# CLAUDE.md — VoicePilot AI

Multilingual (English / Urdu / Roman Urdu) AI voice operations assistant: answers calls, books appointments, looks up orders, answers from a knowledge base, escalates to humans, with a monitoring dashboard. **This is a learning project built with production-style practices.**

Full design lives in `docs/` — start at `docs/README.md`. Decisions and their status (Approved / Deferred) are in `docs/10-decisions.md`.

**Demo business:** a fictional Pakistani salon (ladies/gents sections, stylists, services, product & gift-voucher orders). All data is synthetic.

## Current phase

**Phase 1 (discovery & architecture) — approved 2026-12-28.** **Phase 2.1 (repo tooling) complete** and merged into `main` (PR #1). **Phase 2.2 (Docker Compose foundation) complete** and merged into `main` (PR #2). **Phase 2.3 (minimal FastAPI service) in progress** on `feature/phase-2.3-api-skeleton`; do not push or merge it without owner approval. Roadmap: `docs/09-implementation-plan.md` — the MVP ends at Phase 11; Stretch A–C are optional.

- **Approved decisions** may not be changed without a new owner decision recorded in `docs/10-decisions.md`.
- **Deferred decisions** (D-04b, D-05, D-06, D-10, D-11, D-13, D-17) are decided at the start of the phase named in the log — raise them with the owner then; don't pre-empt them.
- Don't build stretch features (telephony, MFA, tracing, hybrid search, QA scoring, listen-in, settings UI, real SMS) inside MVP phases.

## How to work in this repo

- **Plan before implementing.** For any non-trivial change, state the plan and which docs it touches first.
- **Work one milestone at a time.** Each milestone ends with its acceptance test passing and CI green. Don't build ahead of the current phase.
- **Ask before** adding a new service, a new external provider, a new dependency with a large footprint, or changing anything marked *Proposed*/*Approved* in `docs/10-decisions.md`.
- **Keep docs in sync.** If a change alters architecture, schema, API contracts, agent responsibilities or security rules, update the matching `docs/` file and the decision log **in the same change**.
- **Explain important decisions in beginner-friendly language** — the owner is learning. Avoid listing many alternatives; recommend one and say why.
- **Never invent API keys, credentials, phone numbers or endpoints.** Use `.env.example` with placeholder names only; real values go in an untracked `.env`. If a step needs an account, stop and tell the owner.

## Architecture rules (non-negotiable)

1. **The LLM is untrusted.** Authorization, identity verification and limits are enforced by deterministic code in the API — never by prompts.
2. **The voice agent (`apps/agent`) never accesses Postgres/Redis data directly** and never imports `packages/core`. It calls the API's internal endpoints (`/internal/v1/calls/{call_id}/...`) via a typed client and publishes events to the Redis Stream.
3. **Internal tools are scoped by `call_id`.** Tools never accept `customer_id` or `tenant_id` from the LLM.
4. **Layering in `packages/core`:** `domain` (pure Python) ← `services` ← interfaces (routers/jobs). Services depend on `ports` (Protocols); `adapters` implement them. Dependencies point inward (import-linter enforces it).
5. **Providers (STT/TTS/LLM/embeddings/SMS) are pluggable via config.** No provider SDK imports outside `packages/providers` or `core/adapters`.
6. **Urdu script convention:** STT output and TTS input are Urdu script; the LLM replies in Urdu script for Urdu callers. Roman Urdu is a text/display format only.
7. **Multi-agent orchestration uses LiveKit Agents' native handoffs.** Do not add LangGraph/CrewAI without an approved decision.
8. Every business table has `tenant_id`; every query filters by it.

## Conventions

- **Python 3.12**, managed with `uv` (workspace). Type hints everywhere; `mypy --strict` on `packages/core`.
- **Lint/format:** Ruff. **Tests:** pytest (+ testcontainers for integration). Dashboard: Next.js + TypeScript (strict), pnpm.
- IDs: UUIDv7. Time: `timestamptz` in UTC; display in the tenant timezone (`Asia/Karachi`). Money: integer minor units. Phones: E.164.
- API: `/api/v1` (public), `/internal/v1` (agent only), RFC 9457 problem+json errors, cursor pagination, `Idempotency-Key` on mutating POSTs.
- Logging: structlog JSON with `call_id` / `request_id`. **Never log** phone numbers, transcripts, OTPs or verification answers. No PII in Prometheus labels.
- Migrations: Alembic only; never edit an applied migration.
- Commits: small, focused, conventional-style messages (`feat:`, `fix:`, `docs:`, `chore:`, `test:`). Don't commit or push unless asked.
- **Branches (T-12):** never work directly on `main`. One branch per milestone: `feature/phase-<n>.<m>-<short-name>` (e.g. `feature/phase-2.2-compose`). Merge into `main` only after owner review (via pull request once CI exists). Remote: public GitHub repo — so never commit secrets, real customer data, or personal email addresses.

## Testing expectations

- New domain logic → unit tests. New endpoint → API test including the RBAC/verification-level matrix. New agent behaviour → a scripted scenario (deterministic assertions on tool calls/handoffs).
- Security-relevant changes must keep the prompt-injection and verification eval suites passing.
- LLM-judged evals are not run on every change (cost); deterministic tests are.

## Commands

Run from the repo root (inside WSL Ubuntu):

| Task | Command |
|---|---|
| Install / update dependencies | `uv sync` |
| Tests | `uv run pytest` |
| Lint / format | `uv run ruff check .` · `uv run ruff format .` |
| Type-check | `uv run mypy` |
| All hooks incl. gitleaks | `uv run pre-commit run --all-files` |
| Add a dependency | `uv add <pkg>` (in the member's directory) · dev tool: `uv add --dev <pkg>` (repo root) |
| Local infrastructure | `docker compose up -d` · `docker compose ps` · `docker compose down` (`-v` deletes all data) — `.env` sets `COMPOSE_FILE` |
| Infrastructure acceptance checks | `scripts/verify-compose.sh` |
| Quick tests (no Docker) | `uv run pytest -m "not integration"` |
| Run the API locally | `uv run uvicorn voicepilot_api.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log` |

API conventions (Phase 2.3): build the app with `create_app(settings, checks)` so tests can inject fakes; settings via `Settings` (`VP_` prefix, secrets as `SecretStr`); log with structlog key-value events, never exception messages from drivers; metrics labels use route templates only. Tests needing Docker are marked `@pytest.mark.integration` and pin images from `infra/compose/docker-compose.yml`; share test helpers through fixtures, not `from conftest import`.

Infrastructure rules (Phase 2.2): every published port binds to `127.0.0.1`; images are pinned to exact versions; all credentials come from `.env` (compose fails fast if missing); containers run as non-root with `no-new-privileges`; never use LiveKit `--dev` mode. Grafana is on host port **3001** (3000 is reserved for the Next.js dashboard).

Only document commands that exist.

## Environment notes

- **Develop inside WSL 2 Ubuntu (T-11)**, with the repo cloned in the Linux filesystem (`~/voicepilot-ai`), not `/mnt/c`. Reason: Windows Smart App Control on the owner's machine blocks unsigned native binaries (mypy's compiled modules, gitleaks, venv launcher `.exe`s). Do not suggest disabling Smart App Control.
- LF line endings everywhere (`.gitattributes`); Docker Desktop with WSL integration for Ubuntu.
