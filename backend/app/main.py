from contextlib import asynccontextmanager

from alembic import command
from alembic.config import Config
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError
from fastapi.middleware.cors import CORSMiddleware

from .core import config, auth
from .core.database import engine
from .diagnosis.router import router
from .handoff import read_report
from .learning.integration import index_resources, install_learning


@asynccontextmanager
async def lifespan(app):
    if config.LOCAL:
        command.upgrade(Config(str(config.ROOT / "backend/alembic.ini")), "head")
    with Session(engine) as session:
        index_resources(session)
    yield
    engine.dispose()


app = FastAPI(title="ConceptTrace", version="1.0", lifespan=lifespan)
origins = [config.FRONTEND]
if config.FRONTEND in {"http://localhost:3000", "http://127.0.0.1:3000"}:
    origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"],
                   allow_headers=["Authorization", "Content-Type"])


def learning_session():
    with Session(engine, expire_on_commit=False) as session:
        try:
            yield session
        except IntegrityError as exc:
            # A concurrent start or completion can hit a unique plan/step constraint.
            if getattr(exc.orig, "sqlstate", "") == "23505" or "UNIQUE constraint failed" in str(exc.orig):
                raise HTTPException(409, "Progress changed in another tab. Reload to continue.") from None
            raise


@app.exception_handler(StaleDataError)
async def stale_plan(request, exc):
    return JSONResponse({"detail": "Progress changed in another tab. Reload to continue."}, status_code=409)


app.include_router(router)
install_learning(app, user_dependency=auth.actor, session_dependency=learning_session,
                 read_report=read_report)
if config.LOCAL:
    app.post("/api/v1/auth/guest")(auth.issue_guest)


@app.get("/api/v1/auth/config")
def browser_auth():
    if config.LOCAL:
        return {}
    # Fail closed if a server key was accidentally supplied instead.
    if not config.PUBLISHABLE_KEY.startswith("sb_publishable_"):
        raise HTTPException(503, "Set SUPABASE_PUBLISHABLE_KEY to a publishable key.")
    return {"url": config.SUPABASE_URL, "publishable_key": config.PUBLISHABLE_KEY}


@app.get("/health")
def health():
    return {"status": "ok"}
