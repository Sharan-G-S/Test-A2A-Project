"""Orchestrator -- driver + branch router.

Motivation: persist the lead, drive the sequential pipeline, and route the result
down exactly one branch. This is the only agent that is an A2A *client* to others.
The branch directive travels in metadata.branch -- the official A2A extension point --
so no new wire fields are added.
"""
import time

from shared.a2a_client import A2AClient
from shared.a2a_types import DataPart, Message
from shared.context_store import ContextStore
from shared.metrics import Metrics
from .crm import CRM

ENRICH_URL = "http://localhost:8001"
SCORE_URL = "http://localhost:8002"
ACTION_URL = "http://localhost:8003"
_crm = CRM()


async def run_pipeline(lead: dict, store: ContextStore) -> dict:
    context_id = store.new_context(goal="lead qualification")
    metrics = Metrics(context_id)
    chain = [{"level": 0, "goal": "lead qualification"}]

    # -- Step 0: MCP -- persist lead to CRM --
    contact_id = _crm.upsert(lead, context_id)
    store.record_hop(context_id,
                     metrics.mcp_call("orchestrator", "crm.upsert",
                                      f"contact {contact_id}"))

    # -- Step 1: INDIVIDUAL -- enrich (sequential, 1:1) --
    enr = A2AClient(ENRICH_URL)
    t = time.perf_counter()
    enr_task = await enr.send(Message(
        role="user", context_id=context_id, parts=[DataPart(data={"lead": lead})],
        metadata={"agent_role": "firmographic-enricher", "context_chain": chain},
    ))
    store.record_hop(context_id,
                     metrics.a2a_hop("orchestrator", "enrichment",
                                     (time.perf_counter() - t) * 1000,
                                     enr_task.status.message))
    metrics.add_tokens(enr_task.metadata.get("groq_tokens", 0))
    profile = enr_task.data_artifact() or {}

    # -- Step 2: INDIVIDUAL -- score / decide (sequential, 1:1) --
    sc = A2AClient(SCORE_URL)
    t = time.perf_counter()
    sc_task = await sc.send(Message(
        role="user", context_id=context_id,
        parts=[DataPart(data={"lead": lead, "profile": profile})],
        metadata={"agent_role": "qualification-decider",
                  "context_chain": chain + [{"level": 1,
                                              "goal": "decide qualified vs nurture"}]},
    ))
    store.record_hop(context_id,
                     metrics.a2a_hop("orchestrator", "scoring",
                                     (time.perf_counter() - t) * 1000,
                                     sc_task.status.message))
    metrics.add_tokens(sc_task.metadata.get("groq_tokens", 0))
    decision = sc_task.data_artifact() or {}
    branch = decision.get("decision", "nurture")          # <-- THE BRANCH
    metrics.set_branch(branch)

    # -- Step 3: CONDITIONAL ROUTING -- one directed A2A call --
    act = A2AClient(ACTION_URL)
    t = time.perf_counter()
    act_task = await act.send(Message(
        role="user", context_id=context_id,
        parts=[DataPart(data={"lead": lead, "profile": profile,
                              "decision": decision})],
        metadata={"agent_role": "branch-executor", "branch": branch,
                  "context_chain": chain + [{"level": 2,
                                             "goal": f"execute {branch} path"}]},
    ))
    store.record_hop(context_id,
                     metrics.a2a_hop("orchestrator", f"action[{branch}]",
                                     (time.perf_counter() - t) * 1000,
                                     act_task.status.message))

    result = {
        "contact_id": contact_id,
        "profile": profile,
        "decision": decision,
        "branch_taken": branch,
        "action_result": act_task.data_artifact() or {},
    }
    store.complete_context(context_id, result, metrics.snapshot())
    for c in (enr, sc, act):
        await c.aclose()
    return {"context_id": context_id, "result": result, "metrics": metrics.snapshot()}
