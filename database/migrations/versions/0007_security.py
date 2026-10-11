from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column(
            "active", sa.Boolean(),
            nullable=False, server_default=sa.true()
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "token_version", sa.Integer(),
            nullable=False, server_default="0"
        ),
    )

    op.create_table(
        "security_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id", sa.Integer(),
            sa.ForeignKey("users.id"), nullable=True
        ),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("module", sa.String(50), nullable=False),
        sa.Column("entity", sa.String(250), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
    )
    op.create_index(
        "ix_security_events_timestamp",
        "security_events", ["timestamp"]
    )
    op.create_index(
        "ix_security_events_user_id",
        "security_events", ["user_id"]
    )


def downgrade():
    raise RuntimeError(
        "Restore a backup rather than discard security history."
    )