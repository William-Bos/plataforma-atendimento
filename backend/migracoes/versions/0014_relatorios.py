"""Tarifas da instalação e categoria de cobrança do WhatsApp.

Revision ID: 0014
Revises: 0013
"""

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"


def upgrade() -> None:
    op.add_column("empresa", sa.Column("tarifas_relatorios", sa.JSON(), nullable=False, server_default="{}"))
    op.add_column("mensagem", sa.Column("categoria_cobrada", sa.String(40)))


def downgrade() -> None:
    op.drop_column("mensagem", "categoria_cobrada")
    op.drop_column("empresa", "tarifas_relatorios")
