from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..core import config
from ..core.auth import actor
from ..core.database import engine
from ..core.provider import provider_name
from ..contracts.diagnosis_report import DiagnosisReport
from . import models as m, schemas, service
from .agents.workflow import summaries
from .curriculum import generated
from .curriculum.bank import public_question
from .repository import owned, history, get_owned_report

router = APIRouter(prefix="/api/v1/diagnosis", tags=["diagnosis"])
User = Annotated[UUID, Depends(actor)]


@router.get("/subjects")
def subjects():
    return [{"id": "custom", "name": "Any topic", "ai_provider": provider_name(),
             "max_questions": config.MAX_QUESTIONS,
             "min_evidence": config.MIN_EVIDENCE,
             "generation_timeout_seconds": config.GENERATION_TIMEOUT,
             "followup_timeout_seconds": config.FOLLOWUP_TIMEOUT}]


@router.get("/topics", deprecated=True)
def topics():
    # Older clients expect an array. Generated topics are private.
    return []


@router.post("/sessions", status_code=201)
def session(data: schemas.CustomPreferences, user: User, begin: bool = False):
    sid = uuid4()
    # Generate outside the database transaction. Freeze the plan across restarts.
    topic_id, curriculum = generated.generate(data, sid)
    prefs = dict(data.model_dump(), topic_id=topic_id, topic_name=curriculum.catalog[topic_id]["name"],
                 concept_ids=list(curriculum.catalog), generation_provider=provider_name(),
                 goals=curriculum.goals, budget=curriculum.budget)
    now = datetime.now(UTC)
    with engine.begin() as db:
        generated.save(db, curriculum)
        if not db.scalar(select(m.profiles.c.id).where(m.profiles.c.id == user)):
            try:
                with db.begin_nested():
                    db.execute(m.profiles.insert().values(id=user, created_at=now))
            except IntegrityError:
                if not db.scalar(select(m.profiles.c.id).where(m.profiles.c.id == user)):
                    raise
        db.execute(m.sessions.insert().values(id=sid, created_at=now, owner_id=user,
                   topic_id=prefs["topic_id"], payload=prefs))
        if begin:
            # Return the first public question without another transaction or bank reload.
            aid, first = uuid4(), f"{topic_id}_q0"
            db.execute(m.assessments.insert().values(id=aid, created_at=now, session_id=sid,
                       current=first, revision=0, state="in_progress"))
            return dict(session_id=sid, assessment_id=aid, topic_id=topic_id, topic_name=prefs["topic_name"],
                        revision=0, state="in_progress", budget=curriculum.budget,
                        followup_timeout_seconds=config.FOLLOWUP_TIMEOUT,
                        question={**public_question(curriculum.questions[first], 0), "ai_provider": provider_name()})
    return {"session_id": sid}


@router.post("/assessment/start")
def start(data: schemas.Start, user: User):
    with engine.begin() as db:
        prefs = db.scalar(select(m.sessions.c.payload).where(
            m.sessions.c.id == data.session_id, m.sessions.c.owner_id == user))
        if not prefs:
            raise HTTPException(404, "Session not found")
        if prefs["subject_id"] == "custom":
            # The generated bank already reflects the requested difficulty.
            first = f'{prefs["topic_id"]}_q0'
        else:
            saved = generated.load(db, prefs)
            keys = [key for key, q in saved.questions.items() if q["concept"] == prefs["topic_id"]]
            if not keys:
                raise HTTPException(503, "The saved assessment is incomplete.")
            first = keys[0]
        try:
            with db.begin_nested():
                db.execute(m.assessments.insert().values(id=uuid4(), created_at=datetime.now(UTC),
                           session_id=data.session_id, current=first, revision=0, state="in_progress"))
        except IntegrityError:
            return service.status(owned(db, user, session_id=data.session_id))
        return service.status(owned(db, user, session_id=data.session_id))


@router.get("/assessment/{aid}/status")
def status(aid: UUID, user: User, include_question: bool = False):
    with engine.connect() as db:
        row = owned(db, user, assessment_id=aid)
        result = service.status(row)
        if include_question and row.current:
            current = db.scalar(select(m.questions.c.payload).where(m.questions.c.id == row.current))
            result["question"] = {**public_question(current, row.revision), "ai_provider": provider_name()}
        return result


@router.get("/assessment/{aid}/next")
def question(aid: UUID, user: User):
    with engine.connect() as db:
        row = owned(db, user, assessment_id=aid)
        if not row.current:
            return service.status(row)
        bank = generated.load(db, row.payload).questions
        return {**public_question(bank[row.current], row.revision), "ai_provider": provider_name()}


@router.post("/assessment/{aid}/answer")
def submit(aid: UUID, data: schemas.Submission, user: User):
    return service.answer(aid, user, data)


@router.get("/graph/{session_id}")
def graph(session_id: UUID, user: User):
    with engine.connect() as db:
        row = owned(db, user, session_id=session_id)
        result, details = summaries(row.topic_id, history(db, row.id), generated.load(db, row.payload))
        return {**result["knowledge_graph"], "details": details, "min_evidence": config.MIN_EVIDENCE, "root_causes": result["root_causes"],
                "topic_id": row.topic_id, "diagnosis_id": row.diagnosis_id,
                "misconceptions": result["misconceptions"]}


@router.post("/reports/generate")
def generate(data: schemas.Generate, user: User) -> DiagnosisReport:
    return service.generate(data.assessment_id, user)


@router.get("/reports")
def recent_reports(user: User):
    """Only the current guest's summaries. Never send curriculum or answer keys."""
    query = (select(m.reports.c.id, m.reports.c.created_at, m.reports.c.payload["topic_name"].as_string())
             .select_from(m.reports.join(m.assessments).join(m.sessions))
             .where(m.sessions.c.owner_id == user)
             .order_by(m.reports.c.created_at.desc(), m.reports.c.id.desc()).limit(12))
    with engine.connect() as db:
        return [dict(diagnosis_id=did, topic_name=name, created_at=when)
                for did, when, name in db.execute(query)]


@router.get("/reports/{diagnosis_id}")
def report(diagnosis_id: UUID, user: User) -> DiagnosisReport:
    return get_owned_report(diagnosis_id, user)
