import os
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import assessment, graph, llm, service, teachback
from .curriculum import NOTES, note_for, visual_for
from .models import Lesson, Message, Plan, Result, Teachback
from .reports import ReportReader, report_reader
from .repository import accessible, current_user, db, event, lessons, one, owned
from .schemas import Answer, Chat, Explanation, PlanRequest, Start

router = APIRouter(prefix="/api/v1/learning", tags=["learning"])
DB = Annotated[Session, Depends(db)]
Owner = Annotated[UUID, Depends(current_user)]


@router.get("/capabilities")
def capabilities(owner: Owner):
    return {"provider": llm.provider(), "voice": bool(os.getenv("ASSEMBLYAI_API_KEY"))}


@router.post("/start")
def start(
    body: Start,
    session: DB,
    owner: Owner,
    reader: ReportReader = Depends(report_reader),
):
    return service.view(
        session, service.start_plan(session, owner, body.diagnosis_id, reader)
    )


@router.get("/roadmap/{plan_id}")
@router.get("/progress/{plan_id}")
@router.get("/report/{plan_id}")
def roadmap(plan_id: UUID, session: DB, owner: Owner):
    return service.view(session, owned(session, owner, plan_id))


@router.get("/lesson/{lesson_id}")
def get_lesson(lesson_id: UUID, session: DB, owner: Owner):
    plan, lesson = accessible(session, owner, lesson_id)
    note = note_for(plan, lesson.concept)
    messages = session.scalars(
        select(Message).where(Message.lesson_id == lesson.id).order_by(Message.created_at)
    )
    return {
        "id": lesson_id,
        "rule": note.rule,
        "example": note.example,
        "hint": note.hint,
        "question": note.question,
        "messages": [dict(question=m.question, **m.reply) for m in messages],
    }


@router.post("/lesson/{lesson_id}/complete")
def complete(lesson_id: UUID, session: DB, owner: Owner):
    plan, lesson = accessible(session, owner, lesson_id)
    if not lesson.done:
        lesson.done = True
        event(session, plan, "Reviewed " + note_for(plan, lesson.concept).name)
        session.commit()
    return service.view(session, plan)


@router.post("/tutor/chat")
def chat(body: Chat, session: DB, owner: Owner):
    plan, lesson = accessible(session, owner, body.lesson_id)
    messages = list(
        session.scalars(
            select(Message)
            .where(Message.lesson_id == lesson.id)
            .order_by(Message.created_at.desc())
            .limit(3)
        )
    )
    history = [
        {"question": m.question, "answer": m.reply["reply"]} for m in reversed(messages)
    ]
    reply = graph.respond(plan, lesson, body, history)
    session.add(
        Message(plan_id=plan.id, lesson_id=lesson.id, question=body.message, reply=reply)
    )
    session.commit()
    return dict(question=body.message, **reply)


@router.get("/simulation/{concept_id}")
def simulation(concept_id: str, owner: Owner, session: DB):
    if concept_id not in NOTES:
        lesson_id = session.scalar(select(Lesson.id).join(Plan).where(
            Plan.owner == owner, Lesson.concept == concept_id
        ))
        if not lesson_id:
            raise HTTPException(404, "Unknown concept")
        plan, lesson = accessible(session, owner, lesson_id)
        note = note_for(plan, lesson.concept)
        model = visual_for(note)
        return {"template": "concept", "rule": note.rule, "trap": note.trap,
                "model": ({"template": model.simulation, "values": model.values,
                           "hint": model.hint} if model else None),
                "example": note.example, "hint": note.hint}
    note = NOTES[concept_id]
    return {"template": note.simulation, "values": note.values, "hint": note.hint}


@router.post("/voice/token")
def voice(owner: Owner):
    key = os.getenv("ASSEMBLYAI_API_KEY")
    if not key:
        raise HTTPException(503, "Voice input is off. You can still type your answer.")
    try:
        response = httpx.get(
            "https://streaming.assemblyai.com/v3/token",
            headers={"Authorization": key},
            params={"expires_in_seconds": 60, "max_session_duration_seconds": 180},
            timeout=8,
        )
        response.raise_for_status()
        return {
            "token": response.json()["token"],
            "model": os.getenv("ASSEMBLYAI_MODEL", "universal-3-6-pro"),
        }
    except (httpx.HTTPError, ValueError, KeyError):
        raise HTTPException(
            503, "Voice input is unavailable. You can still type your answer."
        )


@router.post("/teachback/start")
def begin_teaching(body: PlanRequest, session: DB, owner: Owner):
    plan = owned(session, owner, body.plan_id)
    if not all(item.done for item in lessons(session, plan)):
        raise HTTPException(409, "Finish the roadmap lessons first.")
    if not one(session, Teachback, plan):
        session.add(Teachback(plan_id=plan.id))
        session.commit()
    return service.teach_state(session, plan)


@router.post("/teachback/evaluate")
def evaluate(body: Explanation, session: DB, owner: Owner):
    plan = owned(session, owner, body.plan_id)
    record = one(session, Teachback, plan)
    if (
        not record
        or record.evaluation
        or (body.stage == "challenge") != bool(record.explanation)
    ):
        raise HTTPException(409, "This teaching step has changed. Refresh your roadmap.")
    if body.stage == "explain":
        record.explanation = body.text
        event(session, plan, "Explained the concept")
    else:
        record.challenge = body.text
        record.evaluation = teachback.evaluate(
            plan.focus, record.explanation, body.text, body.use_ai, note_for(plan, plan.focus)
        )
        event(session, plan, "Teach-back completed")
    session.commit()
    return service.view(session, plan)


@router.post("/assessment/start")
def start_assessment(body: PlanRequest, session: DB, owner: Owner):
    plan = owned(session, owner, body.plan_id)
    if not service.teach_state(session, plan)["evaluation"]:
        raise HTTPException(409, "Complete the teach-back first.")
    if not assessment.current(session, plan) and not one(session, Result, plan):
        event(session, plan, "Reassessment started")
        assessment.advance(session, plan)
        session.commit()
    return service.view(session, plan)


@router.post("/assessment/answer")
def answer(body: Answer, session: DB, owner: Owner):
    plan = owned(session, owner, body.plan_id)
    q = assessment.current(session, plan)
    if not q or q.id != body.question_id:
        raise HTTPException(409, "This question has already changed. Reload to continue.")
    if body.choice >= len(q.problem["options"]):
        raise HTTPException(422, "Choose a listed answer.")
    q.choice = body.choice
    q.correct = q.problem["key"] == body.choice
    plan.version += 1
    assessment.advance(session, plan)
    session.commit()
    return service.view(session, plan)
