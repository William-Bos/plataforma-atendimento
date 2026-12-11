"""Configuração dos assistentes de IA da instalação.

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade() -> None:
    op.create_table(
        "assistente_ia",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nome", sa.String(100), nullable=False),
        sa.Column("provedor", sa.String(25), nullable=False),
        sa.Column("modelo", sa.String(150), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("tom", sa.String(160), nullable=False),
        sa.Column("chave_cifrada", sa.LargeBinary()),
    )


def downgrade() -> None:
    op.drop_table("assistente_ia")
