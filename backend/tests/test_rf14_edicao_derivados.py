"""Testes de aceitação para RF-14 (Registar operação e criar derivados) e RF-15 (Recusar operação).

Critério RF-14: registar um recorte sobre um conteúdo aprovado cria uma operação com hash
antes e depois e um conteúdo derivado ligado ao original, em Pendente de verificação.
"""

import io
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.conteudo import Derivacao
from app.models.enums import EstadoConteudo, TipoIncoerencia, TipoOperacao
from app.models.incoerencia import Incoerencia
from app.models.utilizador import Utilizador
from app.seed import gerar_imagem_sintetica_bytes
from tests.conftest import autenticar_header


def _submeter_e_aprovar(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
    etiqueta: str,
) -> tuple[str, str]:
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)
    img = gerar_imagem_sintetica_bytes(largura=400, altura=300, etiqueta=etiqueta)
    r = client.post(
        "/api/conteudos",
        headers=h_forn,
        files={"ficheiro": (f"foto_real_{etiqueta.lower()}.jpg", img, "image/jpeg")},
        data={
            "titulo": f"Imagem {etiqueta}",
            "tipo_media": "imagem",
            "data_captacao": datetime.now(UTC).isoformat(),
            "local_captacao": "Funchal",
            "local_geral": "Madeira",
            "origem_declarada": "captado",
        },
    )
    assert r.status_code == 201
    cid = r.json()["conteudo"]["id"]
    h_orig = r.json()["conteudo"]["hash_sha256"]
    ap = client.post(
        f"/api/conteudos/{cid}/parecer",
        headers=h_verif,
        json={"decisao": "aprovar"},
    )
    assert ap.status_code == 200
    return cid, h_orig


def test_rf14_recorte_pillow_cria_operacao_hash_e_derivado_pendente(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-14: recorte sobre conteúdo Aprovado cria operação (hash antes/depois) e derivado Pendente."""
    cid, hash_orig = _submeter_e_aprovar(client, utilizadores_demo, "RECORTE-RF14")
    h_editor = autenticar_header(client, utilizadores_demo["editor_imagem"].email)

    resp = client.post(
        f"/api/conteudos/{cid}/operacoes",
        headers=h_editor,
        data={
            "tipo_operacao": TipoOperacao.RECORTE.value,
            "descricao": "Recorte para destaque de capa",
            "titulo_derivado": "Destaque recortado",
            "crop_x": "20",
            "crop_y": "20",
            "crop_w": "200",
            "crop_h": "150",
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["conteudo_original"]["estado"] == EstadoConteudo.APROVADO.value
    assert body["conteudo_derivado"] is not None
    assert body["conteudo_derivado"]["estado"] == EstadoConteudo.PENDENTE_VERIFICACAO.value

    op = body["operacao"]
    assert op["tipo"] == TipoOperacao.RECORTE.value
    assert op["hash_antes"] == hash_orig
    assert op["hash_depois"] == body["conteudo_derivado"]["hash_sha256"]
    assert op["hash_antes"] != op["hash_depois"]

    # Verifica ligação «deriva de» na BD (RD-05)
    deriv_id = body["conteudo_derivado"]["id"]
    ligacao = db_session.execute(
        select(Derivacao).where(Derivacao.origem_id == cid, Derivacao.derivado_id == deriv_id)
    ).scalar_one_or_none()
    assert ligacao is not None

    # Verifica dimensões reais da imagem recortada pelo Pillow
    dl = client.get(f"/api/conteudos/{deriv_id}/ficheiro", headers=h_editor)
    assert dl.status_code == 200
    with Image.open(io.BytesIO(dl.content)) as im_rec:
        assert im_rec.size == (200, 150)


def test_rf14_edicao_apenas_metadados_regressa_a_pendente(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-14 / Secção 2.4: operação só de metadados devolve o conteúdo a Pendente de verificação."""
    cid, _ = _submeter_e_aprovar(client, utilizadores_demo, "METADADOS-RF14")
    h_editor = autenticar_header(client, utilizadores_demo["editor_imagem"].email)

    resp = client.post(
        f"/api/conteudos/{cid}/operacoes",
        headers=h_editor,
        data={
            "tipo_operacao": TipoOperacao.METADADOS.value,
            "descricao": "Correção da legenda geral",
            "novo_local_geral": "Funchal, Madeira",
        },
    )
    assert resp.status_code == 200
    assert resp.json()["conteudo_derivado"] is None
    assert resp.json()["conteudo_original"]["estado"] == EstadoConteudo.PENDENTE_VERIFICACAO.value


def test_rf15_recusa_operacao_sem_acesso_e_sobre_bloqueado_assinalando_incoerencia(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-15: recusa edição por perfil sem acesso (403) e sobre conteúdo bloqueado (409) registando incoerência."""
    cid, _ = _submeter_e_aprovar(client, utilizadores_demo, "RF15-GUARD")
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)
    h_editor = autenticar_header(client, utilizadores_demo["editor_imagem"].email)

    # Fornecedor tenta registar operação de edição -> 403 + Incoerencia(ACESSO_NAO_AUTORIZADO)
    r_sem_acesso = client.post(
        f"/api/conteudos/{cid}/operacoes",
        headers=h_forn,
        data={"tipo_operacao": TipoOperacao.AJUSTE.value},
    )
    assert r_sem_acesso.status_code == 403
    inc_acesso = db_session.execute(
        select(Incoerencia).where(
            Incoerencia.conteudo_id == cid,
            Incoerencia.tipo == TipoIncoerencia.ACESSO_NAO_AUTORIZADO,
        )
    ).scalars().all()
    assert len(inc_acesso) == 1

    # Invalida conteúdo e tenta editar como editor_imagem -> 409 + Incoerencia(TENTATIVA_CONTEUDO_BLOQUEADO)
    inv = client.post(
        f"/api/conteudos/{cid}/invalidar",
        headers=h_verif,
        json={"motivo": "Conteúdo falso detetado", "confirmacao": True},
    )
    assert inv.status_code == 200

    r_bloq = client.post(
        f"/api/conteudos/{cid}/operacoes",
        headers=h_editor,
        data={"tipo_operacao": TipoOperacao.AJUSTE.value},
    )
    assert r_bloq.status_code == 409
    inc_bloq = db_session.execute(
        select(Incoerencia).where(
            Incoerencia.conteudo_id == cid,
            Incoerencia.tipo == TipoIncoerencia.TENTATIVA_CONTEUDO_BLOQUEADO,
        )
    ).scalars().all()
    assert len(inc_bloq) == 1
