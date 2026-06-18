"""Enrichment Agent -- motivation: turn a sparse lead into a structured profile.

In production this would call Clay/Apollo over MCP; here Groq infers a plausible
profile from the email domain, company name and stated use case so the demo is
self-contained and key-only.
"""
from shared.a2a_types import (
    Artifact, DataPart, Message, Task, TaskState, TaskStatus,
)
from shared.groq_client import complete_json_usage

SYSTEM_PROMPT = """You are the Enrichment Agent in a sales-qualification workflow.
Given a raw inbound lead, infer a firmographic profile. Use the email domain and
company name as strong signals. Return ONLY valid JSON:
{
  "company": "...",
  "industry": "...",
  "size_band": "1-50 | 51-200 | 201-1000 | 1000+",
  "technical_maturity": "low | medium | high",
  "likely_budget_band": "low | medium | high",
  "normalized_use_case": "one concise phrase",
  "notes": "1-2 sentences explaining the inference"
}
If signals are weak, make a conservative estimate and say so in notes."""


async def handle(msg: Message) -> Task:
    lead = {}
    for p in msg.parts:
        if isinstance(p, DataPart):
            lead = p.data.get("lead", p.data)
    profile, tokens = await complete_json_usage(SYSTEM_PROMPT, str(lead))

    task = Task(context_id=msg.context_id)
    task.metadata["groq_tokens"] = tokens
    task.history.append(msg)
    task.artifacts.append(Artifact(name="lead-profile", parts=[DataPart(data=profile)]))
    task.status = TaskStatus(
        state=TaskState.COMPLETED,
        message=f"profiled {profile.get('company', 'lead')} "
                f"({profile.get('size_band', '?')})",
    )
    return task
