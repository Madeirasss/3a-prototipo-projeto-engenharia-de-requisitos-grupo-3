"""Adiciona unicidade a cada ordem da cadeia de operações.

Revision ID: 0002_unicidade_ordem_operacao
Revises: 0001_esquema_inicial
"""

from alembic import op


revision = "0002_unicidade_ordem_operacao"
down_revision = "0001_esquema_inicial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Repara apenas duplicados exatos criados por submeter/abrir duas vezes na
    # mesma operação. Não altera hashes, assinaturas, ordens nem remove dados distintos.
    op.execute(
        """
        WITH duplicados AS (
            SELECT
                id,
                FIRST_VALUE(id) OVER (
                    PARTITION BY
                        conteudo_id,
                        ordem,
                        tipo,
                        autor_id,
                        autor_sistema,
                        data_hora,
                        detalhes,
                        hash_antes,
                        hash_depois,
                        registo_anterior_id,
                        hash_anterior,
                        hash_registo,
                        assinatura
                    ORDER BY id
                ) AS id_a_manter
            FROM operacoes
        ),
        ligacoes AS (
            SELECT DISTINCT d.id AS id_remover, d.id_a_manter
            FROM duplicados d
            WHERE d.id <> d.id_a_manter
        )
        UPDATE operacoes
        SET registo_anterior_id = ligacoes.id_a_manter
        FROM ligacoes
        WHERE operacoes.registo_anterior_id = ligacoes.id_remover
        """
    )
    op.execute(
        """
        WITH duplicados AS (
            SELECT
                id,
                FIRST_VALUE(id) OVER (
                    PARTITION BY
                        conteudo_id,
                        ordem,
                        tipo,
                        autor_id,
                        autor_sistema,
                        data_hora,
                        detalhes,
                        hash_antes,
                        hash_depois,
                        registo_anterior_id,
                        hash_anterior,
                        hash_registo,
                        assinatura
                    ORDER BY id
                ) AS id_a_manter
            FROM operacoes
        )
        DELETE FROM operacoes
        WHERE id IN (
            SELECT id
            FROM duplicados
            WHERE id <> id_a_manter
        )
        """
    )
    op.create_unique_constraint(
        "uq_operacoes_conteudo_ordem",
        "operacoes",
        ["conteudo_id", "ordem"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_operacoes_conteudo_ordem",
        "operacoes",
        type_="unique",
    )
