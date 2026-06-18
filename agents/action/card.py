from shared.a2a_types import AgentCard, AgentSkill

CARD = AgentCard(
    name="ActionAgent",
    description="Branch executor: turns the Orchestrator's decision into real-world "
                "side effects -- books a demo OR enrolls the lead in a nurture drip.",
    role="branch-executor",
    url="http://localhost:8003",
    skills=[
        AgentSkill(
            id="book-demo", name="Book Demo",
            description="Books a demo (proposes slots, assigns an AE) for a "
                        "qualified lead.",
            input_modes=["data"], output_modes=["data"],
            tags=["sales", "demo", "booking"],
        ),
        AgentSkill(
            id="enroll-nurture", name="Enroll in Nurture",
            description="Enrolls a non-qualified lead in a stage-appropriate drip "
                        "sequence and schedules a re-score.",
            input_modes=["data"], output_modes=["data"],
            tags=["sales", "nurture", "drip"],
        ),
    ],
)
