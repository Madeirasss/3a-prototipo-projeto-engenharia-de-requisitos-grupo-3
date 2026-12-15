"""Testes de aceitação para RF-18 (Apresentar origem e registar parecer), RF-19, RF-20, RF-21, RNF-10.

Critério RF-18: o verificador vê origem, pseudónimo, resultado de IA e percurso numa só vista
e regista o parecer atualizando o estado (Pendente -> Em verificação -> Aprovado/Rejeitado/Devolvido).
"""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import EstadoConteudo, TipoIncoerencia, TipoOperacao
from app.models.operacao import Operacao
from app.models.utilizador import Utilizador
from app.seed import gerar_imagem_sintetica_bytes
from tests.conftest import autenticar_header


def test_rf18_vista_unica_abertura_e_pareceres_aprovar_rejeitar_devolver(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-18 / RI-01 / RI-02 / RF-21: vista única completa, abertura regista estado e suporta 3 pareceres."""
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)
    agora = datetime.now(UTC).isoformat()

    fonte = client.post("/api/fontes", headers=h_forn, json={"nivel_risco": "medio"}).json()

    # Submete 3 conteúdos para testar Aprovar, Rejeitar e Devolver/Reenviar
    ids: list[str] = []
    for i in range(3):
        img = gerar_imagem_sintetica_bytes(etiqueta=f"VERIF-{i}", cor_fundo=(30 + i * 20, 70, 100))
        r = client.post(
            "/api/conteudos",
            headers=h_forn,
            files={"ficheiro": (f"foto_real_v{i}.jpg", img, "image/jpeg")},
            data={
                "titulo": f"Conteúdo Verificação {i}",
                "tipo_media": "imagem",
                "data_captacao": agora,
                "local_captacao": "Cais 4, Funchal",
                "origem_declarada": "captado",
                "fonte_id": fonte["id"],
            },
        )
        assert r.status_code == 201
        ids.append(r.json()["conteudo"]["id"])

    # 1. Abrir vista única -> transita para Em verificação e devolve tudo numa só resposta (RI-01)
    vista = client.post(f"/api/conteudos/{ids[0]}/abrir-verificacao", headers=h_verif)
    assert vista.status_code == 200
    v_body = vista.json()
    assert v_body["conteudo"]["estado"] == EstadoConteudo.EM_VERIFICACAO.value
    assert v_body["conteudo"]["origem_declarada"] == "captado"
    assert v_body["conteudo"]["fonte"]["pseudonimo"] == fonte["pseudonimo"]
    assert v_body["conteudo"]["ultima_analise_ia"]["indicacao_textual"]
    assert v_body["integridade_cadeia"]["integra"] is True
    assert any(
        op["tipo"] == TipoOperacao.ABERTURA_VERIFICACAO.value
        for op in v_body["conteudo"]["operacoes"]
    )

    # Aprovar conteúdo 0
    aprov = client.post(
        f"/api/conteudos/{ids[0]}/parecer",
        headers=h_verif,
        json={"decisao": "aprovar"},
    )
    assert aprov.status_code == 200
    assert aprov.json()["conteudo"]["estado"] == EstadoConteudo.APROVADO.value

    # 2. Rejeitar conteúdo 1 (motivo obrigatório)
    rej_sem_motivo = client.post(
        f"/api/conteudos/{ids[1]}/parecer",
        headers=h_verif,
        json={"decisao": "rejeitar"},
    )
    assert rej_sem_motivo.status_code == 409

    rej_ok = client.post(
        f"/api/conteudos/{ids[1]}/parecer",
        headers=h_verif,
        json={"decisao": "rejeitar", "motivo": "Sem confirmação independente da origem."},
    )
    assert rej_ok.status_code == 200
    assert rej_ok.json()["conteudo"]["estado"] == EstadoConteudo.REJEITADO.value

    # 3. Devolver conteúdo 2 ao fornecedor e reenviar (RF-21)
    dev = client.post(
        f"/api/conteudos/{ids[2]}/parecer",
        headers=h_verif,
        json={"decisao": "devolver", "motivo": "Indique a hora exata e contexto da captação."},
    )
    assert dev.status_code == 200
    assert dev.json()["conteudo"]["estado"] == EstadoConteudo.DEVOLVIDO_FORNECEDOR.value

    reenvio = client.post(
        f"/api/conteudos/{ids[2]}/reenviar",
        headers=h_forn,
        json={"informacao_adicional": "Captado às 09:15 durante cobertura jornalística local."},
    )
    assert reenvio.status_code == 200
    assert reenvio.json()["estado"] == EstadoConteudo.PENDENTE_VERIFICACAO.value


def test_rf18_rf20_suspeito_exige_justificacao_e_lacuna_impede_aprovacao(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-18 / RF-19 / RF-20: conteúdo Suspeito exige justificação e lacuna por explicar bloqueia aprovação."""
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)

    # Captado há 100 horas (> 72h configurável) + suspeito IA -> cria 2 incoerências de aviso
    img = gerar_imagem_sintetica_bytes(etiqueta="SUSPEITO-LACUNA")
    r = client.post(
        "/api/conteudos",
        headers=h_forn,
        files={"ficheiro": ("foto_gerado_ia_antiga.png", img, "image/png")},
        data={
            "titulo": "Imagem suspeita com atraso de 100h",
            "tipo_media": "imagem",
            "data_captacao": (datetime.now(UTC) - timedelta(hours=100)).isoformat(),
            "local_captacao": "Serra remota",
            "origem_declarada": "captado",
        },
    )
    assert r.status_code == 201
    cid = r.json()["conteudo"]["id"]

    vista = client.post(f"/api/conteudos/{cid}/abrir-verificacao", headers=h_verif).json()
    assert vista["exige_justificacao"] is True
    assert vista["pode_aprovar"] is False
    tipos_inc = {i["tipo"] for i in vista["conteudo"]["incoerencias"]}
    assert TipoIncoerencia.INTERVALO_POR_EXPLICAR.value in tipos_inc
    assert TipoIncoerencia.DIVERGENCIA_ORIGEM_IA.value in tipos_inc

    # Tentar aprovar com lacunas por explicar -> recusado 409
    assert (
        client.post(
            f"/api/conteudos/{cid}/parecer",
            headers=h_verif,
            json={"decisao": "aprovar", "justificacao": "Validado"},
        ).status_code
        == 409
    )

    # Explicar todas as incoerências de aviso (RF-20)
    for inc in vista["conteudo"]["incoerencias"]:
        exp = client.post(
            f"/api/conteudos/{cid}/incoerencias/{inc['id']}/explicar",
            headers=h_verif,
            json={"explicacao": "Atraso de rede confirmado e falso positivo revisto manualmente."},
        )
        assert exp.status_code == 200

    # Mesmo com lacunas explicadas, continua Suspeito -> sem justificação recusa 409
    assert (
        client.post(
            f"/api/conteudos/{cid}/parecer",
            headers=h_verif,
            json={"decisao": "aprovar"},
        ).status_code
        == 409
    )

    # Com justificação explícita -> aprova
    ok = client.post(
        f"/api/conteudos/{cid}/parecer",
        headers=h_verif,
        json={"decisao": "aprovar", "justificacao": "Confirmado ficheiro original com a fonte."},
    )
    assert ok.status_code == 200
    assert ok.json()["conteudo"]["estado"] == EstadoConteudo.APROVADO.value
    assert ok.json()["conteudo"]["suspeito"] is False


