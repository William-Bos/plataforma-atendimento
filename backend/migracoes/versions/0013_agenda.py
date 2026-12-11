"""Horários e reservas da agenda.

Revision ID: 0013
Revises: 0012
"""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"


def upgrade() -> None:
    op.create_table(
        "horario_agenda",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("recurso", sa.String(100), nullable=False),
        sa.Column("inicio", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fim", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index("ix_horario_agenda_inicio", "horario_agenda", ["inicio"])
    op.create_table(
        "reserva_agenda",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("horario_id", sa.Integer(), sa.ForeignKey("horario_agenda.id"), nullable=False),
        sa.Column("contato_id", sa.Integer(), sa.ForeignKey("contato.id"), nullable=False),
        sa.Column("conversa_id", sa.Integer(), sa.ForeignKey("conversa.id", ondelete="SET NULL")),
        sa.Column("criada_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cancelada_em", sa.DateTime(timezone=True)),
    )
    op.create_index("uq_reserva_agenda_ativa", "reserva_agenda", ["horario_id"],
                    unique=True, postgresql_where=sa.text("cancelada_em IS NULL"))


def downgrade() -> None:
    op.drop_table("reserva_agenda")
    op.drop_table("horario_agenda")
