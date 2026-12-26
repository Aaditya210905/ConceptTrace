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
                SUPABASE_URL="", LLM_API_KEY="", APP_ENV="test", RENDER=""):
    from app.main import app
from app.core import config
from app.contracts.diagnosis_report import DiagnosisReport
from legacy_bank import AUTHORED, BANK, GRAPH, TOPICS
from app.diagnosis.validators.math import rational, polynomial

P = "/api/v1/diagnosis"


@pytest.fixture(autouse=True)
def default_budget(monkeypatch):
    monkeypatch.setattr(config, "MAX_QUESTIONS", 12)


@pytest.fixture()
def client():
    with TestClient(app) as c:
        c.headers["Authorization"] = "Bearer " + c.post("/api/v1/auth/guest").json()["access_token"]
        yield c


def begin(c, topic):
    payload = dict(subject_id="mathematics", topic_id=topic, level="Beginner", difficulty="easy",
                   confidence=3, objective="Check my basics")
    # Reproduce an already-saved pre-AI session. New API requests cannot select this bank.
    from datetime import UTC, datetime
    from hashlib import sha256
    from sqlalchemy import select
    from app.core.database import engine
    from app.diagnosis import models as m
    from app.diagnosis.curriculum.generated import save

    session_id = uuid4()
    with engine.begin() as db:
        if not db.scalar(select(m.catalog.c.id).where(m.catalog.c.id == topic)):
            save(db, AUTHORED)
        token = c.headers["Authorization"].split()[1]
        owner = db.scalar(select(m.profiles.c.id).where(
            m.profiles.c.guest_hash == sha256(token.encode()).hexdigest()))
        db.execute(m.sessions.insert().values(id=session_id, created_at=datetime.now(UTC),
                   owner_id=owner, topic_id=topic, payload=payload))
    sid = {"session_id": str(session_id)}
    start = c.post(P+"/assessment/start", json=sid).json()
    assert start == c.post(P+"/assessment/start", json=sid).json()
    return start["assessment_id"]


def run(c, topic, pattern):
    aid = begin(c, topic)
    path = P+f"/assessment/{aid}"
    body = {"assessment_id":aid}
    assert c.post(P+"/reports/generate",json=body).status_code == 409
    questions = []
    for i in range(12):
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
    assert report["initial_score"]==66.67 and report["root_causes"]==["unit_fractions"]
    assert {c["concept_id"] for c in report["strong_concepts"]} == {"equal_parts","numerator_comparison"}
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
    assert len(qs)==9 and report["initial_score"]==100 and not report["weak_concepts"]
    assert len(report["strong_concepts"]) == 4


def test_uncertain(client):
    report,qs = run(client,TOPICS[0],lambda i,q:(False,"skip"))
    assert len(qs)==12 and not report["total_questions"] and not report["root_causes"]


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
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    aid = begin(client, TOPICS[1])
    path = P+f"/assessment/{aid}"
    q = client.get(path+"/next").json()
    data = dict(submission_id=str(uuid4()), revision=0, question_id=q["question_id"],
                reasoning="I checked by substitution.", consent=True, confidence=4)
    assert q["ai_provider"] == "OpenAI"
    with patch("app.core.provider.OpenAI", side_effect=TimeoutError) as call:
        assert client.post(path+"/answer", json=dict(**data, answer="1/0")).status_code == 422
        call.assert_not_called()
        assert client.post(path+"/answer", json=dict(**data, answer="4")).status_code == 200
        call.assert_called_once()
    assert client.post(path+"/answer", json=dict(**data, answer="9")).status_code == 409
    assert client.get(path+"/status").json()["revision"]==1


def test_multiple_gaps(client):
    report,_ = run(client,TOPICS[0],lambda i,q:(True,"sound") if q["concept"]=="equal_parts" else (False,"trap"))
    assert report["root_causes"] == ["unit_fractions","numerator_comparison"]


def custom_request():
    return dict(subject_id="custom", topic="Python recursion", level="Beginner",
                difficulty="easy", confidence=3, objective="Trace simple calls", consent=True)


