from functools import cache
from hashlib import sha256
from uuid import UUID

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from .config import demo_database_url
from .models import Event, Guest, Lesson, Plan


@cache
def demo_engine():
    """The shared host overrides db and never initializes demo storage."""
    return create_engine(demo_database_url(), pool_pre_ping=True)


def db():
    with Session(demo_engine(), expire_on_commit=False) as session:
        yield session


def current_user(
    auth: HTTPAuthorizationCredentials = Depends(HTTPBearer(auto_error=False)),
    session: Session = Depends(db),
) -> UUID:
    """Demo identity. Override this dependency with the host's verified user ID."""
    if auth:
        digest = sha256(auth.credentials.encode()).hexdigest()
        owner = session.scalar(select(Guest.id).where(Guest.token_hash == digest))
        if owner:
            return owner
    raise HTTPException(401, "Please start a guest session.")


def owned(session, owner, plan_id):
    plan = session.get(Plan, plan_id)
    if not plan or plan.owner != owner:
        raise HTTPException(404, "Learning plan not found")
    return plan


def records(session, model, plan):
    return list(
        session.scalars(
            select(model).where(model.plan_id == plan.id).order_by(model.created_at)
        )
    )


def one(session, model, plan):
    return session.scalar(select(model).where(model.plan_id == plan.id))


def lessons(session, plan):
    return sorted(records(session, Lesson, plan), key=lambda row: row.position)


def accessible(session, owner, lesson_id):
    lesson = session.get(Lesson, lesson_id)
    if not lesson:
        raise HTTPException(404, "Lesson not found")
    plan = owned(session, owner, lesson.plan_id)
    if any(
        not other.done and other.position < lesson.position
        for other in lessons(session, plan)
    ):
        raise HTTPException(409, "Complete the earlier lesson first.")
    return plan, lesson


def event(session, plan, title):
    # Updating the version also prevents two tabs from advancing the same step.
    plan.version += 1
    session.add(Event(plan_id=plan.id, title=title))
