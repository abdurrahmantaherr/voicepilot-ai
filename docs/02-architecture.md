# 02 — High-Level System Architecture

> Status: **Approved (2026-12-28)**. Source: architecture subagent design, reconciled with the security and technology reviews.
> Related: [03-agents](03-agents.md), [04-database-schema](04-database-schema.md), [05-api-contracts](05-api-contracts.md), [07-technology](07-technology.md)

## 1. The big picture in plain words

A phone call (or, during development, a browser call) arrives at **LiveKit**, a media server that puts the caller into a virtual "room". LiveKit then sends an **AI agent** into that room. The agent listens (speech-to-text), thinks (LLM), and talks back (text-to-speech) — in real time.

Whenever the agent needs real data — "is 10:30 free?", "where is my order?" — it **asks our API**. The API is the only part of the system that owns business rules and the database. Everything that happened during the call is streamed into a queue and saved by a background worker. Operators watch it all live on the **dashboard**, and can jump into the room if the AI escalates.

## 2. Services

| Service | Responsibility | Talks to |
|---|---|---|
| **livekit-server** | Real-time audio rooms (WebRTC); dispatches agent jobs; sends webhooks | caller, agent, dashboard; `api` (webhooks) |
| **livekit-sip** *(Stretch A telephony only; not in MVP)* | Bridges phone calls (SIP) into LiveKit rooms | SIP provider, livekit-server |
| **agent** | LiveKit Agents worker: STT → LLM → TTS pipeline, multi-agent handoffs. **No database credentials.** | livekit-server; `api` internal endpoints (HTTP); Redis Stream (events) |
| **api** | FastAPI. The **only** owner of business rules and DB writes. Public API (dashboard), internal tool API (agent), webhooks, SSE live feed | Postgres, Redis, Qdrant, LiveKit server API |
| **worker** | Background jobs (arq): persist call events, KB ingestion (chunk → embed → Qdrant), post-call summary, transliteration; later QA scoring (Stretch C) and retention jobs (Stretch B) | Redis, Postgres, Qdrant, LLM/embedding providers |
| **dashboard** | Next.js + TypeScript: live calls, transcripts, escalation queue (operator joins the room), KB admin, analytics | `api` (REST + SSE), livekit-server (WebRTC) |
| **postgres** 18 | System of record | — |
| **redis** | Ephemeral state, event stream, pub/sub, job queue, rate limits, OTPs | — |
| **qdrant** | Vector search over KB chunks | — |
| **prometheus / grafana** | Metrics collection and dashboards | scrape `/metrics` |

```
   Phone ──SIP──► livekit-sip ──┐
                                 ▼
  Browser (dev) ──WebRTC──► livekit-server ◄──WebRTC── dashboard (operator joins)
                             │    ▲    │ webhooks            │ REST     ▲ SSE
                  job dispatch    │    └──────────────┐      ▼          │
                             ▼    │ audio             ▼                 │
                           agent ─────HTTP tools────► api ──────────────┘
                             │   (service token)       │  ├──► postgres
                             │ XADD call-events        │  ├──► qdrant (search)
                             ▼                         ▼  │
                           redis ◄──── pub/sub / jobs ──┘
                             │
                             └──► worker ──► postgres, qdrant, LLM/embeddings
   prometheus ── scrapes api, agent, worker, livekit ──► grafana
```

## 3. Key architectural decisions (and why)

### 3.1 The agent never touches the database — it calls the API
- **Security:** the agent runs LLM output, which can be manipulated by prompt injection. If the agent has no DB credentials, the worst an injected instruction can do is call a narrow API endpoint, which checks verification level and scope itself.
- **Latency is fine:** an HTTP call inside Docker costs ~2–10 ms; an LLM turn costs 300–1500 ms.
- **Testability:** agent tests mock one typed HTTP client; API tests cover the business rules.

### 3.2 Two kinds of communication
- **Questions and commands** ("book this slot") → synchronous HTTP to the API, because the agent needs the answer.
- **Facts that already happened** ("caller said X", "handed off to Appointments") → fire-and-forget into a **Redis Stream**, persisted by the worker. A slow database write can never freeze the conversation.

