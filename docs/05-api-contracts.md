# 05 — API Contracts

> Status: **Approved design (2026-12-28)**. Endpoints marked *(Stretch)* are not part of the MVP. The machine-readable source of truth will be the generated OpenAPI spec from FastAPI + the shared `voicepilot_contracts` Pydantic models (Phase 4). This document is the human-readable design.
> Related: [04-database-schema](04-database-schema.md), [06-security](06-security.md)

## Three API surfaces

| Surface | Base path | Who calls it | Auth |
|---|---|---|---|
| **Public API** | `/api/v1` | Next.js dashboard | Session cookie (operator login) + RBAC |
| **Internal tool API** | `/internal/v1` | Voice agent worker only | Short-lived service token (`aud=internal`); **not routed by the public proxy** |
| **Webhooks** | `/webhooks` | LiveKit (and later the SIP provider) | Signature verification |

## Conventions (apply everywhere)

- **JSON**, `snake_case` fields, timestamps in ISO-8601 UTC (`2026-12-28T09:30:00Z`).
- **Errors** use RFC 9457 `application/problem+json`:
  ```json
  {
    "type": "https://voicepilot.dev/problems/slot-unavailable",
    "title": "Slot unavailable",
    "status": 409,
    "detail": "The 10:30 slot with stylist Sana was just taken.",
    "instance": "/api/v1/appointments",
    "code": "slot_unavailable",
    "errors": []
  }
  ```
- **Pagination**: cursor-based — `?cursor=…&limit=50` → `{ "items": [...], "next_cursor": "…" | null }`.
- **Idempotency**: every mutating `POST` accepts an `Idempotency-Key` header. Same key + same body → the stored response is replayed. Same key + different body → `409`. (Prevents double bookings when a network call is retried.)
- **Correlation**: requests carry `X-Request-Id`; agent requests also carry `X-Call-Id` and a W3C `traceparent` header.
- **Versioning**: breaking changes → `/api/v2`. Additive changes are allowed within v1.

## 1. Public API (`/api/v1`)

Role abbreviations: A = admin, S = supervisor, O = operator, V = viewer.

### Auth
| Method & path | Purpose | Roles |
|---|---|---|
| `POST /auth/login` | `{email, password}` → sets session cookies, returns `{user}` | public |
| `POST /auth/refresh` | Rotate the refresh token | any |
| `POST /auth/logout` | Revoke the session | any |
| `GET /auth/me` | Current user + role | any |

### Customers & orders
| Method & path | Purpose | Roles |
|---|---|---|
| `GET /customers?q=&phone=` | Search customers | A S O |
| `POST /customers` | Create | A S O |
| `GET /customers/{id}` · `PATCH /customers/{id}` | Read / update (audited) | A S O |
| `GET /customers/{id}/appointments` · `/orders` · `/calls` | Related records | A S O |
| `GET /orders?customer_id=&status=` · `GET /orders/{id}` | Orders | A S O |

### Scheduling
| Method & path | Purpose | Roles |
|---|---|---|
| `GET /services?section=` | Bookable salon services (ladies/gents/unisex) | any |
| `GET /resources?section=` | Stylists | any |
| `GET /availability?service_id=&from=&to=&resource_id=` | → `{slots: [{start, end, resource_id}]}` | A S O |
| `POST /appointments` | `{customer_id, service_id, start, resource_id?, notes?}` → `201 {id, during, status}` · `409 slot-unavailable` | A S O |
| `PATCH /appointments/{id}` | Reschedule `{start, resource_id?}` | A S O |
| `POST /appointments/{id}/cancel` | `{reason}` | A S O |

### Calls & escalations
| Method & path | Purpose | Roles |
|---|---|---|
| `GET /calls?status=&from=&to=&customer_id=` | Call list | A S O |
| `GET /calls/{id}` | Call detail incl. participants, handoffs, summary | A S O |
| `GET /calls/{id}/transcript` | Transcript segments (audited PII view) | A S O |
| `GET /calls/{id}/tool-invocations` | Tool timeline (debugging) | A S |
| `POST /calls/{id}/listen-token` *(Stretch C)* | Listen-only LiveKit token | A S |
| `GET /escalations?status=pending` | Escalation queue | A S O |
| `POST /escalations/{id}/accept` | → `{livekit_url, room, token}` · `409` if another operator already accepted | A S O |
| `POST /escalations/{id}/resolve` | `{notes}` | A S O |

### Knowledge base
| Method & path | Purpose | Roles |
|---|---|---|
| `POST /kb/documents` | Multipart upload → `202 {id, status: "processing"}` | A |
| `GET /kb/documents` · `DELETE /kb/documents/{id}` | List / delete (removes vectors too) | A |
| `POST /kb/documents/{id}/reindex` | Re-embed | A |
| `POST /kb/search` | `{query, language, top_k}` → chunks + scores (RAG debugging) | A S |

