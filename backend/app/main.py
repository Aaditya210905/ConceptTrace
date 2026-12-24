from contextlib import asynccontextmanager

from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .core import config, auth
from .core.database import engine
from .diagnosis.curriculum.seed import seed
from .diagnosis.router import router


@asynccontextmanager
async def lifespan(app):
    if config.LOCAL:
        command.upgrade(Config(str(config.ROOT / "backend/alembic.ini")), "head")
        seed()
    yield
    engine.dispose()


app = FastAPI(title="ConceptTrace", version="1.0", lifespan=lifespan)
origins = [config.FRONTEND]
if config.LOCAL:
    origins.append("http://127.0.0.1:3000")
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"],
                   allow_headers=["Authorization", "Content-Type"])
app.include_router(router)
if config.LOCAL:
    app.post("/api/v1/auth/guest")(auth.issue_guest)


@app.get("/health")
def health():
    return {"status": "ok"}
