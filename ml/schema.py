from sqlalchemy import Table, Column, Integer, String, JSON, UniqueConstraint

def define_ml_tables(metadata):
    return Table("ml_models", metadata,
        Column("id", Integer, primary_key=True),
        Column("name", String(50), nullable=False),
        Column("version", String(32), nullable=False),
        Column("trained_at", String(40), nullable=False),
        Column("metadata_json", JSON, nullable=False),
        Column("predictions", JSON, nullable=False),
        UniqueConstraint("name", "version"))
