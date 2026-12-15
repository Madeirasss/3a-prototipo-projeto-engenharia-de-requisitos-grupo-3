"""Testes de aceitação para RF-01 (Submeter conteúdo), RF-02 (E1), RF-03 (E3), RF-04 (E4), RNF-06.

Critério RF-01: submeter uma imagem e um vídeo de teste devolve identificador único e estado
Recebido; o hash guardado coincide com o calculado externamente; existe um 1.º registo
com autor, data e origem.
"""

import hashlib
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.ai import DetetorFake, definir_detetor_ia_override
from app.models.conteudo import Conteudo
from app.models.enums import EstadoConteudo, TipoOperacao
from app.models.operacao import Operacao
from app.models.sistema import Auditoria
from app.models.utilizador import Utilizador
from app.seed import gerar_imagem_sintetica_bytes, gerar_video_sintetico_mp4_bytes
from tests.conftest import autenticar_header


def test_rf01_submeter_imagem_e_video_hash_e_primeiro_registo(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-01: submissão de imagem JPEG e vídeo MP4 gera ID único, Recebido, SHA-256 exato e 1.º registo."""
    headers = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    agora = datetime.now(UTC).isoformat()

    # 1. Submeter imagem sintética JPEG
    img_bytes = gerar_imagem_sintetica_bytes(etiqueta="TESTE-IMG-RF01")
    hash_img_externo = hashlib.sha256(img_bytes).hexdigest()

    resp_img = client.post(
        "/api/conteudos",
        headers=headers,
        files={"ficheiro": ("foto_real_teste.jpg", img_bytes, "image/jpeg")},
        data={
            "titulo": "Foto de terreno sintética",
            "tipo_media": "imagem",
            "data_captacao": agora,
            "local_captacao": "32.6500 N, 16.9080 W",
            "local_geral": "Funchal",
            "origem_declarada": "captado",
        },
    )
    assert resp_img.status_code == 201, resp_img.text
    body_img = resp_img.json()
    assert body_img["duplicado"] is False
    assert body_img["estado_inicial"] == EstadoConteudo.RECEBIDO.value
    assert body_img["conteudo"]["id"]
    assert body_img["conteudo"]["hash_sha256"] == hash_img_externo
    assert body_img["conteudo"]["estado"] == EstadoConteudo.PENDENTE_VERIFICACAO.value

    # Verificar 1.º registo da cadeia na BD (autor, data, origem, assinatura Ed25519)
    ops_img = db_session.execute(
        select(Operacao)
        .where(Operacao.conteudo_id == body_img["conteudo"]["id"])
        .order_by(Operacao.ordem.asc())
    ).scalars().all()
    assert len(ops_img) >= 2  # submissao + analise_ia
    assert ops_img[0].tipo == TipoOperacao.SUBMISSAO
    assert ops_img[0].autor_id == utilizadores_demo["fornecedor1"].id
    assert ops_img[0].data_hora is not None
    assert ops_img[0].detalhes["origem_declarada"] == "captado"
    assert ops_img[0].hash_depois == hash_img_externo
    assert ops_img[0].assinatura

    # 2. Submeter vídeo sintético MP4
    vid_bytes = gerar_video_sintetico_mp4_bytes(frames=6, fps=6)
    hash_vid_externo = hashlib.sha256(vid_bytes).hexdigest()

    resp_vid = client.post(
        "/api/conteudos",
        headers=headers,
        files={"ficheiro": ("video_real_teste.mp4", vid_bytes, "video/mp4")},
        data={
            "titulo": "Vídeo sintético de reportagem",
            "tipo_media": "video",
            "data_captacao": agora,
            "local_captacao": "Cais do Funchal",
            "local_geral": "Madeira",
            "origem_declarada": "captado",
        },
    )
    assert resp_vid.status_code == 201, resp_vid.text
    body_vid = resp_vid.json()
    assert body_vid["estado_inicial"] == EstadoConteudo.RECEBIDO.value
    assert body_vid["conteudo"]["hash_sha256"] == hash_vid_externo
    assert body_vid["conteudo"]["id"] != body_img["conteudo"]["id"]


def test_rf01_e1_recusa_formato_invalido_e_corrompido_sem_criar_registo(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-01 / RF-02 / UC-01 E1: formato inválido ou corrompido é recusado sem criar registo."""
    headers = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    agora = datetime.now(UTC).isoformat()

    # Extensão proibida (.txt)
    resp_txt = client.post(
        "/api/conteudos",
        headers=headers,
        files={"ficheiro": ("notas.txt", b"conteudo textual", "text/plain")},
        data={
            "titulo": "Texto inválido",
            "tipo_media": "imagem",
            "data_captacao": agora,
            "local_captacao": "Funchal",
        },
    )
    assert resp_txt.status_code == 400
    assert "motivo" in resp_txt.json()["detail"]

    # Ficheiro .jpg com bytes inválidos (corrompido / falsificado)
    resp_fake = client.post(
        "/api/conteudos",
        headers=headers,
        files={"ficheiro": ("falso.jpg", b"isto nao e uma imagem jpeg", "image/jpeg")},
        data={
            "titulo": "JPEG falso",
            "tipo_media": "imagem",
            "data_captacao": agora,
            "local_captacao": "Funchal",
        },
    )
    assert resp_fake.status_code == 400
    total = db_session.execute(select(func.count(Conteudo.id))).scalar_one()
    assert total == 0


def test_rf01_e3_deteta_duplicado_por_hash_e_liga_ao_existente(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-01 / RF-03 / UC-01 E3: submeter ficheiro com SHA-256 repetido liga ao existente sem duplicar."""
    headers = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    agora = datetime.now(UTC).isoformat()
    img_bytes = gerar_imagem_sintetica_bytes(etiqueta="DUPLICADO-E3")

    r1 = client.post(
        "/api/conteudos",
        headers=headers,
        files={"ficheiro": ("foto_real_1.jpg", img_bytes, "image/jpeg")},
        data={
            "titulo": "Original",
            "tipo_media": "imagem",
            "data_captacao": agora,
            "local_captacao": "Funchal",
        },
    )
    assert r1.status_code == 201
    r2 = client.post(
        "/api/conteudos",
        headers=headers,
        files={"ficheiro": ("foto_real_copia.jpg", img_bytes, "image/jpeg")},
        data={
            "titulo": "Cópia",
            "tipo_media": "imagem",
            "data_captacao": agora,
            "local_captacao": "Funchal",
        },
    )
    assert r2.status_code == 201
    assert r2.json()["duplicado"] is True
    assert r2.json()["conteudo"]["id"] == r1.json()["conteudo"]["id"]
    assert db_session.execute(select(func.count(Conteudo.id))).scalar_one() == 1


def test_rf01_e4_gravacao_atomica_sem_registos_parciais(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RF-01 / RF-04 / UC-01 E4: falha a meio da gravação faz rollback sem deixar registos nem ficheiros."""
    from app.services import submissao_service

    def _falhar_cadeia(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("Falha simulada na criação do 1.º registo da cadeia")

    monkeypatch.setattr(submissao_service, "acrescentar_operacao", _falhar_cadeia)

    headers = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    img_bytes = gerar_imagem_sintetica_bytes(etiqueta="ROLLBACK-E4")
    resp = client.post(
        "/api/conteudos",
        headers=headers,
        files={"ficheiro": ("foto_real_e4.jpg", img_bytes, "image/jpeg")},
        data={
            "titulo": "Falha atómica",
            "tipo_media": "imagem",
            "data_captacao": datetime.now(UTC).isoformat(),
            "local_captacao": "Funchal",
        },
    )
    assert resp.status_code == 500
    assert db_session.execute(select(func.count(Conteudo.id))).scalar_one() == 0
    assert db_session.execute(select(func.count(Operacao.id))).scalar_one() == 0


def test_rf01_e2_falha_ia_mantem_submissao_em_analise_pendente_e_repete(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-01 / RF-12 / UC-01 E2: falha da IA confirma submissão em «Análise pendente» e permite repetir."""
    headers = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    img_bytes = gerar_imagem_sintetica_bytes(etiqueta="FALHA-IA-E2")

    definir_detetor_ia_override(DetetorFake(simular_falha=True))
    try:
        resp = client.post(
            "/api/conteudos",
            headers=headers,
            files={"ficheiro": ("foto_real_e2.jpg", img_bytes, "image/jpeg")},
            data={
                "titulo": "Submissão sem IA disponível",
                "tipo_media": "imagem",
                "data_captacao": datetime.now(UTC).isoformat(),
                "local_captacao": "Funchal",
            },
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["estado_inicial"] == EstadoConteudo.RECEBIDO.value
        assert body["conteudo"]["estado"] == EstadoConteudo.ANALISE_PENDENTE.value
        cid = body["conteudo"]["id"]
    finally:
        definir_detetor_ia_override(None)

    # Serviço de IA volta a estar disponível -> repetir análise
    resp_re = client.post(f"/api/conteudos/{cid}/reanalisar", headers=headers)
    assert resp_re.status_code == 200
    assert resp_re.json()["estado"] == EstadoConteudo.PENDENTE_VERIFICACAO.value


def test_rf01_rnf06_cofre_cifrado_em_repouso_e_acesso_auditado(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RNF-06 / RD-07: ficheiros do cofre ficam cifrados em repouso em /storage/cofre."""
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)
    img_bytes = gerar_imagem_sintetica_bytes(etiqueta="COFRE-CIFRADO")

    resp = client.post(
        "/api/conteudos",
        headers=h_forn,
        files={"ficheiro": ("sensivel_cofre.jpg", img_bytes, "image/jpeg")},
        data={
            "titulo": "Conteúdo sensível no cofre",
            "tipo_media": "imagem",
            "data_captacao": datetime.now(UTC).isoformat(),
            "local_captacao": "Local protegido",
            "conteudo_sensivel_cofre": "true",
        },
    )
    assert resp.status_code == 201
    cid = resp.json()["conteudo"]["id"]
    c = db_session.get(Conteudo, cid)
    assert c is not None
    assert c.armazenado_em_cofre is True

    # Em disco o ficheiro está cifrado (não coincide com JPEG em claro)
    disco_bytes = Path(c.caminho_ficheiro).read_bytes()
    assert disco_bytes != img_bytes
    assert not disco_bytes.startswith(b"\xff\xd8\xff")
    assert "cofre" in c.caminho_ficheiro

    # Fornecedor não pode abrir cofre diretamente (403); Verificador decifra com sucesso e audita
    assert client.get(f"/api/conteudos/{cid}/ficheiro", headers=h_forn).status_code == 403
    dl = client.get(f"/api/conteudos/{cid}/ficheiro", headers=h_verif)
    assert dl.status_code == 200
    assert dl.content == img_bytes
    audit_cofre = db_session.execute(
        select(Auditoria).where(Auditoria.acao == "acesso_cofre_cifrado")
    ).scalars().all()
    assert len(audit_cofre) == 1
