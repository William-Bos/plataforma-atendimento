"""Preferências de envio e registro do despacho Conecta.

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    op.add_column("empresa", sa.Column("conecta_digitando", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("empresa", sa.Column("conecta_intervalo", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("mensagem", sa.Column("enviada_em", sa.DateTime(timezone=True)))
    op.create_index(
        "ix_mensagem_enviada_em", "mensagem", ["enviada_em"],
        postgresql_where=sa.text("enviada_em IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_mensagem_enviada_em", table_name="mensagem")
    op.drop_column("mensagem", "enviada_em")
    op.drop_column("empresa", "conecta_intervalo")
    op.drop_column("empresa", "conecta_digitando")
