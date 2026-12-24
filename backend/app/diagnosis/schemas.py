from typing import Literal
from uuid import UUID
from pydantic import Field, model_validator
from ..contracts.diagnosis_report import Strict
from .curriculum.bank import TOPICS


class Profile(Strict):
    level: Literal["Beginner", "Intermediate", "Advanced"]
    difficulty: Literal["easy", "medium", "hard"]
    confidence: int = Field(ge=1, le=5)
    objective: str = Field(max_length=240)


class Preferences(Profile):
    subject_id: Literal["mathematics"]
    topic_id: Literal[*TOPICS]


class CustomPreferences(Profile):
    subject_id: Literal["custom"]
    topic: str = Field(min_length=1, max_length=120)
    consent: Literal[True]

    @model_validator(mode="after")
    def require_topic(self):
        if not self.topic.strip():
            raise ValueError("Enter a topic")
        return self


class Start(Strict):
    session_id: UUID


class Generate(Strict):
    assessment_id: UUID


class Submission(Strict):
    submission_id: UUID
    revision: int = Field(ge=0)
    question_id: str
    answer: str | None = Field(default=None, max_length=80)
    reasoning: str = Field(default="", max_length=700)
    confidence: int = Field(ge=1, le=5)
    skipped: bool = False
    consent: bool = False

    @model_validator(mode="after")
    def check_answer(self):
        if self.skipped and self.answer is not None or not self.skipped and not (self.answer or "").strip():
            raise ValueError("Submit an answer or skip")
        return self
