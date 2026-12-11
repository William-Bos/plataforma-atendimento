"""Memória revisada, perguntas pendentes e contexto individual.

Revision ID: 0010
Revises: 0009
"""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"


def upgrade() -> None:
    op.add_column("contato", sa.Column("memoria_ia", sa.Text(), nullable=False, server_default=""))
    op.create_table(
        "aprendizado_ia",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("assistente_id", sa.Integer(), sa.ForeignKey("assistente_ia.id", ondelete="CASCADE"), nullable=False),
        sa.Column("mensagem_id", sa.Integer(), sa.ForeignKey("mensagem.id", ondelete="SET NULL"), unique=True),
        sa.Column("pergunta", sa.Text(), nullable=False),
        sa.Column("chave_pergunta", sa.String(64), nullable=False),
        sa.Column("resposta", sa.Text(), nullable=False),
        sa.Column("origem", sa.String(20), nullable=False),
        sa.Column("parecer", sa.String(20)),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_aprendizado_consulta", "aprendizado_ia", ["assistente_id", "chave_pergunta", "estado"])
    op.create_index(
        "uq_aprendizado_pendencia", "aprendizado_ia", ["assistente_id", "chave_pergunta"],
        unique=True, postgresql_where=sa.text("origem = 'pendencia' AND estado = 'pendente'"),
    )


def downgrade() -> None:
    op.drop_table("aprendizado_ia")
    op.drop_column("contato", "memoria_ia")