def generated_plan():
    from app.diagnosis.curriculum.generated import Generation

    def course(name, questions):
        return dict(name=name, description="Explain "+name, principle="Check "+name,
                    misconception="Ignore "+name, practice="Draw "+name,
                    questions=[dict(prompt=prompt, answer="Yes", distractors=["No", "Depends"])
                               for prompt in questions])

    return Generation.model_validate(dict(assessment=dict(
        subject="Computer Science",
        target=course("Python recursion", ["Can a function call itself?", "Can recursion replace a loop?",
                                         "Can a call return a string?"]),
        prerequisites=[course("Base cases", ["Can a base case stop recursion?", "Can zero be a base case?"]),
                       course("Function calls", ["Can calls take arguments?", "Can a function return a value?"])]
    )))


def test_custom_diagnosis(client, monkeypatch):
    from app.core.database import engine
    from app.diagnosis import models as m
    from sqlalchemy import select
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setenv("LLM_MODEL", "test")
    assert client.get(P+"/subjects").json()[-1]["ai_provider"] == "OpenAI"
    with patch("app.core.provider.review", return_value=generated_plan()) as generate:
        response = client.post(P+"/sessions", json=custom_request())
        assert response.status_code == 201
        generate.assert_called_once()
        assert generate.call_args.args[1] == dict(topic="Python recursion", level="Beginner",
                                                   difficulty="easy", goal="Trace simple calls")
    # Further requests must be independent of both provider availability and process state.
    monkeypatch.setenv("LLM_API_KEY", "")
    engine.dispose()
    sid = response.json()
    started = client.post(P+"/assessment/start", json=sid).json()
    assert started["topic_name"] == "Python recursion"
    path = P+"/assessment/"+started["assessment_id"]
    seen = set()
    for i in range(7):
        q = client.get(path+"/next").json()
        assert q == client.get(path+"/next").json()
        assert "expected" not in q and "concept" not in q and len(q["options"]) == 3
        assert q["question_id"] not in seen
        seen.add(q["question_id"])
        reasons = [r for r in q["reasons"] if r.startswith("Ignore" if i<3 else "Check")]
        data = dict(submission_id=str(uuid4()), revision=i, question_id=q["question_id"],
                    answer="No" if i<3 else "Yes", reasoning=reasons[0], confidence=4)
        res = client.post(path+"/answer", json=data)
        assert res.status_code==200, res.text
    report = client.post(P+"/reports/generate",json={"assessment_id":started["assessment_id"]}).json()
    assert report["subject"]=="Computer Science" and report["topic_name"]=="Python recursion"
    assert report["initial_score"]==57.14 and len(report["root_causes"])==1
    assert report["weak_concepts"][0]["concept_name"]=="Base cases"
    assert report["strong_concepts"][0]["concept_name"]=="Function calls"
    assert report["misconceptions"][0]["misconception"]=="Ignore Base cases"
    assert report["recommended_focus"]==report["root_causes"]
    assert client.get(P+"/reports/"+report["diagnosis_id"]).json()==report
    graph = client.get(P+"/graph/"+sid["session_id"]).json()
    assert graph["details"][report["root_causes"][0]]["name"]=="Base cases"
    with engine.connect() as db:
        assert db.scalar(select(m.catalog.c.name).where(m.catalog.c.id==report["topic_id"]))=="Python recursion"
    assert set(BANK).isdisjoint(seen)
    assert client.get(P+"/topics").json() == []
    client.headers["Authorization"]="Bearer "+client.post("/api/v1/auth/guest").json()["access_token"]
    assert client.get(path+"/next").status_code==404
    assert client.get(P+"/reports/"+report["diagnosis_id"]).status_code==404
    assert client.post(P+"/assessment/start",json=sid).status_code==404


def test_custom_requires_consent_and_provider(client, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "")
    with patch("app.core.provider.review") as review:
        for override in ({"topic":"  "}, {"consent":False}, {"topic_id":"fraction_comparison"}):
            assert client.post(P+"/sessions",json={**custom_request(),**override}).status_code==422
        assert client.post(P+"/sessions",json=custom_request()).status_code==503
        review.assert_not_called()
        monkeypatch.setenv("LLM_PROVIDER", "openai")
        monkeypatch.setenv("LLM_API_KEY", "test")
        monkeypatch.setenv("LLM_MODEL", "test")
        review.return_value=None
        assert client.post(P+"/sessions",json=custom_request()).status_code==503
        review.return_value=generated_plan().model_copy(update={"assessment":None})
        assert client.post(P+"/sessions",json=custom_request()).status_code==422
    assert begin(client,TOPICS[0])


