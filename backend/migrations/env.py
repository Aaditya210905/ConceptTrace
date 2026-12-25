from alembic import context
from app.core.database import engine
from app.diagnosis.models import metadata
from app.learning.models import Base, Guest

with engine.connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=[metadata, Base.metadata],
        include_object=lambda obj, name, kind, reflected, compare_to:
            kind != "table" or name != Guest.__tablename__,
    )
    with context.begin_transaction():
        context.run_migrations()
