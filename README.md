# VoicePilot AI

A multilingual (English / Urdu / Roman Urdu) AI voice operations assistant for a **fictional Pakistani salon**: it answers calls, books appointments, checks order status, answers questions from a knowledge base, and hands difficult calls to a human operator — with a live monitoring dashboard.

> **Learning project.** Built step by step with production-style practices. All customer data is synthetic.

**Status:** Phases 2.1 (repository tooling) and 2.2 (Docker Compose foundation) complete. In progress: Phase 2.3 (minimal FastAPI service). See the [roadmap](docs/09-implementation-plan.md).

## Documentation

Start at [docs/README.md](docs/README.md) — requirements, architecture, agents, schema, API, security, risks, plan and the [decision log](docs/10-decisions.md).

## Development setup

Development happens inside **WSL 2 (Ubuntu)** on Windows, or natively on Linux/macOS (decision T-11).

1. **Windows only — install WSL Ubuntu** (PowerShell as administrator, then reboot if asked):
   ```powershell
   wsl --install -d Ubuntu
   ```
   Open *Ubuntu* from the Start menu and create your Linux user. Enable *Settings → Resources → WSL integration → Ubuntu* in Docker Desktop.
2. **Install tools** (inside Ubuntu):
   ```bash
   sudo apt update && sudo apt install -y git curl
   curl -LsSf https://astral.sh/uv/install.sh | sh   # installs uv
   ```
3. **Clone into the Linux filesystem** (not `/mnt/c/...`, which is slow):
   ```bash
   git clone <repository-url> ~/voicepilot-ai && cd ~/voicepilot-ai
   ```
4. **Install dependencies and git hooks:**
   ```bash
   uv sync
   uv run pre-commit install
   ```

## Everyday commands

| Task | Command |
|---|---|
| Run all tests (integration tests need Docker) | `uv run pytest` |
| Run quick tests only | `uv run pytest -m "not integration"` |
| Lint | `uv run ruff check .` |
| Format | `uv run ruff format .` |
| Type-check | `uv run mypy` |
| All pre-commit hooks (incl. gitleaks secret scan) | `uv run pre-commit run --all-files` |

## Run the API

With the local infrastructure running (next section), start the API from the repository root:

```bash
uv run uvicorn voicepilot_api.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

| Endpoint | Purpose |
|---|---|
| http://127.0.0.1:8000/healthz | Liveness: the process is up (always 200) |
| http://127.0.0.1:8000/readyz | Readiness: 200 if Postgres, Redis and Qdrant answer, otherwise 503 |
| http://127.0.0.1:8000/metrics | Prometheus metrics |
| http://127.0.0.1:8000/docs | Interactive API docs (not in production) |

Logs are JSON lines on stdout; every response carries an `X-Request-Id` header that also appears in the logs.

## Local infrastructure (Docker Compose)

Six supporting services run in Docker: PostgreSQL, Redis, Qdrant, LiveKit, Prometheus and Grafana. Every port is bound to `127.0.0.1`, so they are reachable only from this computer.

**First time:** create `.env` from the example and replace every `change-me` value (e.g. with `openssl rand -hex 32`), then restrict it to your user:

```bash
cp .env.example .env && chmod 600 .env   # then edit .env
```

`.env` also sets `COMPOSE_FILE`, so plain `docker compose` commands work from the repository root.

| Task | Command |
|---|---|
| Start everything (background) | `docker compose up -d` |
| Status and health | `docker compose ps` |
| Run the acceptance checks | `scripts/verify-compose.sh` |
| Follow one service's logs | `docker compose logs -f postgres` |
| Stop (keep data) | `docker compose down` |
| Stop and **delete all data** | `docker compose down -v` |

| Service | Address | Login |
|---|---|---|
| PostgreSQL 18 | `127.0.0.1:5432` | `VP_POSTGRES_USER` / `VP_POSTGRES_PASSWORD` |
| Redis 8.12 | `127.0.0.1:6379` | `VP_REDIS_PASSWORD` |
| Qdrant 1.21 | http://127.0.0.1:6333 | header `api-key: <VP_QDRANT_API_KEY>` |
| LiveKit 1.14 | http://127.0.0.1:7880 (+ 7881/tcp, 7882/udp) | `VP_LIVEKIT_API_KEY` / `VP_LIVEKIT_API_SECRET` |
| Prometheus 3.17 | http://127.0.0.1:9090 | — (local only) |
| Grafana 13.4 | http://127.0.0.1:3001 | `VP_GRAFANA_ADMIN_USER` / `VP_GRAFANA_ADMIN_PASSWORD` |

Grafana reads the admin login from `.env` only when its data volume is first created. To change it later, use the Grafana UI, or reset with `docker compose down -v` (deletes all data).

## Repository layout

```
packages/core/        domain + application services (no web/voice framework code)
packages/contracts/   models shared by the API and the voice agent
apps/api/             FastAPI service (settings, logging, health, metrics)
infra/compose/        docker-compose.yml + LiveKit config
infra/prometheus/     Prometheus scrape config
infra/grafana/        Grafana provisioning (data sources)
scripts/              developer scripts (e.g. verify-compose.sh)
docs/                 design documentation; docs/adr/ decision records
```

More apps (agent, worker, dashboard) arrive in later phases.

## Branches

`main` holds reviewed work. Each milestone is developed on a branch named `feature/phase-<n>.<m>-<short-name>` and merged into `main` after review (see `CLAUDE.md`).

## Configuration

Copy `.env.example` to `.env` and fill in values locally. `.env` is git-ignored — never commit secrets.
