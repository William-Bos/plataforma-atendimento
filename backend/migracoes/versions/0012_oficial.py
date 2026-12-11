"""Envios e confirmações da Cloud API.

Revision ID: 0012
Revises: 0011
"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"


def upgrade() -> None:
    op.add_column("mensagem", sa.Column("id_envio_externo", sa.String(220)))
    op.create_unique_constraint("uq_mensagem_id_envio_externo", "mensagem", ["id_envio_externo"])
    op.add_column("mensagem", sa.Column("entrega", sa.String(24)))
    op.add_column("mensagem", sa.Column("entrega_atualizada_em", sa.DateTime(timezone=True)))
    op.add_column("mensagem", sa.Column("modelo_envio", sa.JSON()))


def downgrade() -> None:
    op.drop_column("mensagem", "modelo_envio")
    op.drop_column("mensagem", "entrega_atualizada_em")
    op.drop_column("mensagem", "entrega")
    op.drop_constraint("uq_mensagem_id_envio_externo", "mensagem", type_="unique")
    op.drop_column("mensagem", "id_envio_externo")
