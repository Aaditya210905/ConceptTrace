from unittest.mock import patch
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.learning import llm
from backend.app.learning.ingest import chunks
from backend.app.learning.integration import install_learning
from backend.app.learning.migrations import learn_v1
from backend.app.learning.reports import templates


def test_host_integration_and_migration():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    with engine.begin() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        with Operations.context(MigrationContext.configure(conn)):
            learn_v1.upgrade()
    assert len(inspect(engine).get_table_names()) == 8

    def session():
        with Session(engine) as db:
            yield db

    owner = uuid4()
    expected = templates()[0]

    def reader(user, diagnosis):
        assert user == owner
        if diagnosis != expected.diagnosis_id:
            raise HTTPException(404)
        return expected.model_dump(mode="json")

    host = FastAPI()
    install_learning(
        host, user_dependency=lambda: owner, session_dependency=session, read_report=reader
    )
    with TestClient(host) as api:
        base = "/api/v1/learning/"
        assert api.post(base + "demo/session").status_code == 404
        assert (
            api.post(base + "start", json={"diagnosis_id": str(uuid4())}).status_code == 404
        )
        response = api.post(base + "start", json={"diagnosis_id": str(expected.diagnosis_id)})
        assert response.status_code == 200
        assert response.json()["report"]["session_id"] == str(expected.session_id)

    with engine.begin() as conn:
        with Operations.context(MigrationContext.configure(conn)):
            learn_v1.downgrade()
    assert inspect(engine).get_table_names() == []
    engine.dispose()


@pytest.mark.parametrize("provider", ["gemini", "groq", "ollama"])
def test_model_validation_and_fallback(monkeypatch, provider):
    monkeypatch.setenv("LEARNING_LLM", provider)
    monkeypatch.setenv(provider.upper() + "_API_KEY", "test")
    with patch.object(llm, "ChatOpenAI") as model:
        message = model.return_value.bind.return_value.invoke.return_value
        message.content = '{"reply":"One part out of six."}'
        assert llm.generate("Answer.", {}, llm.TutorResponse).reply == "One part out of six."
        message.content = "No structured answer"
        assert llm.generate("Answer.", {}, llm.TutorResponse) is None
        assert model.call_args.kwargs["max_retries"] == 0


def test_pdf(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    path = tmp_path / "short.pdf"
    with pymupdf.open() as doc:
        for i in (1, 2):
            page = doc.new_page()
            page.insert_text((80, 80), f"Header\nLesson {i} with 1/2 = 2/4\nPage {i}")
        doc.save(path)
    rows = list(chunks(path, "equivalent_fractions", "Test notes"))
    assert [row.content for row in rows] == [
        "Lesson 1 with 1/2 = 2/4",
        "Lesson 2 with 1/2 = 2/4",
    ]
    assert rows[1].metadata_json["page"] == 2
