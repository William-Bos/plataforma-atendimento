"""Papéis com permissões e tempo de sessão por inatividade

Revision ID: 0018
Revises: 0017
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

PADRAO = [
    ("Atendente", "Atende as próprias conversas e as das suas filas", []),
    ("Supervisor", "Acompanha todas as conversas e os relatórios", ["conversas_todas", "relatorios", "agenda"]),
    ("Administrador de conteúdo", "Cuida da IA, da base de conhecimento e das automações",
     ["ia", "conhecimento", "automacoes"]),
]


def upgrade() -> None:
    papel = op.create_table(
        "papel",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nome", sa.String(80), nullable=False, unique=True),
        sa.Column("descricao", sa.String(200), nullable=False, server_default=""),
        sa.Column("permissoes", sa.JSON(), nullable=False),
    )
    op.bulk_insert(papel, [{"nome": n, "descricao": d, "permissoes": json.loads(json.dumps(p))} for n, d, p in PADRAO])
    op.add_column("usuario", sa.Column("papel_id", sa.Integer(), sa.ForeignKey("papel.id", ondelete="SET NULL")))
    op.add_column("usuario", sa.Column("sessao_minutos", sa.Integer()))
    op.add_column("sessao_login", sa.Column("ultimo_uso_em", sa.DateTime(timezone=True)))
    op.add_column("empresa", sa.Column("inatividade_minutos", sa.Integer(), nullable=False, server_default="30"))


def downgrade() -> None:
    op.drop_column("empresa", "inatividade_minutos")
    op.drop_column("sessao_login", "ultimo_uso_em")
    op.drop_column("usuario", "sessao_minutos")
    op.drop_column("usuario", "papel_id")
    op.drop_table("papel")
