"""Remove incoerências duplicadas e impede novas duplicações por tipo.

Revision ID: 0003_unicidade_incoerencia
Revises: 0002_unicidade_ordem_operacao
"""

from alembic import op


revision = "0003_unicidade_incoerencia"
down_revision = "0002_unicidade_ordem_operacao"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        DELETE FROM incoerencias
        WHERE id NOT IN (
            SELECT DISTINCT ON (conteudo_id, tipo) id
            FROM incoerencias
            ORDER BY conteudo_id, tipo, detetada_em, id
        )
        """
    )
    op.create_unique_constraint(
        "uq_incoerencias_conteudo_tipo",
        "incoerencias",
        ["conteudo_id", "tipo"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_incoerencias_conteudo_tipo",
        "incoerencias",
        type_="unique",
    )
