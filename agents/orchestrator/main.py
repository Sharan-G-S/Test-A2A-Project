import asyncio
import json
import os

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from shared.a2a_server import build_agent_app
from shared.a2a_types import Artifact, DataPart, Message, Task, TaskState, TaskStatus
from shared.context_store import ContextStore
from .card import CARD
from .logic import run_pipeline

_store = ContextStore()

# Static roster (name/role/url) so the dashboard can render agents even before a run.
ROSTER = [
    {"name": "OrchestratorAgent", "role": "orchestrator",
     "url": "http://localhost:8000"},
    {"name": "EnrichmentAgent", "role": "firmographic-enricher",
     "url": "http://localhost:8001"},
    {"name": "ScoringAgent", "role": "qualification-decider",
     "url": "http://localhost:8002"},
    {"name": "ActionAgent", "role": "branch-executor",
     "url": "http://localhost:8003"},
]


async def _orchestrator_handler(msg: Message) -> Task:
    """A2A entrypoint: a lead DataPart submitted to /messages/send runs the
    full pipeline, so the orchestrator is itself a spec-compliant A2A agent."""
    lead = {}
    for p in msg.parts:
        if isinstance(p, DataPart):
            lead = p.data.get("lead", p.data)
    out = await run_pipeline(lead, _store)
    task = Task(context_id=out["context_id"])
    task.history.append(msg)
    task.artifacts.append(Artifact(name="pipeline-result", parts=[DataPart(data=out)]))
    task.status = TaskStatus(state=TaskState.COMPLETED,
                             message=f"branch={out['result']['branch_taken']}")
    return task


app = build_agent_app(CARD, _orchestrator_handler, _store)


class LeadBody(BaseModel):
    name: str = ""
    email: str = ""
    company: str = ""
    use_case: str = ""


@app.post("/run")
async def run(lead: LeadBody):
    return await run_pipeline(lead.model_dump(), _store)


@app.get("/trace/{context_id}")
async def trace(context_id: str):
    t = _store.trace(context_id)
    if t is None:
        raise HTTPException(status_code=404, detail="context not found")
    t["agents"] = [{**a, "status": "ok"} for a in ROSTER]
    return t


@app.get("/stream/{context_id}")
async def stream(context_id: str):
    """SSE: emit hops as they accumulate, then a final 'done' event."""
    async def gen():
        sent = 0
        for _ in range(150):  # ~60s ceiling at 400ms
            t = _store.trace(context_id)
            if t is None:
                await asyncio.sleep(0.4)
                continue
            hops = t.get("hops", [])
            while sent < len(hops):
                yield f"event: hop\ndata: {json.dumps(hops[sent])}\n\n"
                sent += 1
            if t.get("state") == "completed":
                yield f"event: done\ndata: {json.dumps(t)}\n\n"
                return
            await asyncio.sleep(0.4)
    return StreamingResponse(gen(), media_type="text/event-stream")


# Mount the dashboard SPA at / (must be added last so API routes win).
_dash = os.path.join(os.path.dirname(__file__), "..", "..", "dashboard")
if os.path.isdir(_dash):
    app.mount("/", StaticFiles(directory=_dash, html=True), name="dashboard")
# run: uvicorn agents.orchestrator.main:app --port 8000
