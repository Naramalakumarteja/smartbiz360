from alembic import op
import sqlalchemy as sa
revision='0006'
down_revision='0005'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('generated_reports',sa.Column('id',sa.String(36),primary_key=True),sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),sa.Column('report_type',sa.String(30),nullable=False),sa.Column('title',sa.String(100),nullable=False),sa.Column('created',sa.DateTime(),nullable=False),sa.Column('start',sa.Date(),nullable=False),sa.Column('end',sa.Date(),nullable=False),sa.Column('snapshot',sa.JSON(),nullable=False),sa.Column('pdf',sa.LargeBinary(),nullable=False),sa.Column('xlsx',sa.LargeBinary(),nullable=False),sa.Column('csv',sa.LargeBinary(),nullable=False),sa.Column('deleted',sa.Boolean(),nullable=False))
    op.create_index('ix_generated_reports_user_id','generated_reports',['user_id'])

def downgrade():
    raise RuntimeError('Restore a backup rather than discard saved reports.')
