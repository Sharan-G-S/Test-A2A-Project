import httpx
from .a2a_types import AgentCard, Message, Task


class A2AClient:
    """A2A OPERATIONS (client side): discover a peer agent and send it messages
    over the HTTP+JSON / REST binding."""

    def __init__(self, base_url: str, timeout: float = 90.0):
        self.base_url = base_url.rstrip("/")
        self._http = httpx.AsyncClient(timeout=timeout)

    async def get_card(self) -> AgentCard:
        r = await self._http.get(f"{self.base_url}/.well-known/agent.json")
        r.raise_for_status()
        return AgentCard.model_validate(r.json())

    async def send(self, message: Message) -> Task:
        r = await self._http.post(
            f"{self.base_url}/messages/send",
            json={"message": message.model_dump(mode="json")},
        )
        r.raise_for_status()
        return Task.model_validate(r.json())

    async def get_task(self, task_id: str) -> Task:
        r = await self._http.get(f"{self.base_url}/tasks/{task_id}")
        r.raise_for_status()
        return Task.model_validate(r.json())

    async def aclose(self) -> None:
        await self._http.aclose()
