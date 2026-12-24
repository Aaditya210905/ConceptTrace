"""Only the demo application installs the fixture reader."""

from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from uuid import UUID, uuid5

from fastapi import HTTPException

from .schemas import DiagnosisReport

ReportReader = Callable[[UUID, UUID], DiagnosisReport]


def report_reader() -> ReportReader:
    raise HTTPException(503, "Connect the authenticated diagnosis reader.")


@lru_cache
def templates():
    return [
        DiagnosisReport.model_validate_json(path.read_text(encoding="utf8"))
        for path in sorted(Path(__file__).with_name("fixtures").glob("*.json"))
    ]


def reports_for(owner):
    for report in templates():
        yield report.model_copy(
            update={
                "diagnosis_id": uuid5(owner, str(report.diagnosis_id)),
                "session_id": uuid5(owner, str(report.session_id)),
            }
        )


def mock_reader(owner, diagnosis_id):
    for report in reports_for(owner):
        if report.diagnosis_id == diagnosis_id:
            return report
    raise HTTPException(404, "Diagnosis report not found")
