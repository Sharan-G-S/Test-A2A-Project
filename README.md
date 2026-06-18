# A2A Lead → Demo

Four independent **A2A-protocol** agent servers + a dashboard that qualify an
inbound sales lead and **branch** down one of two mutually-exclusive paths.

> Implements Use Case 03 — *Lead That Qualifies Itself* — from the A2A spec
> (https://a2a-protocol.org/latest/specification/), HTTP+JSON / REST binding.

## The pipeline

```
demo form → Orchestrator (persist to CRM)
          → Enrichment  (Groq → firmographic profile)      individual / sequential
          → Scoring     (rules math + Groq rationale → DECIDE)
          → BRANCH on decision
              qualified → Action: book demo  (demo.db)
              nurture   → Action: enroll drip (nurture.db)
```

Exactly **one** branch executes per lead; the other store stays empty.

| Agent | Port | Role | Reasoning |
|-------|------|------|-----------|
| Orchestrator | 8000 | `orchestrator` — driver + branch router | — |
| Enrichment   | 8001 | `firmographic-enricher` | Groq (Llama 3.3 70B) |
| Scoring      | 8002 | `qualification-decider` — pure A2A, no tools | Groq + rules |
| Action       | 8003 | `branch-executor` | — |

## Run it

```bash
pip install -r requirements.txt
cp .env.example .env          # add your GROQ_API_KEY (already set if .env present)
python run_all.py             # boots 4 agents + dashboard
# open http://localhost:8000
```

Load the *qualified* or *nurture* example in the dashboard and hit **Run pipeline**.
The live flow shows the real A2A hops between processes and the visible fork;
the decision panel shows the verdict, score-vs-threshold, Groq rationale, and the
booked demo slots **or** the nurture enrollment.

## Tests

```bash
pytest tests/test_a2a_contract.py     # offline — cards + lifecycle
pytest tests/test_branching.py        # boots agents, asserts both branches (needs GROQ_API_KEY)
```

## Layout

- `shared/` — A2A data model (`a2a_types.py`), client/server operations, SQLite
  context persistence (`context_store.py`), coordination metrics, Groq wrapper.
- `agents/<name>/` — each agent = `card.py` (identity) + `logic.py` (handler) +
  `main.py` (wires card + handler into the shared app factory).
- `dashboard/` — vanilla-JS Claude-themed SPA served by the orchestrator at `/`.

## How the A2A concepts map

- **Branch directive** travels in `metadata.branch` — the official A2A extension
  point — so no custom wire fields are added.
- **Intention propagation**: every message carries `metadata.context_chain` (the
  goal hierarchy) so a downstream agent knows *why* it was called.
- **Context persistence**: `context.db` keeps every run (incl. which branch it
  took) queryable after a restart — `GET /trace/{context_id}`.
- **Coordination metrics**: A2A messages, MCP writes, Groq tokens, branch taken,
  total ms. The un-taken branch costs zero.
