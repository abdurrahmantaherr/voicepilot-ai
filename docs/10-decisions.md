# 10 — Decision Log

> Statuses: **Approved** (owner approved — do not change without a new owner decision) · **Deferred** (to be decided at the named phase; the recommended default is only a starting point) · **Proposed** (awaiting approval).
> When a decision is made or changed, update this log **and** the affected docs in the same change (see `CLAUDE.md`). Larger decisions also get a record in `docs/adr/NNNN-title.md`.

## A. Product & architecture decisions

| ID | Decision | Outcome / recommended default | Status | Decide at |
|---|---|---|---|---|
| D-01 | Demo business | **Fictional Pakistani salon** (ladies/gents sections, stylists, services, product/voucher orders) | **Approved** 2026-12-28 | — |
| D-02 | Tenancy | Single tenant, `tenant_id` on every business table, no RLS yet | **Approved** 2026-12-28 | — |
| D-03 | Agent data access | Agent calls call-scoped internal API endpoints; never touches the DB | **Approved** 2026-12-28 | — |
| D-04a | LiveKit for local development | Self-hosted `livekit-server` in Docker Compose, configured by `infra/compose/livekit.yaml` with API key/secret from `.env` — the insecure `--dev` flag is not used (refined by T-13) | **Approved** 2026-12-28 | — |
| D-04b | LiveKit for voice/telephony | Recommended: LiveKit Cloud Build plan. Note: free plan is a hard cap with ~$2.50 Inference credit; phone numbers US-only | **Deferred** | Phase 9 |
| D-05 | LLM provider | Recommended: choose by Urdu-script + tool-calling eval; Anthropic Claude Haiku-tier as first candidate | **Deferred** | Phase 5 |
| D-06 | STT / TTS providers | Recommended: STT Soniox (fallback Deepgram); TTS Azure ur-PK (fallback Cartesia Sonic 3.6) | **Deferred** | Spike S-1 / Phase 9 |
| D-07 | Roman Urdu policy | Urdu script internally and for TTS; Roman Urdu as text only (post-call transliteration, KB query normalisation) | **Approved** 2026-12-28 | — |
| D-08 | Caller verification policy | L0–L3; L1 = caller ID + booking/order number or postcode; L2 adds SMS OTP; console SMS fake in development | **Approved** 2026-12-28 | — |
| D-09 | Vector store | Qdrant | **Approved** 2026-12-28 | — |
| D-10 | Embeddings | Recommended: BGE-M3 self-hosted (dense first); fallback hosted (Cohere) | **Deferred** | Phase 7 |
| D-11 | SMS provider | Console fake until needed | **Deferred** | Stretch C |
| D-12 | Recording & consent | Disclose AI + transcription at call start; implied consent by continuing; no raw audio stored | **Approved** 2026-12-28 | — |
| D-13 | Retention values | Proposed: transcripts 90 days, call metadata 12 months, audit logs 1 year (configurable) | **Deferred** | Stretch B |
| D-14 | Dashboard auth | Built into the FastAPI API: Argon2id, secure cookies, RBAC (admin/supervisor/operator/viewer); MFA in Stretch B | **Approved** 2026-12-28 | — |
| D-15 | MVP exclusions | Inbound only; no payments, outbound calling, or SMS/WhatsApp/chat channels | **Approved** 2026-12-28 | — |
| D-16 | Orders data source | VoicePilot-owned `orders` table with synthetic salon product/voucher orders | **Approved** 2026-12-28 | — |
| D-17 | Telephony provider | Recommended: LiveKit SIP with the free US number first; Pakistani number researched later | **Deferred** | Stretch A |
| D-18 | MVP scope | MVP ends at Phase 11 (browser voice, EN/UR, booking, verification with SMS fake, orders, dense RAG, escalation, summaries, overview analytics); telephony, hardening and extras are stretch phases | **Approved** 2026-12-28 | — |

## B. Technical defaults

| ID | Decision | Status |
|---|---|---|
| T-01 | Monorepo: `uv` workspace (Python 3.12) + `pnpm` (Next.js 16, TypeScript) | **Approved** 2026-12-28 |
| T-02 | LiveKit Agents `~=1.9` with native multi-agent handoffs; no LangGraph/CrewAI | **Approved** 2026-12-28 |
| T-03 | Ports-and-adapters layering in `packages/core`; `apps/agent` never imports `core` | **Approved** 2026-12-28 |
| T-04 | PostgreSQL 18 (`uuidv7()` IDs, `timestamptz` UTC, money in minor units, E.164 phones) | **Approved** 2026-12-28 |
| T-05 | SQLAlchemy 2.0 async + asyncpg + Alembic | **Approved** 2026-12-28 |
| T-06 | arq jobs; Redis Stream for call events; Redis pub/sub → SSE for the live dashboard | **Approved** 2026-12-28 |
| T-07 | REST `/api/v1`, RFC 9457 problem+json, cursor pagination, `Idempotency-Key` on mutating POSTs | **Approved** 2026-12-28 |
| T-08 | structlog JSON logs, Prometheus metrics from LiveKit events; OpenTelemetry in Stretch B | **Approved** 2026-12-28 |
| T-09 | pytest + testcontainers; LiveKit Agents test helpers; scenario evals (deterministic per PR, LLM-judged on demand/nightly) | **Approved** 2026-12-28 |
| T-10 | Ruff, mypy, pre-commit, gitleaks, import-linter, GitHub Actions | **Approved** 2026-12-28 |
| T-11 | Development environment: **WSL 2 Ubuntu** (repo in the Linux filesystem). Reason: Windows Smart App Control blocks unsigned native tools (mypy, gitleaks, venv launchers) on the owner's machine; Smart App Control stays on | **Approved** 2026-12-28 |
| T-12 | Source control: **public GitHub repo**; `main` holds reviewed work; one branch per milestone `feature/phase-<n>.<m>-<name>`, merged after owner review | **Approved** 2026-12-28 |
| T-13 | Local infrastructure conventions (Phase 2.2): ports bound to `127.0.0.1`; exact image tags; all credentials from `.env` incl. Redis password and Qdrant API key; non-root containers (Qdrant `-unprivileged` image, LiveKit uid 65532) with `no-new-privileges`; LiveKit runs from a config file with `.env` keys instead of the insecure `--dev` flag (refines D-04a); Grafana on host port 3001; `.env` sets `COMPOSE_FILE` | **Approved** 2026-12-28 |

## C. Change history

| Date | Change |
|---|---|
| 2026-12-28 | Initial decision set proposed in Phase 1 |
| 2026-12-28 | Decision review: factual correction to D-04 (LiveKit free-tier limits) |
| 2026-12-28 | Owner approval: D-01 changed from clinic to **salon**; MVP scope reduced (new D-18); postponements applied (D-04 split into D-04a approved / D-04b deferred; D-05, D-06, D-10, D-11, D-13 deferred; new D-17 deferred); all other defaults and T-01–T-10 approved |
| 2026-12-28 | Phase 2.1: owner approved T-11 (develop in WSL Ubuntu, after Smart App Control blocked mypy/gitleaks on Windows) and T-12 (public GitHub repo, feature branch per milestone) |
| 2026-12-28 | Phase 2.2: owner approved T-13 (local infrastructure conventions); D-04a wording updated to match (LiveKit config file + `.env` keys, no `--dev`) |
