"""Scoring Agent -- the decision agent (pure A2A, no tools).

Motivation: be EXPLAINABLE. The fit/intent math is deterministic rules so the
decision is testable and auditable; Groq only writes the human-facing rationale,
never the number. This agent touches no external tool -- decision agents coordinate
and judge; they don't write to the world.
"""
from shared.a2a_types import (
    Artifact, DataPart, Message, Task, TaskState, TaskStatus,
)
from shared.groq_client import complete_json_usage

QUALIFY_THRESHOLD = 70  # composite score >= this -> qualified

# -- Deterministic scoring (rules) so the decision is explainable + testable --
_SIZE = {"1-50": 40, "51-200": 70, "201-1000": 90, "1000+": 100}
_MATURITY = {"low": 40, "medium": 70, "high": 90}
_BUDGET = {"low": 30, "medium": 70, "high": 100}


def _fit_score(profile: dict) -> int:
    s = (_SIZE.get(profile.get("size_band"), 50)
         + _MATURITY.get(profile.get("technical_maturity"), 50)
         + _BUDGET.get(profile.get("likely_budget_band"), 50)) / 3
    return round(s)


def _intent_score(lead: dict) -> int:
    # Cheap heuristic intent: explicit use case + business email = stronger intent.
    score = 50
    if lead.get("use_case"):
        score += 25
    email = lead.get("email", "")
    if email and not any(d in email for d in ("gmail", "yahoo", "outlook", "hotmail")):
        score += 25  # business domain
    return min(score, 100)


RATIONALE_PROMPT = """You are the Scoring Agent. Given a lead profile, a fit score,
an intent score, and a decision, write a crisp 2-sentence rationale a sales manager
would trust. Return ONLY JSON: {"rationale": "..."}"""


async def handle(msg: Message) -> Task:
    payload = {}
    for p in msg.parts:
        if isinstance(p, DataPart):
            payload = p.data
    lead = payload.get("lead", {})
    profile = payload.get("profile", {})

    fit = _fit_score(profile)
    intent = _intent_score(lead)
    composite = round(0.6 * fit + 0.4 * intent)
    decision = "qualified" if composite >= QUALIFY_THRESHOLD else "nurture"

    rationale_obj, tokens = await complete_json_usage(
        RATIONALE_PROMPT,
        f"profile={profile} fit={fit} intent={intent} decision={decision}",
    )
    rationale = rationale_obj.get("rationale", "")

    result = {
        "fit_score": fit, "intent_score": intent, "composite_score": composite,
        "threshold": QUALIFY_THRESHOLD, "decision": decision, "rationale": rationale,
    }
    task = Task(context_id=msg.context_id)
    task.metadata["groq_tokens"] = tokens
    task.history.append(msg)
    task.artifacts.append(Artifact(name="score-decision", parts=[DataPart(data=result)]))
    task.status = TaskStatus(state=TaskState.COMPLETED,
                             message=f"{decision} (score {composite})")
    return task
