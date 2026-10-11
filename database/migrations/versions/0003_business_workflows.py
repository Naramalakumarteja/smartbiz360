from alembic import op
from sqlalchemy import MetaData
from database.migrations.initial_schema import Base
from database.migrations.enterprise_v2_schema import define_enterprise_tables
from database.migrations.business_v3_schema import define_business_tables
revision='0003'
down_revision='0002'
branch_labels=None
depends_on=None
def upgrade():
    metadata=MetaData()
    for table in Base.metadata.sorted_tables:table.to_metadata(metadata)
    define_enterprise_tables(metadata)
    existing=set(metadata.tables)
    define_business_tables(metadata)
    for table in metadata.sorted_tables:
        if table.name not in existing:table.create(op.get_bind())
def downgrade():raise RuntimeError('Restore a backup rather than discard management records.')
