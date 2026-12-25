"""Turn an owned, completed diagnosis into private learning materials."""

from dataclasses import asdict

from sqlalchemy import select

from .core.database import engine
from .diagnosis.curriculum import generated
from .diagnosis.models import sessions
from .diagnosis.repository import get_owned_report
from .learning.curriculum import Note
from .learning.schemas import DiagnosisReport


def read_report(owner, diagnosis_id):
    saved = get_owned_report(diagnosis_id, owner)
    report = DiagnosisReport.model_validate(saved.model_dump(mode="json"))
    with engine.connect() as db:
        preferences = db.execute(select(sessions.c.payload).where(
            sessions.c.id == report.session_id, sessions.c.owner_id == owner
        )).scalar_one()
        if "concept_ids" not in preferences:
            return report  # Older reports use the reviewed lesson library.
        course = generated.load(db, preferences)

    for cid, skill in course.catalog.items():
        _, principle, misconception, practice = course.rules[cid]
        items = [
            {k: q[k] for k in ("prompt", "expected", "options")}
            for q in course.questions.values() if q["concept"] == cid
        ]
        example = items[0]
        note = Note(
            name=skill["name"], goal=skill["description"], minutes=5,
            rule=principle, trap=misconception, hint=practice,
            example=f"{example['prompt']} → {example['expected']}. {principle}",
            analogy=f"Think of a familiar situation where this applies. {practice}",
            question=items[1]["prompt"], simulation="concept", values=(),
        )
        report.materials[cid] = {"note": asdict(note), "items": items}
    return report
