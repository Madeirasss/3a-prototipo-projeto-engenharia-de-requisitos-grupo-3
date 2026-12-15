"""Testes de aceitação para RF-09 (Pseudónimo estável da fonte), RNF-05, RD-03, RL-03.

Critério RF-09: dois conteúdos da mesma fonte recebem o mesmo pseudónimo; a inspeção
da BD, dos logs e do registo de auditoria não encontra identidade real.
"""

import logging
import re
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.models.fonte import Fonte
from app.models.utilizador import Utilizador
from app.seed import gerar_imagem_sintetica_bytes
from tests.conftest import autenticar_header


def test_rf09_dois_conteudos_mesma_fonte_mesmo_pseudonimo(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-09: dois conteúdos associados à mesma fonte recebem exatamente o mesmo pseudónimo estável."""
    headers = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    agora = datetime.now(UTC).isoformat()

    # Cria nova fonte confidencial (gera pseudónimo Fonte-XXXX)
    r_fonte = client.post("/api/fontes", headers=headers, json={"nivel_risco": "alto"})
    assert r_fonte.status_code == 201
    fonte = r_fonte.json()
    assert re.fullmatch(r"Fonte-[0-9A-F]{4,6}", fonte["pseudonimo"])
    assert fonte["nivel_risco"] == "alto"

    # Submete 2 conteúdos distintos ligados à mesma fonte
    img1 = gerar_imagem_sintetica_bytes(etiqueta="FONTE-1")
    img2 = gerar_imagem_sintetica_bytes(etiqueta="FONTE-2")

    c1 = client.post(
        "/api/conteudos",
        headers=headers,
        files={"ficheiro": ("foto_real_f1.jpg", img1, "image/jpeg")},
        data={
            "titulo": "Envio 1 da fonte",
            "tipo_media": "imagem",
            "data_captacao": agora,
            "local_captacao": "Zona confidencial 1",
            "fonte_id": fonte["id"],
        },
    )
    c2 = client.post(
        "/api/conteudos",
        headers=headers,
        files={"ficheiro": ("foto_real_f2.jpg", img2, "image/jpeg")},
        data={
            "titulo": "Envio 2 da fonte",
            "tipo_media": "imagem",
            "data_captacao": agora,
            "local_captacao": "Zona confidencial 2",
            "fonte_id": fonte["id"],
        },
    )
    assert c1.status_code == 201
    assert c2.status_code == 201
    assert c1.json()["conteudo"]["fonte"]["pseudonimo"] == fonte["pseudonimo"]
    assert c2.json()["conteudo"]["fonte"]["pseudonimo"] == fonte["pseudonimo"]


def test_rf09_modelo_e_api_nao_possuem_campo_identidade_real(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RD-03 / RNF-05: a tabela fontes não tem colunas de identidade real e a API recusa campos extra."""
    colunas = {col.key for col in inspect(Fonte).column_attrs}
    assert colunas == {"id", "pseudonimo", "nivel_risco", "criado_em"}

    colunas_proibidas = {"nome", "identidade", "email", "telefone", "contacto", "morada", "nif", "bi"}
    assert colunas.isdisjoint(colunas_proibidas)

    # API rejeita explicitamente tentativas de enviar identidade real (extra="forbid")
    headers = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    resp = client.post(
        "/api/fontes",
        headers=headers,
        json={"nivel_risco": "alto", "nome_real": "João Confidencial"},
    )
    assert resp.status_code == 422


def test_rf09_varrimento_bd_logs_auditoria_sem_identidade_real(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """RF-09 / RNF-05: varre TODAS as tabelas da BD, auditoria e logs garantindo zero identidade de fonte."""
    caplog.set_level(logging.DEBUG)
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_admin = autenticar_header(client, utilizadores_demo["administrador"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)

    img = gerar_imagem_sintetica_bytes(etiqueta="VARRIMENTO-RNF05")
    resp = client.post(
        "/api/conteudos",
        headers=h_forn,
        files={"ficheiro": ("foto_real_sigilo.jpg", img, "image/jpeg")},
        data={
            "titulo": "Envio sob proteção de fonte",
            "tipo_media": "imagem",
            "data_captacao": datetime.now(UTC).isoformat(),
            "local_captacao": "Local reservado",
            "criar_nova_fonte": "true",
            "nivel_risco_fonte": "alto",
        },
    )
    assert resp.status_code == 201
    cid = resp.json()["conteudo"]["id"]
    pseudonimo = resp.json()["conteudo"]["fonte"]["pseudonimo"]

    # Verificador abre vista; Administrador é bloqueado de aceder a conteúdos (RF-31)
    assert client.post(f"/api/conteudos/{cid}/abrir-verificacao", headers=h_verif).status_code == 200
    assert client.get("/api/conteudos", headers=h_admin).status_code == 403
    assert client.get(f"/api/conteudos/{cid}", headers=h_admin).status_code == 403

    # 1. Varrimento de esquema de todas as tabelas da BD (nenhuma coluna de identidade de fonte)
    colunas_bd = db_session.execute(
        text(
            "SELECT table_name, column_name FROM information_schema.columns "
            "WHERE table_schema = 'public'"
        )
    ).all()
    for tabela, coluna in colunas_bd:
        assert "identidade_fonte" not in coluna.lower()
        if tabela == "fontes":
            assert coluna in {"id", "pseudonimo", "nivel_risco", "criado_em"}

    # 2. Varrimento da tabela fontes: apenas pseudónimo Fonte-XXXX
    linhas_fontes = db_session.execute(text("SELECT pseudonimo, nivel_risco FROM fontes")).all()
    assert len(linhas_fontes) == 1
    assert linhas_fontes[0][0] == pseudonimo

    # 3. Varrimento da trilha de auditoria e logs: nunca registam pseudónimo ou identidade de fonte
    linhas_auditoria = db_session.execute(text("SELECT acao, detalhes::text FROM auditoria")).all()
    texto_auditoria = " ".join(f"{a} {d}" for a, d in linhas_auditoria)
    assert "identidade_real" not in texto_auditoria.lower()
    assert pseudonimo not in texto_auditoria

    texto_logs = "\n".join(rec.getMessage() for rec in caplog.records)
    assert "identidade_real" not in texto_logs.lower()
