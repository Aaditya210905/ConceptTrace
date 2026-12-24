from fastapi import HTTPException
from sqlalchemy import select

from ..contracts.diagnosis_report import DiagnosisReport
from ..core.database import engine
from .models import sessions, assessments, attempts, evidence, reports


def owned(db, actor_id, *, assessment_id=None, session_id=None):
    query = select(assessments, sessions.c.topic_id, sessions.c.payload,
                   reports.c.id.label("diagnosis_id")).select_from(
        assessments.join(sessions).outerjoin(reports)).where(sessions.c.owner_id == actor_id)
    condition = assessments.c.id == assessment_id if assessment_id else sessions.c.id == session_id
    row = db.execute(query.where(condition)).mappings().first()
    if not row:
        raise HTTPException(404, "Assessment not found")
    return row


def history(db, assessment_id):
    return list(db.scalars(select(evidence.c.payload).join(attempts).where(
        attempts.c.assessment_id == assessment_id).order_by(attempts.c.revision)))


def get_owned_report(diagnosis_id, actor_id) -> DiagnosisReport:
    with engine.connect() as db:
        data = db.scalar(select(reports.c.payload).select_from(reports.join(assessments).join(sessions))
                         .where(reports.c.id == diagnosis_id, sessions.c.owner_id == actor_id))
        if data is None:
            raise HTTPException(404, "Report not found")
        return DiagnosisReport.model_validate(data)
