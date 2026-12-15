"""Esquema inicial completo da base de dados GIC (PostgreSQL).

Rastreabilidade: RD-01..RD-09, Secção 2.4, Secção 4.1, RF-01..RF-33.

Revision ID: 0001_esquema_inicial
Revises: None
Create Date: 2026-11-27 12:50:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_esquema_inicial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "utilizadores",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("nome", sa.String(160), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("perfil", sa.String(40), nullable=False),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("pseudonimizado", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("tentativas_falhadas", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("bloqueado_ate", sa.DateTime(timezone=True), nullable=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "perfil IN ('fornecedor','editor_imagem','verificador','editor_responsavel',"
            "'administrador','arquivo','direcao')",
            name="ck_utilizadores_perfil",
        ),
    )
    op.create_index("ix_utilizadores_email", "utilizadores", ["email"], unique=True)

    op.create_table(
        "sessoes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "utilizador_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("utilizadores.id"),
            nullable=False,
        ),
        sa.Column("token_jti", sa.String(64), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ultima_atividade_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expira_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ativa", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.create_index("ix_sessoes_utilizador_id", "sessoes", ["utilizador_id"])
    op.create_index("ix_sessoes_token_jti", "sessoes", ["token_jti"], unique=True)

    # RD-03 / RNF-05: Tabela fontes estritamente sem campos de identidade real
    op.create_table(
        "fontes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("pseudonimo", sa.String(32), nullable=False),
        sa.Column("nivel_risco", sa.String(20), nullable=False, server_default="medio"),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("nivel_risco IN ('baixo','medio','alto')", name="ck_fontes_risco"),
    )
    op.create_index("ix_fontes_pseudonimo", "fontes", ["pseudonimo"], unique=True)

    op.create_table(
        "conteudos",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("titulo", sa.String(255), nullable=False),
        sa.Column("nome_ficheiro_original", sa.String(255), nullable=False),
        sa.Column("caminho_ficheiro", sa.String(512), nullable=False),
        sa.Column(
            "armazenado_em_cofre", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("tipo_media", sa.String(20), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=False),
        sa.Column("tamanho_bytes", sa.BigInteger(), nullable=False),
        sa.Column("hash_sha256", sa.String(64), nullable=False),
        sa.Column("data_captacao", sa.DateTime(timezone=True), nullable=False),
        sa.Column("local_captacao", sa.String(255), nullable=False),
        sa.Column("local_geral", sa.String(120), nullable=True),
        sa.Column("origem_declarada", sa.String(30), nullable=False, server_default="nao_declarada"),
        sa.Column("ferramenta_declarada", sa.String(120), nullable=True),
        sa.Column("operacoes_previas_declaradas", sa.Text(), nullable=True),
        sa.Column("estado", sa.String(40), nullable=False, server_default="Recebido"),
        sa.Column("suspeito", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "bloqueado_por_propagacao",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("motivo_bloqueio", sa.Text(), nullable=True),
        sa.Column(
            "bloqueado_por_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("utilizadores.id"),
            nullable=True,
        ),
        sa.Column("bloqueado_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "fonte_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("fontes.id"),
            nullable=True,
        ),
        sa.Column(
            "submetido_por_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("utilizadores.id"),
            nullable=False,
        ),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "tipo_media IN ('imagem','video','audio','texto')", name="ck_conteudos_tipo_media"
        ),
        sa.CheckConstraint(
            "origem_declarada IN ('captado','alterado_ia','gerado_ia','nao_declarada')",
            name="ck_conteudos_origem",
        ),
        sa.CheckConstraint(
            "estado IN ('Recebido','Em análise IA','Análise pendente',"
            "'Pendente de verificação','Em verificação','Devolvido ao fornecedor',"
            "'Aprovado','Rejeitado','Em edição','Publicado','Arquivado','Bloqueado')",
            name="ck_conteudos_estado",
        ),
    )
    op.create_index("ix_conteudos_hash_sha256", "conteudos", ["hash_sha256"], unique=True)
    op.create_index("ix_conteudos_estado", "conteudos", ["estado"])
    op.create_index("ix_conteudos_fonte_id", "conteudos", ["fonte_id"])
    op.create_index("ix_conteudos_submetido_por_id", "conteudos", ["submetido_por_id"])

    op.create_table(
        "operacoes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "conteudo_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("conteudos.id"),
            nullable=False,
        ),
        sa.Column("ordem", sa.Integer(), nullable=False),
        sa.Column("tipo", sa.String(40), nullable=False),
        sa.Column(
            "autor_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("utilizadores.id"),
            nullable=True,
        ),
        sa.Column("autor_sistema", sa.String(80), nullable=True),
        sa.Column("data_hora", sa.DateTime(timezone=True), nullable=False),
        sa.Column("detalhes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("hash_antes", sa.String(64), nullable=True),
        sa.Column("hash_depois", sa.String(64), nullable=True),
        sa.Column(
            "registo_anterior_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("operacoes.id"),
            nullable=True,
        ),
        sa.Column("hash_anterior", sa.String(64), nullable=True),
        sa.Column("hash_registo", sa.String(64), nullable=False),
        sa.Column("assinatura", sa.Text(), nullable=False),
    )
    op.create_index("ix_operacoes_conteudo_id", "operacoes", ["conteudo_id"])

    op.create_table(
        "derivacoes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "origem_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("conteudos.id"),
            nullable=False,
        ),
        sa.Column(
            "derivado_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("conteudos.id"),
            nullable=False,
        ),
        sa.Column(
            "operacao_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("operacoes.id"),
            nullable=True,
        ),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("origem_id", "derivado_id", name="uq_derivacao_origem_derivado"),
    )
    op.create_index("ix_derivacoes_origem_id", "derivacoes", ["origem_id"])
    op.create_index("ix_derivacoes_derivado_id", "derivacoes", ["derivado_id"])

    op.create_table(
        "analises_ia",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "conteudo_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("conteudos.id"),
            nullable=False,
        ),
        sa.Column("probabilidade_ia", sa.Float(), nullable=False),
        sa.Column("limiar_aplicado", sa.Float(), nullable=False),
        sa.Column("classificacao", sa.String(20), nullable=False),
        sa.Column(
            "conteudo_sensivel", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("modelo_nome", sa.String(180), nullable=False),
        sa.Column("modelo_versao", sa.String(80), nullable=False),
        sa.Column("detalhes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("duracao_ms", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("analisado_em", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_analises_ia_conteudo_id", "analises_ia", ["conteudo_id"])

    op.create_table(
        "incoerencias",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "conteudo_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("conteudos.id"),
            nullable=False,
        ),
        sa.Column("tipo", sa.String(40), nullable=False),
        sa.Column("gravidade", sa.String(20), nullable=False, server_default="aviso"),
        sa.Column("descricao", sa.Text(), nullable=False),
        sa.Column("resolvida", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("explicacao_resolucao", sa.Text(), nullable=True),
        sa.Column(
            "resolvida_por_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("utilizadores.id"),
            nullable=True,
        ),
        sa.Column("detetada_em", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_incoerencias_conteudo_id", "incoerencias", ["conteudo_id"])

    op.create_table(
        "pecas",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("titulo", sa.String(255), nullable=False),
        sa.Column("descricao", sa.Text(), nullable=True),
        sa.Column("estado", sa.String(20), nullable=False, server_default="rascunho"),
        sa.Column(
            "responsavel_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("utilizadores.id"),
            nullable=False,
        ),
        sa.Column(
            "autorizado_por_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("utilizadores.id"),
            nullable=True,
        ),
        sa.Column("publicado_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_pecas_estado", "pecas", ["estado"])
    op.create_index("ix_pecas_responsavel_id", "pecas", ["responsavel_id"])

    op.create_table(
        "peca_conteudos",
        sa.Column(
            "peca_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("pecas.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "conteudo_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("conteudos.id"),
            primary_key=True,
        ),
        sa.Column("direto", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("associado_em", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_peca_conteudos_conteudo_id", "peca_conteudos", ["conteudo_id"])

    op.create_table(
        "peca_participantes",
        sa.Column(
            "peca_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("pecas.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "utilizador_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("utilizadores.id"),
            primary_key=True,
        ),
    )
    op.create_index("ix_peca_participantes_utilizador_id", "peca_participantes", ["utilizador_id"])

    op.create_table(
        "resumos_publicos",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "conteudo_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("conteudos.id"),
            nullable=False,
        ),
        sa.Column(
            "peca_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("pecas.id"),
            nullable=True,
        ),
        sa.Column("origem_geral", sa.String(255), nullable=False),
        sa.Column("operacoes_gerais", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("indicacao_ia", sa.String(80), nullable=False),
        sa.Column("organizacao_responsavel", sa.String(255), nullable=False),
        sa.Column("regiao_geral", sa.String(120), nullable=True),
        sa.Column("gerado_em", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_resumos_publicos_conteudo_id", "resumos_publicos", ["conteudo_id"], unique=True)

    op.create_table(
        "auditoria",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("data_hora", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "utilizador_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("utilizadores.id"),
            nullable=True,
        ),
        sa.Column("perfil", sa.String(50), nullable=True),
        sa.Column("acao", sa.String(80), nullable=False),
        sa.Column("recurso", sa.String(180), nullable=True),
        sa.Column("resultado", sa.String(32), nullable=False),
        sa.Column("detalhes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("ip_origem", sa.String(64), nullable=True),
    )
    op.create_index("ix_auditoria_data_hora", "auditoria", ["data_hora"])
    op.create_index("ix_auditoria_utilizador_id", "auditoria", ["utilizador_id"])
    op.create_index("ix_auditoria_acao", "auditoria", ["acao"])

    op.create_table(
        "configuracoes_sistema",
        sa.Column("chave", sa.String(80), primary_key=True),
        sa.Column("valor", sa.Text(), nullable=False),
        sa.Column("descricao", sa.Text(), nullable=False),
        sa.Column(
            "atualizado_por_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("utilizadores.id"),
            nullable=True,
        ),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "notificacoes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "destinatario_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("utilizadores.id"),
            nullable=False,
        ),
        sa.Column("tipo", sa.String(64), nullable=False),
        sa.Column("titulo", sa.String(200), nullable=False),
        sa.Column("mensagem", sa.Text(), nullable=False),
        sa.Column("conteudo_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("peca_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("lida", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_notificacoes_destinatario_id", "notificacoes", ["destinatario_id"])
    op.create_index("ix_notificacoes_criado_em", "notificacoes", ["criado_em"])


def downgrade() -> None:
    op.drop_table("notificacoes")
    op.drop_table("configuracoes_sistema")
    op.drop_table("auditoria")
    op.drop_table("resumos_publicos")
    op.drop_table("peca_participantes")
    op.drop_table("peca_conteudos")
    op.drop_table("pecas")
    op.drop_table("incoerencias")
    op.drop_table("analises_ia")
    op.drop_table("derivacoes")
    op.drop_table("operacoes")
    op.drop_table("conteudos")
    op.drop_table("fontes")
    op.drop_table("sessoes")
    op.drop_table("utilizadores")
