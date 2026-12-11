"""Licença assinada da instalação.

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade() -> None:
    op.add_column("empresa", sa.Column("licenca_assinada", sa.Text()))


def downgrade() -> None:
    op.drop_column("empresa", "licenca_assinada")
