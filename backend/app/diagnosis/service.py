from datetime import UTC, datetime
from hashlib import sha256
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from langsmith import tracing_context

from ..core.database import engine
from ..contracts.diagnosis_report import DiagnosisReport
from . import models as m
from .agents.workflow import workflow, summaries, coverage, LIMIT, TARGET_GOAL
from .curriculum.generated import load, replacements, save_questions
from .curriculum.bank import AUTHORED
from .repository import get_owned_report, owned, history


def status(row):
    return dict(assessment_id=row["id"], session_id=row["session_id"], topic_id=row["topic_id"],
                topic_name=row["payload"].get("topic_name"), state=row["state"], revision=row["revision"], answered=row["revision"],
                budget=LIMIT, diagnosis_id=row["diagnosis_id"])


def fingerprint(data):
    return sha256(data.model_dump_json().encode()).hexdigest()


def retry(db, aid, data):
    saved = db.scalar(select(m.attempts.c.payload).where(
        m.attempts.c.assessment_id == aid, m.attempts.c.submission_id == data.submission_id))
    if saved:
        if saved.get("fingerprint") != fingerprint(data):
            raise HTTPException(409, "Submission ID already used")
        return saved["response"]


def answer(aid, user, data):
    with engine.connect() as db:
        row = owned(db, user, assessment_id=aid)
        previous = retry(db, aid, data)
        if previous:
            return previous
        if row.current != data.question_id or row.revision != data.revision:
            raise HTTPException(409, "Question changed. Refresh the assessment.")
        prior = history(db, aid)
        curriculum = load(db, row.payload)

    attempt_id = uuid4()
    try:
        with tracing_context(enabled=False):
            turn = workflow.invoke(dict(curriculum=curriculum, topic=row.topic_id, submission=data, history=prior,
                                        attempt_id=str(attempt_id)))
    except ValueError as exc:
        raise HTTPException(422, "Enter a valid answer for this question") from exc
    extra = {}
    entries = turn["history"]
    if (not turn["next_id"] and curriculum is not AUTHORED and len(entries) < LIMIT
            and any(a["correct"] is not None for a in entries)):
        gaps = list(coverage(row.topic_id, entries, curriculum))
        # Give each missing skill a turn before assigning a second replacement.
        needed = [cid for i in range(TARGET_GOAL) for cid, _, missing in gaps if missing > i]
        extra = replacements(curriculum, row.payload, needed[:LIMIT - len(entries)])
        if extra:
            turn["next_id"] = next(iter(extra))
    state = "in_progress" if turn["next_id"] else "ready_for_report"
    response = dict(attempt_id=str(attempt_id), revision=row.revision+1, answered=row.revision+1, state=state)
    with engine.begin() as db:
        next_id = turn["next_id"]
        # Older installations may have seeded the maths bank before foundational items existed.
        if next_id and curriculum is AUTHORED and curriculum.questions[next_id]["concept"] in {"equal_parts", "subtraction"}:
            if not db.scalar(select(m.questions.c.id).where(m.questions.c.id == next_id)):
                try:
                    with db.begin_nested():
                        save_questions(db, {next_id: curriculum.questions[next_id]})
                except IntegrityError:
                    if not db.scalar(select(m.questions.c.id).where(m.questions.c.id == next_id)):
                        raise
        updated = db.execute(m.assessments.update().where(
            m.assessments.c.id == aid, m.assessments.c.revision == row.revision,
            m.assessments.c.current == data.question_id,
            m.assessments.c.session_id.in_(select(m.sessions.c.id).where(m.sessions.c.owner_id == user))
        ).values(revision=row.revision+1, current=None if extra else next_id, state=state))
        if not updated.rowcount:
            previous = retry(db, aid, data)
            if previous:
                return previous
            raise HTTPException(409, "Question already answered")
        if extra:
            # Only the winning revision may add new question IDs, before the FK points at them.
            save_questions(db, extra)
            db.execute(m.assessments.update().where(m.assessments.c.id == aid).values(current=next_id))
        db.execute(m.attempts.insert().values(
            id=attempt_id, assessment_id=aid, submission_id=data.submission_id, revision=data.revision,
            question_id=data.question_id, created_at=datetime.now(UTC),
            payload=dict(request=data.model_dump(mode="json", exclude={"reasoning"}),
                         fingerprint=fingerprint(data), response=response)))
        db.execute(m.evidence.insert().values(attempt_id=attempt_id, concept_id=turn["entry"]["concept"],
                                              payload=turn["entry"]))
        result = turn.get("result") or summaries(row.topic_id, turn["history"], curriculum)[0]
        db.execute(m.mastery.delete().where(m.mastery.c.assessment_id == aid))
        db.execute(m.mastery.insert(), [dict(assessment_id=aid, concept_id=n["id"], payload=n)
                                        for n in result["knowledge_graph"]["nodes"]])
    return response


def generate(aid, user):
    try:
        with engine.begin() as db:
            row = owned(db, user, assessment_id=aid)
            if row.state == "in_progress":
                raise HTTPException(409, "Finish the assessment first")
            if row.diagnosis_id:
                return get_owned_report(row.diagnosis_id, user)
            curriculum = load(db, row.payload)
            topic = curriculum.catalog[row.topic_id]
            values, _ = summaries(row.topic_id, history(db, aid), curriculum)
            report = DiagnosisReport(schema_version="1.0", diagnosis_id=uuid4(), session_id=row.session_id,
                                     subject=topic["subject"], topic_id=row.topic_id,
                                     topic_name=topic["name"], level=row.payload["level"],
                                     created_at=datetime.now(UTC), **values)
            db.execute(m.reports.insert().values(id=report.diagnosis_id, assessment_id=aid,
                       schema_version=report.schema_version, payload=report.model_dump(mode="json"),
                       created_at=report.created_at))
            db.execute(m.assessments.update().where(m.assessments.c.id == aid).values(state="completed"))
            return report
    except IntegrityError:
        with engine.connect() as db:
            saved = owned(db, user, assessment_id=aid).diagnosis_id
            if not saved:
                raise
        return get_owned_report(saved, user)
