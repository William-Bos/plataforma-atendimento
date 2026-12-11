"""Seleção de modelo de reserva.

Revision ID: 0011
Revises: 0010
"""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"


def upgrade() -> None:
    op.add_column("assistente_ia", sa.Column("reserva_id", sa.Integer()))
    op.create_foreign_key(
        "fk_assistente_reserva", "assistente_ia", "assistente_ia", ["reserva_id"], ["id"], ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_assistente_reserva", "assistente_ia", type_="foreignkey")
    op.drop_column("assistente_ia", "reserva_id")
