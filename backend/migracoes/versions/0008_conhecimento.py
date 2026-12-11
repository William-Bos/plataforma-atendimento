"""Fontes e trechos da base de conhecimento.

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision = "0008"
down_revision = "0007"


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "fonte_conhecimento",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("titulo", sa.String(160), nullable=False),
        sa.Column("tipo", sa.String(15), nullable=False),
        sa.Column("referencia", sa.String(1000)),
        sa.Column("conteudo", sa.Text(), nullable=False),
        sa.Column("criada_em", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "trecho_conhecimento",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("fonte_id", sa.Integer(), sa.ForeignKey("fonte_conhecimento.id", ondelete="CASCADE"), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("vetor", Vector()),
        sa.Column("modelo_vetor", sa.String(80)),
        sa.Column("vetor_tentar_em", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_trecho_conhecimento_fonte_id", "trecho_conhecimento", ["fonte_id"])
    op.execute("CREATE INDEX ix_trecho_conhecimento_texto ON trecho_conhecimento "
               "USING GIN (to_tsvector('portuguese', texto))")


def downgrade() -> None:
    op.drop_table("trecho_conhecimento")
    op.drop_table("fonte_conhecimento")
