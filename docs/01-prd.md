# 01 — Product Requirements Document: VoicePilot AI

> Status: **Approved scope (Phase 1)** · Last updated 2026-12-28
> Related: [02-architecture](02-architecture.md), [03-agents](03-agents.md), [09-implementation-plan](09-implementation-plan.md), [10-decisions](10-decisions.md)

## 1. Summary

VoicePilot AI is a multilingual (English, Urdu, Roman Urdu) AI voice operations assistant. It answers customer calls in real time, books and manages appointments, looks up customer and order information, answers questions from a company knowledge base, and hands difficult conversations to human operators. A web dashboard lets staff watch conversations live, take over calls, and see performance.

It is an **advanced learning project** for one developer working with Claude Code, built with production-style practices: modular architecture, security by design, automated tests, and observability.

## 2. Demo business (D-01, approved)

The demo runs for a **fictional Pakistani salon** (working name *Roshni Salon, Lahore* — fictional, any resemblance unintended; name can change).

| Aspect | Demo setup |
|---|---|
| Sections | Ladies and gents sections (modelled as a `section` on services and staff) |
| Services | e.g. haircut, blow-dry, colour, keratin, facial, manicure/pedicure, bridal/groom packages — each with a duration, buffer and price in PKR |
| Staff | Stylists/beauticians as bookable resources; callers may ask for a preferred stylist |
| Hours | Business hours in `Asia/Karachi`, weekly closures, holiday exceptions |
| Orders | Hair-care/skin-care products and gift vouchers ordered for delivery — callers ask for order status |
| Knowledge base | Price list, packages, aftercare advice, cancellation and late-arrival policy, location/parking, FAQs — in English and Urdu |
| Callers | Mix of English, Urdu and code-switched speech |

Why a salon instead of a clinic: no health data, low risk of harmful advice, natural fit for both appointments and product orders.

## 3. Problem & goals

**Problem.** Busy salons miss calls during peak hours, and staff spend time on repetitive questions ("how much is a keratin treatment?") and bookings — in a mix of English and Urdu.

| ID | Goal | Measure (target for demo) |
|---|---|---|
| G-1 | Handle routine calls without a human | Containment rate ≥ 60 % on the scripted scenario set |
| G-2 | Feel natural to talk to | p95 turn latency < 2.0 s; p50 < 1.2 s (browser voice, local) |
| G-3 | Be correct and safe | 0 unauthorised disclosures/actions in injection & verification evals; 0 double bookings |
| G-4 | Smooth human handoff | Operator connected within 60 s or callback scheduled, for 100 % of escalations |
| G-5 | Operational visibility | Every call has a transcript, outcome and summary in the dashboard |

**Non-goals (MVP):** outbound calling, payments, SMS/WhatsApp/web-chat channels, multi-tenant signup, mobile app, storing raw audio, external CRM/shop integrations. Real phone calls are a **stretch goal**, not MVP (see §7).

## 4. Users & personas

| Persona | Needs |
|---|---|
| **Caller (customer)** | Book or get an answer quickly, in their language, without waiting |
| **Operator** (front desk) | Receive escalations with context, join the call, act for the customer |
| **Supervisor** (salon manager) | Monitor live calls, review transcripts, manage the escalation queue |
| **Admin** | Configure hours, services, staff, greeting; manage users; upload KB documents |
| **Viewer** (owner) | Aggregate performance, no personal data |

## 5. Functional requirements

Priority: **M** = MVP, **X** = stretch (after MVP).

### 5.1 Call handling & conversation
| ID | Requirement | P |
|---|---|---|
| FR-01 | Answer calls from a **browser** (WebRTC) in the MVP | M |
| FR-01b | Answer real **phone** calls via SIP (LiveKit US number first) | X |
| FR-02 | Greet and disclose that the caller is speaking to an AI assistant and that the call is transcribed | M |
| FR-03 | Understand and respond in English and Urdu, including code-switched speech; show Roman Urdu in text contexts | M |
| FR-04 | Handle interruptions (caller can talk over the agent) | M |
| FR-05 | Route by intent to specialist agents ([03-agents](03-agents.md)) | M |
| FR-06 | Enforce per-call limits: duration, tool calls per turn/call, token budget | M |
| FR-07 | Caller can ask for a human at any time | M |

### 5.2 Appointments
| ID | Requirement | P |
|---|---|---|
| FR-10 | List services (by section) and find available slots by service, date, time preference and optional preferred stylist | M |
| FR-11 | Book after reading back details and getting explicit confirmation | M |
| FR-12 | Reschedule/cancel own appointments (requires verification level L2) | M |
| FR-13 | Never double-book a stylist; never offer invented slots | M |
| FR-14 | Respect business hours, staff schedules, buffers and closures in `Asia/Karachi` | M |
| FR-15 | SMS confirmation of bookings/changes | X |

