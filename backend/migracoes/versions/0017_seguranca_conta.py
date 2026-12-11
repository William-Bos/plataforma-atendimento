"""Autenticador (TOTP), códigos de recuperação e tentativas de login

Revision ID: 0017
Revises: 0016
"""

import sqlalchemy as sa
from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("usuario", sa.Column("totp_segredo", sa.LargeBinary()))
    op.add_column("usuario", sa.Column("totp_ativo", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("usuario", sa.Column("totp_ultimo_passo", sa.BigInteger()))
    op.add_column("usuario", sa.Column("codigos_recuperacao", sa.JSON()))
    op.create_table(
        "tentativa_login",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("chave", sa.String(220), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_tentativa_login_chave", "tentativa_login", ["chave", "criado_em"])


def downgrade() -> None:
    op.drop_table("tentativa_login")
    for coluna in ("codigos_recuperacao", "totp_ultimo_passo", "totp_ativo", "totp_segredo"):
        op.drop_column("usuario", coluna)
