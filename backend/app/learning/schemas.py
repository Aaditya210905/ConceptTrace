from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class WeakConcept(BaseModel):
    concept_id: str
    concept_name: str
    mastery_score: float = Field(ge=0, le=100)
    evidence_count: int = Field(ge=0)
    priority: str
    confidence: str
    explanation: str


class Misconception(BaseModel):
    misconception_id: str
    concept_id: str
    misconception: str
    evidence: str
    supporting_attempt_ids: list[UUID]
    recommended_intervention: str


class DiagnosisReport(BaseModel):
    """Read-only view of v1. Replace with the shared type when it lands."""

    # Internal curriculum snapshot, never serialized with the public report.
    materials: dict = Field(default_factory=dict, exclude=True)
    schema_version: Literal["1.0"]
    diagnosis_id: UUID
    session_id: UUID
    subject: str
    topic_id: str
    topic_name: str
    level: str
    initial_score: float = Field(ge=0, le=100)
    total_questions: int = Field(ge=0)
    correct_answers: int = Field(ge=0)
    weak_concepts: list[WeakConcept]
    strong_concepts: list[str | dict]
    misconceptions: list[Misconception]
    root_causes: list[str | dict]
    prerequisite_order: list[str]
    recommended_focus: list[str]
    knowledge_graph: dict
    created_at: datetime

    @model_validator(mode="after")
    def valid_counts(self):
        if self.correct_answers > self.total_questions:
            raise ValueError("More correct answers than questions")
        return self


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Start(Request):
    diagnosis_id: UUID


class PlanRequest(Request):
    plan_id: UUID


class Chat(Request):
    lesson_id: UUID
    message: str = Field(min_length=1, max_length=1000)
    mode: Literal[
        "auto",
        "simple",
        "analogy",
        "example",
        "visual",
        "steps",
        "question",
        "hint",
        "check",
    ] = "auto"
    use_ai: bool = False


class Explanation(PlanRequest):
    stage: Literal["explain", "challenge"]
    text: str = Field(min_length=3, max_length=1600)
    use_ai: bool = False


class Answer(PlanRequest):
    question_id: UUID
    choice: int = Field(ge=0, le=3, strict=True)
