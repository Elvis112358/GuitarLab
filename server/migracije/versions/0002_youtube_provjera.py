"""youtube provjera: ID videa i naslov (oEmbed)

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-06
"""
from alembic import op
import sqlalchemy as sa


revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('versions', sa.Column('youtube_id', sa.String(length=11), nullable=True))
    op.add_column('versions', sa.Column('youtube_naslov', sa.String(length=300), nullable=True))
    op.add_column('corrections', sa.Column('youtube_id', sa.String(length=11), nullable=True))


def downgrade() -> None:
    op.drop_column('corrections', 'youtube_id')
    op.drop_column('versions', 'youtube_naslov')
    op.drop_column('versions', 'youtube_id')
