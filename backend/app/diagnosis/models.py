from sqlalchemy import (JSON, Column, DateTime, ForeignKey, Integer, MetaData,
                        String, Table, UniqueConstraint, Uuid)

metadata = MetaData()


def key():
    return Column("id", Uuid, primary_key=True)


def ref(name, target, **kw):
    return Column(name, ForeignKey(target + ".id"), nullable=False, **kw)


def payload():
    return Column("payload", JSON, nullable=False)


def timestamp():
    return Column("created_at", DateTime(timezone=True), nullable=False)


profiles = Table("profiles", metadata, key(), timestamp(),
                 Column("guest_hash", String(64), unique=True))
catalog = Table("concept_catalog", metadata, Column("id", String, primary_key=True),
                Column("name", String, nullable=False))
sessions = Table("learning_sessions", metadata, key(), timestamp(), ref("owner_id", "profiles"),
                 ref("topic_id", "concept_catalog"), payload())
concepts = Table("diagnosis_concepts", metadata, ref("id", "concept_catalog", primary_key=True), payload())
edges = Table("diagnosis_edges", metadata, ref("source", "concept_catalog", primary_key=True),
              ref("target", "concept_catalog", primary_key=True))
questions = Table("diagnosis_questions", metadata, Column("id", String, primary_key=True),
                  ref("concept_id", "concept_catalog"), payload())
misconceptions = Table("diagnosis_misconceptions", metadata, Column("id", String, primary_key=True),
                       ref("concept_id", "concept_catalog"), payload())
assessments = Table("diagnosis_assessments", metadata, key(), timestamp(),
                    ref("session_id", "learning_sessions", unique=True),
                    Column("revision", Integer, nullable=False),
                    Column("state", String, nullable=False),
                    Column("current", ForeignKey("diagnosis_questions.id")))
attempts = Table("diagnosis_attempts", metadata, key(), timestamp(),
                 ref("assessment_id", "diagnosis_assessments"), ref("question_id", "diagnosis_questions"),
                 Column("submission_id", Uuid, nullable=False), Column("revision", Integer, nullable=False),
                 payload(), UniqueConstraint("assessment_id", "submission_id"),
                 UniqueConstraint("assessment_id", "revision"))
evidence = Table("diagnosis_evidence", metadata, ref("attempt_id", "diagnosis_attempts", primary_key=True),
                 ref("concept_id", "concept_catalog"), payload())
mastery = Table("diagnosis_mastery", metadata, ref("assessment_id", "diagnosis_assessments", primary_key=True),
                ref("concept_id", "concept_catalog", primary_key=True), payload())
reports = Table("diagnosis_reports", metadata, key(), timestamp(),
                ref("assessment_id", "diagnosis_assessments", unique=True),
                Column("schema_version", String, nullable=False), payload())
