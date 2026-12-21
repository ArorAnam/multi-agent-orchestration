# multi-agent-orchestration

A small multi-agent orchestration scaffold: a supervisor runs three
specialised agents in sequence — researcher, writer, reviewer — as an
explicit state machine with a typed state object and a full step trace.

> **M2 honesty note:** the researcher now queries the real GST RAG API
> from Project 1 (`POST /search`) by default. The writer is still a
> deterministic extractive drafter (no LLM, no paid key): it builds the
> answer only from the returned evidence, citing HSN, GST rate and
> notification. Fixture evidence (`[FIXTURE]`) is still available, but
> only behind the explicit `--fixture` flag — there is no silent
> fallback if the API is down.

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
  Default: real results from the GST RAG API via `GstSearchTool`
  (`agents/tools/gst_search.py`). With `use_fixture=True` (CLI
  `--fixture`, or in tests) it returns the M1 built-in fixtures instead.
- **WriterAgent** (`agents/writer.py`) — deterministic extractive draft
  built only from the evidence, citing HSN, GST rate and notification
  for every claim. Weak/ambiguous retrieval (see the rule in the module
  docstring: top score below -5.0, or top two within 1.0) produces an
  explicit uncertainty statement listing the top candidates instead of
  presenting rank 1 as certain.
- **ReviewerAgent** (`agents/reviewer.py`) — plain-code checks (not via
  the model): every HSN cited in the draft must appear in the evidence,
  and every GST rate cited next to an HSN must match that evidence
  item's rate. A mismatch returns `needs_revision` with a specific reason.
- **Supervisor** (`agents/supervisor.py`) — runs the state machine, appends
  a `StepRecord` per step, caps revisions at 1. Unchanged in M2.

Typed state lives in `agents/state.py` (`TaskState`, `StepRecord`,
`EvidenceItem`, `ReviewResult`); `EvidenceItem` gained optional M2 fields
(`description`, `notification`, `schedule`, `serial_no`, `score`, `cgst`,
`sgst`, `igst`) populated from the GST API, all defaulting to `None` so
M1 fixture construction still works. Every agent receives and returns
typed objects, not loose dicts. The provider interface is in
`agents/provider.py` (`ModelProvider` protocol + `MockProvider`) and
remains the future LLM plug point via `MODEL_PROVIDER`; no key is
required in M2.

## Run both services

Start the GST RAG API first (from the Project 1 repo, with its
Colima/Postgres DB up):

```bash
cd ../gst-rag
uv run uvicorn api.main:app --port 8000
curl http://127.0.0.1:8000/health   # {"status": "ok", "entries": 1541}
```

Then run this CLI (default mode talks to the API):

```bash
uv run python -m agents.cli "GST rate on butter"
uv run python -m agents.cli "GST rate on butter" --json
uv run python -m agents.cli "GST rate on butter" --fixture   # offline M1 behaviour
uv run python -m agents.cli ""        # clean error, no traceback
```

- `GST_RAG_BASE_URL` — API base URL (default `http://127.0.0.1:8000`).
- `--fixture` — offline M1 fixture evidence, labelled `[FIXTURE]`.
- `--json` prints the full `TaskState` as JSON (status, draft, evidence,
  revision_count, full trace).

The default output prints the final answer (or failure reason), then the
trace as a table: step, agent, duration_ms, ok. The researcher row shows
the GST tool call duration. If the API is down in default mode the run
fails honestly: status `failed`, trace `ok=false`, clean reason, no
fixture fallback.

## Real example run (butter)

```
$ uv run python -m agents.cli "GST rate on butter"
The closest matching entry is: Butter and other fats and oils derived from milk, including ghee; dairy spreads [HSN 0405, GST 5%, Notification 9/2025-Central Tax (Rate)].

Trace:
step  agent         duration_ms   ok
--------------------------------------------
1     researcher    301.163       true
2     writer        0.01          true
3     reviewer      0.017         true
```

For "GST rate on a laptop computer" the API returns HSN 8471 only at
rank 4 (top hit is HSN 8528, monitors), so the writer states it cannot
confidently identify a single entry and lists all five candidates with
citations, including HSN 8471.

## Run the tests

```bash
uv run pytest
```

All tests run offline (httpx `MockTransport` stubs, fixture researcher,
mock provider). 19 tests: 7 M1 + 12 M2.

## Honest limits

- Extractive writer only — no real LLM yet. `ModelProvider` /
  `MODEL_PROVIDER` is the optional future plug point.
- The GST RAG API must be running locally (with its database up) for
  default mode; otherwise the run fails cleanly. `--fixture` works offline.
- Goods-rates-only scope, based on the rate table. This is not tax advice.

## Milestones

- [x] M1 — orchestration scaffold: typed state, mock provider, 3 agents, supervisor, CLI, offline tests
- [x] M2 — researcher wired to the real GST RAG API (`GstSearchTool`), extractive writer, rate-checking reviewer, `--fixture` offline mode
- [ ] M3 — reviewer loop + human approval + retry-with-backoff
- [ ] M4 — failure-recovery demo + cost/time vs single-agent baseline + finished README

A real LLM provider stays an optional plug point via `MODEL_PROVIDER`.
The LLM gateway is Project 3, a separate repo — it is not a milestone here.
