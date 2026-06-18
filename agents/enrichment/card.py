from shared.a2a_types import AgentCard, AgentSkill

CARD = AgentCard(
    name="EnrichmentAgent",
    description="Infers a firmographic profile (industry, size band, technical "
                "maturity, likely budget) from a raw inbound lead.",
    role="firmographic-enricher",
    url="http://localhost:8001",
    skills=[AgentSkill(
        id="enrich-lead", name="Enrich Lead",
        description="Returns a structured company/contact profile as JSON.",
        input_modes=["data"], output_modes=["data"],
        tags=["sales", "enrichment", "firmographics"],
    )],
)
