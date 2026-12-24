"""Server-only model configuration and structured chat for both entry points."""
import json
import os
from dataclasses import dataclass, field
from typing import TypeVar
from urllib.parse import urlsplit

from openai import OpenAI, OpenAIError
from pydantic import BaseModel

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


def review(instructions: str, data: dict, schema: type[T], *, timeout: float) -> T | None:
    config = settings()
    if not config:
        return None
    # Request plain JSON from compatible servers that lack strict Structured Outputs.
    strict = config.base_url == PROVIDERS["openai"][1]
    if not strict:
        instructions += " Return only a JSON object matching this schema: " + json.dumps(schema.model_json_schema())
    messages = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": json.dumps(data)},
    ]
    try:
        with OpenAI(api_key=config.api_key, base_url=config.base_url,
                    timeout=timeout, max_retries=0) as client:
            if strict:
                completion = client.chat.completions.parse(
                    model=config.model, messages=messages, response_format=schema, store=False
                )
                message = completion.choices[0].message
                return None if message.refusal else message.parsed
            completion = client.chat.completions.create(model=config.model, messages=messages)
            message = completion.choices[0].message
            if message.refusal or not message.content:
                return None
            return schema.model_validate_json(message.content)
    except (OpenAIError, ValueError, TypeError, AttributeError, IndexError, TimeoutError):
        # Errors may contain the student's explanation. Keep them out of logs.
        return None
