import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / ".env")
DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{ROOT.as_posix()}/data/diagnosis.sqlite3"
if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
LOCAL = DATABASE_URL.startswith("sqlite") and not SUPABASE_URL
if not LOCAL and not (SUPABASE_URL.startswith("https://") and PUBLISHABLE_KEY):
    raise RuntimeError("Configure SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY")
if LOCAL and (os.getenv("RENDER") or os.getenv("APP_ENV") == "production"):
    raise RuntimeError("Configure Supabase before deploying")
FRONTEND = os.getenv("FRONTEND_URL") or "http://localhost:3000"
