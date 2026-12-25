import os
from pathlib import Path

from dotenv import load_dotenv

from ..core.deployment import database_url, is_production

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / "backend" / ".env")
load_dotenv(ROOT / ".env")


def demo_database_url():
    if is_production():
        raise RuntimeError("The learning demo is for development only. Start app.main:app in production.")
    url = database_url(os.getenv("LEARNING_DATABASE_URL", ""))
    if url:
        return url
    (ROOT / "data").mkdir(exist_ok=True)
    return f"sqlite:///{ROOT / 'data' / 'learning.sqlite3'}"
