"""Persisted business workflow records and explicitly labelled planning inputs."""

from sqlalchemy import (
    Table,
    Column as C,
    Integer as I,
    String as S,
    Date as D,
    Float as F,
    ForeignKey as FK,
    UniqueConstraint as UQ,
    CheckConstraint as CK,
)


def define_business_tables(metadata):
    Table(
        "strategic_records",
        metadata,
        C("id", I, primary_key=True),
        C("kind", S(30), nullable=False),
        C("title", S(200), nullable=False),
        C("description", S(5000), nullable=False),
        C("owner_id", I, FK("users.id"), nullable=False),
        C("perspective", S(40), nullable=False),
        C("target", F, nullable=False),
        C("progress", F, nullable=False),
        C("status", S(30), nullable=False),
        C("due_date", D, nullable=False),
        CK("progress >= 0 AND progress <= 100"),
    )
    Table(
        "document_metadata",
        metadata,
        C("id", I, primary_key=True),
        C("document_id", I, FK("knowledge_documents.id"), nullable=False, unique=True),
        C("category", S(80), nullable=False),
        C("document_type", S(30), nullable=False),
        C("tags", S(300), nullable=False),
        C("updated_on", D, nullable=False),
    )
    Table(
        "compliance_tracking",
        metadata,
        C("id", I, primary_key=True),
        C("record_id", I, FK("compliance_records.id"), nullable=False, unique=True),
        C("owner_id", I, FK("users.id"), nullable=False),
        C("risk", S(20), nullable=False),
        C("notes", S(2000), nullable=False),
        C("reminder_days", I, nullable=False),
        CK("reminder_days BETWEEN 0 AND 180"),
    )
    Table(
        "business_assumptions",
        metadata,
        C("id", I, primary_key=True),
        C("name", S(100), nullable=False, unique=True),
        C("value", F, nullable=False),
        C("unit", S(80), nullable=False),
        C("description", S(1000), nullable=False),
        CK("value > 0"),
    )
    Table(
        "campaign_leads",
        metadata,
        C("id", I, primary_key=True),
        C(
            "metric_id",
            I,
            FK("digital_campaign_metrics.id"),
            nullable=False,
            unique=True,
        ),
        C("leads", I, nullable=False),
        CK("leads >= 0"),
    )
    Table(
        "training_assignments",
        metadata,
        C("id", I, primary_key=True),
        C("employee_id", I, FK("employees.id"), nullable=False),
        C("training_id", I, FK("employee_training.id"), unique=True),
        C("course", S(100), nullable=False),
        C("due_date", D, nullable=False),
        C("status", S(20), nullable=False),
    )
