"""modo teste: lista de números liberados

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-10 23:55:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0003'
down_revision: str | Sequence[str] | None = '0002'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('empresa', sa.Column('modo_teste', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('empresa', sa.Column('numeros_teste', sa.JSON(), nullable=False, server_default='[]'))


def downgrade() -> None:
    op.drop_column('empresa', 'numeros_teste')
    op.drop_column('empresa', 'modo_teste')
