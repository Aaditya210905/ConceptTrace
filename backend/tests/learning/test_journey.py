from unittest.mock import patch
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.learning import llm, rag
from backend.app.learning.demo import app
from backend.app.learning.models import Assessment, Base
from backend.app.learning.repository import db

ROOT = "/api/v1/learning/"


@pytest.fixture()
def client(monkeypatch):
    for var in ("QDRANT_URL", "ASSEMBLYAI_API_KEY", "LEARNING_EMBEDDINGS"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LEARNING_LLM", "off")
    monkeypatch.setenv("LEARNING_EMBEDDINGS", "lexical")
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)

    def local_db():
        with Session(engine, expire_on_commit=False) as s:
            yield s

    app.dependency_overrides[db] = local_db
    api = TestClient(app, base_url="http://testserver" + ROOT)
    api.engine = engine
    assert api.get("demo/reports").status_code == 401
    token = api.post("demo/session").json()["token"]
    api.headers["Authorization"] = "Bearer " + token
    api.reports = api.get("demo/reports").json()["reports"]
    yield api
    api.close()
    del app.dependency_overrides[db]
    engine.dispose()


def start(api, i=0):
    diagnosis_id = api.reports[i]["diagnosis_id"]
    result = api.post("start", json={"diagnosis_id": diagnosis_id})
    assert result.status_code == 200, result.text
    return result.json()


def prepare(api, plan):
    pid = plan["id"]
    data = {"plan_id": pid}
    assert api.post("assessment/start", json=data).status_code == 409
    assert api.post("teachback/start", json=data).status_code == 409
    for lesson in plan["lessons"]:
        assert api.get("lesson/" + lesson["id"]).status_code == 200
        assert api.post("lesson/" + lesson["id"] + "/complete").status_code == 200
    assert api.post("teachback/start", json=data).json()["challenge"] is None
    explain = dict(
        data,
        stage="explain",
        text="The same whole split into more pieces makes each smaller.",
    )
    result = api.post("teachback/evaluate", json=explain).json()
    assert result["teach"]["challenge"]
    assert api.post("teachback/evaluate", json=explain).status_code == 409
    result = api.post(
        "teachback/evaluate",
        json=dict(
            data, stage="challenge", text="No, one tenth is larger than one hundredth."
        ),
    ).json()
    review = result["teach"]["evaluation"]
    assert review["score"] is None and review["provider"] == "checklist"
    assert len(review["criteria"]) == 4 and review["reference"]
    return api.post("assessment/start", json=data).json()


@pytest.mark.parametrize(("index", "expected"), [(0, 4), (1, 1), (2, 1), (3, 2), (4, 2)])
def test_all_paths(client, index, expected):
    plan = start(client, index)
    assert len(plan["lessons"]) == expected
    assert start(client, index)["id"] == plan["id"]
    state = prepare(client, plan)
    initial = state["report"]["initial_score"]
    pid = plan["id"]
    count = 0
    prompts = set()
    while q := state["question"]:
        assert "key" not in q
        if not q["retry"]:
            assert q["prompt"] not in prompts
            prompts.add(q["prompt"])
        with Session(client.engine) as session:
            key = session.get(Assessment, UUID(q["id"])).problem["key"]
        choice = (key + 1) % len(q["options"]) if not count else key
        body = {"question_id": q["id"], "plan_id": pid, "choice": choice}
        result = client.post("assessment/answer", json=body)
        assert result.status_code == 200, result.text
        assert client.post("assessment/answer", json=body).status_code == 409
        state = result.json()
        count += 1
        assert count <= 6
    assert count == 6 and len(prompts) == 5
    final = client.get("report/" + pid).json()
    assert final["result"]["final"] == 80
    assert final["result"]["assisted"] == 100
    assert final["result"]["improvement"] == (None if index == 4 else 80 - initial)
    assert final["remaining"]
    assert client.post("assessment/start", json={"plan_id": pid}).json()["question"] is None


def test_isolation_locks_and_validation(client):
    p = start(client)
    first, second = p["lessons"][:2]
    assert client.get("lesson/" + second["id"]).status_code == 409
    assert client.post("lesson/" + second["id"] + "/complete").status_code == 409
    assert (
        client.post(
            "start", json={"diagnosis_id": p["report"]["diagnosis_id"], "initial_score": 100}
        ).status_code
        == 422
    )
    assert client.post("voice/token").status_code == 503
    client.headers["Authorization"] = "Bearer " + client.post("demo/session").json()["token"]
    for route in ("roadmap", "report", "progress"):
        assert client.get(route + "/" + p["id"]).status_code == 404
    assert client.get("lesson/" + first["id"]).status_code == 404
    assert (
        client.post("start", json={"diagnosis_id": p["report"]["diagnosis_id"]}).status_code
        == 404
    )


def test_tutor(client):
    plan = start(client, 1)
    lesson = plan["lessons"][0]
    body = {"lesson_id": lesson["id"], "message": "What is one sixth?", "mode": "example"}
    with patch.object(llm, "generate") as generate:
        reply = client.post("tutor/chat", json=body).json()
        generate.assert_not_called()
        assert "1/6" in reply["reply"] and reply["sources"]
        generate.return_value = llm.TutorResponse(reply="A sixth is one of six equal pieces.")
        assert (
            client.post("tutor/chat", json=dict(body, use_ai=True)).json()["reply"]
            == generate.return_value.reply
        )
    assert len(client.get("lesson/" + lesson["id"]).json()["messages"]) == 2
    assert all(
        d["concept_id"] == "unit_fractions"
        for d in rag.retrieve("unit_fractions", "slope", "hint")
    )
    assert client.get("simulation/unit_fractions").json()["values"] == [1, 6, 1, 8]
