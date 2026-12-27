# 09 — Phased Implementation Plan

> Status: **Approved roadmap (2026-12-28)**. Each milestone is small, ends with **CI green**, and has an **acceptance test**. A phase starts only after the owner accepts the previous one.
> Related: [01-prd](01-prd.md), [02-architecture](02-architecture.md), [08-risks](08-risks.md), [10-decisions](10-decisions.md)

Principle: **text first, voice second, phone last** — each phase adds one new kind of complexity.
The **MVP ends at Phase 11**. Stretch phases A–C are optional.

## Phase 1 — Product discovery & architecture ✅
Deliverables: `docs/01`–`10`, `CLAUDE.md`, decision review. Accepted by owner 2026-12-28.

## Phase 2 — Foundations (no business features, no accounts)

Progress: **2.1 ✅ complete** (2026-12-28 — pytest, Ruff, mypy and all pre-commit hooks incl. gitleaks pass in WSL Ubuntu) · **2.2 ✅ complete** (2026-12-28 — all 33 `scripts/verify-compose.sh` checks pass; PR #2) · **2.3 implemented — in owner review** (26 unit + 3 integration tests; manual `/readyz` 200 → 503 → 200 against the stack) · 2.4

| # | Milestone | Acceptance test |
|---|---|---|
| 2.1 | Repo tooling: `uv` workspace (`packages/core`, `packages/contracts`, `apps/api`), Ruff, mypy, pytest, pre-commit, gitleaks, `.editorconfig`, `.gitattributes`, `.gitignore`, `.env.example`, README, ADR template | `uv run pytest` passes a smoke test; `uv run ruff check .` and `uv run mypy` clean; gitleaks hook runs |
| 2.2 | `infra/compose`: postgres 18, redis, qdrant, livekit-server (config file + `.env` keys, no `--dev`), prometheus, grafana — healthchecks, persistent volumes, ports bound to `127.0.0.1`, credentials from `.env` (T-13) | `docker compose up -d` → all services `healthy`; `scripts/verify-compose.sh` passes |
| 2.3 | Minimal FastAPI app: `/healthz`, `/readyz` (Postgres, Redis, Qdrant), `/metrics`, pydantic-settings, structlog JSON logs with request IDs | Integration test (testcontainers): `/readyz` = 200 with deps up, 503 with Postgres down |
| 2.4 | GitHub Actions CI: lint, typecheck, tests, docker build, gitleaks, dependency audit | A PR shows a green CI run |

## Phase 3 — Domain & data (salon)
- Alembic migration for [04-database-schema](04-database-schema.md); seed script for the fictional salon (sections, services, stylists, hours, closures, synthetic customers, product/voucher orders).
- Availability service (`Asia/Karachi`, buffers, exceptions, optional preferred stylist) and booking with idempotency.
- **Accept:** two concurrent bookings of the same stylist/slot → exactly one succeeds, one `409`; availability tests across Karachi ↔ UTC day boundaries; migration up/down test.

## Phase 4 — Public & internal API
- Operator auth (Argon2id, secure cookies, CSRF), RBAC, problem+json, pagination, idempotency middleware.
- `contracts` package; call-scoped internal tool endpoints; verification state machine L0–L2 with the **console SMS fake**; audit logging.
- **Accept:** RBAC matrix test (every endpoint × role); internal call without service token → 401; order details at L0 → 403 `verification_required`; 3 wrong factors → lockout.

## Phase 5 — Text-only agent (English)
- **Decide D-05 (LLM provider) at the start of this phase** — first account/API key needed.
- LiveKit Agents worker in text/console mode; Receptionist + Appointment agents; `CallState`; typed API client; limits/circuit breaker.
- **Accept:** 10 scripted English salon scenarios pass (correct handoff, confirmation before booking, no invented slots, preferred-stylist request).

## Phase 6 — Verification, orders & multilingual
- Customer & Order agent; OTP flow (fake SMS); Urdu and Roman Urdu prompts with the Urdu-script output rule.
- **Accept:** scenario evals pass for EN / UR / Roman UR input; prompt-injection suite (≥ 20 cases) → zero unauthorised tool executions; script assertions pass.

## Spike S-1 — Urdu STT/TTS benchmark *(any time after Phase 2; before Phase 9)*
- 20–50 consented clips (English, Urdu, code-switched salon phrases); WER for Soniox vs Deepgram; listen test of Azure ur-PK vs Cartesia Sonic 3.6; optionally test whether OpenAI `gpt-transcribe` can be prompted to Roman Urdu.
- **Accept:** ADR in `docs/adr/` that **decides D-06** with measured numbers.

## Phase 7 — Knowledge base (RAG, dense search)
- **Decide D-10 (embeddings) at the start of this phase.**
- Upload → chunk → embed → Qdrant (worker job); Knowledge agent with retrieval threshold; Roman Urdu query normalisation. Salon KB: price list, packages, aftercare, policies.
- **Accept:** 30-question eval set — ≥ 85 % judged correct, correct abstention on out-of-KB questions; poisoned-document test does not change behaviour.

## Phase 8 — Events & live dashboard
- Redis Stream → worker persistence; SSE feed; Next.js dashboard: login, live calls, transcript view, call history, customer view with previous calls/appointments.
- **Accept:** a text conversation appears live in the dashboard and is persisted; viewer role sees no PII.

## Phase 9 — Voice in the browser
- **Decide D-04b (LiveKit Cloud vs self-hosted for voice) at the start of this phase**, using the D-06 result.
- STT/TTS/LLM via the provider factory; VAD + STT endpointing (no Urdu turn-detector model); language switching; Prometheus metrics from LiveKit events; Grafana "Voice latency" board.
- **Accept:** a browser call completes a booking in English and in Urdu; p95 turn latency < 2 s (shown in Grafana).

## Phase 10 — Human escalation
- Escalation agent, escalation queue UI, operator joins the room, SilentObserver, callback fallback.
- **Accept:** operator accepts and talks with the caller; AI goes silent; a second accept → `409`; no accept within 60 s → callback scheduled.

## Phase 11 — Post-call summary & overview analytics → **MVP complete**
- Worker job: summary, intent, outcome, sentiment, Roman Urdu transliteration; overview analytics endpoint and page.
- **Accept:** every completed call has a summary and transliteration within 60 s; overview page shows containment, escalation rate, handle time, bookings; end-to-end MVP demo script passes.

---

## Stretch phases (optional, after MVP)

### Stretch A — Telephony
- **Decide D-17 (telephony provider).** LiveKit SIP inbound + dispatch rule using LiveKit's free **US** number; caller-ID lookup; tenant from dialled number.
- **Accept:** a real phone call books an appointment end to end.

### Stretch B — Hardening
- **Decide D-13 (retention values).** MFA, daily spend cap, retention jobs, OpenTelemetry tracing, backups, rate-limit tuning, load tests, security review, runbooks.
- **Accept:** all *Hardening* items in [06-security](06-security.md) §11 pass; one trace spans agent → api → db; load-test report.

### Stretch C — Extras
- Hybrid (dense + sparse) search, QA scoring, time-series analytics, settings UI, supervisor listen-in, real SMS provider (**D-11**), Pakistani phone number research (PTA, local SIP trunk).
