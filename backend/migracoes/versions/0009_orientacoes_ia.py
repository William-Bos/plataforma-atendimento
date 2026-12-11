"""Versões de orientações de cada assistente.

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"


def upgrade() -> None:
    op.add_column("assistente_ia", sa.Column("orientacoes_rascunho", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("assistente_ia", sa.Column("orientacoes_publicadas", sa.JSON(), nullable=False, server_default="[]"))


def downgrade() -> None:
    op.drop_column("assistente_ia", "orientacoes_publicadas")
    op.drop_column("assistente_ia", "orientacoes_rascunho")
