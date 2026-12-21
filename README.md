# multi-agent-orchestration

A small multi-agent orchestration scaffold: a supervisor runs three
specialised agents in sequence — researcher, writer, reviewer — as an
explicit state machine with a typed state object and a full step trace.

> **M1 honesty note:** M1 uses **fixture evidence** (3 built-in GST facts,
> labelled `[FIXTURE]`) and a **mock provider** (`MockProvider`, deterministic
> canned text). There is **no real LLM and no GST API connection yet** — no
> network calls, no API key required. A real provider will be added later
> via the `MODEL_PROVIDER` environment variable; the GST RAG API from
> Project 1 is not connected in this milestone.

## Agents + supervisor

```
                ┌─────────────┐
   question ──▶ │  Supervisor │  (explicit state machine)
                └──────┬──────┘
                       │
          ┌────────────┼────────────┐
          ▼            ▼            ▼
   ┌────────────┐ ┌──────────┐ ┌────────────┐
   │ Researcher │ │  Writer  │ │  Reviewer  │
   │  evidence  │ │  draft   │ │ approve /  │
   └────────────┘ └──────────┘ │ needs_rev. │
                               └────────────┘
   approved       -> stop (status=approved)
   needs_revision -> back to Writer ONCE, review again;
                     second failure -> status=failed
   any exception  -> trace ok=false, status=failed (no traceback escapes)
```

- **ResearcherAgent** (`agents/researcher.py`) — returns evidence items.
  M1: built-in fixtures (butter HSN 0405 GST 5%, laptop HSN 8471 GST 18%,
  bare HSN 0405).
- **WriterAgent** (`agents/writer.py`) — drafts an answer from question +
  evidence via the provider, citing the HSNs it used.
- **ReviewerAgent** (`agents/reviewer.py`) — plain-code check (not via the
  model) that every HSN cited in the draft appears in the evidence.
- **Supervisor** (`agents/supervisor.py`) — runs the state machine, appends
  a `StepRecord` per step, caps revisions at 1.

Typed state lives in `agents/state.py` (`TaskState`, `StepRecord`,
`EvidenceItem`, `ReviewResult`); every agent receives and returns typed
objects, not loose dicts. The provider interface is in
`agents/provider.py` (`ModelProvider` protocol + `MockProvider`).

## Run the CLI

```bash
uv run python -m agents.cli "GST rate on butter"
uv run python -m agents.cli "GST rate on butter" --json
uv run python -m agents.cli ""        # clean error, no traceback
```

The default output prints the final answer (or failure reason), then the
trace as a table: step, agent, duration_ms, ok. `--json` prints the full
`TaskState` as JSON (status, draft, revision_count, full trace).

## Run the tests

```bash
uv run pytest
```

All tests run offline with the mock provider.

## Milestones

- [x] M1 — orchestration scaffold: typed state, mock provider, 3 agents, supervisor, CLI, offline tests
- [ ] M2 — connect GST RAG API as researcher evidence source
- [ ] M3 — real LLM provider via `MODEL_PROVIDER`
- [ ] M4 — LLM gateway / service hardening
