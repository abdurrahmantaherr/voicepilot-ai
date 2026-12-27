# 04 — Initial Database Schema

> Status: **Approved design (2026-12-28)** for the fictional salon (D-01). This is a design, not a migration. The first Alembic migration is written in Phase 3.
> Related: [02-architecture](02-architecture.md), [05-api-contracts](05-api-contracts.md), [06-security](06-security.md)

## Beginner's guide to the choices

- **PostgreSQL is the system of record.** Anything that must survive a restart or be audited lives here.
- **Redis is short-term memory.** Live call state, job queues, rate-limit counters, OTP codes — all with expiry times (TTLs).
- **Qdrant stores vectors only.** Text chunks and their metadata are also kept in Postgres so we can always rebuild Qdrant from Postgres.
- **IDs are UUIDv7** (`uuidv7()` is built into PostgreSQL 18). UUIDv7 values are time-ordered, so they index well, and they don't reveal how many customers you have (unlike 1, 2, 3…).
- **All timestamps are `timestamptz` stored in UTC.** The tenant's timezone (e.g. `Asia/Karachi`) is used only for display and for working out business hours.
- **Money is stored in minor units** (`price_minor = 150000` means PKR 1,500.00) to avoid floating-point rounding errors.
- **Phone numbers are stored in E.164** format (`+923001234567`).
- **Single tenant for now, multi-tenant ready.** Every business table has `tenant_id`, and indexes lead with it. One tenant is seeded.

## Double-booking prevention (the most important constraint)

Appointments store their time as a range: `during tstzrange` (e.g. `[10:00, 10:30)`). PostgreSQL's **exclusion constraint** makes the *database itself* refuse two active appointments for the same resource whose ranges overlap:

```sql
EXCLUDE USING gist (resource_id WITH =, during WITH &&)
  WHERE (status IN ('pending', 'confirmed'))
```

Even if two callers try to book the same slot at the same millisecond, exactly one wins. The API turns the loser's error into a `409 slot-unavailable` response. (Requires the `btree_gist` extension.)

## Enums

| Enum | Values |
|---|---|
| `user_role` | admin, supervisor, operator, viewer |
| `appointment_status` | pending, confirmed, cancelled, completed, no_show |
| `appointment_source` | agent, dashboard |
| `order_status` | pending, paid, shipped, delivered, cancelled, refunded |
| `call_status` | ringing, active, escalated, completed, abandoned, failed |
| `call_direction` | inbound, outbound *(outbound unused in MVP)* |
| `channel` | sip, web, text |
| `speaker` | caller, agent, operator, system |
| `verification_level` | L0, L1, L2 |
| `escalation_status` | pending, accepted, resolved, callback_scheduled, expired |
| `kb_doc_status` | uploaded, processing, ready, failed |
| `language_code` | en, ur |
| `salon_section` | ladies, gents, unisex |
| `script_code` | latin, arabic *(Roman Urdu = `ur` + `latin`)* |

## Tables

Common columns on every table unless noted: `id uuid PK DEFAULT uuidv7()`, `created_at timestamptz NOT NULL DEFAULT now()`, `updated_at timestamptz NOT NULL DEFAULT now()`.

### Tenancy & users

| Table | Columns & constraints |
|---|---|
| **tenants** | name, timezone (`Asia/Karachi`), default_language, enabled_languages `language_code[]`, settings `jsonb` (greeting text, escalation timeout, limits) |
| **tenant_phone_numbers** | tenant_id FK, phone_e164 UNIQUE — maps dialled number → tenant |
| **users** | tenant_id FK, email `citext`, password_hash, display_name, role `user_role`, is_active, mfa_secret_encrypted NULL, last_login_at · UNIQUE(tenant_id, email) |

### Customers

| Table | Columns & constraints |
|---|---|
| **customers** | tenant_id, full_name, preferred_language, preferred_resource_id NULL FK resources (preferred stylist), email NULL, postcode NULL, notes, deleted_at NULL (soft delete) |
| **customer_phone_numbers** | tenant_id, customer_id FK, phone_e164, is_primary, verified_at · UNIQUE(tenant_id, phone_e164) |

### Scheduling

| Table | Columns & constraints |
|---|---|
| **services** | tenant_id, name, name_ur, section `salon_section`, duration_minutes, buffer_minutes, price_minor, currency (PKR), is_active |
| **resources** | tenant_id, name, kind (`stylist`; `station` possible later), section `salon_section`, is_active — salon stylists/beauticians |
| **resource_services** | resource_id FK, service_id FK · PK(resource_id, service_id) |
| **business_hours** | tenant_id, resource_id NULL (NULL = whole business), weekday `smallint` 0–6, opens_at `time`, closes_at `time` |
| **availability_exceptions** | tenant_id, resource_id NULL, during `tstzrange`, kind (`closed`/`extra_open`), reason |
| **appointments** | tenant_id, customer_id FK, service_id FK, resource_id FK, **during `tstzrange` NOT NULL**, status, source, call_id NULL FK, idempotency_key NULL, notes, cancelled_reason · **EXCLUDE (above)** · UNIQUE(tenant_id, idempotency_key) · INDEX(tenant_id, customer_id, lower(during)) |

