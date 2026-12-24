"""Keep direct Supabase Data API clients out of backend-managed tables."""
from alembic import op

revision = "c409ee1255e2"
down_revision = "f5b33757abaa"

TABLES = (
    "concept_catalog", "learning_sessions", "profiles", "diagnosis_attempts",
    "diagnosis_assessments", "diagnosis_concepts", "diagnosis_edges",
    "diagnosis_evidence", "diagnosis_mastery", "diagnosis_misconceptions",
    "diagnosis_questions", "diagnosis_reports",
)


def upgrade():
    if op.get_bind().dialect.name == "postgresql":
        for table in TABLES:
            op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        for table in TABLES:
            op.execute(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY')
