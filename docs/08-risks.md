# 08 — Risks, Dependencies & Mitigations

> Status: **Current (2026-12-28)**. Review at the end of every phase.
> Likelihood/Impact: H = high, M = medium, L = low.

## Risk register

| ID | Risk | L | I | Mitigation | Owner phase |
|---|---|---|---|---|---|
| R-01 | **Urdu STT accuracy** too low for real calls, especially code-switched speech and Pakistani accents | H | H | Build Urdu audio test set early; benchmark Soniox vs Deepgram by WER; provider is swappable by config; confirm-back critical values (dates, names) | 9 |
| R-02 | **Turn detection in Urdu** — LiveKit turn detector doesn't support Urdu; agent interrupts callers or waits too long | M | H | VAD + STT endpointing for Urdu; tune silence thresholds; measure `eou_delay` | 9 |
| R-03 | **End-to-end latency** > 2 s makes the agent feel robotic | M | H | Measure every stage from day one of voice; fast LLM tier; spoken fillers for slow tools; colocate services | 9 |
| R-04 | **LLM answers in wrong script** (Roman/Hindi instead of Urdu script) → broken TTS | M | M | Explicit prompt rules + eval assertions on script; post-processing check | 6 |
| R-05 | **Prompt injection** causes unauthorised data disclosure or actions | M | H | API-side verification levels, call-scoped tools, no IDs from LLM, injection eval suite in CI ([06-security](06-security.md)) | 4–6 |
| R-06 | **Caller impersonation** via caller-ID spoofing | M | H | L0–L2 verification with OTP; L3 human-only for sensitive changes | 6 |
| R-07 | **LiveKit Agents 2.0** (launch announced for 14 Jan 2027; text `MultilingualModel` turn detector to be removed in 2.0) introduces breaking changes | H | M | Pin `~=1.9`; don't use the deprecated `MultilingualModel`; isolate LiveKit-specific code in `apps/agent` and `packages/providers`; planned migration spike | 9+ |
| R-08 | **Provider deprecations / pricing changes** | M | M | Provider factory behind config; avoid deprecated OpenAI audio models; track in [07-technology](07-technology.md) | ongoing |
| R-09 | **LLM / telephony cost runaway** (loops, abuse, long calls) | M | M | Hard limits (duration, tool calls, tokens), daily spend cap, per-caller rate limits (spend cap in Stretch B) | 5, Stretch B |
| R-10 | **Legal/regulatory uncertainty** in Pakistan (PDP Bill status, recording consent, AI calling rules, cross-border data) | M | H | No real customer data until legal review; disclosure at call start; transcripts-only, short retention; pluggable providers to allow regional hosting | before real use |
| R-11 | **Self-hosted SIP behind home NAT** is painful (public IP, UDP port ranges) | H | M | Use LiveKit Cloud SIP / phone number for the telephony phase | Stretch A |
| R-12 | **Pakistani phone number availability** — LiveKit numbers are US-only; Twilio PK numbers not confirmed; PTA rules unverified | H | M | Use LiveKit's free US number for the telephony milestone; treat a Pakistani number (third-party DID / local trunk + PTA check) as a post-MVP research task | Stretch A/C |
| R-18 | **LiveKit Cloud free tier is a hard cap** — only ~$2.50 (~50 min) of Inference credit; requests fail when exhausted | H | M | Develop in text mode and with local/self-hosted pieces; use own provider keys (plugins) for heavy voice testing; budget a small paid spend before Phase 9 | 9 |
| R-13 | **Scope creep / overwhelm** for a learning project | H | M | Strict phase gates with acceptance tests; approved MVP scope in [01-prd](01-prd.md) §7 (D-18) | all |
| R-14 | **Double booking** under concurrent calls | L | H | Postgres exclusion constraint + idempotency keys + short slot holds; concurrency test | 3 |
| R-15 | **RAG hallucination** — agent invents policy answers | M | M | Retrieval score threshold, "I don't know + offer a human" behaviour, grounded-answer eval set | 7 |
| R-16 | **Eval cost and flakiness** (LLM-judged tests are non-deterministic) | M | L | Deterministic tool/handoff assertions on every PR; LLM-judged evals nightly/on demand; track pass rate trends | 5+ |
| R-17 | **Windows development environment** — *occurred in Phase 2.1:* Smart App Control blocks unsigned native tools (mypy, gitleaks, venv launchers); also line endings, audio devices for console mode | H | M | Develop in WSL 2 Ubuntu (T-11); `.gitattributes` for LF; for voice console mode (Phase 9) verify microphone access from WSL or use the browser client | 2, 9 |
| R-19 | **Public repository** exposes anything committed (secrets, personal data, commit email) | M | H | gitleaks pre-commit + CI; synthetic data only; `.env` ignored; recommend GitHub no-reply commit email | 2 |
| R-20 | **Known vulnerabilities in upstream images** — Trivy (2026-12-28, HIGH/CRITICAL with fixes available): postgres 1 CRITICAL (Go stdlib in the `gosu` startup helper) + 29 HIGH, livekit 12, prometheus 12, grafana 98, qdrant 1, redis 0. All images are already the latest releases | M | M | Ports bound to 127.0.0.1 and no real data (dev only); update pinned tags regularly; Trivy in CI (2.4) with a documented, reviewed ignore policy instead of blanket failures | 2.4, Stretch B |

## Dependencies

### Internal (build order)
`contracts` → `core` (domain, services) → `api` → `agent` (text) → `worker` (events, ingestion) → `dashboard` live views → voice → escalation → telephony.

### External services
LiveKit (server or Cloud) · LLM provider · STT provider · TTS provider · SMS provider · SIP/telephony provider · Hugging Face (BGE-M3 weights). See [07-technology](07-technology.md) §4 for when each becomes necessary.

### Tooling prerequisites on the developer machine
Docker Desktop (WSL 2 backend) · `uv` · Node 22/24 LTS + pnpm · Git · (voice phase) working microphone/headset.