### Orders (salon product & gift-voucher orders; VoicePilot-owned, seeded with synthetic data — D-16)

| Table | Columns & constraints |
|---|---|
| **orders** | tenant_id, customer_id FK, order_number, status, total_minor, currency, placed_at, shipping_postcode, tracking_ref · UNIQUE(tenant_id, order_number) |
| **order_items** | order_id FK, sku, name, qty, unit_price_minor |

### Calls & conversations

| Table | Columns & constraints |
|---|---|
| **calls** | tenant_id, livekit_room UNIQUE, sip_call_id NULL, direction, channel, from_e164_hash, from_e164_last4, to_e164, customer_id NULL, status, language, **verification_level** (default L0), verification_failures `smallint`, started_at, answered_at, ended_at, end_reason, transcript_enabled bool, contained bool (resolved without a human) · INDEX(tenant_id, started_at DESC), INDEX(customer_id) |
| **call_participants** | call_id FK, kind (caller/agent/operator), identity, user_id NULL, joined_at, left_at |
| **transcript_segments** | call_id FK, seq int, speaker, agent_name NULL, text (redacted, original script), text_roman NULL (Roman Urdu transliteration, filled post-call), language, script, stt_confidence NULL, started_at, ended_at · UNIQUE(call_id, seq) |
| **agent_handoffs** | call_id FK, from_agent, to_agent, reason |
| **tool_invocations** | call_id FK, agent_name, tool_name, args `jsonb` (redacted), result_status (ok/denied/error), error_code NULL, latency_ms · INDEX(tool_name, created_at) |
| **escalations** | tenant_id, call_id FK, reason, priority, status, summary, assigned_user_id NULL, requested_at, accepted_at, resolved_at, callback_at, version int (optimistic lock: only one operator can accept) |
| **call_summaries** | call_id PK/FK, summary, intent, outcome, sentiment, follow_ups jsonb, model, qa_score numeric NULL, qa_details jsonb NULL (QA columns filled only from Stretch C) |
| **consent_records** | call_id FK, customer_id NULL, consent_type (ai_disclosure / transcription), granted bool, method (implied / explicit), disclosure_version |

> Why store a **hash + last 4 digits** of the caller number on `calls` instead of the full number? It lets us match repeat callers and show "…4567" to operators while keeping raw phone numbers out of the high-volume call table. The full number lives only in `customer_phone_numbers`.

### Knowledge base

| Table | Columns & constraints |
|---|---|
| **kb_documents** | tenant_id, title, source_uri, mime_type, language, status, checksum, version, uploaded_by FK users, error NULL |
| **kb_chunks** | document_id FK, chunk_index, text, token_count, language · `id` is also the Qdrant point ID |

Qdrant collection `kb_chunks`: one vector per chunk, payload `{tenant_id, document_id, language, chunk_index}`. Every search filters on `tenant_id`.

### Cross-cutting

| Table | Columns & constraints |
|---|---|
| **audit_logs** | tenant_id, actor_type (user/agent/system), actor_id, action, entity_type, entity_id, before jsonb, after jsonb, call_id NULL · append-only (app role has INSERT/SELECT only) · INDEX(entity_type, entity_id) |
| **idempotency_keys** | key, tenant_id, request_hash, response jsonb, expires_at · PK(tenant_id, key) |

## Entity relationships (simplified)

```
tenants ─┬─< users
         ├─< customers ─┬─< customer_phone_numbers
         │              ├─< appointments >── services, resources
         │              └─< orders ─< order_items
         ├─< calls ─┬─< transcript_segments
         │          ├─< agent_handoffs
         │          ├─< tool_invocations
         │          ├─< escalations
         │          ├─< consent_records
         │          └── call_summaries (1:1)
         └─< kb_documents ─< kb_chunks  ⇢ Qdrant points
```

## What lives in Redis (all keys tenant-prefixed, all with TTLs)

| Key / structure | Purpose | TTL |
|---|---|---|
| `t:{tenant}:call:{id}:state` | Live call snapshot for the dashboard | call end + 24 h |
| `t:{tenant}:calls:active` (set) | Active calls list | — (maintained) |
| Stream `call-events` | Fire-and-forget events from the agent → worker persists to Postgres | trimmed |
| Pub/sub `dashboard:{tenant}` | Fan-out to the SSE live feed | — |
| `t:{tenant}:otp:{call_id}` | Hashed OTP + attempt counter | 5 min |
| `t:{tenant}:hold:{resource}:{start}` | Short slot hold while a caller confirms | 2 min |
| `rl:*` | Rate-limit counters | window |
| arq queues | Background jobs | — |

## Resolved questions

- Orders are **owned** by VoicePilot and seeded with synthetic data (D-16, approved). External sync is out of MVP scope.
- Salon specifics (D-01, approved): `section` on services and stylists, optional `preferred_resource_id` on customers.
