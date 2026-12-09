"""Store per-account Databricks connection metadata and encrypted credentials."""
from alembic import op
import sqlalchemy as sa

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "databricks_connections",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_host", sa.String(length=255), nullable=False),
        sa.Column("http_path", sa.String(length=300), nullable=False),
        sa.Column("catalog", sa.String(length=128), nullable=False),
        sa.Column("schema_name", sa.String(length=128), nullable=False),
        sa.Column("client_id", sa.String(length=255), nullable=False),
        sa.Column("encrypted_client_secret", sa.LargeBinary(), nullable=False),
        sa.Column("connection_status", sa.String(length=24), nullable=False, server_default="not_tested"),
        sa.Column("last_tested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", name="uq_databricks_connections_user_id"),
    )
    op.create_index("ix_databricks_connections_user_id", "databricks_connections", ["user_id"])


def downgrade():
    raise RuntimeError("Restore a database backup rather than discard saved integration credentials.")
