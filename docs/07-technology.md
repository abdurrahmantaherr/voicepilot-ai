# 07 — Technology Evaluation & External Dependencies

> Status: **Reviewed 2026-12-28**; provider choices D-05, D-06, D-10, D-17 are **deferred** to their phases (see [10-decisions](10-decisions.md)). Researched 2026-12-28 by the technology-evaluation subagent. Vendor accuracy figures are **claims**, not verified. Re-check versions before each phase.
> Related: [02-architecture](02-architecture.md), [08-risks](08-risks.md), [10-decisions](10-decisions.md)

## 1. Recommended stack

| Area | Default | Fallback | Notes |
|---|---|---|---|
| Language/runtime | Python **3.12** | 3.13 | Widest wheel compatibility (ML/embedding libs) |
| Voice framework | `livekit-agents ~=1.9` (1.9.7 latest stable) | — | **Agents 2.0** is in beta and launches 14 Jan 2027 — do not adopt until GA; plan a migration spike later |
| Media server (dev) | Self-hosted `livekit-server` v1.14.1 in Compose (WebRTC; config file + `.env` keys, no `--dev` — T-13) | LiveKit Cloud Build (free) | Local dev approved (D-04a); voice-phase hosting deferred to Phase 9 (D-04b) |
| STT | **Soniox** (via LiveKit Inference), `language_hints=["ur","en"]` | **Deepgram Nova-3** `language="ur"` | Benchmark both on our own audio before committing. LiveKit Inference models listing Urdu ([STT docs](https://docs.livekit.io/agents/models/stt/), verified 2026-12-28): AssemblyAI STT 3.7 realtime / Universal 3.6 Pro, Deepgram Nova-3, Cartesia Ink-Whisper, Fish Audio, Microsoft MAI-Transcribe-2, OpenAI gpt-live-transcribe, Soniox v6, Speechmatics Linden-1/Oak-1 |
| TTS | **Azure Speech** `ur-PK-UzmaNeural` / `ur-PK-AsadNeural` + an Azure English voice (**plugin — needs own Azure key**) | **Cartesia Sonic 3.6** via LiveKit Inference, or Uplift AI plugin | Azure has the only verified **ur-PK** (Pakistani) voices ([Azure language support](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support)). Inference models listing Urdu ([TTS docs](https://docs.livekit.io/agents/models/tts/)): Cartesia Sonic 3.6, Inworld TTS 2 / 2 Flash, AssemblyAI TTS 1.1 — accent unverified. Note: Azure Urdu **STT** exists only as `ur-IN` |
| LLM | Fast mid-tier model with reliable tool calling, chosen by an **Urdu-script eval** | Equivalent tier from a second provider | Candidates: Anthropic Claude (e.g. `claude-haiku-5-5` for latency, `claude-sonnet-5-5` for quality), OpenAI, Google Gemini |
| Embeddings | **BGE-M3** (open source, self-hosted; dense vectors in MVP, sparse/hybrid in Stretch C) | Cohere Embed v4 | No account needed; final choice deferred to Phase 7 (D-10) |
| Vector store | **Qdrant** v1.21 | pgvector | pgvector would suffice at this scale; Qdrant kept for hybrid search and learning value (D-09) |
| Database | **PostgreSQL 18** | — | `uuidv7()` built in; `btree_gist` for exclusion constraints |
| Cache/queue | **Redis 8.12.x** | — | Use latest patch (8.12.2 is a security release) |
| ORM/migrations | SQLAlchemy 2.0 (async) + asyncpg + Alembic | — | |
| Background jobs | **arq** | — | Async-native, lightweight, Redis-based |
| API | FastAPI + Pydantic v2 + pydantic-settings | — | |
| Dashboard | **Next.js 16.5.x** (App Router) + TypeScript, Node 22/24 LTS, pnpm | — | `@livekit/components-react` for joining rooms |
| Observability | prometheus_client, structlog, OpenTelemetry, Grafana | — | LiveKit has OTel tracing but **no built-in Prometheus exporter** |
| Tooling | uv, Ruff, mypy, pytest, testcontainers, pre-commit, gitleaks, import-linter, GitHub Actions | — | |
| Telephony (Stretch A) | LiveKit SIP inbound + dispatch rule with LiveKit's free **US** number | Twilio / Telnyx SIP trunk | Pakistani numbers: see §6; decision D-17 deferred |

## 2. The Urdu / Roman Urdu reality (biggest technical risk)

1. **Every Urdu STT outputs Urdu script** (Nastaliq/Arabic letters), never Roman Urdu.
2. **Urdu TTS voices expect Urdu script.** Feeding Roman Urdu to them produces poor pronunciation.
3. Multilingual auto-detection can **mistake Urdu for Hindi** → always pass `ur` + `en` hints.
4. **True mid-sentence English/Urdu code-switching** is claimed by a few vendors (Soniox, Gladia) but not independently verified.
5. LiveKit's **turn-detector model does not support Urdu** (it supports Hindi and Arabic). For Urdu we rely on VAD (Silero) + STT endpointing, and must test whether the detector behaves acceptably anyway.
6. LLMs understand Roman Urdu well, but sometimes answer in Roman Urdu or Hindi when asked for Urdu script → enforce the output script in prompts and test it with evals.

**Consequence:** "Roman Urdu support" means *text* support (dashboard display, transliterated transcripts, knowledge-base query normalisation), not a separate spoken language. See [03-agents](03-agents.md) §Language handling.

**Mitigation:** build a 20–50 clip Urdu / English / code-switched audio test set early and measure word error rate per STT candidate before committing (milestone in [09-implementation-plan](09-implementation-plan.md)).

### Roman Urdu *transcription* (re-checked 2026-12-28)

No mainstream streaming STT provider documents a mode that outputs Urdu speech in Roman (Latin) script. Soniox's language-hints and supported-languages docs mention no script/transliteration option ([language hints](https://docs.soniox.com/stt/concepts/language-hints), [supported languages](https://docs.soniox.com/stt/concepts/supported-languages)). Options that exist:

| Option | Status | Verdict |
|---|---|---|
| Post-hoc LLM transliteration of Urdu-script transcripts | Standard technique | **Recommended** (already planned, worker job) |
| Whisper "prompt trick" (force English decoding + Roman Urdu prompt), e.g. open-source projects on GitHub | Community projects, unverified accuracy; `whisper-1` API is being shut down | Not for MVP |
| Fine-tuned Roman Urdu ASR research models | Non-commercial research licences, very high reported WER | Not for MVP |
| OpenAI `gpt-transcribe` / `gpt-live-transcribe` with a prompt | *Assumption, not verified* — whether a prompt can steer script | Could be tested in Spike S-1 |

## 3. Deprecations to avoid (verified 2026-12-28 on [OpenAI deprecations](https://developers.openai.com/api/docs/deprecations))

- OpenAI `tts-1`, `tts-1-hd`, `gpt-4o-mini-tts` — shut down **6 Jan 2027** (replacement runs on the Realtime API only).
- OpenAI `gpt-4o`, `gpt-4o-mini`, `gpt-4.1` — shut down **14 Jan 2027**.
- OpenAI `gpt-4o-mini-transcribe-2025-03-20` — shut down **20 Jan 2027**; `gpt-realtime`, `gpt-realtime-mini` — also **20 Jan 2027**.
- OpenAI `whisper-1`, `gpt-4o-transcribe`, `gpt-4o-mini-transcribe` — shut down **26 Feb 2027** (replacements `gpt-transcribe` / `gpt-live-transcribe`).
- LiveKit's text-based `MultilingualModel` turn detector is deprecated and "slated for removal in version 2.0" ([turn detector docs](https://docs.livekit.io/agents/build/turns/turn-detector/)).

## 4. External accounts & API keys

**No credentials exist yet and none will be invented.** Keys go in a local `.env` (git-ignored); `.env.example` documents the variable names only.

| Account | Needed from | Purpose | Free tier |
|---|---|---|---|
| *None* | Phase 2–4 | Infrastructure, domain, API — fully local | — |
| **LLM provider** (one of Anthropic / OpenAI / Google, or LiveKit Inference) | Phase 5 (text agent) | Agent reasoning, post-call summaries | Mostly pay-as-you-go |
| **LiveKit Cloud** (optional until telephony) | Phase 9 voice | Inference (Soniox, Deepgram, Cartesia, LLMs), hosted media | Build plan ([pricing](https://livekit.com/pricing), [quotas](https://docs.livekit.io/deploy/admin/quotas-and-limits/)): 1,000 agent-session min/month, 5 concurrent sessions, **only $2.50 Inference credit (~50 min)**, 1 **US** number with 50 inbound min, 1,000 third-party SIP min. Allowances are a **hard cap** (requests fail when exhausted) and are shared across all of a user's free projects |
| **Azure Speech** | Phase 9 voice | Urdu (ur-PK) TTS | F0 free tier (quota unverified) |
| **Soniox / Deepgram** (direct) | Phase 9, only if not via LiveKit Inference | STT | Signup credits (unverified) |
| **SMS provider** | Stretch C (MVP uses a console fake) | OTP delivery | Varies; dev uses a console fake |
| **Twilio or Telnyx** (only if not using the LiveKit US number) | Stretch A telephony | Phone numbers / SIP trunk | Trial credit (unverified) |
| Hugging Face (no account needed) | Phase 7 | BGE-M3 model download | Free |

## 5. Unverified / uncertain

- All Urdu word-error-rate figures (vendor claims only).
- Real code-switching quality for every provider.
- Turn-detector behaviour on Urdu.
- Accent suitability of `ur-IN` voices (Cartesia, Google) for Pakistani callers.
- Uplift AI pricing, limits and reliability.
- Free-tier quotas (Azure F0, Soniox, Deepgram, Twilio, Telnyx, LiveKit Inference credit).
- LiveKit Agents 2.0 breaking changes and GA date (launch announced for DevDay, 14 Jan 2027 — [event page](https://livekit.com/events/dev-day); 2.0.0b1–b3 pre-releases on [PyPI](https://pypi.org/project/livekit-agents/#history)).
- Pakistani phone numbers / PSTN regulation — see §6.

## 6. Pakistani telephony (re-checked 2026-12-28)

| Claim | Status |
|---|---|
| LiveKit Phone Numbers are **US only**; for other countries "bring your own SIP trunk" ([docs](https://docs.livekit.io/telephony/start/phone-numbers/)) | Verified |
| LiveKit lists tested SIP providers incl. Twilio, Telnyx, Plivo, DIDWW, Sinch, Exotel ([docs](https://docs.livekit.io/telephony/)) | Verified; none documented for Pakistan specifically |
| Twilio sells Pakistani numbers | **Not confirmed** — Pakistan was not found in Twilio's [regulatory guidelines](https://www.twilio.com/en-us/guidelines/regulatory) country list; Twilio's PK SMS guidelines say two-way SMS is not supported ([PK SMS](https://www.twilio.com/en-us/guidelines/pk/sms)) |
| Pakistani numbers available via third-party DID vendors (e.g. DIDWW, Telnyx) and local trunks (PTCL, Nayatel, Vision Telecom) | Vendor marketing only — unverified |
| PTA licensing, KYC for numbers, grey-route VoIP enforcement | Reported by secondary sources only — **needs a primary-source check (PTA) before real deployment** |

**Practical consequence:** the telephony phase should first be done with LiveKit's free **US** number (works for testing from anywhere that can call the US). A Pakistani number is a separate, later research task.
