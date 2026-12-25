"""Initial learning tables. Coordinate down_revision with the shared Alembic history."""

import sqlalchemy as sa
from alembic import op

revision = "learn_v1"
down_revision = None
branch_labels = ("learning",)
depends_on = None


def upgrade():
    op.create_table(
        "learning_plans",
        sa.Column("owner", sa.Uuid(), nullable=False),
        sa.Column("diagnosis_id", sa.Uuid(), nullable=False),
        sa.Column("report", sa.JSON(), nullable=False),
        sa.Column("materials", sa.JSON(), nullable=False),
        sa.Column("focus", sa.String(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("owner", "diagnosis_id"),
    )
    op.create_index(
        op.f("ix_learning_plans_owner"), "learning_plans", ["owner"], unique=False
    )
    op.create_table(
        "learning_resources",
        sa.Column("concept", sa.String(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("content", sa.String(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_learning_resources_concept"), "learning_resources", ["concept"], unique=False
    )
    op.create_table(
        "learning_assessments",
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("retry", sa.Boolean(), nullable=False),
        sa.Column("problem", sa.JSON(), nullable=False),
        sa.Column("choice", sa.Integer(), nullable=True),
        sa.Column("correct", sa.Boolean(), nullable=True),
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["learning_plans.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("plan_id", "position", "retry"),
    )
    op.create_index(
        op.f("ix_learning_assessments_plan_id"),
        "learning_assessments",
        ["plan_id"],
        unique=False,
    )
    op.create_table(
        "learning_lessons",
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("concept", sa.String(), nullable=False),
        sa.Column("done", sa.Boolean(), nullable=False),
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["learning_plans.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("plan_id", "position"),
    )
    op.create_index(
        op.f("ix_learning_lessons_plan_id"), "learning_lessons", ["plan_id"], unique=False
    )
    op.create_table(
        "learning_progress",
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["learning_plans.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_learning_progress_plan_id"), "learning_progress", ["plan_id"], unique=False
    )
    op.create_table(
        "learning_results",
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("assisted_score", sa.Integer(), nullable=False),
        sa.Column("recommendation", sa.String(), nullable=False),
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["learning_plans.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("plan_id"),
    )
    op.create_index(
        op.f("ix_learning_results_plan_id"), "learning_results", ["plan_id"], unique=False
    )
    op.create_table(
        "learning_teachback",
        sa.Column("explanation", sa.String(), nullable=True),
        sa.Column("challenge", sa.String(), nullable=True),
        sa.Column("evaluation", sa.JSON(), nullable=True),
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["learning_plans.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("plan_id"),
    )
    op.create_index(
        op.f("ix_learning_teachback_plan_id"), "learning_teachback", ["plan_id"], unique=False
    )
    op.create_table(
        "learning_messages",
        sa.Column("lesson_id", sa.Uuid(), nullable=False),
        sa.Column("question", sa.String(), nullable=False),
        sa.Column("reply", sa.JSON(), nullable=False),
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["lesson_id"],
            ["learning_lessons.id"],
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["learning_plans.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_learning_messages_plan_id"), "learning_messages", ["plan_id"], unique=False
    )


def downgrade():
    for table in (
        "messages",
        "results",
        "assessments",
        "teachback",
        "progress",
        "lessons",
        "resources",
        "plans",
    ):
        op.drop_table("learning_" + table)
