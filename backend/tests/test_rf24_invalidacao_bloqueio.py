"""Testes de aceitação para RF-24 (Invalidar, bloquear e propagar), RI-05 e RF-26.

Critério RF-24: invalidar um conteúdo com motivo passa-o a Bloqueado, impede a descarga e
marca os derivados como Suspeitos; motivo, autor e data ficam registados.
"""

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.models.enums import EstadoConteudo, TipoOperacao
from app.models.utilizador import Utilizador
from app.seed import gerar_imagem_sintetica_bytes
from tests.conftest import autenticar_header


def test_rf24_invalidar_bloqueia_impede_descarga_propaga_suspeito_e_exige_confirmacao(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-24 / RI-05 / RF-26: confirmação obrigatória, bloqueio imediato, descarga recusada, derivados Suspeitos."""
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)
    h_ed = autenticar_header(client, utilizadores_demo["editor_imagem"].email)
    h_resp = autenticar_header(client, utilizadores_demo["editor_responsavel"].email)

    c_orig = client.post(
        "/api/conteudos",
        headers=h_forn,
        files={
            "ficheiro": (
                "foto_real_inv.jpg",
                gerar_imagem_sintetica_bytes(etiqueta="INV-ORIG"),
                "image/jpeg",
            )
        },
        data={
            "titulo": "Original a invalidar",
            "tipo_media": "imagem",
            "data_captacao": datetime.now(UTC).isoformat(),
            "local_captacao": "Funchal",
            "origem_declarada": "captado",
        },
    ).json()["conteudo"]["id"]

    client.post(f"/api/conteudos/{c_orig}/parecer", headers=h_verif, json={"decisao": "aprovar"})
    c_deriv = client.post(
        f"/api/conteudos/{c_orig}/operacoes",
        headers=h_ed,
        data={
            "tipo_operacao": TipoOperacao.RECORTE.value,
            "crop_x": "10",
            "crop_y": "10",
            "crop_w": "250",
            "crop_h": "180",
        },
    ).json()["conteudo_derivado"]["id"]
    client.post(f"/api/conteudos/{c_deriv}/parecer", headers=h_verif, json={"decisao": "aprovar"})

    # Peça publicada com derivado
    peca = client.post("/api/pecas", headers=h_resp, json={"titulo": "Peça Afetada RF-24"}).json()
    client.post(f"/api/pecas/{peca['id']}/conteudos", headers=h_resp, json={"conteudo_id": c_deriv})
    client.post(f"/api/pecas/{peca['id']}/publicar", headers=h_resp)

    # RI-05: sem confirmação explícita é recusado
    sem_conf = client.post(
        f"/api/conteudos/{c_orig}/invalidar",
        headers=h_verif,
        json={"motivo": "Confirmado como manipulado", "confirmacao": False},
    )
    assert sem_conf.status_code == 409

    # Invalidação válida
    inv = client.post(
        f"/api/conteudos/{c_orig}/invalidar",
        headers=h_verif,
        json={"motivo": "Fotografia confirmada como falsa pela agência.", "confirmacao": True},
    )
    assert inv.status_code == 200
    body = inv.json()
    assert body["conteudo"]["estado"] == EstadoConteudo.BLOQUEADO.value
    assert body["notificacoes_criadas"] >= 1

    # Motivo, autor e data ficam registados
    det = client.get(f"/api/conteudos/{c_orig}", headers=h_verif).json()
    assert det["motivo_bloqueio"] == "Fotografia confirmada como falsa pela agência."
    assert det["bloqueado_por_id"] == str(utilizadores_demo["verificador"].id)
    assert det["bloqueado_em"] is not None

    # Descarga impedida (RF-24)
    assert client.get(f"/api/conteudos/{c_orig}/ficheiro", headers=h_verif).status_code == 403

    # Derivado foi marcado Suspeito e não pode ser reutilizado noutra peça
    det_deriv = client.get(f"/api/conteudos/{c_deriv}", headers=h_verif).json()
    assert det_deriv["suspeito"] is True
    assert det_deriv["bloqueado_por_propagacao"] is True

    nova_peca = client.post("/api/pecas", headers=h_resp, json={"titulo": "Nova Peça"}).json()
    reuso = client.post(
        f"/api/pecas/{nova_peca['id']}/conteudos",
        headers=h_resp,
        json={"conteudo_id": c_deriv},
    )
    assert reuso.status_code == 409

    # Invalidar conteúdo já Bloqueado informa claramente (UC-08 E1)
    repetida = client.post(
        f"/api/conteudos/{c_orig}/invalidar",
        headers=h_resp,
        json={"motivo": "Segunda tentativa", "confirmacao": True},
    )
    assert repetida.status_code == 409
    assert "já se encontra" in repetida.json()["detail"]["motivo"].lower()

    # Notificação interna criada para o editor responsável (RF-26 bónus)
    notifs = client.get("/api/notificacoes", headers=h_resp).json()
    assert any(n["peca_id"] == peca["id"] for n in notifs)
