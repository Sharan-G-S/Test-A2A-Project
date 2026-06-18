from shared.a2a_server import build_agent_app
from shared.context_store import ContextStore
from .card import CARD
from .logic import handle

app = build_agent_app(CARD, handle, ContextStore())
# run: uvicorn agents.action.main:app --port 8003
