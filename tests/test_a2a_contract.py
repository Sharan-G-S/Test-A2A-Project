"""AgentCard + Task lifecycle compliance -- runs without the network."""
from shared.a2a_types import (
    AgentCard, Artifact, DataPart, Message, Task, TaskState, TaskStatus,
)
from agents.enrichment.card import CARD as ENR
from agents.scoring.card import CARD as SCORE
from agents.action.card import CARD as ACTION
from agents.orchestrator.card import CARD as ORCH


def test_all_cards_valid():
    for card in (ENR, SCORE, ACTION, ORCH):
        assert isinstance(card, AgentCard)
        assert card.name and card.role and card.url
        assert card.protocol_version == "1.0"
        # round-trip through JSON the way the .well-known endpoint serves it
        again = AgentCard.model_validate(card.model_dump(mode="json"))
        assert again.role == card.role


def test_roles_are_distinct_and_persistent():
    roles = {ENR.role, SCORE.role, ACTION.role, ORCH.role}
    assert roles == {"firmographic-enricher", "qualification-decider",
                     "branch-executor", "orchestrator"}


def test_message_part_discriminator():
    msg = Message(role="user", parts=[DataPart(data={"lead": {"x": 1}})])
    again = Message.model_validate(msg.model_dump(mode="json"))
    assert isinstance(again.parts[0], DataPart)
    assert again.parts[0].data["lead"]["x"] == 1


def test_task_data_artifact_helper():
    task = Task(context_id="ctx_test")
    task.artifacts.append(Artifact(name="p", parts=[DataPart(data={"k": "v"})]))
    task.status = TaskStatus(state=TaskState.COMPLETED)
    assert task.data_artifact() == {"k": "v"}
    assert task.status.state in {TaskState.COMPLETED}
