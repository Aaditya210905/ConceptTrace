from alembic import context
from app.core.database import engine
from app.diagnosis.models import metadata

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=metadata)
    with context.begin_transaction():
        context.run_migrations()