### 3.3 Native LiveKit multi-agent handoffs (no LangGraph)
See [03-agents](03-agents.md). One framework for real-time voice and agent routing keeps latency low and the learning curve manageable.

### 3.4 Server-Sent Events for the live dashboard
The live feed only flows server → browser. SSE is plain HTTP, reconnects automatically, and works with cookie auth.

### 3.5 Pluggable providers via configuration
STT, TTS, LLM and embeddings are chosen by environment variables (e.g. `VP_STT_PROVIDER=soniox`). The agent uses a small **provider factory** that returns LiveKit plugin instances; the worker uses Python `Protocol` interfaces (`LLMClient`, `Embedder`) with fake implementations for tests. Swapping a provider is a config change, not a code change.

### 3.6 Text first, voice second, phone last
The agent is built and tested as **text-only** first (LiveKit supports text mode and console mode), then voice in the browser, then real phone calls. Each step adds one new source of complexity.

## 4. Call lifecycle

1. **Inbound** — SIP INVITE → LiveKit SIP inbound trunk → dispatch rule creates room `call-<id>` and requests agent `voicepilot`. (In development: browser joins a room instead.)
2. **Dispatch** — LiveKit hands the job to an agent worker process; it joins the room and reads the caller number.
3. **Register** — agent calls `POST /internal/v1/calls` → gets `call_id`, tenant config (from the dialled number), and an optional customer first name. `call_id` is now the correlation ID in every log, metric and trace.
4. **Greeting & disclosure** — Receptionist greets, states it is an AI assistant and that the call is transcribed; `consent.recorded` event.
5. **Language** — after the first meaningful utterance, set `en` or `ur`; switch only on consistent change over 2+ turns.
6. **Routing** — Receptionist hands off to Appointment / Customer & Order / Knowledge.
7. **Tools** — specialist calls internal endpoints; the API enforces verification level; slow tools get a spoken filler ("One moment…").
8. **Escalation** — Escalation agent creates an escalation → API publishes to Redis → dashboard shows it via SSE → operator clicks *Accept* (optimistic lock: only one wins) → API mints a LiveKit token → operator joins the room → agent switches to SilentObserver. No acceptance within 60 s → offer a callback.
9. **End** — hang-up or goodbye → `call.ended` event + LiveKit `room_finished` webhook (idempotent).
10. **Post-call** — worker job: summary, outcome, sentiment, Roman Urdu transliteration, analytics update → `call.summarized` to dashboard. (QA rubric scoring is Stretch C.)

## 5. Code organisation (monorepo)

`uv` workspace for Python, `pnpm` for the dashboard.

```
voicepilot-ai/
  CLAUDE.md
  pyproject.toml              # uv workspace root; ruff, mypy, pytest config
  packages/
    core/                     # domain + application services (no FastAPI, no LiveKit)
      src/voicepilot_core/
        domain/               # entities, value objects, enums, domain errors (pure Python)
        services/             # use cases: AppointmentService, VerificationService, CallService, KBService
        ports/                # Protocols: repositories, LLMClient, Embedder, VectorStore, SmsSender, Clock, EventBus
        adapters/             # SQLAlchemy repos, Qdrant, Redis, provider clients
        testing/              # fakes for every port
    contracts/                # Pydantic models shared by api + agent (internal API, event schemas)
    providers/                # STT/TTS/LLM factory returning LiveKit plugins, chosen by config
  apps/
    api/                      # FastAPI routers (public, internal, webhooks), auth, SSE; alembic/
    agent/                    # LiveKit worker: entrypoint, agents/, tools/, api_client, state
    worker/                   # arq jobs + stream consumers
    dashboard/                # Next.js App Router + TS; types generated from OpenAPI
  infra/
    compose/                  # docker-compose.yml, livekit.yaml
    prometheus/  grafana/
  evals/                      # scripted conversation scenarios (EN / UR / Roman UR) + runners
  docs/                       # this documentation; adr/ for decision records
```

