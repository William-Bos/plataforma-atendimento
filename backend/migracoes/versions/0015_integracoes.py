"""Credenciais e fila de webhooks de saída.

Revision ID: 0015
Revises: 0014
"""

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"


def upgrade() -> None:
    op.create_table(
        "integracao",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nome", sa.String(100), nullable=False),
        sa.Column("url", sa.String(1000)),
        sa.Column("chave_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("segredo_cifrado", sa.LargeBinary()),
        sa.Column("escopos", sa.JSON(), nullable=False),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "entrega_integracao",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("integracao_id", sa.Integer(), sa.ForeignKey("integracao.id", ondelete="CASCADE"), nullable=False),
        sa.Column("evento", sa.JSON(), nullable=False),
        sa.Column("tentativas", sa.Integer(), nullable=False),
        sa.Column("proxima_tentativa", sa.DateTime(timezone=True), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
    )
    op.create_index("ix_entrega_integracao_proxima_tentativa", "entrega_integracao", ["proxima_tentativa"])


def downgrade() -> None:
    op.drop_table("entrega_integracao")
    op.drop_table("integracao")
