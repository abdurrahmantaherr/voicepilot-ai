# 0001 — Record architecture decisions

- **Status:** Approved
- **Date:** 2026-12-28
- **Decision log entry:** process decision (see [10-decisions](../10-decisions.md))

## Context

VoicePilot AI is built step by step with an AI coding assistant. Decisions made in one session must stay visible and consistent in later sessions, and the owner must be able to see what was approved and why.

## Decision

- Every decision is listed in `docs/10-decisions.md` with a status (Proposed / Approved / Deferred).
- Decisions that need more explanation — especially deferred decisions resolved at the start of a phase (e.g. D-05 LLM provider, D-06 STT/TTS) — also get an Architecture Decision Record (ADR) in `docs/adr/`, numbered `NNNN-short-title.md`, based on [0000-template.md](0000-template.md).
- ADRs are not edited after approval; a new ADR supersedes an old one.

## Why (beginner-friendly)

The decision log is the quick "what did we decide?" index; an ADR is the longer "why did we decide it?" story. Writing the *why* down stops the same debate from happening again and makes it safe to change a decision later on purpose instead of by accident.

## Consequences

- Small overhead: a short document per significant decision.
- `CLAUDE.md` requires decision-log and doc updates in the same change as the decision.
