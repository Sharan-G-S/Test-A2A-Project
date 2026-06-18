from shared.a2a_types import AgentCard, AgentSkill

CARD = AgentCard(
    name="ScoringAgent",
    description="Decision agent: scores a lead on fit + intent and decides "
                "qualified vs nurture, with a written rationale. Pure A2A -- no tools.",
    role="qualification-decider",
    url="http://localhost:8002",
    skills=[AgentSkill(
        id="score-lead", name="Score Lead",
        description="Returns fit/intent/composite scores and a qualified|nurture "
                    "decision with rationale.",
        input_modes=["data"], output_modes=["data"],
        tags=["sales", "scoring", "decision", "qualification"],
    )],
)
