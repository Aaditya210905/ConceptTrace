"""Mount the learning slice alongside the real diagnosis API."""

from fastapi import FastAPI
from sqlalchemy import select

from . import rag
from .models import Resource
from .reports import ReportReader, report_reader
from .repository import current_user, db
from .router import router


def install_learning(
    app: FastAPI, *, user_dependency, session_dependency, read_report: ReportReader
):
    """user_dependency returns the verified owner's UUID. read_report must enforce ownership."""
    app.include_router(router)
    app.dependency_overrides[current_user] = user_dependency
    app.dependency_overrides[db] = session_dependency
    app.dependency_overrides[report_reader] = lambda: read_report


def index_resources(session):
    """Call once in the host lifespan after the learning migration."""
    return rag.initialize(
        dict(row.metadata_json, text=row.content) for row in session.scalars(select(Resource))
    )