def test_rf18_rnf10_adulteracao_cadeia_ed25519_detetada_100_por_cento(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-16 / RF-19 / RNF-10: adulteração de registo na BD é detetada ao abrir e impede aprovação."""
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)

    img = gerar_imagem_sintetica_bytes(etiqueta="ADULTERACAO-RNF10")
    r = client.post(
        "/api/conteudos",
        headers=h_forn,
        files={"ficheiro": ("foto_real_cadeia.jpg", img, "image/jpeg")},
        data={
            "titulo": "Teste integridade cadeia",
            "tipo_media": "imagem",
            "data_captacao": datetime.now(UTC).isoformat(),
            "local_captacao": "Funchal",
            "origem_declarada": "captado",
        },
    )
    cid = r.json()["conteudo"]["id"]

    # Adultera diretamente o 1.º registo na BD sem re-assinar
    op1 = db_session.execute(
        select(Operacao).where(Operacao.conteudo_id == cid, Operacao.ordem == 1)
    ).scalar_one()
    op1.detalhes = {**op1.detalhes, "origem_declarada": "adulterado_maliciosamente"}
    db_session.commit()

    vista = client.post(f"/api/conteudos/{cid}/abrir-verificacao", headers=h_verif).json()
    assert vista["integridade_cadeia"]["integra"] is False
    assert len(vista["integridade_cadeia"]["erros"]) >= 1
    assert vista["pode_aprovar"] is False

    inc_critica = next(
        i for i in vista["conteudo"]["incoerencias"] if i["tipo"] == TipoIncoerencia.QUEBRA_CADEIA.value
    )
    # Incoerência crítica não pode ser descartada
    assert (
        client.post(
            f"/api/conteudos/{cid}/incoerencias/{inc_critica['id']}/explicar",
            headers=h_verif,
            json={"explicacao": "Tentativa de ignorar quebra"},
        ).status_code
        == 409
    )
    # Aprovação impedida
    assert (
        client.post(
            f"/api/conteudos/{cid}/parecer",
            headers=h_verif,
            json={"decisao": "aprovar", "justificacao": "Forçar"},
        ).status_code
        == 409
    )
