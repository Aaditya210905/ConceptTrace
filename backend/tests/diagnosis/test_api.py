import json
import os
import tempfile
import shutil
import atexit
from unittest.mock import patch
from uuid import uuid4
from pathlib import Path

import jsonschema
import pytest
import networkx as nx
from fastapi.testclient import TestClient

temp = Path(tempfile.mkdtemp(prefix="concepttrace-test-"))
atexit.register(shutil.rmtree, temp, ignore_errors=True)
with patch.dict(os.environ, DATABASE_URL=f"sqlite:///{temp.as_posix()}/test.sqlite3",
                SUPABASE_URL="", GEMINI_API_KEY="", APP_ENV="test", RENDER=""):
    from app.main import app
from app.core import config
from app.contracts.diagnosis_report import DiagnosisReport
from app.diagnosis.curriculum.bank import BANK, GRAPH, TOPICS, RULES
from app.diagnosis.validators.math import rational, polynomial

P = "/api/v1/diagnosis"


@pytest.fixture()
def client():
    with TestClient(app) as c:
        c.headers["Authorization"] = "Bearer " + c.post("/api/v1/auth/guest").json()["access_token"]
        yield c


def begin(c, topic):
    payload = dict(subject_id="mathematics", topic_id=topic, level="Beginner", difficulty="easy",
                   confidence=3, objective="Check my basics")
    sid = c.post(P+"/sessions", json=payload).json()
    start = c.post(P+"/assessment/start", json=sid).json()
    assert start == c.post(P+"/assessment/start", json=sid).json()
    return start["assessment_id"]


def run(c, topic, pattern):
    aid = begin(c, topic)
    path = P+f"/assessment/{aid}"
    body = {"assessment_id":aid}
    assert c.post(P+"/reports/generate",json=body).status_code == 409
    questions = []
    for i in range(8):
        q = c.get(path+"/next").json()
        assert q == c.get(path+"/next").json() and "expected" not in q
        key = q["question_id"]
        questions.append(key)
        item = BANK[key]
        correct, label = pattern(i, item)
        answer = item["expected"] if correct else next((o for o in item["options"] if o!=item["expected"]), "99")
        reason = next((r for r,v in item["reasons"].items() if v==label), "I guessed")
        data = dict(question_id=key, submission_id=str(uuid4()), revision=i, confidence=4, reasoning=reason,
                    answer=answer if label!="skip" else None, skipped=label=="skip")
        saved = c.post(path+"/answer",json=data)
        assert saved.status_code == 200, saved.text
        assert c.post(path+"/answer",json=data).json()==saved.json()
        assert c.post(path+"/answer",json={**data,"submission_id":str(uuid4())}).status_code==409
        if saved.json()["state"]=="ready_for_report":
            break
    assert len(set(questions))==len(questions)
    report = c.post(P+"/reports/generate", json=body).json()
    assert report == c.post(P+"/reports/generate", json=body).json()
    assert report == c.get(P+"/reports/"+report["diagnosis_id"]).json()
    assert c.get(path+"/status").json()["diagnosis_id"]==report["diagnosis_id"]
    schema = json.loads((config.ROOT/"contracts/diagnosis-report.schema.json").read_text())
    assert schema == DiagnosisReport.model_json_schema()
    jsonschema.validate(report,schema)
    return report,questions


def test_demo(client):
    report, questions = run(client,TOPICS[0],lambda i,q:(i>=3, "trap" if i<3 else "sound"))
    assert report["initial_score"]==40 and report["root_causes"]==["unit_fractions"]
    assert report["strong_concepts"][0]["concept_id"]=="numerator_comparison"
    assert len(report["misconceptions"][0]["supporting_attempt_ids"])==2
    url = P+"/graph/"+report["session_id"]
    assert client.get(url).json()["edges"]==report["knowledge_graph"]["edges"]
    client.headers["Authorization"]="Bearer "+client.post("/api/v1/auth/guest").json()["access_token"]
    assert client.get(url).status_code==404
    assert client.get(P+"/reports/"+report["diagnosis_id"]).status_code==404
    del client.headers["Authorization"]
    assert client.get(url).status_code==401


@pytest.mark.parametrize("topic",TOPICS)
def test_sound(client,topic):
    report,qs = run(client,topic,lambda i,q:(True,"sound"))
    assert len(qs)==5 and report["initial_score"]==100 and not report["weak_concepts"]


def test_uncertain(client):
    report,qs = run(client,TOPICS[0],lambda i,q:(False,"skip"))
    assert len(qs)==8 and not report["total_questions"] and not report["root_causes"]


def test_contradiction(client):
    report,qs = run(client,TOPICS[0],lambda i,q:(True,"trap" if i==0 else "sound"))
    assert qs[1].startswith(TOPICS[0]) and report["initial_score"]==100


def test_grading():
    assert nx.is_directed_acyclic_graph(GRAPH)
    assert rational("0.5")==rational("2/4")==rational("1/2")
    assert polynomial("2*(x+1)")==polynomial("2*x+2")
    for bad in ["1/0","x**100","exec()","x.y","x/x"]:
        with pytest.raises(ValueError):
            polynomial(bad)


def test_sample():
    sample = (config.ROOT/"contracts/sample-diagnosis.json").read_text()
    report = DiagnosisReport.model_validate_json(sample)
    assert report.root_causes == ["unit_fractions"]


def test_failed_provider_and_invalid_math(client, monkeypatch):
    from app.core import llm
    from langchain_google_genai import ChatGoogleGenerativeAI
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setenv("GEMINI_MODEL", "test")
    aid = begin(client, TOPICS[1])
    path = P+f"/assessment/{aid}"
    q = client.get(path+"/next").json()
    data = dict(submission_id=str(uuid4()), revision=0, question_id=q["question_id"],
                reasoning="I checked by substitution.", consent=True, confidence=4)
    with patch.object(ChatGoogleGenerativeAI, "with_structured_output", side_effect=TimeoutError) as call:
        assert client.post(path+"/answer", json=dict(**data, answer="1/0")).status_code == 422
        call.assert_not_called()
        assert client.post(path+"/answer", json=dict(**data, answer="4")).status_code == 200
        call.assert_called_once()
    assert client.post(path+"/answer", json=dict(**data, answer="9")).status_code == 409
    assert client.get(path+"/status").json()["revision"]==1


def test_multiple_gaps(client):
    report,_ = run(client,TOPICS[0],lambda i,q:(False,"trap"))
    assert report["root_causes"] == ["unit_fractions","numerator_comparison"]
