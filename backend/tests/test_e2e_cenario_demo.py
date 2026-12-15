"""Teste E2E completo percorrendo os 7 passos exatos do Cenário de Demo (15 min).

Rastreabilidade: RF-31, RF-01, RF-09, RF-10, RF-18, RF-14, RF-23, RF-29, RF-24, RF-25, RF-33.
"""

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.models.enums import EstadoConteudo, EstadoPeca, TipoOperacao
from app.models.utilizador import Utilizador
from app.seed import gerar_imagem_sintetica_bytes
from tests.conftest import autenticar_header


def test_e2e_cenario_demo_sete_passos_completo(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """Executa sem intervenção manual na BD os 7 passos do cenário de demonstração."""
    h_j1 = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_j2 = autenticar_header(client, utilizadores_demo["fornecedor2"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)
    h_ed = autenticar_header(client, utilizadores_demo["editor_imagem"].email)
    h_resp = autenticar_header(client, utilizadores_demo["editor_responsavel"].email)
    h_admin = autenticar_header(client, utilizadores_demo["administrador"].email)

    # Passo 1: Login como fornecedor -> submete imagem associada a "Fonte-xxxx" -> Recebido -> Pendente
    fonte = client.post("/api/fontes", headers=h_j1, json={"nivel_risco": "alto"}).json()
    sub = client.post(
        "/api/conteudos",
        headers=h_j1,
        files={
            "ficheiro": (
                "foto_real_demo.jpg",
                gerar_imagem_sintetica_bytes(largura=640, altura=400, etiqueta="DEMO-7-PASSOS"),
                "image/jpeg",
            )
        },
        data={
            "titulo": "Fotografia Demo 7 Passos",
            "tipo_media": "imagem",
            "data_captacao": datetime.now(UTC).isoformat(),
            "local_captacao": "Cais 8 — Coordenadas Reservadas",
            "local_geral": "Funchal, Madeira",
            "origem_declarada": "captado",
            "fonte_id": fonte["id"],
        },
    )
    assert sub.status_code == 201
    assert sub.json()["estado_inicial"] == EstadoConteudo.RECEBIDO.value
    orig_id = sub.json()["conteudo"]["id"]
    assert sub.json()["conteudo"]["estado"] == EstadoConteudo.PENDENTE_VERIFICACAO.value

    # Passo 2: Verificador abre vista única e aprova
    vista = client.post(f"/api/conteudos/{orig_id}/abrir-verificacao", headers=h_verif).json()
    assert vista["conteudo"]["fonte"]["pseudonimo"] == fonte["pseudonimo"]
    assert vista["integridade_cadeia"]["integra"] is True
    aprov = client.post(
        f"/api/conteudos/{orig_id}/parecer", headers=h_verif, json={"decisao": "aprovar"}
    )
    assert aprov.status_code == 200
    assert aprov.json()["conteudo"]["estado"] == EstadoConteudo.APROVADO.value

    # Passo 3: Editor de imagem recorta -> nasce derivado Pendente
    ed = client.post(
        f"/api/conteudos/{orig_id}/operacoes",
        headers=h_ed,
        data={
            "tipo_operacao": TipoOperacao.RECORTE.value,
            "descricao": "Recorte de capa",
            "titulo_derivado": "Fotografia Demo (Recorte Capa)",
            "crop_x": "20",
            "crop_y": "20",
            "crop_w": "300",
            "crop_h": "200",
        },
    )
    assert ed.status_code == 200
    deriv_id = ed.json()["conteudo_derivado"]["id"]
    assert ed.json()["conteudo_derivado"]["estado"] == EstadoConteudo.PENDENTE_VERIFICACAO.value

    # Passo 4: Editor responsável cria peça, associa conteúdos, tenta publicar com derivado pendente -> recusa
    peca = client.post(
        "/api/pecas",
        headers=h_resp,
        json={"titulo": "Reportagem Demo Completa", "participantes_ids": []},
    ).json()
    pid = peca["id"]
    client.post(f"/api/pecas/{pid}/conteudos", headers=h_resp, json={"conteudo_id": orig_id})
    client.post(f"/api/pecas/{pid}/conteudos", headers=h_resp, json={"conteudo_id": deriv_id})

    recusa_pub = client.post(f"/api/pecas/{pid}/publicar", headers=h_resp)
    assert recusa_pub.status_code == 409
    assert deriv_id in recusa_pub.json()["detail"]["motivo"]

    # Verificador aprova o derivado -> Editor responsável publica
    assert (
        client.post(
            f"/api/conteudos/{deriv_id}/parecer", headers=h_verif, json={"decisao": "aprovar"}
        ).status_code
        == 200
    )
    pub = client.post(f"/api/pecas/{pid}/publicar", headers=h_resp)
    assert pub.status_code == 200
    assert pub.json()["peca"]["estado"] == EstadoPeca.PUBLICADA.value

    # Passo 5: Leitor abre página pública SEM login (sem identidades nem localização exata)
    pub_res = client.get(f"/api/publico/conteudos/{deriv_id}")
    assert pub_res.status_code == 200
    pub_json = pub_res.json()
    assert pub_json["estado_publico"] == "verificado"
    assert fonte["pseudonimo"] not in str(pub_json)
    assert "Cais 8" not in str(pub_json)

    # Passo 6: Invalidar original -> Bloqueado -> derivado Suspeito -> peças afetadas < 60 s
    inv = client.post(
        f"/api/conteudos/{orig_id}/invalidar",
        headers=h_resp,
        json={"motivo": "Conteúdo invalidado na demonstração E2E", "confirmacao": True},
    )
    assert inv.status_code == 200
    assert inv.json()["conteudo"]["estado"] == EstadoConteudo.BLOQUEADO.value
    assert inv.json()["impacto"]["total_derivados"] == 1
    assert inv.json()["impacto"]["total_pecas_afetadas"] == 1
    assert inv.json()["impacto"]["duracao_ms"] < 60_000
    assert client.get(f"/api/conteudos/{orig_id}/ficheiro", headers=h_resp).status_code == 403
    assert client.get(f"/api/conteudos/{deriv_id}", headers=h_verif).json()["suspeito"] is True

    # Passo 7: Acesso recusado (jornalista2 tenta ver conteúdo de jornalista1 -> 403) + auditoria pelo admin
    assert client.get(f"/api/conteudos/{orig_id}", headers=h_j2).status_code == 403
    assert client.get("/api/conteudos", headers=h_admin).status_code == 403

    auditoria = client.get("/api/admin/auditoria", headers=h_admin).json()
    acoes = {item["acao"] for item in auditoria}
    assert "autenticacao" in acoes
    assert "acesso_recusado" in acoes
    assert "bloqueio_conteudo" in acoes
