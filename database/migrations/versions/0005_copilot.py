from alembic import op
import sqlalchemy as sa
revision='0005'
down_revision='0004'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('copilot_turns',sa.Column('id',sa.Integer(),primary_key=True),sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),sa.Column('conversation_id',sa.String(36),nullable=False),sa.Column('question',sa.String(1000),nullable=False),sa.Column('response',sa.JSON(),nullable=False),sa.Column('created',sa.DateTime(),nullable=False))
    op.create_index('ix_copilot_turns_user_id','copilot_turns',['user_id'])
    op.create_index('ix_copilot_turns_conversation_id','copilot_turns',['conversation_id'])

def downgrade():
    raise RuntimeError('Restore a backup rather than discard conversation history.')
