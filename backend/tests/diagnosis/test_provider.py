"""Exercise the installed OpenAI SDK without sending student data to a provider."""
import json
from unittest.mock import patch
from uuid import uuid4

import httpx
import pytest

from app.core import llm, provider
from app.diagnosis.agents.workflow import workflow
from legacy_bank import AUTHORED, BANK, RULES, UNIT
from app.diagnosis.schemas import Submission


@pytest.fixture(autouse=True)
def configure(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_API_KEY", "fake-key")
    monkeypatch.setenv("LLM_MODEL", "chosen-model")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.invalid/v1/")


def reply(request, content):
    return httpx.Response(200, request=request, json={
        "id": "chatcmpl-test", "created": 1, "model": "chosen-model", "object": "chat.completion",
        "choices": [{"index": 0, "finish_reason": "stop",
                     "message": {"role": "assistant", "content": content}}],
    })


@pytest.mark.parametrize("name,host,path", [
    ("openai", "api.openai.com", "/v1/chat/completions"),
    ("groq", "api.groq.com", "/openai/v1/chat/completions"),
    ("openrouter", "openrouter.ai", "/api/v1/chat/completions"),
    ("custom", "example.invalid", "/v1/chat/completions"),
])
def test_sdk_routing_and_classification(monkeypatch, name, host, path):
    monkeypatch.setenv("LLM_PROVIDER", name)
    text = "A larger denominator means bigger pieces."

    def send(request, **kwargs):
        assert request.url.host == host and request.url.path == path
        assert request.headers["authorization"] == "Bearer fake-key"
        payload = json.loads(request.content)
        assert payload["model"] == "chosen-model"
        if name == "openai":
            assert payload["response_format"]["type"] == "json_schema"
            assert payload["store"] is False
        else:
            assert "response_format" not in payload
        return reply(request, json.dumps(dict(label="conceptual_error",
                     misconception_id=RULES[UNIT][0], excerpt="bigger pieces")))

    with patch.object(httpx.Client, "send", side_effect=send) as call:
        assert llm.analyze(BANK["unit_fractions_v1_1"], text, False, RULES[UNIT]) == "trap"
        call.assert_called_once()


@pytest.mark.parametrize("name,value", [
    ("LLM_PROVIDER", "typo"), ("LLM_API_KEY", ""), ("LLM_MODEL", ""),
    ("LLM_BASE_URL", ""), ("LLM_BASE_URL", "http://example.invalid/v1"),
])
def test_missing_config_stays_offline(monkeypatch, name, value):
    monkeypatch.setenv("LLM_PROVIDER", "custom")
    monkeypatch.setenv(name, value)
    with patch("app.core.provider.OpenAI") as sdk:
        assert provider.provider_name() is None
        assert llm.analyze(BANK["unit_fractions_v1_1"], "example", False, RULES[UNIT]) == "insufficient"
        sdk.assert_not_called()


@pytest.mark.parametrize("content", [
    "not JSON",
    '{"label":"conceptual_error","misconception_id":"BAD_ID","excerpt":"pieces"}',
    '{"label":"sound","misconception_id":null,"excerpt":"invented"}',
])
def test_invalid_review_preserves_grade(content):
    submission = Submission(submission_id=uuid4(), revision=0, question_id="unit_fractions_v1_1",
                            answer="1/6", reasoning="Bigger pieces", confidence=4, consent=True)
    with patch.object(httpx.Client, "send", side_effect=lambda req, **kw: reply(req, content)) as call:
        result = workflow.invoke(dict(curriculum=AUTHORED, topic=UNIT, attempt_id=str(uuid4()), submission=submission, history=[]))
        call.assert_called_once()
    assert result["correct"] is True
    assert result["entry"]["value"] is None


def test_no_consent_or_authored_reason_stays_offline():
    item = BANK["unit_fractions_v1_1"]
    with patch("app.core.provider.OpenAI") as sdk:
        for consent, reason in [(False, "Private text"), (True, RULES[UNIT][1])]:
            data = Submission(submission_id=uuid4(), revision=0, question_id=item["id"], answer="1/6",
                              reasoning=reason, confidence=4, consent=consent)
            workflow.invoke(dict(curriculum=AUTHORED, topic=UNIT, attempt_id=str(uuid4()), submission=data, history=[]))
        sdk.assert_not_called()
