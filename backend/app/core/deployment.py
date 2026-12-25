"""Production settings shared by the API and the standalone learning tools."""
import os
from ipaddress import ip_address
from urllib.parse import urlsplit

from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from . import provider


def is_production():
    return (
        os.getenv("APP_ENV", "").strip().lower() in {"production", "prod"}
        or os.getenv("RENDER", "").strip().lower() not in {"", "0", "false"}
    )


def database_url(value):
    """Normalize Postgres URLs for the installed psycopg driver."""
    scheme, separator, rest = value.strip().partition("://")
    if scheme in {"postgres", "postgresql"} and separator:
        return "postgresql+psycopg://" + rest
    return value.strip()


def _postgres(value):
    try:
        url = make_url(value)
        return (url.drivername == "postgresql+psycopg" and url.host and url.database
                and (url.port is None or 0 < url.port <= 65535))
    except (ArgumentError, ValueError):
        # Parser exceptions can contain credentials. Report only the setting name.
        return False


def _https_url(value, *, origin=False):
    try:
        url = urlsplit(value)
        host = (url.hostname or "").rstrip(".")
        if (url.scheme != "https" or not host or url.username is not None
                or url.query or url.fragment or url.port == 0
                or any(c.isspace() for c in value) or "\\" in value
                or (origin and url.path not in {"", "/"})):
            return False
        if host == "localhost" or host.endswith(".localhost"):
            return False
        try:
            address = ip_address(host)
        except ValueError:
            return True
        return not (address.is_loopback or address.is_unspecified)
    except ValueError:
        return False


def validate_production(database, supabase, publishable_key, frontend):
    errors = []
    if not _postgres(database):
        errors.append("DATABASE_URL must be a PostgreSQL URL with a host and database name")
    for name, value in (("SUPABASE_URL", supabase), ("FRONTEND_URL", frontend)):
        if not _https_url(value, origin=True):
            errors.append(f"{name} must be a deployed HTTPS origin without a path")
    if not publishable_key.startswith("sb_publishable_") or publishable_key == "sb_publishable_":
        errors.append("SUPABASE_PUBLISHABLE_KEY must be a public sb_publishable_ key")
    for name in ("LLM_API_KEY", "LLM_MODEL"):
        if not os.getenv(name, "").strip():
            errors.append(f"{name} is required to create assessments")
    name = os.getenv("LLM_PROVIDER", "openai").strip().lower()
    if name == "custom":
        if not _https_url(os.getenv("LLM_BASE_URL", "").strip()):
            errors.append("LLM_BASE_URL must be a deployed HTTPS endpoint for a custom provider")
    elif name not in provider.PROVIDERS:
        errors.append("LLM_PROVIDER must be openai, groq, openrouter or custom")
    if errors:
        raise RuntimeError("Invalid production configuration\n- " + "\n- ".join(errors))
