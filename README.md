# A2A Lead Qualification System

A reference implementation of four independent **A2A-protocol** agent servers and a
dashboard that qualify an inbound sales lead and route it down one of two
mutually-exclusive paths.

> Implements Use Case 03 — *Lead That Qualifies Itself* — from the
> [A2A specification](https://a2a-protocol.org/latest/specification/),
> using the HTTP+JSON / REST binding.

## Overview

The system models a sales pipeline as a set of cooperating agents. An inbound lead
is persisted, enriched, scored, and then branched: a qualified lead is handed to
booking, while an unqualified lead is enrolled in a nurture sequence.

```
lead form → Orchestrator (persist to CRM)
          → Enrichment  (Groq → firmographic profile)      sequential
          → Scoring     (rules math + Groq rationale → DECIDE)
          → BRANCH on decision
              qualified → Action: book a demo   (demo.db)
              nurture   → Action: enroll in drip (nurture.db)
```

Exactly **one** branch executes per lead; the other store remains empty.

| Agent        | Port | Role                                              | Reasoning            |
|--------------|------|---------------------------------------------------|----------------------|
| Orchestrator | 8000 | `orchestrator` — driver and branch router         | —                    |
| Enrichment   | 8001 | `firmographic-enricher`                           | Groq (Llama 3.3 70B) |
| Scoring      | 8002 | `qualification-decider` — pure A2A, no tools      | Groq + rules         |
| Action       | 8003 | `branch-executor`                                 | —                    |

## Getting started

```bash
pip install -r requirements.txt
cp .env.example .env          # add your GROQ_API_KEY
python run_all.py             # boots the 4 agents + dashboard
# open http://localhost:8000
```

Load the *qualified* or *nurture* example in the dashboard and select **Run
pipeline**. The live view shows the A2A hops between processes and the branch
fork; the decision panel reports the verdict, the score against the threshold, the
Groq rationale, and either the booked demo slots or the nurture enrollment.

## Testing

```bash
pytest tests/test_a2a_contract.py     # offline — agent cards and lifecycle
pytest tests/test_branching.py        # boots agents, asserts both branches (requires GROQ_API_KEY)
```

## Project layout

- `shared/` — A2A data model (`a2a_types.py`), client/server operations, SQLite
  context persistence (`context_store.py`), coordination metrics, and the Groq wrapper.
- `agents/<name>/` — each agent is composed of `card.py` (identity), `logic.py`
  (handler), and `main.py` (wires the card and handler into the shared app factory).
- `dashboard/` — a vanilla-JavaScript single-page app served by the orchestrator at `/`.

## How the A2A concepts map

- **Branch directive** travels in `metadata.branch` — the official A2A extension
  point — so no custom wire fields are introduced.
- **Intention propagation** — every message carries `metadata.context_chain` (the
  goal hierarchy) so a downstream agent knows *why* it was invoked.
- **Context persistence** — `context.db` retains every run (including the branch
  taken) and remains queryable after a restart via `GET /trace/{context_id}`.
- **Coordination metrics** — A2A messages, MCP writes, Groq tokens, branch taken,
  and total latency. The branch that is not taken incurs zero cost.
