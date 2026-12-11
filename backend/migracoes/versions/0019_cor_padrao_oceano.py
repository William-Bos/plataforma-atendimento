"""Troca as cores padrão antigas pela do tema Oceano (quem escolheu outra cor não é alterado)

Revision ID: 0019
Revises: 0018
"""

import sqlalchemy as sa
from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(sa.text("UPDATE empresa SET cor_primaria = '#0e8f9a' WHERE cor_primaria IN ('#0f766e', '#4f46e5')"))


def downgrade() -> None:
    pass
