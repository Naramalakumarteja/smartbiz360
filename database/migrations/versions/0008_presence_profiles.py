"""Add online presence and profile avatars."""
from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column(
            "avatar_key", sa.String(length=40), nullable=False,
            server_default=sa.text("'mint-fox'")
        ),
    )
    op.add_column("users", sa.Column("avatar_data", sa.LargeBinary(), nullable=True))
    op.add_column("users", sa.Column("avatar_mime_type", sa.String(length=64), nullable=True))
    op.add_column(
        "users",
        sa.Column("avatar_updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "user_presence",
        sa.Column(
            "user_id", sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_user_presence_last_seen_at", "user_presence", ["last_seen_at"]
    )


def downgrade():
    raise RuntimeError(
        "Restore a database backup rather than remove user profile and presence data."
    )
