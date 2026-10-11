"""Add linked enterprise facts without changing or deleting existing records."""

from alembic import op
from sqlalchemy import MetaData
from database.migrations.initial_schema import Base as InitialBase
from database.migrations.enterprise_v2_schema import define_enterprise_tables

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    metadata = MetaData()
    for table in InitialBase.metadata.sorted_tables:
        table.to_metadata(metadata)
    before = set(metadata.tables)
    define_enterprise_tables(metadata)
    for table in metadata.sorted_tables:
        if table.name not in before:
            table.create(op.get_bind())


def downgrade():
    raise RuntimeError(
        "Restore a pre-migration backup instead of discarding enterprise history."
    )
