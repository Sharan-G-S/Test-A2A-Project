"""Coordination efficiency metrics, accumulated per context and surfaced in the
dashboard. The conditional branch means cost scales with the path actually taken --
the un-taken branch costs zero, which the dashboard calls out explicitly.
"""
from __future__ import annotations
import time
from typing import Optional


class Metrics:
    def __init__(self, context_id: str):
        self.context_id = context_id
        self._start = time.perf_counter()
        self.hops: list[dict] = []
        self.a2a_messages = 0
        self.mcp_calls = 0
        self.groq_tokens = 0
        self.branch_taken: Optional[str] = None

    def a2a_hop(self, src: str, dst: str, latency_ms: float, summary: str) -> dict:
        self.a2a_messages += 1
        hop = {
            "type": "a2a", "src": src, "dst": dst, "op": "sendMessage",
            "summary": summary, "latency_ms": round(latency_ms, 1),
        }
        self.hops.append(hop)
        return hop

    def mcp_call(self, agent: str, tool: str, summary: str) -> dict:
        self.mcp_calls += 1
        op = tool.split(".")[-1]
        hop = {
            "type": "mcp", "src": agent, "dst": tool.split(".")[0],
            "op": op, "summary": summary, "latency_ms": 1,
        }
        self.hops.append(hop)
        return hop

    def add_tokens(self, n: int) -> None:
        self.groq_tokens += int(n or 0)

    def set_branch(self, branch: str) -> None:
        self.branch_taken = branch

    def snapshot(self) -> dict:
        return {
            "agents": 4,
            "a2a_messages": self.a2a_messages,
            "mcp_calls": self.mcp_calls,
            "groq_tokens": self.groq_tokens,
            "branch_taken": self.branch_taken,
            "total_ms": round((time.perf_counter() - self._start) * 1000, 1),
        }
