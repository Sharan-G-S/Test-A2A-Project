from typing import Awaitable, Callable
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from .a2a_types import AgentCard, Message, Task
from .context_store import ContextStore

Handler = Callable[[Message], Awaitable[Task]]


class SendRequest(BaseModel):
    message: Message


def build_agent_app(card: AgentCard, handler: Handler, store: ContextStore) -> FastAPI:
    """A2A OPERATIONS (server side): wrap an agent's handler into a FastAPI app
    that serves the standard A2A REST endpoints."""

    app = FastAPI(title=card.name)
    app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )

    @app.get("/.well-known/agent.json")
    async def get_card():
        return card.model_dump(mode="json")

    @app.get("/health")
    async def health():
        return {"status": "ok", "agent": card.name, "role": card.role}

    @app.post("/messages/send")
    async def send_message(req: SendRequest):
        msg = req.message
        if not msg.context_id:
            msg.context_id = store.new_context(goal="(direct call)")
        store.record_message(msg.context_id, card.name, msg)
        task = await handler(msg)
        store.record_task(msg.context_id, card.name, task)
        return task.model_dump(mode="json")

    @app.get("/tasks/{task_id}")
    async def get_task(task_id: str):
        task = store.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="task not found")
        return task.model_dump(mode="json")

    return app
