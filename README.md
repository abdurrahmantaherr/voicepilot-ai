# VoicePilot AI

A multilingual (English / Urdu / Roman Urdu) AI voice operations assistant for a **fictional Pakistani salon**: it answers calls, books appointments, checks order status, answers questions from a knowledge base, and hands difficult calls to a human operator — with a live monitoring dashboard.

> **Learning project.** Built step by step with production-style practices. All customer data is synthetic.

**Status:** Phase 2.1 (repository tooling) complete. Next: Phase 2.2 (Docker Compose foundation). See the [roadmap](docs/09-implementation-plan.md).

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
| Run tests | `uv run pytest` |
| Lint | `uv run ruff check .` |
| Format | `uv run ruff format .` |
| Type-check | `uv run mypy` |
| All pre-commit hooks (incl. gitleaks secret scan) | `uv run pre-commit run --all-files` |

## Repository layout

```
packages/core/        domain + application services (no web/voice framework code)
packages/contracts/   models shared by the API and the voice agent
apps/api/             FastAPI service
docs/                 design documentation; docs/adr/ decision records
```

More apps (agent, worker, dashboard) and `infra/` arrive in later phases.

## Branches

`main` holds reviewed work. Each milestone is developed on a branch named `feature/phase-<n>.<m>-<short-name>` and merged into `main` after review (see `CLAUDE.md`).

## Configuration

Copy `.env.example` to `.env` and fill in values locally. `.env` is git-ignored — never commit secrets.