def test_generated_bank_validation():
    from app.diagnosis.curriculum.generated import Generation
    from pydantic import ValidationError
    for error in ["duplicate_option", "duplicate_prompt", "missing_skill", "invalid_reason"]:
        plan = generated_plan().model_dump()
        quiz = plan["assessment"]
        questions = quiz["target"]["questions"]
        if error == "duplicate_option":
            questions[0]["distractors"][0] = " YES "
        elif error == "duplicate_prompt":
            questions[1]["prompt"] = questions[0]["prompt"]
        elif error == "missing_skill":
            quiz["prerequisites"].clear()
        else:
            quiz["target"]["principle"] = quiz["target"]["misconception"]
        with pytest.raises(ValidationError):
            Generation.model_validate(plan)


@pytest.mark.parametrize("vendor", ["openai", "openrouter", "custom"])
def test_generation_sdk_flow(client, monkeypatch, vendor):
    import httpx
    monkeypatch.setattr(config, "MAX_OUTPUT_TOKENS", 3500)
    monkeypatch.setenv("LLM_PROVIDER", vendor)
    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setenv("LLM_MODEL", "nvidia/nemotron-3.5-lightning:free" if vendor=="openrouter" else "model")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.invalid/v1")

    async def send(request, **kwargs):
        payload = json.loads(request.content)
        assert "Python recursion" in payload["messages"][1]["content"]
        assert payload["max_completion_tokens" if vendor=="openai" else "max_tokens"] == 3500
        if vendor!="custom":
            assert payload["response_format"]["type"]=="json_schema"
        return httpx.Response(200, request=request, json={
            "id":"chatcmpl-test", "created":1, "model":"model", "object":"chat.completion",
            "choices":[{"index":0,"finish_reason":"stop","message":{
                "role":"assistant","content":generated_plan().model_dump_json()
            }}]})

    with patch.object(httpx.AsyncClient, "send", side_effect=send) as call:
        response = client.post(P+"/sessions",json=custom_request())
        assert response.status_code == 201
        call.assert_called_once()


