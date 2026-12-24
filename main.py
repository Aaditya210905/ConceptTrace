import json
import os
import secrets
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from coach import classify
from backend.app.core.provider import provider_name
from curriculum import PREREQUISITES, TOPICS, diagnose, grade

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
DB = Path(os.getenv("DB_PATH", "./data/practice.sqlite3"))
STAGES = ["diagnostic", "teach", "transfer", "retry", "report", "probe_unit", "probe_count"]

def db():
    return sqlite3.connect(DB, timeout=5)

@asynccontextmanager
async def lifespan(app):
    DB.parent.mkdir(parents=True, exist_ok=True)
    with closing(db()) as conn, conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS sessions(
            token TEXT PRIMARY KEY, topic TEXT NOT NULL,
            version INTEGER NOT NULL, results TEXT NOT NULL,
            created INTEGER DEFAULT (unixepoch()))""")
    yield

app = FastAPI(lifespan=lifespan)

@app.get("/health")
def health():
    with closing(db()) as conn:
        conn.execute("SELECT version FROM sessions LIMIT 1")
    return {"ok": True}

@app.get("/api/topics")
def topics():
    return {key: t["title"] for key, t in TOPICS.items()}

def read(token):
    with closing(db()) as conn:
        row = conn.execute("SELECT topic,version,results FROM sessions WHERE token=? AND created>unixepoch()-86400",
                           (token,)).fetchone()
    if not row:
        raise HTTPException(404, "Session missing or expired. Start a new lesson.")
    return row[0], row[1], json.loads(row[2])

def view(key, version, results):
    topic = TOPICS[key]
    stage = STAGES[version]
    out = dict(title=topic["title"], stage=stage, version=version,
               path=topic["path"], results=results)
    if version in (5, 6):
        child = PREREQUISITES[key][version-5]
        out["pair"] = TOPICS[child]["pairs"][0]
        return out
    if version in (0, 2, 3):
        out["pair"] = topic["pairs"][max(0, version-1)]
    if version == 0:
        options = [topic["rule"], topic["trap"], "I'm unsure"]
        secrets.SystemRandom().shuffle(options)
        out["options"] = options
    if version >= 1:
        out["rule"] = topic["rule"]
        out["example"] = topic["pairs"][0]
    if version >= 3:
        out["hint"] = topic["hint"]
    if version == 1:
        out["ai_provider"] = provider_name()
        out["ai"] = bool(out["ai_provider"])
    return out

@app.post("/api/start/{key}", status_code=201)
def start(key: str):
    if key not in TOPICS:
        raise HTTPException(404, "Unknown lesson")
    token = secrets.token_urlsafe(32)
    with closing(db()) as conn, conn:
        conn.execute("DELETE FROM sessions WHERE created<=unixepoch()-86400")
        conn.execute("INSERT INTO sessions(token,topic,version,results) VALUES(?,?,0,'{}')", (token,key))
    return {"token": token, **view(key, 0, {})}

@app.get("/api/session")
def session(x_session: str = Header(max_length=64)):
    return view(*read(x_session))

class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: int = Field(ge=0, le=6, strict=True)
    choice: Literal["A","B"] | None = None
    reason: str = Field(default="", max_length=160)
    explanation: str = Field(default="", max_length=600)
    consent: bool = Field(default=False, strict=True)

@app.post("/api/submit")
def submit(body: Submission, x_session: str = Header(max_length=64)):
    key, v, results = read(x_session)
    if v != body.version or v == 4:
        raise HTTPException(409, "This step has already changed. Refresh the page.")
    topic = TOPICS[key]
    if v in (5, 6):
        if not body.choice:
            raise HTTPException(422, "Choose A or B.")
        child = PREREQUISITES[key][v-5]
        results[STAGES[v]] = grade(TOPICS[child]["pairs"][0], body.choice)
        if v == 6:
            gaps = [k for k in PREREQUISITES[key] if not results["probe_" + k]]
            results["focus"] = " ".join(TOPICS[k]["rule"] for k in gaps) or (
                "Both prerequisite checks passed. Focus on finding a common denominator."
            )
        nxt = 6 if v == 5 else 1
    elif v == 1:
        if len(body.explanation) < 12:
            raise HTTPException(422, "Explain your reasoning in at least 12 characters.")
        results["review"] = classify(topic, body.explanation, body.consent)
        nxt = 2
    else:
        if not body.choice:
            raise HTTPException(422, "Choose A or B.")
        ok = grade(topic["pairs"][max(0, v-1)], body.choice)
        results[STAGES[v]] = ok
        if v == 0:
            reasons = {topic["rule"]: "rule", topic["trap"]: "trap", "I'm unsure": "unsure"}
            if body.reason not in reasons:
                raise HTTPException(422, "Choose a reason.")
            results["reason"] = reasons[body.reason]
            results["feedback"] = diagnose(ok, results["reason"], topic)
            nxt = 5 if key in PREREQUISITES and (not ok or results["reason"] != "rule") else 1
        else:
            nxt = 3 if v == 2 and not ok else 4
    with closing(db()) as conn, conn:
        changed = conn.execute("UPDATE sessions SET version=?,results=? WHERE token=? AND version=?",
                               (nxt, json.dumps(results), x_session, v)).rowcount
        if not changed:
            raise HTTPException(409, "Already submitted. Refresh the page.")
    return view(key, nxt, results)

app.mount("/", StaticFiles(directory=ROOT / "static", html=True), name="web")
