"""Server-only model configuration and structured chat for diagnosis and learning."""
import asyncio
import json
import logging
import os
from dataclasses import dataclass, field
from typing import TypeVar
from urllib.parse import urlsplit

from openai import (APIConnectionError, APIStatusError, APITimeoutError, AsyncOpenAI,
                    ContentFilterFinishReasonError, LengthFinishReasonError, OpenAI, OpenAIError)
from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)
PROVIDERS = {
    "openai": ("OpenAI", "https://api.openai.com/v1"),
    "groq": ("Groq", "https://api.groq.com/openai/v1"),
    "openrouter": ("OpenRouter", "https://openrouter.ai/api/v1"),
}


@dataclass(frozen=True)
class Settings:
    name: str
    base_url: str
    model: str
    api_key: str = field(repr=False)


def settings() -> Settings | None:
    provider = os.getenv("LLM_PROVIDER", "openai").strip().lower()
    model = os.getenv("LLM_MODEL", "").strip()
    key = os.getenv("LLM_API_KEY", "").strip()
    if not model or not key:
        return None
    if provider in PROVIDERS:
        name, url = PROVIDERS[provider]
    elif provider == "custom":
        url = os.getenv("LLM_BASE_URL", "").strip().rstrip("/")
        try:
            parsed = urlsplit(url)
            name = parsed.hostname
        except ValueError:
            return None
        if not name or parsed.username is not None or parsed.query or parsed.fragment:
            return None
        if parsed.scheme != "https" and not (
            parsed.scheme == "http" and name in {"localhost", "127.0.0.1", "::1"}
        ):
            return None
    else:
        return None
    return Settings(name, url, model, key)


def provider_name() -> str | None:
    config = settings()
    return config.name if config else None


class GenerationError(Exception):
    """A safe category only. Never propagate provider payloads to clients or logs."""

    def __init__(self, reason: str, status: int | None = None):
        super().__init__(reason)
        self.reason = reason
        self.status = status


async def _generate(config, messages, schema, strict, timeout, *, plain_json=False):
    from .config import MAX_OUTPUT_TOKENS

    # Some upstreams send keep-alive bytes while queuing. Bound the whole operation,
    # including time spent waiting between those bytes.
    async with asyncio.timeout(timeout), AsyncOpenAI(
        api_key=config.api_key, base_url=config.base_url, timeout=timeout, max_retries=0
    ) as client:
        if strict:
            return await client.chat.completions.parse(
                model=config.model, messages=messages, response_format=schema, store=False,
                max_completion_tokens=MAX_OUTPUT_TOKENS,
            )
        options = {"max_tokens": MAX_OUTPUT_TOKENS}
        if config.name == "OpenRouter":
            options["response_format"] = {"type": "json_object"}
            if config.model.startswith("nvidia/nemotron-3.5-lightning"):
                options["extra_body"] = {"reasoning": {"effort": "none"}}
                if not plain_json:
                    options["response_format"] = {
                        "type": "json_schema",
                        "json_schema": {"name": schema.__name__, "strict": True,
                                        "schema": schema.model_json_schema()},
                    }
        return await client.chat.completions.create(model=config.model, messages=messages, **options)


def _status_failure(status):
    reason = {
        400: "request_rejected", 401: "credentials", 402: "credits",
        403: "access", 404: "model", 408: "timeout", 429: "rate_limit",
    }.get(status, "unavailable" if status >= 500 else "request_rejected")
    return GenerationError(reason, status)


def _parse(completion, schema, strict):
    # A routed request may carry a provider error in a successful HTTP envelope.
    error = getattr(completion, "error", None)
    if isinstance(error, dict) and isinstance(error.get("code"), int):
        raise _status_failure(error["code"])
    if not completion.choices:
        raise GenerationError("empty_output")
    choice = completion.choices[0]
    message = choice.message
    if message.refusal or choice.finish_reason == "content_filter":
        raise GenerationError("refused")
    if choice.finish_reason == "length":
        raise GenerationError("truncated")
    if strict:
        if message.parsed is None:
            raise GenerationError("invalid_output")
        return message.parsed
    if not message.content:
        raise GenerationError("empty_output")
    content = message.content.strip()
    if content.startswith("```") and content.endswith("```"):
        content = content[3:-3].removeprefix("json").strip()
    return schema.model_validate_json(content)


