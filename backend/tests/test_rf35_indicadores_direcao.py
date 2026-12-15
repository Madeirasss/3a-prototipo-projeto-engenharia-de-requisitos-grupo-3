"""Testes de RF-35: indicadores agregados e acesso exclusivo da Direção."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.conteudo import Conteudo
from app.models.enums import (
    EstadoConteudo,
    EstadoPeca,
    OrigemDeclarada,
    TipoMedia,
    TipoOperacao,
)
from app.models.operacao import Operacao
from app.models.peca import Peca, PecaConteudo
from app.models.utilizador import Utilizador
from tests.conftest import autenticar_header


def _criar_publicacao(
    db: Session,
    *,
    autor: Utilizador,
    responsavel: Utilizador,
    hash_prefixo: str,
    origem: OrigemDeclarada,
    submetida_em: datetime,
    parecer_em: datetime,
    publicada_em: datetime,
) -> None:
    conteudo = Conteudo(
        titulo=f"Conteúdo privado {hash_prefixo}",
        nome_ficheiro_original=f"{hash_prefixo}.jpg",
        caminho_ficheiro=f"{hash_prefixo}.jpg",
        tipo_media=TipoMedia.IMAGEM,
        mime_type="image/jpeg",
        tamanho_bytes=100,
        hash_sha256=hash_prefixo * 64,
        data_captacao=submetida_em,
        local_captacao="Local privado",
        local_geral="Madeira",
        origem_declarada=origem,
        estado=EstadoConteudo.PUBLICADO,
        submetido_por_id=autor.id,
        criado_em=submetida_em,
        atualizado_em=publicada_em,
    )
    peca = Peca(
        titulo=f"Peça privada {hash_prefixo}",
        estado=EstadoPeca.PUBLICADA,
        responsavel_id=responsavel.id,
        autorizado_por_id=responsavel.id,
        publicado_em=publicada_em,
        criado_em=submetida_em,
    )
    db.add_all([conteudo, peca])
    db.flush()
    db.add(PecaConteudo(peca_id=peca.id, conteudo_id=conteudo.id, direto=True))
    db.add_all(
        [
            Operacao(
                conteudo_id=conteudo.id,
                ordem=1,
                tipo=TipoOperacao.SUBMISSAO,
                autor_id=autor.id,
                data_hora=submetida_em,
                hash_registo=uuid.uuid4().hex + uuid.uuid4().hex,
                assinatura="assinatura-de-teste",
            ),
            Operacao(
                conteudo_id=conteudo.id,
                ordem=2,
                tipo=TipoOperacao.ABERTURA_VERIFICACAO,
                autor_id=responsavel.id,
                data_hora=submetida_em + timedelta(hours=1),
                hash_registo=uuid.uuid4().hex + uuid.uuid4().hex,
                assinatura="assinatura-de-teste",
            ),
            Operacao(
                conteudo_id=conteudo.id,
                ordem=3,
                tipo=TipoOperacao.PARECER_APROVADO,
                autor_id=responsavel.id,
                data_hora=parecer_em,
                hash_registo=uuid.uuid4().hex + uuid.uuid4().hex,
                assinatura="assinatura-de-teste",
            ),
        ]
    )


def test_rf35_indicadores_agregados_e_filtrados_por_periodo(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """Calcula adoção e tempos sem devolver dados individuais ou registos fora do período."""
    agora = datetime.now(UTC)
    _criar_publicacao(
        db_session,
        autor=utilizadores_demo["fornecedor1"],
        responsavel=utilizadores_demo["editor_responsavel"],
        hash_prefixo="a",
        origem=OrigemDeclarada.CAPTADO,
        submetida_em=agora - timedelta(hours=20),
        parecer_em=agora - timedelta(hours=18),
        publicada_em=agora - timedelta(hours=12),
    )
    _criar_publicacao(
        db_session,
        autor=utilizadores_demo["fornecedor1"],
        responsavel=utilizadores_demo["editor_responsavel"],
        hash_prefixo="b",
        origem=OrigemDeclarada.NAO_DECLARADA,
        submetida_em=agora - timedelta(hours=16),
        parecer_em=agora - timedelta(hours=12),
        publicada_em=agora - timedelta(hours=4),
    )
    _criar_publicacao(
        db_session,
        autor=utilizadores_demo["fornecedor1"],
        responsavel=utilizadores_demo["editor_responsavel"],
        hash_prefixo="c",
        origem=OrigemDeclarada.CAPTADO,
        submetida_em=agora - timedelta(days=40),
        parecer_em=agora - timedelta(days=39),
        publicada_em=agora - timedelta(days=38),
    )
    db_session.commit()

    resposta = client.get(
        "/api/direcao/indicadores?periodo_dias=30",
        headers=autenticar_header(client, utilizadores_demo["direcao"].email),
    )

    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["periodo_dias"] == 30
    assert dados["conteudos"]["total_submissoes"] == 2
    assert dados["adocao"]["pecas_publicadas"] == 2
    assert dados["adocao"]["pecas_publicadas_com_origem"] == 1
    assert dados["adocao"]["percentagem_adocao"] == 50.0
    assert dados["desempenho"]["tempo_medio_verificacao_segundos"] == 5400.0
    assert dados["desempenho"]["tempo_medio_submissao_publicacao_horas"] == 10.0
    assert "titulo" not in resposta.text
    assert "email" not in resposta.text


def test_rf35_acesso_exclusivo_da_direcao(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """A API de indicadores exige perfil Direção e valida o período."""
    assert client.get("/api/direcao/indicadores").status_code == 401

    headers_admin = autenticar_header(client, utilizadores_demo["administrador"].email)
    assert client.get("/api/direcao/indicadores", headers=headers_admin).status_code == 403
    assert (
        client.get(
            "/api/direcao/indicadores?periodo_dias=0",
            headers=autenticar_header(client, utilizadores_demo["direcao"].email),
        ).status_code
        == 422
    )
