"""Groq reasoning wrapper. Sync SDK calls are pushed onto a threadpool so they
don't block the asyncio event loop. Confirm the current model id in the Groq
console -- availability changes (GROQ_MODEL env var overrides the default).
"""
import asyncio
import json
import os
from typing import Tuple

from groq import Groq

MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

_client: Groq | None = None


def _get_client() -> Groq:
    global _client
    if _client is None:
        _client = Groq(api_key=os.environ["GROQ_API_KEY"])
    return _client


def _complete(system: str, user: str, json_mode: bool) -> Tuple[str, int]:
    kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}
    resp = _get_client().chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0.2,
        **kwargs,
    )
    tokens = 0
    if resp.usage is not None:
        tokens = resp.usage.total_tokens or 0
    return resp.choices[0].message.content, tokens


async def complete_json(system: str, user: str) -> dict:
    data, _ = await complete_json_usage(system, user)
    return data


async def complete_json_usage(system: str, user: str) -> Tuple[dict, int]:
    """Like complete_json but also returns Groq total token usage so the
    orchestrator can roll reasoning cost into the coordination metrics."""
    raw, tokens = await asyncio.to_thread(_complete, system, user, True)
    return json.loads(raw), tokens
