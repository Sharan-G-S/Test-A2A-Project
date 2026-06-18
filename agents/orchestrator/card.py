from shared.a2a_types import AgentCard, AgentSkill

CARD = AgentCard(
    name="OrchestratorAgent",
    description="Pipeline driver + branch router. Persists the lead to CRM, drives "
                "the sequential enrich->score pipeline, then routes the result down "
                "exactly one branch (demo vs nurture).",
    role="orchestrator",
    url="http://localhost:8000",
    skills=[AgentSkill(
        id="run-pipeline", name="Run Lead Pipeline",
        description="Drives a lead through enrichment, scoring and the chosen "
                    "action branch.",
        input_modes=["data"], output_modes=["data"],
        tags=["sales", "orchestration", "branching"],
    )],
)
