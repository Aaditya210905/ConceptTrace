import os
from pathlib import Path
from dotenv import load_dotenv
from ..contracts.diagnosis_report import MIN_EVIDENCE
from .deployment import database_url, is_production, validate_production

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / ".env")
PRODUCTION = is_production()
DATABASE_URL = database_url(os.getenv("DATABASE_URL", ""))
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY", "").strip()
FRONTEND = os.getenv("FRONTEND_URL", "").strip().rstrip("/")

if PRODUCTION:
    validate_production(DATABASE_URL, SUPABASE_URL, PUBLISHABLE_KEY, FRONTEND)
else:
    DATABASE_URL = DATABASE_URL or f"sqlite:///{ROOT.as_posix()}/data/diagnosis.sqlite3"
    FRONTEND = FRONTEND or "http://localhost:3000"

LOCAL = DATABASE_URL.startswith("sqlite") and not SUPABASE_URL
if not LOCAL and not (SUPABASE_URL.startswith("https://") and PUBLISHABLE_KEY):
    raise RuntimeError("Configure SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY")


def bounded_int(name, default, minimum, maximum):
    try:
        value = int(os.getenv(name, "") or default)
    except ValueError:
        raise RuntimeError(f"{name} must be an integer") from None
    if not minimum <= value <= maximum:
        raise RuntimeError(f"{name} must be between {minimum} and {maximum}")
    return value


MAX_QUESTIONS = bounded_int("DIAGNOSIS_MAX_QUESTIONS", 12, 2 * MIN_EVIDENCE, 40)
GENERATION_TIMEOUT = bounded_int("LLM_GENERATION_TIMEOUT_SECONDS", 150, 5, 600)
FOLLOWUP_TIMEOUT = bounded_int("LLM_FOLLOWUP_TIMEOUT_SECONDS", 25, 5, 300)
MAX_OUTPUT_TOKENS = bounded_int("LLM_MAX_OUTPUT_TOKENS", 6000, 256, 65536)
