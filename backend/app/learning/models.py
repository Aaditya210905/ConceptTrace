from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import JSON, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def now():
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Record:
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Guest(Record, Base):
    __tablename__ = "learning_demo_guests"
    token_hash: Mapped[str] = mapped_column(unique=True)


class Plan(Record, Base):
    __tablename__ = "learning_plans"
    __table_args__ = (UniqueConstraint("owner", "diagnosis_id"),)
    owner: Mapped[UUID] = mapped_column(index=True)
    diagnosis_id: Mapped[UUID]
    report: Mapped[dict] = mapped_column(JSON)
    materials: Mapped[dict] = mapped_column(JSON, default=dict)
    focus: Mapped[str]
    version: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": version}


class Child(Record):
    plan_id: Mapped[UUID] = mapped_column(ForeignKey("learning_plans.id"), index=True)


class Lesson(Child, Base):
    __tablename__ = "learning_lessons"
    __table_args__ = (UniqueConstraint("plan_id", "position"),)
    position: Mapped[int]
    concept: Mapped[str]
    done: Mapped[bool] = mapped_column(default=False)


class Event(Child, Base):
    __tablename__ = "learning_progress"
    title: Mapped[str]


class Message(Child, Base):
    __tablename__ = "learning_messages"
    lesson_id: Mapped[UUID] = mapped_column(ForeignKey("learning_lessons.id"))
    question: Mapped[str]
    reply: Mapped[dict] = mapped_column(JSON)


class Teachback(Child, Base):
    __tablename__ = "learning_teachback"
    __table_args__ = (UniqueConstraint("plan_id"),)
    explanation: Mapped[str | None]
    challenge: Mapped[str | None]
    evaluation: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class Assessment(Child, Base):
    __tablename__ = "learning_assessments"
    __table_args__ = (UniqueConstraint("plan_id", "position", "retry"),)
    position: Mapped[int]
    retry: Mapped[bool]
    problem: Mapped[dict] = mapped_column(JSON)
    choice: Mapped[int | None]
    correct: Mapped[bool | None]


class Result(Child, Base):
    __tablename__ = "learning_results"
    __table_args__ = (UniqueConstraint("plan_id"),)
    score: Mapped[int]
    assisted_score: Mapped[int]
    recommendation: Mapped[str]


class Resource(Record, Base):
    __tablename__ = "learning_resources"
    concept: Mapped[str] = mapped_column(index=True)
    metadata_json: Mapped[dict] = mapped_column(JSON)
    content: Mapped[str]
