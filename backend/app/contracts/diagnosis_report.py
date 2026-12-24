from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

MIN_EVIDENCE = 2
Score = Annotated[float, Field(ge=0, le=100)]
Level = Literal["Low", "Medium", "High"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Strength(Strict):
    concept_id: str
    concept_name: str
    mastery_score: Score
    evidence_count: int = Field(ge=MIN_EVIDENCE)


class Gap(Strength):
    priority: Level
    confidence: Level
    explanation: str


class Finding(Strict):
    misconception_id: str
    concept_id: str
    misconception: str
    evidence: str
    supporting_attempt_ids: list[UUID] = Field(min_length=2)
    recommended_intervention: str


class Node(Strict):
    id: str
    status: Literal["unknown", "strong", "developing", "needs_review"]
    mastery_score: Score | None


class Edge(Strict):
    source: str
    target: str


class Graph(Strict):
    nodes: list[Node]
    edges: list[Edge]


class DiagnosisReport(Strict):
    schema_version: Literal["1.0"]
    diagnosis_id: UUID
    session_id: UUID
    subject: str
    topic_id: str
    topic_name: str
    level: str
    initial_score: Score
    total_questions: int = Field(ge=0)
    correct_answers: int = Field(ge=0)
    weak_concepts: list[Gap]
    strong_concepts: list[Strength]
    misconceptions: list[Finding]
    root_causes: list[str]
    prerequisite_order: list[str]
    recommended_focus: list[str]
    knowledge_graph: Graph
    created_at: AwareDatetime

    @model_validator(mode="after")
    def consistent(self):
        ids = self.prerequisite_order
        weak = {x.concept_id for x in self.weak_concepts}
        strong = {x.concept_id for x in self.strong_concepts}
        node_ids = {n.id for n in self.knowledge_graph.nodes}
        if (self.topic_id not in ids or set(ids) != node_ids or len(ids) != len(node_ids)
                or len(node_ids) != len(self.knowledge_graph.nodes)
                or weak & strong or not (weak | strong) <= node_ids
                or not set(self.root_causes + self.recommended_focus) <= weak
                or any(m.concept_id not in weak or len(set(m.supporting_attempt_ids)) < 2
                       for m in self.misconceptions)
                or any(ids.index(e.source) >= ids.index(e.target) for e in self.knowledge_graph.edges)):
            raise ValueError("Inconsistent diagnostic graph")
        if self.correct_answers > self.total_questions or self.initial_score != round(
                100 * self.correct_answers / max(1, self.total_questions), 2):
            raise ValueError("Inconsistent accuracy")
        return self