def _failure(exc):
    if isinstance(exc, GenerationError):
        return exc
    if isinstance(exc, (TimeoutError, APITimeoutError)):
        return GenerationError("timeout")
    if isinstance(exc, APIStatusError):
        return _status_failure(exc.status_code)
    if isinstance(exc, APIConnectionError):
        return GenerationError("timeout" if isinstance(exc.__cause__, TimeoutError) else "connection")
    if isinstance(exc, ContentFilterFinishReasonError):
        return GenerationError("refused")
    if isinstance(exc, LengthFinishReasonError):
        return GenerationError("truncated")
    if isinstance(exc, ValidationError):
        return GenerationError("invalid_output")
    return GenerationError("invalid_response")


async def _assessment(config, messages, schema, strict, timeout):
    # Limit the whole session request, including any retry, to the browser's budget.
    deadline = asyncio.get_running_loop().time() + timeout
    plain_json = False
    for attempt in (1, 2):
        remaining = deadline - asyncio.get_running_loop().time()
        try:
            completion = await _generate(
                config, messages, schema, strict,
                min(remaining, timeout * 2 / 3) if attempt == 1 else remaining,
                plain_json=plain_json,
            )
            return _parse(completion, schema, strict)
        except (GenerationError, OpenAIError, ValueError, TypeError, AttributeError, IndexError, TimeoutError) as exc:
            failure = _failure(exc)
            # Never log the raw exception, topic, API key, or generated content.
            logger.warning("Assessment generation provider=%s attempt=%d reason=%s status=%s",
                           config.name, attempt, failure.reason, failure.status)
            retry_after = isinstance(exc, APIStatusError) and exc.response.headers.get("retry-after")
        if attempt == 2 or retry_after or deadline - asyncio.get_running_loop().time() < 5:
            raise failure from None
        if failure.reason in {"invalid_output", "empty_output", "truncated", "invalid_response"}:
            reminder = (
                "The previous output was incomplete or invalid. Generate a fresh, concise JSON "
                "object with all required fields. Respect the exact item counts requested above. "
                "Use unique prompts and follow the requested answer format. No commentary or markdown."
            )
            messages = [{**messages[0], "content": messages[0]["content"] + "\n" + reminder}, *messages[1:]]
        elif failure.reason == "request_rejected" and failure.status == 400 and (
            config.name == "OpenRouter" and config.model.startswith("nvidia/nemotron-3.5-lightning")
        ):
            # Some routed endpoints reject strict schemas. Local validation still applies.
            plain_json = True
        elif failure.reason in {"timeout", "unavailable", "connection"}:
            await asyncio.sleep(1)
        else:
            raise failure from None


def review(instructions: str, data: dict, schema: type[T], *, timeout: float,
           generation: bool = False) -> T | None:
    config = settings()
    if not config:
        return None
    # Request plain JSON from compatible servers that lack strict Structured Outputs.
    strict = config.base_url == PROVIDERS["openai"][1]
    if not strict and not generation:
        instructions += " Return only a JSON object matching this schema: " + json.dumps(schema.model_json_schema())
    messages = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": json.dumps(data)},
    ]
    if generation:
        return asyncio.run(_assessment(config, messages, schema, strict, timeout))
    try:
        with OpenAI(api_key=config.api_key, base_url=config.base_url,
                    timeout=timeout, max_retries=0) as client:
            if strict:
                completion = client.chat.completions.parse(
                    model=config.model, messages=messages, response_format=schema, store=False
                )
            else:
                completion = client.chat.completions.create(model=config.model, messages=messages)
        return _parse(completion, schema, strict)
    except (GenerationError, OpenAIError, ValueError, TypeError, AttributeError, IndexError, TimeoutError):
        # Optional explanation review may fail without affecting the objective grade.
        return None
