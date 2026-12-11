"""Campanhas, público importado e descadastro.

Revision ID: 0016
Revises: 0015
"""

import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"


def upgrade() -> None:
    op.add_column("contato", sa.Column("marketing_bloqueado", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_table(
        "campanha",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("titulo", sa.String(100), nullable=False),
        sa.Column("canal_id", sa.Integer(), sa.ForeignKey("canal.id"), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("modelo", sa.JSON()),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("intervalo", sa.Integer(), nullable=False),
        sa.Column("proximo_envio", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("uq_campanha_ativa_por_canal", "campanha", ["canal_id"],
                    unique=True, postgresql_where=sa.text("estado = 'ativa'"))
    op.create_table(
        "destino_campanha",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("campanha_id", sa.Integer(), sa.ForeignKey("campanha.id", ondelete="CASCADE"), nullable=False),
        sa.Column("telefone", sa.String(20), nullable=False),
        sa.Column("nome", sa.String(120), nullable=False),
        sa.Column("origem_consentimento", sa.String(240), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("mensagem_id", sa.Integer(), sa.ForeignKey("mensagem.id", ondelete="SET NULL"), unique=True),
        sa.UniqueConstraint("campanha_id", "telefone", name="uq_destino_campanha_telefone"),
    )


def downgrade() -> None:
    op.drop_table("destino_campanha")
    op.drop_table("campanha")
    op.drop_column("contato", "marketing_bloqueado")
