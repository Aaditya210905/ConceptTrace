"""Standalone host for independent development. No diagnosis routes are registered."""

import logging
import os
import secrets
from contextlib import asynccontextmanager
from hashlib import sha256

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from . import llm, rag
from .models import Base, Guest, Resource
from .reports import mock_reader, report_reader, reports_for
from .repository import engine
from .router import DB, Owner, router


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        extra = [
            dict(row.metadata_json, text=row.content)
            for row in session.scalars(select(Resource))
        ]
    try:
        rag.initialize(extra)
    except Exception as exc:
        logging.warning(
            "Index unavailable (%s). Using the authored notes.", type(exc).__name__
        )
    yield


app = FastAPI(title="ConceptTrace Learn", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        os.getenv("FRONTEND_URL", "http://localhost:3000"),
        "http://127.0.0.1:3000",
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(router)
app.dependency_overrides[report_reader] = lambda: mock_reader


@app.exception_handler(IntegrityError)
@app.exception_handler(StaleDataError)
async def conflict(request, exc):
    return JSONResponse(
        status_code=409,
        content={"detail": "Progress changed in another tab. Reload to continue."},
    )


@app.get("/health")
def health():
    return {
        "ok": True,
        "provider": llm.provider(),
        "index": "qdrant" if rag._index else "notes",
    }


@app.post("/api/v1/learning/demo/session")
def guest(session: DB):
    token = secrets.token_urlsafe(32)
    session.add(Guest(token_hash=sha256(token.encode()).hexdigest()))
    session.commit()
    return {"token": token}


@app.get("/api/v1/learning/demo/reports")
def reports(owner: Owner):
    return {
        "reports": list(reports_for(owner)),
        "provider": llm.provider(),
        "voice": bool(os.getenv("ASSEMBLYAI_API_KEY")),
    }
