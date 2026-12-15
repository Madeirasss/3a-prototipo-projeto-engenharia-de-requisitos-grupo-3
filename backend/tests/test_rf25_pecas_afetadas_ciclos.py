"""Testes de aceitação para RF-25 (Identificar peças afetadas), RD-05 e RNF-01 (< 60 s).

Critério RF-25: num cenário de teste com 3 níveis de derivação e 5 peças, a lista devolve
todas as peças em menos de 60 s, sem repetir conteúdos em ligações circulares.
"""

from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.conteudo import Derivacao
from app.models.enums import TipoOperacao
from app.models.utilizador import Utilizador
from app.seed import gerar_imagem_sintetica_bytes
from tests.conftest import autenticar_header


def test_rf25_tres_niveis_derivacao_e_cinco_pecas_menos_60s(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-25 / RNF-01: 3 níveis de derivação e 5 peças devolvidas em < 60 s sem duplicados."""
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)
    h_ed = autenticar_header(client, utilizadores_demo["editor_imagem"].email)
    h_resp = autenticar_header(client, utilizadores_demo["editor_responsavel"].email)

    # Raiz
    raiz = client.post(
        "/api/conteudos",
        headers=h_forn,
        files={
            "ficheiro": (
                "foto_real_raiz.jpg",
                gerar_imagem_sintetica_bytes(largura=500, altura=400, etiqueta="RF25-RAIZ"),
                "image/jpeg",
            )
        },
        data={
            "titulo": "Raiz RF-25",
            "tipo_media": "imagem",
            "data_captacao": datetime.now(UTC).isoformat(),
            "local_captacao": "Funchal",
            "origem_declarada": "captado",
        },
    ).json()["conteudo"]["id"]
    client.post(f"/api/conteudos/{raiz}/parecer", headers=h_verif, json={"decisao": "aprovar"})

    # Nível 1 (recorte) -> Nível 2 (ajuste) -> Nível 3 (conversão)
    n1 = client.post(
        f"/api/conteudos/{raiz}/operacoes",
        headers=h_ed,
        data={
            "tipo_operacao": TipoOperacao.RECORTE.value,
            "crop_x": "10",
            "crop_y": "10",
            "crop_w": "380",
            "crop_h": "300",
        },
    ).json()["conteudo_derivado"]["id"]
    client.post(f"/api/conteudos/{n1}/parecer", headers=h_verif, json={"decisao": "aprovar"})

    n2 = client.post(
        f"/api/conteudos/{n1}/operacoes",
        headers=h_ed,
        data={"tipo_operacao": TipoOperacao.AJUSTE.value, "ajuste_brilho": "1.25"},
    ).json()["conteudo_derivado"]["id"]
    client.post(f"/api/conteudos/{n2}/parecer", headers=h_verif, json={"decisao": "aprovar"})

    n3 = client.post(
        f"/api/conteudos/{n2}/operacoes",
        headers=h_ed,
        data={"tipo_operacao": TipoOperacao.CONVERSAO.value, "formato_destino": "png"},
    ).json()["conteudo_derivado"]["id"]
    client.post(f"/api/conteudos/{n3}/parecer", headers=h_verif, json={"decisao": "aprovar"})

    # Cria 5 peças ligadas aos vários níveis e publica todas
    pecas_ids = []
    alvos = [raiz, n1, n2, n3, n3]
    for idx, cid in enumerate(alvos, start=1):
        p = client.post("/api/pecas", headers=h_resp, json={"titulo": f"Peça Afetada #{idx}"}).json()
        client.post(f"/api/pecas/{p['id']}/conteudos", headers=h_resp, json={"conteudo_id": cid})
        assert client.post(f"/api/pecas/{p['id']}/publicar", headers=h_resp).status_code == 200
        pecas_ids.append(p["id"])

    # Invalida raiz e consulta peças afetadas
    inv = client.post(
        f"/api/conteudos/{raiz}/invalidar",
        headers=h_resp,
        json={"motivo": "Falso descoberto após publicação (CEN-1)", "confirmacao": True},
    )
    assert inv.status_code == 200
    impacto = inv.json()["impacto"]
    assert impacto["duracao_ms"] < 60_000
    assert impacto["total_derivados"] == 3
    assert {d["conteudo_id"] for d in impacto["derivados"]} == {n1, n2, n3}
    assert impacto["total_pecas_afetadas"] == 5
    assert impacto["total_pecas_publicadas_afetadas"] == 5
    assert {p["peca_id"] for p in impacto["pecas_afetadas"]} == set(pecas_ids)
    for p in impacto["pecas_afetadas"]:
        assert p["responsavel_nome"]
        assert p["estado"] == "publicada"


def test_rf25_pecas_afetadas_ciclos(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-25 / RD-05: trata ligações circulares deliberadas (A -> B -> C -> A) sem repetições nem loop."""
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)
    h_resp = autenticar_header(client, utilizadores_demo["editor_responsavel"].email)

    nos: list[str] = []
    for idx, cor in enumerate([(15, 70, 90), (25, 95, 75), (45, 110, 60)]):
        cid = client.post(
            "/api/conteudos",
            headers=h_forn,
            files={
                "ficheiro": (
                    f"foto_real_ciclo_{idx}.jpg",
                    gerar_imagem_sintetica_bytes(cor_fundo=cor, etiqueta=f"CICLO-{idx}"),
                    "image/jpeg",
                )
            },
            data={
                "titulo": f"Nó Ciclo {idx}",
                "tipo_media": "imagem",
                "data_captacao": datetime.now(UTC).isoformat(),
                "local_captacao": "Funchal",
                "origem_declarada": "captado",
            },
        ).json()["conteudo"]["id"]
        client.post(f"/api/conteudos/{cid}/parecer", headers=h_verif, json={"decisao": "aprovar"})
        nos.append(cid)

    # Insere ciclo deliberado A -> B -> C -> A e ainda B -> A
    db_session.add_all(
        [
            Derivacao(origem_id=nos[0], derivado_id=nos[1]),
            Derivacao(origem_id=nos[1], derivado_id=nos[2]),
            Derivacao(origem_id=nos[2], derivado_id=nos[0]),
            Derivacao(origem_id=nos[1], derivado_id=nos[0]),
        ]
    )
    db_session.commit()

    p = client.post("/api/pecas", headers=h_resp, json={"titulo": "Peça com Ciclo"}).json()
    client.post(f"/api/pecas/{p['id']}/conteudos", headers=h_resp, json={"conteudo_id": nos[2]})
    assert client.post(f"/api/pecas/{p['id']}/publicar", headers=h_resp).status_code == 200

    resp = client.get(f"/api/conteudos/{nos[0]}/pecas-afetadas", headers=h_verif)
    assert resp.status_code == 200
    body = resp.json()
    derivados_ids = [d["conteudo_id"] for d in body["derivados"]]
    assert len(derivados_ids) == len(set(derivados_ids)) == 2
    assert set(derivados_ids) == {nos[1], nos[2]}
    assert body["total_pecas_afetadas"] == 1
    assert body["duracao_ms"] < 60_000