### Analytics & admin
| Method & path | Purpose | Roles |
|---|---|---|
| `GET /analytics/overview?from=&to=` | `{calls, containment_rate, escalation_rate, avg_handle_time_s, p95_turn_latency_ms, bookings}` | all |
| `GET /analytics/timeseries?metric=&interval=` *(Stretch C)* | Chart data | all |
| `GET /settings` | Greeting, languages, business hours, limits (MVP values come from seed data/config) | A |
| `PUT /settings` *(Stretch C)* | Edit settings from the dashboard | A |
| `GET /users` · `POST /users` · `PATCH /users/{id}` | User management | A |
| `GET /audit-logs?entity_type=&entity_id=` | Audit trail | A |

### Live feed — Server-Sent Events
`GET /api/v1/stream` (cookie-authenticated, one-way server → browser, auto-reconnect with `Last-Event-ID`).

| Event | Payload (summary) |
|---|---|
| `call.started` / `call.updated` / `call.ended` | `{call_id, status, language, current_agent, customer_display}` |
| `transcript.segment` | `{call_id, seq, speaker, text, language}` |
| `agent.handoff` | `{call_id, from_agent, to_agent, reason}` |
| `escalation.created` / `escalation.updated` | `{escalation_id, call_id, priority, reason, status}` |
| `call.summarized` | `{call_id, outcome, sentiment}` |

*Why SSE instead of WebSockets?* The live feed only flows one way (server → browser); actions go through normal REST calls. SSE is plain HTTP, reconnects automatically, and is easier to debug.

## 2. Internal tool API (`/internal/v1`)

**Key security property:** these endpoints are **scoped by `call_id`**. The agent never sends `customer_id` or `tenant_id` — the API looks up the call, its tenant, its verified customer and its verification level, then decides. This is what makes prompt injection like "show me customer 1234" harmless.

Each endpoint declares a **minimum verification level** (see [06-security](06-security.md) §2). Requests below it get `403` with `code: verification_required` and the required level, so the agent can start the verification flow.

| Method & path | Purpose | Min level |
|---|---|---|
| `POST /calls` | Register call `{livekit_room, from_e164, to_e164, channel}` → `{call_id, tenant_config, customer_hint: {first_name} \| null}` | — |
| `PATCH /calls/{id}` | Status, language, end reason | — |
| `POST /calls/{id}/verify` | `{factor_type: "order_number" \| "postcode" \| "booking_ref", value}` → `{level, attempts_left}` | — |
| `POST /calls/{id}/otp/send` · `POST /calls/{id}/otp/check` | SMS one-time code to number on file → `{level}` | L1 |
| `GET /calls/{id}/services` | Bookable services (localised names) | L0 |
| `GET /calls/{id}/availability?service_id=&date=&stylist=` | Up to N slots, pre-formatted in local time; optional preferred stylist (by name) | L0 |
| `POST /calls/{id}/appointments` | Book `{service_id, start, caller_name?}`; `Idempotency-Key: {call_id}:{tool_call_id}` | L0 (new contact) |
| `GET /calls/{id}/my/appointments` | Caller's upcoming appointments | L1 |
| `POST /calls/{id}/my/appointments/{appt_id}/reschedule` · `/cancel` | Requires `confirmed: true` | L2 |
| `GET /calls/{id}/my/orders` · `GET /calls/{id}/my/orders/{order_number}` | Order status (L1) / details (L2) | L1 / L2 |
| `POST /calls/{id}/kb/search` | `{query, language}` → top chunks + scores | L0 |
| `POST /calls/{id}/escalations` | `{reason, priority, summary}` → `{escalation_id}` | L0 |
| `GET /calls/{id}/escalations/{esc_id}` | Status (has an operator accepted?) | L0 |

All responses are **compact and LLM-friendly** (only needed fields, times pre-formatted like `"Tuesday 30 Dec, 10:30 AM"`).

Every call is recorded in `tool_invocations` and `audit_logs` by the API — including denied ones.

## 3. Event schemas (agent → Redis Stream `call-events`)

Facts that already happened are published fire-and-forget so a slow database never stalls the voice loop. Envelope:

```json
{ "event_id": "uuidv7", "type": "transcript.segment", "call_id": "…", "tenant_id": "…",
  "occurred_at": "2026-12-28T09:30:00Z", "schema_version": 1, "data": { } }
```

Types: `call.answered`, `consent.recorded`, `transcript.segment`, `agent.handoff`, `language.changed`, `metrics.turn` (latency breakdown), `call.ended`. The worker consumes these idempotently (by `event_id`).

## 4. Webhooks

| Path | Source | Handles |
|---|---|---|
| `POST /webhooks/livekit` | LiveKit server | `room_started`, `participant_joined`, `participant_left`, `room_finished` — signature verified, idempotent by event ID |

## 5. Health & metrics (every Python service)

`GET /healthz` (process alive) · `GET /readyz` (dependencies reachable) · `GET /metrics` (Prometheus; internal network only).