**Layering rule:** interfaces (routers, jobs) → application services → domain. Services depend only on **ports** (interfaces); **adapters** implement them. Dependencies point inward only (enforced by `import-linter` in CI). The `agent` app depends on `contracts` and `providers` — **never on `core`**.

*Beginner note:* "ports and adapters" simply means business logic talks to an interface like `SmsSender.send(...)`, and we plug in a real SMS adapter in production or a fake one in tests. The business logic never knows the difference.

## 6. Observability

**Metrics (Prometheus)** — the agent turns LiveKit's `metrics_collected` events into Prometheus metrics (LiveKit has no built-in Prometheus exporter):

| Metric | Why it matters |
|---|---|
| `vp_turn_latency_seconds` | Time from caller stops speaking → agent starts speaking. **Target p50 < 1.2 s, p95 < 2.0 s** |
| `vp_stt_latency_seconds`, `vp_eou_delay_seconds`, `vp_llm_ttft_seconds`, `vp_tts_ttfb_seconds` | Which stage is slow |
| `vp_tool_calls_total{tool,status}`, `vp_tool_latency_seconds` | Tool reliability |
| `vp_handoffs_total{from,to}`, `vp_interruptions_total`, `vp_llm_tokens_total` | Behaviour and cost |
| `vp_calls_active`, `vp_calls_total{outcome}` | Load and outcomes |
| HTTP rate/errors/duration per route; job duration; stream consumer lag | Platform health |

Business KPIs (containment rate, escalation rate, average handle time, booking conversion; QA score in Stretch C) are computed from Postgres and shown on the dashboard overview page. Labels never include phone numbers or customer IDs.

**Logging** — `structlog` JSON to stdout; every line carries `call_id`, `tenant_id`, `agent_name`, `request_id`; PII redaction processor.

**Tracing** — OpenTelemetry across agent → api → worker (spans: call, turn, stt, llm, tool, http, db). Not in the MVP — added in Stretch B (hardening). Until then, `call_id` in logs and metrics provides correlation.

## 7. Testing strategy

| Layer | What | Tools |
|---|---|---|
| Unit | Availability maths (timezones, buffers), verification state machine, domain rules | pytest, fakes |
| Contract | Internal API ↔ agent client share `contracts` models; OpenAPI snapshot diff; dashboard types generated from OpenAPI | pytest, respx |
| Integration | Migrations, repositories, **concurrent booking (exactly one wins)**, idempotency, stream → DB, ingestion | pytest + testcontainers |
| Agent behaviour | Text-mode sessions: assert the right tool call / handoff happens; mock tools | LiveKit Agents test helpers (`session.run`, `expect`, `judge`) |
| Scenario evals | Multi-turn scripts in English, Urdu, Roman Urdu: booking, verification, prompt injection, angry caller | `evals/` + LLM-as-judge (run nightly / on demand to control cost) |
| Speech | Urdu/English/code-switched audio clips → word error rate per STT provider | nightly script |
| E2E / load | Later: scripted LiveKit participant; Locust + LiveKit load tester | — |

## 8. Environments

- **Local dev:** Docker Compose (`infra/compose/docker-compose.yml`) runs Postgres, Redis, Qdrant, Prometheus, Grafana and a **self-hosted livekit-server** configured by `infra/compose/livekit.yaml`, with its API key/secret from `.env` (LiveKit's insecure `--dev` mode is not used). All ports bind to `127.0.0.1`; conventions in decision T-13. Python apps run either in Compose or directly with `uv run` for fast iteration.
- **Voice/telephony phases:** optionally switch to **LiveKit Cloud** (free Build plan) for LiveKit Inference (STT/TTS/LLM without separate keys) and SIP/phone numbers — avoids exposing SIP/RTP ports from a home network. The free plan is a **hard cap** with only ~$2.50 of Inference credit and a **US-only** phone number (see [07-technology](07-technology.md) §4, §6). Local development uses self-hosted LiveKit (D-04a, approved); the voice-phase hosting choice is deferred to Phase 9 (D-04b).
