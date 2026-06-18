"""Action Agent -- branch executor.

Motivation: do EXACTLY ONE irreversible thing per call. It reads metadata.branch
(set by the Orchestrator) and runs the matching path -- never both. The un-taken
path's store is never touched.
"""
from shared.a2a_types import (
    Artifact, DataPart, Message, Task, TaskState, TaskStatus,
)
from .stores import DemoStore, NurtureStore

_demo, _nurture = DemoStore(), NurtureStore()


async def handle(msg: Message) -> Task:
    branch = msg.metadata.get("branch")             # "qualified" | "nurture"
    payload = {}
    for p in msg.parts:
        if isinstance(p, DataPart):
            payload = p.data
    company = payload.get("profile", {}).get("company", "unknown")

    if branch == "qualified":
        out = _demo.book(company, msg.context_id)
        out["branch"] = "qualified"
        summary = f"booked demo for {company}"
    elif branch == "nurture":
        maturity = payload.get("profile", {}).get("technical_maturity", "medium")
        out = _nurture.enroll(company, maturity, msg.context_id)
        out["branch"] = "nurture"
        summary = f"enrolled {company} in {out['sequence']}"
    else:
        return Task(context_id=msg.context_id,
                    status=TaskStatus(state=TaskState.REJECTED,
                                      message="no branch directive in metadata"))

    task = Task(context_id=msg.context_id)
    task.history.append(msg)
    task.artifacts.append(Artifact(name="branch-result", parts=[DataPart(data=out)]))
    task.status = TaskStatus(state=TaskState.COMPLETED, message=summary)
    return task
