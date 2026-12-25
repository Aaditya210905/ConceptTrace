"""Run startup configuration in isolation from the developer's .env and database."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

import pytest

from app.core import deployment


@pytest.fixture
def hosted(monkeypatch):
    for key, value in {
        "APP_ENV": "production",
        "RENDER": "",
        "DATABASE_URL": "postgres://user:fake%23password@db.example.com:5432/postgres",
        "SUPABASE_URL": "https://auth.example.com/",
        "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_fixture",
        "FRONTEND_URL": "https://web.example.com/",
        "LLM_PROVIDER": "groq",
        "LLM_MODEL": "fixture",
        "LLM_API_KEY": "fake-key",
    }.items():
        monkeypatch.setenv(key, value)


def read_config():
    # Leave the config already used by the API tests untouched.
    path = Path(deployment.__file__).with_name("config.py")
    spec = spec_from_file_location("app.core.test_config", path)
    module = module_from_spec(spec)
    with patch("dotenv.load_dotenv"):
        spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("name,value", [
    ("DATABASE_URL", ""),
    ("DATABASE_URL", "sqlite:///production.db"),
    ("DATABASE_URL", "sqlite+pysqlite:///:memory:"),
    ("DATABASE_URL", "postgresql://user:fake-password@db.example.com:bad/db"),
    ("SUPABASE_URL", ""),
    ("SUPABASE_URL", "http://auth.example.com"),
    ("SUPABASE_PUBLISHABLE_KEY", "sb_secret_fake"),
    ("FRONTEND_URL", ""),
    ("FRONTEND_URL", "https://localhost:3000"),
    ("FRONTEND_URL", "https://web.example.com/path"),
    ("LLM_PROVIDER", "unknown"),
    ("LLM_MODEL", " "),
    ("LLM_API_KEY", ""),
])
def test_production_fails_before_startup(hosted, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(RuntimeError, match=name) as error:
        read_config()
    assert "fake" not in str(error.value)


def test_custom_model_needs_https_endpoint(hosted, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "custom")
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:11434/v1")
    with pytest.raises(RuntimeError, match="LLM_BASE_URL"):
        read_config()
    monkeypatch.setenv("LLM_BASE_URL", "https://models.example.com/v1")
    assert not read_config().LOCAL


def test_render_disables_fallback_even_with_supabase(hosted, monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.delenv("DATABASE_URL")
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        read_config()


def test_production_normalizes_origin_and_postgres_driver(hosted):
    config = read_config()
    assert config.PRODUCTION and not config.LOCAL
    assert config.FRONTEND == "https://web.example.com"
    assert config.SUPABASE_URL == "https://auth.example.com"
    assert config.DATABASE_URL.startswith("postgresql+psycopg://user:fake%23password@")


def test_development_preserves_local_guests(hosted, monkeypatch):
    for name in ("APP_ENV", "DATABASE_URL", "SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY",
                 "FRONTEND_URL", "LLM_API_KEY"):
        monkeypatch.delenv(name)
    config = read_config()
    assert config.LOCAL and not config.PRODUCTION
    assert config.DATABASE_URL.startswith("sqlite:///")
    assert config.FRONTEND == "http://localhost:3000"


def test_production_never_initializes_demo_storage(hosted, monkeypatch):
    from app.learning import repository

    monkeypatch.setenv("LEARNING_DATABASE_URL", "sqlite:///demo.sqlite3")
    assert repository.demo_engine.cache_info().currsize == 0
    with patch.object(repository, "create_engine") as create:
        with pytest.raises(RuntimeError, match="development only"):
            repository.demo_engine()
        create.assert_not_called()
