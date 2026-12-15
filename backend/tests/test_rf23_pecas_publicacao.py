"""Testes de aceitação para RF-23 (Associar a peça e publicar) e visibilidade RF-31 por participação.

Critério RF-23: uma peça só é publicada se todos os conteúdos estiverem aprovados e não
bloqueados; caso contrário, a recusa indica qual é o conteúdo.
"""

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.models.enums import EstadoConteudo, EstadoPeca, TipoOperacao
from app.models.utilizador import Utilizador
from app.seed import gerar_imagem_sintetica_bytes
from tests.conftest import autenticar_header


def test_rf23_publicar_recusa_indicando_conteudo_pendente_e_depois_publica(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-23: publicação falha indicando explicitamente qual conteúdo não está Aprovado e só publica depois."""
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)
    h_resp = autenticar_header(client, utilizadores_demo["editor_responsavel"].email)
    agora = datetime.now(UTC).isoformat()

    # Submete 2 conteúdos: c1 aprovado, c2 fica Pendente de verificação
    c1 = client.post(
        "/api/conteudos",
        headers=h_forn,
        files={
            "ficheiro": (
                "foto_real_p1.jpg",
                gerar_imagem_sintetica_bytes(etiqueta="PECA-C1"),
                "image/jpeg",
            )
        },
        data={
            "titulo": "Foto Aprovada Capa",
            "tipo_media": "imagem",
            "data_captacao": agora,
            "local_captacao": "Funchal",
            "local_geral": "Madeira",
            "origem_declarada": "captado",
        },
    ).json()["conteudo"]["id"]

    c2 = client.post(
        "/api/conteudos",
        headers=h_forn,
        files={
            "ficheiro": (
                "foto_real_p2.jpg",
                gerar_imagem_sintetica_bytes(etiqueta="PECA-C2", cor_fundo=(60, 80, 120)),
                "image/jpeg",
            )
        },
        data={
            "titulo": "Foto Ainda Pendente",
            "tipo_media": "imagem",
            "data_captacao": agora,
            "local_captacao": "Funchal",
            "local_geral": "Madeira",
            "origem_declarada": "captado",
        },
    ).json()["conteudo"]["id"]

    assert (
        client.post(f"/api/conteudos/{c1}/parecer", headers=h_verif, json={"decisao": "aprovar"}).status_code
        == 200
    )

    # Cria peça e associa ambos os conteúdos
    peca = client.post(
        "/api/pecas",
        headers=h_resp,
        json={"titulo": "Reportagem Especial Madeira", "descricao": "Texto editorial"},
    ).json()
    pid = peca["id"]
    assert client.post(f"/api/pecas/{pid}/conteudos", headers=h_resp, json={"conteudo_id": c1}).status_code == 200
    assert client.post(f"/api/pecas/{pid}/conteudos", headers=h_resp, json={"conteudo_id": c2}).status_code == 200

    # Tentativa de publicar com c2 pendente -> 409 indicando explicitamente c2
    recusa = client.post(f"/api/pecas/{pid}/publicar", headers=h_resp)
    assert recusa.status_code == 409
    det = recusa.json()["detail"]
    assert "Foto Ainda Pendente" in det["motivo"]
    assert c2 in det["motivo"]
    assert any(item["conteudo_id"] == c2 for item in det["conteudos_impeditivos"])

    # Aprova c2 e volta a publicar -> sucesso!
    assert (
        client.post(f"/api/conteudos/{c2}/parecer", headers=h_verif, json={"decisao": "aprovar"}).status_code
        == 200
    )
    pub = client.post(f"/api/pecas/{pid}/publicar", headers=h_resp)
    assert pub.status_code == 200
    assert pub.json()["peca"]["estado"] == EstadoPeca.PUBLICADA.value
    assert pub.json()["resumos_publicos_gerados"] == 2
    for item in pub.json()["peca"]["conteudos"]:
        assert item["estado"] == EstadoConteudo.PUBLICADO.value


def test_rf23_rf31_derivado_liga_origem_e_jornalista_participante_ve_conteudo_da_peca(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-23 + RF-31: derivado liga peça à origem; jornalista2 só vê conteúdo de jornalista1 se participar na peça."""
    h_j1 = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_j2 = autenticar_header(client, utilizadores_demo["fornecedor2"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)
    h_ed = autenticar_header(client, utilizadores_demo["editor_imagem"].email)
    h_resp = autenticar_header(client, utilizadores_demo["editor_responsavel"].email)

    c_orig = client.post(
        "/api/conteudos",
        headers=h_j1,
        files={
            "ficheiro": (
                "foto_real_j1.jpg",
                gerar_imagem_sintetica_bytes(etiqueta="ORIG-J1"),
                "image/jpeg",
            )
        },
        data={
            "titulo": "Original J1",
            "tipo_media": "imagem",
            "data_captacao": datetime.now(UTC).isoformat(),
            "local_captacao": "Local privado J1",
            "origem_declarada": "captado",
        },
    ).json()["conteudo"]["id"]

    # Antes de participar na peça, jornalista2 NÃO vê conteúdo de jornalista1 (RF-31 -> 403)
    assert client.get(f"/api/conteudos/{c_orig}", headers=h_j2).status_code == 403
    assert all(c["id"] != c_orig for c in client.get("/api/conteudos", headers=h_j2).json())

    # Aprova original, cria derivado recortado e aprova derivado
    client.post(f"/api/conteudos/{c_orig}/parecer", headers=h_verif, json={"decisao": "aprovar"})
    ed = client.post(
        f"/api/conteudos/{c_orig}/operacoes",
        headers=h_ed,
        data={
            "tipo_operacao": TipoOperacao.RECORTE.value,
            "crop_x": "10",
            "crop_y": "10",
            "crop_w": "200",
            "crop_h": "150",
        },
    ).json()
    c_deriv = ed["conteudo_derivado"]["id"]
    client.post(f"/api/conteudos/{c_deriv}/parecer", headers=h_verif, json={"decisao": "aprovar"})

    # Cria peça com jornalista2 como participante e associa o derivado
    peca = client.post(
        "/api/pecas",
        headers=h_resp,
        json={
            "titulo": "Peça Conjunta J1+J2",
            "participantes_ids": [str(utilizadores_demo["fornecedor2"].id)],
        },
    ).json()
    assoc = client.post(
        f"/api/pecas/{peca['id']}/conteudos",
        headers=h_resp,
        json={"conteudo_id": c_deriv},
    ).json()

    # Peça tem ligação direta ao derivado E ligação automática (direto=False) à origem (RF-23)
    mapa_direto = {item["conteudo_id"]: item["direto"] for item in assoc["conteudos"]}
    assert mapa_direto[c_deriv] is True
    assert mapa_direto[c_orig] is False

    # Agora jornalista2 participa na peça -> já pode consultar o conteúdo ligado à peça (RF-31),
    # mas continua SEM ver localização exata privada do outro jornalista (RD-06)!
    det_j2 = client.get(f"/api/conteudos/{c_orig}", headers=h_j2)
    assert det_j2.status_code == 200
    assert det_j2.json()["local_captacao"] is None
