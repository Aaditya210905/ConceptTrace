"""Add the learning tables to the shared database."""

from alembic import op
from app.learning.migrations import learn_v1

revision = "learn_v1"
down_revision = "c409ee1255e2"


def upgrade():
    learn_v1.upgrade()
    if op.get_bind().dialect.name == "postgresql":
        for table in ("plans", "resources", "assessments", "lessons", "progress",
                      "results", "teachback", "messages"):
            op.execute(f'ALTER TABLE "learning_{table}" ENABLE ROW LEVEL SECURITY')


def downgrade():
    learn_v1.downgrade()