### 5.3 Customers & orders
| ID | Requirement | P |
|---|---|---|
| FR-20 | Recognise returning callers by phone number (a hint, not proof) | M |
| FR-21 | Verify identity L0–L2 before disclosing data ([06-security](06-security.md) §2); OTP via a **development SMS fake** | M |
| FR-21b | Real SMS provider for OTP | X |
| FR-22 | Order status (L1) and details (L2) for product/voucher orders | M |
| FR-23 | Refunds, disputes, contact-detail changes → human only | M |

### 5.4 Knowledge base
| ID | Requirement | P |
|---|---|---|
| FR-30 | Admins upload documents (PDF, DOCX, Markdown, TXT) in English or Urdu | M |
| FR-31 | Answer grounded in retrieved KB content (dense vector search), in the caller's language | M |
| FR-31b | Hybrid (dense + sparse) search | X |
| FR-32 | Say "I don't know" and offer a human when no confident answer exists | M |
| FR-33 | Re-index and delete documents (removing their vectors) | M |

### 5.5 Escalation
| ID | Requirement | P |
|---|---|---|
| FR-40 | Escalate on request, frustration, repeated failures, sensitive topics, or limits | M |
| FR-41 | Live escalation queue with reason, summary and transcript | M |
| FR-42 | One operator accepts and joins the live call; the AI goes silent | M |
| FR-43 | No acceptance within the timeout (default 60 s) or outside hours → schedule a callback | M |
| FR-44 | Transfer to an external phone number (allowlisted) | X |

### 5.6 History, context & post-call
| ID | Requirement | P |
|---|---|---|
| FR-50 | Store call metadata, transcript segments, handoffs, tool calls, consent | M |
| FR-51 | Post-call summary, intent, outcome, sentiment | M |
| FR-51b | Post-call QA rubric scoring | X |
| FR-52 | Show the customer's previous calls and appointments to operators | M |
| FR-53 | Roman Urdu transliteration of Urdu transcripts | M |

### 5.7 Dashboard
| ID | Requirement | P |
|---|---|---|
| FR-60 | Login with roles: admin, supervisor, operator, viewer | M |
| FR-60b | MFA for admin/supervisor | X |
| FR-61 | Live calls view with streaming transcript and current agent | M |
| FR-62 | Call history with search and filters | M |
| FR-63 | Escalation queue and "join call" | M |
| FR-64 | KB management | M |
| FR-65 | **Overview** analytics page: volume, containment, escalation rate, handle time, bookings | M |
| FR-65b | Time-series analytics charts | X |
| FR-66 | Settings UI for business hours, services, staff, greeting (MVP uses seed data + config instead) | X |
| FR-67 | Supervisor listen-in | X |

## 6. Non-functional requirements

| ID | Category | Requirement | P |
|---|---|---|---|
| NFR-01 | Latency | p95 turn latency < 2.0 s; slow tools trigger a spoken filler within 1 s | M |
| NFR-02 | Capacity | 5 concurrent browser calls on one developer machine | M |
| NFR-03 | Resilience | If a provider fails, apologise and escalate rather than go silent | M |
| NFR-04 | Security & privacy | All *MVP* items in [06-security](06-security.md) §11 | M |
| NFR-05 | Observability | Logs and metrics correlated by `call_id`; Grafana "Voice latency" board | M |
| NFR-05b | Tracing | OpenTelemetry traces across agent → api → worker | X |
| NFR-06 | Maintainability | Layered modules, typed Python (mypy), shared contracts, ≥ 80 % line coverage on `core` | M |
| NFR-07 | Portability | Stack starts with `docker compose up` on Windows (WSL 2), macOS or Linux | M |
| NFR-08 | Configurability | Providers, limits, languages and business settings via config | M |
| NFR-09 | Localisation | Dashboard UI in English; times in `Asia/Karachi` | M |
| NFR-10 | Accessibility | Dashboard basics of WCAG 2.1 AA (keyboard, contrast) | M |

## 7. MVP definition (approved 2026-12-28)

**MVP = end of Phase 11** in [09-implementation-plan](09-implementation-plan.md): browser-based voice calls in English and Urdu for the demo salon, with booking, verified order lookup (SMS fake), knowledge-base answers, human escalation, post-call summaries, a live dashboard with an overview page, and latency metrics in Grafana.

**Stretch goals (after MVP, each optional):** real phone calls (US number), hardening (MFA, spend caps, retention jobs, OpenTelemetry tracing, load tests), and extras (hybrid search, QA scoring, time-series analytics, listen-in, real SMS provider, Pakistani phone number).

## 8. Requirements identified as missing from the original brief

Discovered in Phase 1 and now covered here or in [10-decisions](10-decisions.md): caller identity verification · AI/recording disclosure and retention · meaning of "Roman Urdu" for voice · business domain · source of order data · tenancy · human-handoff mechanics · abuse and cost limits · dashboard roles · quality targets · business timezone/hours/buffers · evaluation strategy for AI behaviour.

## 9. Assumptions

- One fictional salon in `Asia/Karachi`; all customer data is synthetic.
- No real customer data is used until a legal review is done ([08-risks](08-risks.md) R-10).
- The developer works on Windows 11 with Docker Desktop (WSL 2).
- Third-party accounts are created by the owner when a phase needs them; credentials are never invented.
