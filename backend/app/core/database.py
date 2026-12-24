from sqlalchemy import create_engine, event
from .config import DATABASE_URL, ROOT

if DATABASE_URL.startswith("sqlite"):
    (ROOT / "data").mkdir(exist_ok=True)
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
if engine.dialect.name == "sqlite":
    @event.listens_for(engine, "connect")
    def foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
