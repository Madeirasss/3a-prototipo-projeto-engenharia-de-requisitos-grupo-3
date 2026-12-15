"""Testes de aceitação para RF-29 (Resumo público de origem), RF-30, RD-06, RI-04, RNF-05.

Critério RF-29: a página pública de um conteúdo publicado mostra origem, indicação de IA
e organização; nenhum teste expõe identidade nem localização exata (testa resposta JSON
campo a campo).
"""

import json
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.models.utilizador import Utilizador
from app.seed import gerar_imagem_sintetica_bytes
from tests.conftest import autenticar_header

CHAVES_PUBLICAS_PERMITIDAS = {
    "conteudo_id",
    "estado_publico",
    "titulo",
    "tipo_media",
    "mensagem_estado",
    "origem_geral",
    "operacoes_gerais",
    "indicacao_ia",
    "organizacao_responsavel",
    "regiao_geral",
    "publicado_em",
}


def test_rf29_api_publica_allowlist_estrita_sem_login_identidade_ou_local_exato(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-29 / RD-06 / RI-04 / RNF-05: inspeciona JSON público campo a campo sem autenticação."""
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)
    h_resp = autenticar_header(client, utilizadores_demo["editor_responsavel"].email)

    fonte = client.post("/api/fontes", headers=h_forn, json={"nivel_risco": "alto"}).json()
    pseudonimo = fonte["pseudonimo"]
    local_exato_secreto = "Rua Privada 99, 32.6669N 16.9241W — Apartamento 4B"

    sub = client.post(
        "/api/conteudos",
        headers=h_forn,
        files={
            "ficheiro": (
                "foto_real_publica.jpg",
                gerar_imagem_sintetica_bytes(etiqueta="PUBLICO-RF29"),
                "image/jpeg",
            )
        },
        data={
            "titulo": "Reportagem Pública Funchal",
            "tipo_media": "imagem",
            "data_captacao": datetime.now(UTC).isoformat(),
            "local_captacao": local_exato_secreto,
            "local_geral": "Região Autónoma da Madeira",
            "origem_declarada": "captado",
            "fonte_id": fonte["id"],
        },
    ).json()
    cid = sub["conteudo"]["id"]

    # Antes de publicar: RF-30 -> estado "nao_verificado" sem login
    r_nao_verif = client.get(f"/api/publico/conteudos/{cid}")
    assert r_nao_verif.status_code == 200
    assert r_nao_verif.json()["estado_publico"] == "nao_verificado"
    assert "origem não verificada" in r_nao_verif.json()["mensagem_estado"].lower()

    # Aprova e publica numa peça
    client.post(f"/api/conteudos/{cid}/parecer", headers=h_verif, json={"decisao": "aprovar"})
    peca = client.post("/api/pecas", headers=h_resp, json={"titulo": "Peça Pública"}).json()
    client.post(f"/api/pecas/{peca['id']}/conteudos", headers=h_resp, json={"conteudo_id": cid})
    assert client.post(f"/api/pecas/{peca['id']}/publicar", headers=h_resp).status_code == 200

    # Consulta pública SEM cabeçalho Authorization (RI-04)
    r_pub = client.get(f"/api/publico/conteudos/{cid}")
    assert r_pub.status_code == 200
    dados = r_pub.json()

    # Inspeção campo a campo: apenas chaves da allowlist
    assert set(dados.keys()) == CHAVES_PUBLICAS_PERMITIDAS
    assert dados["estado_publico"] == "verificado"
    assert dados["origem_geral"]
    assert dados["indicacao_ia"]
    assert dados["organizacao_responsavel"]
    assert dados["regiao_geral"] == "Região Autónoma da Madeira"
    assert len(dados["operacoes_gerais"]) >= 1

    # Nenhum dado sensível, pseudónimo, identidade ou localização exata aparece no JSON serializado
    json_bruto = json.dumps(dados, ensure_ascii=False)
    for proibido in [
        pseudonimo,
        local_exato_secreto,
        "32.6669N",
        "Apartamento 4B",
        utilizadores_demo["fornecedor1"].email,
        utilizadores_demo["fornecedor1"].nome,
        utilizadores_demo["verificador"].email,
        utilizadores_demo["editor_responsavel"].email,
        sub["conteudo"]["hash_sha256"],
    ]:
        assert proibido not in json_bruto, f"Dado proibido vazou na API pública: {proibido}"

    # RF-30: após invalidação, página pública passa a mostrar "retirado"
    inv = client.post(
        f"/api/conteudos/{cid}/invalidar",
        headers=h_resp,
        json={"motivo": "Erro editorial grave", "confirmacao": True},
    )
    assert inv.status_code == 200

    r_retirado = client.get(f"/api/publico/conteudos/{cid}")
    assert r_retirado.status_code == 200
    dados_ret = r_retirado.json()
    assert dados_ret["estado_publico"] == "retirado"
    assert "retirado" in dados_ret["mensagem_estado"].lower()
    assert dados_ret["origem_geral"] is None
    assert dados_ret["regiao_geral"] is None


def test_rf29_derivado_herda_indicacao_ia_da_origem_no_resumo_publico(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-29 / RL-04: derivado recortado de conteúdo sinalizado por IA preserva a indicação de IA no resumo público."""
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)
    h_ed = autenticar_header(client, utilizadores_demo["editor_imagem"].email)
    h_resp = autenticar_header(client, utilizadores_demo["editor_responsavel"].email)

    local_exato_privado = "Estrada Monumental 404, 32.6391N 16.9350W, Piso 3"
    sub = client.post(
        "/api/conteudos",
        headers=h_forn,
        files={
            "ficheiro": (
                "imagem_gerado_ia_derivado.jpg",
                gerar_imagem_sintetica_bytes(
                    largura=400,
                    altura=300,
                    cor_fundo=(120, 40, 80),
                    etiqueta="IA-DERIV-RF29",
                ),
                "image/jpeg",
            )
        },
        data={
            "titulo": "Ilustração editorial com indícios de IA",
            "tipo_media": "imagem",
            "data_captacao": datetime.now(UTC).isoformat(),
            "local_captacao": local_exato_privado,
            "local_geral": "Funchal, Madeira",
            "origem_declarada": "captado",
        },
    )
    assert sub.status_code == 201
    origem_id = sub.json()["conteudo"]["id"]
    assert sub.json()["conteudo"]["suspeito"] is True

    vista_orig = client.post(f"/api/conteudos/{origem_id}/abrir-verificacao", headers=h_verif)
    assert vista_orig.status_code == 200
    for inc in vista_orig.json()["conteudo"]["incoerencias"]:
        if not inc["resolvida"]:
            r_exp = client.post(
                f"/api/conteudos/{origem_id}/incoerencias/{inc['id']}/explicar",
                headers=h_verif,
                json={"explicacao": "Confirmado como imagem ilustrativa produzida com IA."},
            )
            assert r_exp.status_code == 200
    ap_orig = client.post(
        f"/api/conteudos/{origem_id}/parecer",
        headers=h_verif,
        json={
            "decisao": "aprovar",
            "justificacao": "Aprovado para ilustração com indicação transparente de IA.",
        },
    )
    assert ap_orig.status_code == 200

    ed = client.post(
        f"/api/conteudos/{origem_id}/operacoes",
        headers=h_ed,
        data={
            "tipo_operacao": "recorte",
            "descricao": "Recorte para destaque de capa",
            "crop_x": "10",
            "crop_y": "10",
            "crop_w": "200",
            "crop_h": "150",
        },
    )
    assert ed.status_code == 200
    derivado_id = ed.json()["conteudo_derivado"]["id"]

    vista_deriv = client.post(f"/api/conteudos/{derivado_id}/abrir-verificacao", headers=h_verif)
    assert vista_deriv.status_code == 200
    for inc in vista_deriv.json()["conteudo"]["incoerencias"]:
        if not inc["resolvida"]:
            r_exp = client.post(
                f"/api/conteudos/{derivado_id}/incoerencias/{inc['id']}/explicar",
                headers=h_verif,
                json={"explicacao": "Derivado mantém contexto ilustrativo com IA."},
            )
            assert r_exp.status_code == 200
    ap_deriv = client.post(
        f"/api/conteudos/{derivado_id}/parecer",
        headers=h_verif,
        json={
            "decisao": "aprovar",
            "justificacao": "Derivado aprovado com herança da indicação de IA.",
        },
    )
    assert ap_deriv.status_code == 200

    peca = client.post(
        "/api/pecas",
        headers=h_resp,
        json={"titulo": "Peça com derivado de IA"},
    ).json()
    client.post(
        f"/api/pecas/{peca['id']}/conteudos",
        headers=h_resp,
        json={"conteudo_id": derivado_id},
    )
    pub = client.post(f"/api/pecas/{peca['id']}/publicar", headers=h_resp)
    assert pub.status_code == 200

    r_pub = client.get(f"/api/publico/conteudos/{derivado_id}")
    assert r_pub.status_code == 200
    dados = r_pub.json()
    assert set(dados.keys()) == CHAVES_PUBLICAS_PERMITIDAS
    assert dados["estado_publico"] == "verificado"
    assert dados["indicacao_ia"] == "Gerado por IA"
    assert "Recorte de enquadramento" in dados["operacoes_gerais"]
    assert dados["regiao_geral"] == "Funchal, Madeira"

    json_bruto = json.dumps(dados, ensure_ascii=False)
    for proibido in [
        local_exato_privado,
        "32.6391N",
        "Piso 3",
        utilizadores_demo["fornecedor1"].email,
        utilizadores_demo["editor_imagem"].email,
    ]:
        assert proibido not in json_bruto, f"Dado proibido vazou no resumo do derivado: {proibido}"
