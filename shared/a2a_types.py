from __future__ import annotations
import time
from enum import Enum
from typing import Annotated, Any, Literal, Optional, Union
from uuid import uuid4
from pydantic import BaseModel, Field


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


class TaskState(str, Enum):
    SUBMITTED = "submitted"
    WORKING = "working"
    INPUT_REQUIRED = "input-required"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELED = "canceled"
    REJECTED = "rejected"


TERMINAL_STATES = {
    TaskState.COMPLETED, TaskState.FAILED,
    TaskState.CANCELED, TaskState.REJECTED,
}


class TextPart(BaseModel):
    kind: Literal["text"] = "text"
    text: str


class DataPart(BaseModel):
    kind: Literal["data"] = "data"
    data: dict[str, Any]


class FilePart(BaseModel):
    kind: Literal["file"] = "file"
    name: str
    mime_type: str
    bytes: Optional[str] = None
    uri: Optional[str] = None


Part = Annotated[Union[TextPart, DataPart, FilePart], Field(discriminator="kind")]


class Message(BaseModel):
    role: Literal["user", "agent"]
    parts: list[Part]
    message_id: str = Field(default_factory=lambda: new_id("msg"))
    task_id: Optional[str] = None
    context_id: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class TaskStatus(BaseModel):
    state: TaskState = TaskState.SUBMITTED
    message: Optional[str] = None
    timestamp: float = Field(default_factory=time.time)


class Artifact(BaseModel):
    artifact_id: str = Field(default_factory=lambda: new_id("art"))
    name: str
    parts: list[Part]


class Task(BaseModel):
    id: str = Field(default_factory=lambda: new_id("task"))
    context_id: str
    status: TaskStatus = Field(default_factory=TaskStatus)
    history: list[Message] = Field(default_factory=list)
    artifacts: list[Artifact] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    def data_artifact(self) -> Optional[dict[str, Any]]:
        for art in self.artifacts:
            for part in art.parts:
                if isinstance(part, DataPart):
                    return part.data
        return None


class AgentSkill(BaseModel):
    id: str
    name: str
    description: str
    input_modes: list[str] = Field(default_factory=lambda: ["text"])
    output_modes: list[str] = Field(default_factory=lambda: ["text"])
    tags: list[str] = Field(default_factory=list)


class AgentCapabilities(BaseModel):
    streaming: bool = True
    push_notifications: bool = False
    state_transition_history: bool = True


class AgentCard(BaseModel):
    name: str
    description: str
    role: str                       # persistent role / intent
    version: str = "0.1.0"
    protocol_version: str = "1.0"
    url: str
    capabilities: AgentCapabilities = Field(default_factory=AgentCapabilities)
    default_input_modes: list[str] = Field(default_factory=lambda: ["text"])
    default_output_modes: list[str] = Field(default_factory=lambda: ["text", "data"])
    skills: list[AgentSkill] = Field(default_factory=list)