@pytest.fixture()
def routed_model(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openrouter")
    monkeypatch.setenv("LLM_API_KEY", "private-test-key")
    monkeypatch.setenv("LLM_MODEL", "nvidia/nemotron-3.5-lightning:free")


@pytest.mark.parametrize("first", ["invalid", "length", "unsupported", "busy"])
def test_generation_recovers_once(client, routed_model, first):
    import httpx
    formats = []

    async def send(request, **kwargs):
        payload = json.loads(request.content)
        formats.append(payload["response_format"]["type"])
        initial = len(formats) == 1
        if initial and first in {"unsupported", "busy"}:
            return httpx.Response(400 if first == "unsupported" else 503, request=request,
                                  json={"error": {"message": "provider error"}})
        content = "{}" if initial else generated_plan().model_dump_json()
        finish = "length" if initial and first == "length" else "stop"
        return httpx.Response(200, request=request, json={
            "id": "test", "created": 1, "model": "test", "object": "chat.completion",
            "choices": [{"index": 0, "finish_reason": finish,
                         "message": {"role": "assistant", "content": content}}]})

    with patch.object(httpx.AsyncClient, "send", side_effect=send):
        response = client.post(P+"/sessions", json=custom_request())
    assert response.status_code == 201
    assert formats == ["json_schema", "json_object" if first == "unsupported" else "json_schema"]


@pytest.mark.parametrize("failure,status,reason,attempts", [
    (401, 503, "credentials", 1), (429, 429, "rate_limit", 1),
    ("embedded", 429, "rate_limit", 1), ("malformed", 502, "invalid_output", 2),
    ("timeout", 504, "timeout", 2), ("read_timeout", 504, "timeout", 2),
    ("blocked", 422, "refused", 1),
])
def test_generation_errors(client, routed_model, failure, status, reason, attempts, caplog):
    import httpx
    from sqlalchemy import func, select
    from app.core.database import engine
    from app.diagnosis import models as m

    def counts():
        with engine.connect() as db:
            return [db.scalar(select(func.count()).select_from(t)) for t in (m.sessions, m.questions)]

    async def send(request, **kwargs):
        if failure == "read_timeout":
            raise httpx.ReadTimeout("private-data", request=request)
        if failure == "timeout":
            raise TimeoutError("private-data")
        if isinstance(failure, int) or failure == "embedded":
            return httpx.Response(200 if failure == "embedded" else failure, request=request,
                                  json={"error": {"message": "private-data", "code": 429}})
        finish = "content_filter" if failure == "blocked" else "stop"
        return httpx.Response(200, request=request, json={
            "id": "test", "created": 1, "model": "test", "object": "chat.completion",
            "choices": [{"index": 0, "finish_reason": finish,
                         "message": {"role": "assistant", "content": "private-data"}}]})

    before = counts()
    with patch.object(httpx.AsyncClient, "send", side_effect=send) as call:
        response = client.post(P+"/sessions", json=custom_request())
    assert response.status_code == status
    assert call.call_count == attempts
    assert f"reason={reason}" in caplog.text
    for secret in ("private-data", "private-test-key", custom_request()["topic"]):
        assert secret not in response.text + caplog.text
    assert counts() == before


@pytest.mark.parametrize("correct,reason,score", [
    (True, "I’m unsure", 70), (True, "Unreviewed text", 70), (False, "I’m unsure", 0)
])
def test_custom_answer_only_evidence(client, routed_model, correct, reason, score):
    with patch("app.core.provider.review", return_value=generated_plan()) as generate:
        sid = client.post(P+"/sessions", json=custom_request()).json()
        start = client.post(P+"/assessment/start", json=sid).json()
        assert start["budget"] == 12
        path = P+"/assessment/"+start["assessment_id"]
        for i in range(7):
            q = client.get(path+"/next").json()
            data = dict(submission_id=str(uuid4()), revision=i, question_id=q["question_id"],
                        answer="Yes" if correct else "No", reasoning=reason, confidence=1)
            res = client.post(path+"/answer", json=data)
            assert res.json()["state"] == ("in_progress" if i < 6 else "ready_for_report")
        generate.assert_called_once()
    graph = client.get(P+"/graph/"+sid["session_id"]).json()
    assert sorted(v["scored"] for v in graph["details"].values()) == [2, 2, 3]
    assert all(v["answer_only"] == v["scored"] for v in graph["details"].values())
    assert all(node["mastery_score"] == score for node in graph["nodes"])
    assert graph["misconceptions"] == []


@pytest.mark.parametrize("outcome", ["valid", "duplicate", "offline", "changed_provider"])
def test_custom_skip_replacement(client, routed_model, monkeypatch, outcome):
    from app.core.provider import GenerationError
    from app.diagnosis.curriculum.generated import FollowUps

    with patch("app.core.provider.review", return_value=generated_plan()):
        sid = client.post(P+"/sessions", json=custom_request()).json()
    start = client.post(P+"/assessment/start", json=sid).json()
    path = P+"/assessment/"+start["assessment_id"]
    if outcome == "changed_provider":
        monkeypatch.setenv("LLM_PROVIDER", "groq")
    prompt = "Can zero be a base case?" if outcome == "duplicate" else "Can an empty list be a base case?"
    follow = FollowUps.model_validate({"questions": [dict(skill="Base cases", prompt=prompt,
                                                        answer="Yes", distractors=["No", "Unknown"])]})
    seen = set()
    with patch("app.core.provider.review", return_value=follow) as generate:
        if outcome == "offline":
            generate.side_effect = GenerationError("timeout")
        for i in range(12):
            q = client.get(path+"/next").json()
            assert q["question_id"] not in seen
            seen.add(q["question_id"])
            if i == 7:
                assert q["prompt"] == prompt and "expected" not in q
            data = dict(submission_id=str(uuid4()), revision=i, question_id=q["question_id"],
                        answer=None if i == 1 else "Yes", skipped=i == 1,
                        reasoning="private student text", confidence=3)
            res = client.post(path+"/answer", json=data)
            assert res.status_code == 200
            assert client.post(path+"/answer", json=data).json() == res.json()
            if res.json()["state"] == "ready_for_report":
                break
        if outcome == "changed_provider":
            generate.assert_not_called()
        else:
            generate.assert_called_once()
            assert "private student text" not in str(generate.call_args)
    assert len(seen) == (8 if outcome == "valid" else 7)
    report = client.post(P+"/reports/generate", json={"assessment_id": start["assessment_id"]}).json()
    graph = client.get(P+"/graph/"+sid["session_id"]).json()
    assert report["knowledge_graph"]["nodes"] == graph["nodes"]
    assert report["total_questions"] == len(seen)-1
    detail = next(d for d in graph["details"].values() if d["name"] == "Base cases")
    assert detail["skipped"] == 1
    assert detail["scored"] == (2 if outcome == "valid" else 1)
    assert sum(n["status"] == "unknown" for n in graph["nodes"]) == (0 if outcome == "valid" else 1)


def test_repeated_skips_stay_bounded(client, routed_model):
    from app.diagnosis.curriculum.generated import FollowUps

    def fill(instructions, payload, schema, **kwargs):
        assert schema is FollowUps
        assert [s["skill"] for s in payload["skills"]] == [
            "Base cases", "Function calls", "Python recursion", "Base cases", "Function calls"]
        return FollowUps.model_validate({"questions": [
            dict(skill=item["skill"], prompt=f"Extra question {i}?", answer="Yes",
                 distractors=["No", "Depends"]) for i, item in enumerate(payload["skills"])]})

    with patch("app.core.provider.review", return_value=generated_plan()):
        sid = client.post(P+"/sessions", json=custom_request()).json()
    started = client.post(P+"/assessment/start", json=sid).json()
    path = P+"/assessment/"+started["assessment_id"]
    seen = set()
    with patch("app.core.provider.review", side_effect=fill) as generate:
        for i in range(12):
            q = client.get(path+"/next").json()
            assert q["question_id"] not in seen
            seen.add(q["question_id"])
            res = client.post(path+"/answer", json=dict(
                submission_id=str(uuid4()), revision=i, question_id=q["question_id"], confidence=3,
                skipped=i>0, answer=None if i else "Yes", reasoning="I’m unsure"))
            assert res.json()["state"] == ("in_progress" if i<11 else "ready_for_report")
        generate.assert_called_once()
    report = client.post(P+"/reports/generate", json={"assessment_id": started["assessment_id"]}).json()
    assert report["total_questions"] == 1 and report["initial_score"] == 100
    assert all(n["mastery_score"] is None for n in report["knowledge_graph"]["nodes"])
    assert not report["weak_concepts"] and not report["misconceptions"]


def test_legacy_evidence_keeps_saved_interpretation():
    from app.diagnosis.agents.workflow import summaries
    entries = [dict(concept=TOPICS[0], correct=True, value=None, label="unsure", weight=1)
               for _ in range(2)]
    report, details = summaries(TOPICS[0], entries, AUTHORED)
    assert details[TOPICS[0]]["scored"] == 0
    assert report["knowledge_graph"]["nodes"][-1]["status"] == "unknown"


def test_free_text_only(client):
    assert [s["id"] for s in client.get(P+"/subjects").json()] == ["custom"]
    assert client.get(P+"/topics?subject_id=mathematics").json() == []
    payload = dict(subject_id="mathematics", topic_id=TOPICS[0], level="Beginner",
                   difficulty="easy", confidence=3, objective="")
    assert client.post(P+"/sessions", json=payload).status_code == 422


@pytest.mark.parametrize("parents,confidence,expected", [(1, 4, 4), (1, 1, 5), (3, 4, 8), (3, 1, 9)])
def test_variable_plan_and_formats(client, routed_model, monkeypatch, parents, confidence, expected):
    from app.diagnosis.curriculum.generated import Generation
    plan = generated_plan().model_dump()
    skills = plan["assessment"]["prerequisites"]
    if parents == 1:
        skills.pop()
    else:
        skills.append(dict(skills[0], name="Stack frames", questions=[
            dict(q, prompt="Frame check "+str(i)) for i,q in enumerate(skills[0]["questions"])]))
    questions = plan["assessment"]["target"]["questions"]
    questions[0] = dict(prompt="What fraction is half?", answer="1/2", distractors=[])
    questions[1] = dict(prompt="Is this a function?", answer="Yes", distractors=["No"])
    budget = 2 * parents + 3
    monkeypatch.setattr(config, "MAX_QUESTIONS", budget)
    monkeypatch.setattr(config, "GENERATION_TIMEOUT", 87)
    assert client.get(P+"/subjects").json()[0]["max_questions"] == budget
    with patch("app.core.provider.review", return_value=Generation.model_validate(plan)) as review:
        sid = client.post(P+"/sessions", json=custom_request()).json()
        assert review.call_args.kwargs["timeout"] == 87
    monkeypatch.setattr(config, "MAX_QUESTIONS", 4)
    start = client.post(P+"/assessment/start", json=sid).json()
    assert start["budget"] == budget
    path = P+"/assessment/"+start["assessment_id"]
    formats = set()
    for i in range(expected):
        q = client.get(path+"/next").json()
        assert "expected" not in q
        formats.add(q["kind"])
        data = dict(submission_id=str(uuid4()), revision=i, question_id=q["question_id"],
                    confidence=confidence, reasoning=next(r for r in q["reasons"] if r.startswith("Check ")))
        if q["kind"] == "number":
            assert not q["options"]
            assert client.post(path+"/answer", json=dict(**data, answer="1/0")).status_code == 422
            answer = "0.5"
        else:
            assert len(q["options"]) == (2 if q["kind"] == "binary" else 3)
            answer = "Yes"
        response = client.post(path+"/answer", json=dict(**data, answer=answer))
        assert response.json()["state"] == ("ready_for_report" if i+1 == expected else "in_progress")
    assert formats == {"choice", "binary", "number"}
    report = client.post(P+"/reports/generate", json={"assessment_id":start["assessment_id"]}).json()
    assert report["total_questions"] == expected and report["initial_score"] == 100
    assert len(report["strong_concepts"]) == parents + 1
    assert len(report["knowledge_graph"]["edges"]) == parents
    assert all(e["target"] == report["topic_id"] for e in report["knowledge_graph"]["edges"])


def test_generation_bounds(monkeypatch):
    from app.diagnosis.curriculum.generated import Generation, Item
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        Item(prompt="Invalid number", answer="2/0", distractors=[])
    monkeypatch.setattr(config, "MAX_QUESTIONS", 12)
    plan = generated_plan().model_dump()
    monkeypatch.setattr(config, "MAX_QUESTIONS", 6)
    with pytest.raises(ValidationError, match="budget"):
        Generation.model_validate(plan)
    for value in ("-1", "3", "invalid", "1000"):
        monkeypatch.setenv("DIAGNOSIS_MAX_QUESTIONS", value)
        with pytest.raises(RuntimeError):
            config.bounded_int("DIAGNOSIS_MAX_QUESTIONS", 12, 4, 40)


def test_saved_generation_before_variable_plans(client, routed_model, monkeypatch):
    from sqlalchemy import select
    from uuid import UUID
    from app.core.database import engine
    from app.diagnosis import models as m

    with patch("app.core.provider.review", return_value=generated_plan()):
        sid = client.post(P+"/sessions", json=custom_request()).json()
    with engine.begin() as db:
        match = m.sessions.c.id == UUID(sid["session_id"])
        prefs = db.scalar(select(m.sessions.c.payload).where(match))
        del prefs["goals"], prefs["budget"]
        db.execute(m.sessions.update().where(match).values(payload=prefs))
    monkeypatch.setattr(config, "MAX_QUESTIONS", 4)
    started = client.post(P+"/assessment/start", json=sid).json()
    assert started["budget"] == 12
    path = P+"/assessment/"+started["assessment_id"]
    for i in range(7):
        q = client.get(path+"/next").json()
        res = client.post(path+"/answer", json=dict(
            submission_id=str(uuid4()), revision=i, question_id=q["question_id"],
            confidence=5, answer="Yes", reasoning=next(r for r in q["reasons"] if r.startswith("Check "))))
        assert res.json()["state"] == ("ready_for_report" if i==6 else "in_progress")
    report = client.post(P+"/reports/generate", json={"assessment_id": started["assessment_id"]}).json()
    assert report["initial_score"] == 100
    assert client.get(P+"/reports/"+report["diagnosis_id"]).json() == report


def test_generated_learning_journey(client, monkeypatch):
    from app.core.database import engine

    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_MODEL", "test")
    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setenv("LEARNING_LLM", "off")
    api = "/api/v1/learning/"
    assert client.get("/api/v1/auth/config").json() == {}
    assert client.get(api+"demo/reports").status_code == 404
    assert client.get(api+"capabilities").json()["provider"] == "off"
    with patch("app.core.provider.review", return_value=generated_plan()):
        sid = client.post(P+"/sessions", json=custom_request()).json()
    aid = client.post(P+"/assessment/start", json=sid).json()["assessment_id"]
    path = P+"/assessment/"+aid
    for i in range(7):
        q = client.get(path+"/next").json()
        res = client.post(path+"/answer", json=dict(
            submission_id=str(uuid4()), revision=i, question_id=q["question_id"],
            confidence=5, answer="No" if i < 3 else "Yes",
            reasoning=next(r for r in q["reasons"] if r.startswith("Ignore" if i < 3 else "Check"))))
        assert res.status_code == 200
    report = client.post(P+"/reports/generate", json={"assessment_id": aid}).json()
    request = {"diagnosis_id": report["diagnosis_id"]}
    plan = client.post(api+"start", json=request).json()
    assert plan["report"] == report and "materials" not in plan
    assert plan["practice"] and plan["lessons"][0]["name"] == "Base cases"
    assert plan["lessons"][-1]["name"] == "Python recursion"
    body = {"plan_id": plan["id"]}
    assert client.get(api+"lesson/"+plan["lessons"][-1]["id"]).status_code == 409
    for lesson in plan["lessons"]:
        url = api+"lesson/"+lesson["id"]
        assert client.get(url).json()["rule"] == "Check "+lesson["name"]
        assert client.get(api+"simulation/"+lesson["concept"]).json()["template"] == "concept"
        chat = client.post(api+"tutor/chat", json={
            "lesson_id": lesson["id"], "message": "Show me an example", "use_ai": False,
        }).json()
        assert chat["provider"] == "notes" and lesson["name"] in chat["reply"]
        assert client.post(url+"/complete").status_code == 200

    assert "Base cases" in client.post(api+"teachback/start", json=body).json()["prompt"]
    for stage in ["explain", "challenge"]:
        res = client.post(api+"teachback/evaluate", json={
            **body, "stage": stage, "text": "Check base cases, for example when n is zero."
        })
        assert res.status_code == 200
    plan = client.post(api+"assessment/start", json=body).json()
    prompts = set()
    for _ in range(5):
        q = plan["question"]
        assert "key" not in q and "expected" not in q and q["prompt"] not in prompts
        prompts.add(q["prompt"])
        index = next(i for i, option in enumerate(q["options"])
                     if option == "Yes" or option.startswith("Check "))
        plan = client.post(api+"assessment/answer", json={
            **body, "question_id": q["id"], "choice": index
        }).json()
    assert plan["result"]["final"] == 100 and plan["result"]["improvement"] is None
    engine.dispose()
    assert client.post(api+"start", json=request).json() == plan
    client.headers["Authorization"] = "Bearer "+client.post("/api/v1/auth/guest").json()["access_token"]
    assert client.post(api+"start", json=request).status_code == 404
    assert client.get(api+"progress/"+plan["id"]).status_code == 404
    assert client.get(api+"simulation/"+lesson["concept"]).status_code == 404


def test_quiz_fast_path_and_private_reports(client, monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "test")
    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    generated = generated_plan()
    questions = generated.assessment.target.questions
    first = questions[0] = questions[0].model_copy(update={
        "reasoning": "A function can call itself inside its body.",
        "mistaken_reasoning": "A function can only call other functions.",
    })
    assert client.get(P+"/reports").json() == []
    with patch("app.core.provider.review", return_value=generated):
        res = client.post(P+"/sessions?begin=true", json=custom_request())
    assert res.status_code == 201
    state = res.json()
    aid = state["assessment_id"]
    path = P+"/assessment/"+aid
    assert first.reasoning in state["question"]["reasons"]
    assert first.mistaken_reasoning in state["question"]["reasons"]
    for _ in range(state["budget"]):
        q = state["question"]
        assert q == client.get(path+"/status?include_question=true").json()["question"]
        assert q == client.get(path+"/next").json()
        assert not {"expected", "concept", "weight"} & q.keys()
        reason = next(r for r in q["reasons"] if r == first.reasoning or r.startswith("Check"))
        attempt = dict(submission_id=str(uuid4()), revision=q["revision"], question_id=q["question_id"],
                       confidence=4, answer="Yes", reasoning=reason)
        state = client.post(path+"/answer", json=attempt).json()
        assert client.post(path+"/answer", json=attempt).json() == state
        if state["state"] == "ready_for_report":
            break
    assert "question" not in state
    report = client.post(P+"/reports/generate", json={"assessment_id": aid}).json()
    summaries = client.get(P+"/reports").json()
    assert len(summaries) == 1
    assert set(summaries[0]) == {"diagnosis_id", "topic_name", "created_at"}
    assert summaries[0]["diagnosis_id"] == report["diagnosis_id"]
    assert summaries[0]["topic_name"] == "Python recursion"
    client.headers["Authorization"] = "Bearer "+client.post("/api/v1/auth/guest").json()["access_token"]
    assert client.get(P+"/reports").json() == []
    assert client.get(path+"/status?include_question=true").status_code == 404
