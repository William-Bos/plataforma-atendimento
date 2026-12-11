"""Fila de envio e identificação de mensagens externas.

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.drop_index("uq_conversa_aberta", table_name="conversa")
    op.create_index("uq_conversa_aberta", "conversa", ["contato_id", "canal_id"],
                    unique=True, postgresql_where=sa.text("estado <> 'ENCERRADA'"))
    op.add_column("mensagem", sa.Column("id_externo", sa.String(220)))
    op.create_unique_constraint("uq_mensagem_id_externo", "mensagem", ["id_externo"])
    op.add_column("mensagem", sa.Column("envio_pendente", sa.Boolean()))
    op.create_index("ix_mensagem_envio_pendente", "mensagem", ["envio_pendente"])


def downgrade() -> None:
    op.drop_index("ix_mensagem_envio_pendente", table_name="mensagem")
    op.drop_column("mensagem", "envio_pendente")
    op.drop_constraint("uq_mensagem_id_externo", "mensagem", type_="unique")
    op.drop_column("mensagem", "id_externo")
    op.drop_index("uq_conversa_aberta", table_name="conversa")
    op.create_index("uq_conversa_aberta", "conversa", ["contato_id"],
                    unique=True, postgresql_where=sa.text("estado <> 'ENCERRADA'"))
