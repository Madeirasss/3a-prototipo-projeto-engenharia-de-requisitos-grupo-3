"""Testes de aceitação para as funcionalidades concluídas:
- Painel agregado de indicadores da Direção (RF-17 / RF-35, RNG-07)
- Desfoque automático de conteúdo sensível + original cifrado no cofre (RF-05 / RF-11)
- Arquivamento, reabertura de conteúdos bloqueados e reutilização em arquivo (RF-15 / RF-17)
"""

import hashlib
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.ai import DetetorFake, definir_detetor_ia_override
from app.domain.ai.sensibilidade import aplicar_desfoque_imagem
from app.models.conteudo import Conteudo
from app.models.enums import EstadoConteudo, EstadoPeca, TipoOperacao
from app.models.operacao import Operacao
from app.models.sistema import Auditoria
from app.models.utilizador import Utilizador
from app.seed import gerar_imagem_sintetica_bytes
from tests.conftest import autenticar_header


def test_direcao_indicadores_agregados_e_menor_privilegio(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-17 / RNG-07: apenas Direção acede ao painel agregado sem exposição de dados individuais."""
    h_dir = autenticar_header(client, utilizadores_demo["direcao"].email)
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)
    h_resp = autenticar_header(client, utilizadores_demo["editor_responsavel"].email)

    # Fornecedor não pode consultar indicadores da Direção (403)
    assert client.get("/api/direcao/indicadores", headers=h_forn).status_code == 403
    # Direção continua impedida de listar conteúdos individuais (403)
    assert client.get("/api/conteudos", headers=h_dir).status_code == 403

    # Cria, verifica e publica uma peça para gerar amostras reais de adoção e verificação
    img = gerar_imagem_sintetica_bytes(etiqueta="DIR-KPI")
    c_id = client.post(
        "/api/conteudos",
        headers=h_forn,
        files={"ficheiro": ("foto_real_dir.jpg", img, "image/jpeg")},
        data={
            "titulo": "Conteúdo KPI Direção",
            "tipo_media": "imagem",
            "data_captacao": datetime.now(UTC).isoformat(),
            "local_captacao": "Local Privado",
            "origem_declarada": "captado",
        },
    ).json()["conteudo"]["id"]

    assert client.post(f"/api/conteudos/{c_id}/abrir-verificacao", headers=h_verif).status_code == 200
    assert (
        client.post(
            f"/api/conteudos/{c_id}/parecer", headers=h_verif, json={"decisao": "aprovar"}
        ).status_code
        == 200
    )

    peca_id = client.post(
        "/api/pecas",
        headers=h_resp,
        json={"titulo": "Peça KPI"},
    ).json()["id"]
    assert client.post(f"/api/pecas/{peca_id}/conteudos", headers=h_resp, json={"conteudo_id": c_id}).status_code == 200
    assert client.post(f"/api/pecas/{peca_id}/publicar", headers=h_resp).status_code == 200

    resp = client.get("/api/direcao/indicadores", headers=h_dir)
    assert resp.status_code == 200, resp.text
    dados = resp.json()
    assert dados["adocao"]["pecas_publicadas"] == 1
    assert dados["adocao"]["pecas_publicadas_com_origem"] == 1
    assert dados["adocao"]["percentagem_adocao"] == 100.0
    assert dados["adocao"]["cumpre_meta_adocao"] is True
    assert dados["desempenho"]["total_verificacoes_medidas"] == 1
    assert dados["desempenho"]["cumpre_meta_verificacao"] is True
    assert dados["conteudos"]["total"] == 1
    assert "Fonte-" not in resp.text
    assert "Local Privado" not in resp.text


def test_desfoque_automatico_conteudo_sensivel_e_original_cofre(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-05 / RC6: conteúdo sensível gera versão desfocada de trabalho e guarda original cifrado no cofre."""
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)
    img_bytes = gerar_imagem_sintetica_bytes(etiqueta="ROSTO-SENSIVEL")
    hash_orig = hashlib.sha256(img_bytes).hexdigest()

    # Garante também funcionamento unitário do desfoque Pillow
    desfocada_unit, zonas = aplicar_desfoque_imagem(
        dados=img_bytes, caixas=[(20, 20, 120, 120)], mime_type="image/jpeg"
    )
    assert desfocada_unit != img_bytes
    assert len(zonas) == 1

    definir_detetor_ia_override(DetetorFake(conteudo_sensivel_padrao=True))
    try:
        resp = client.post(
            "/api/conteudos",
            headers=h_forn,
            files={"ficheiro": ("foto_real_sensivel.jpg", img_bytes, "image/jpeg")},
            data={
                "titulo": "Imagem com rosto sensível",
                "tipo_media": "imagem",
                "data_captacao": datetime.now(UTC).isoformat(),
                "local_captacao": "Funchal",
                "origem_declarada": "captado",
            },
        )
    finally:
        definir_detetor_ia_override(None)

    assert resp.status_code == 201, resp.text
    cid = resp.json()["conteudo"]["id"]
    c = db_session.get(Conteudo, cid)
    assert c is not None
    assert c.hash_sha256 == hash_orig

    # Cópia de trabalho em disco foi desfocada (diferente do original enviado)
    bytes_trabalho = Path(c.caminho_ficheiro).read_bytes()
    assert bytes_trabalho != img_bytes

    # Registo DESFOQUE_SISTEMA presente na cadeia assinada
    ops = db_session.execute(
        select(Operacao).where(Operacao.conteudo_id == c.id).order_by(Operacao.ordem.asc())
    ).scalars().all()
    op_desfoque = [o for o in ops if o.tipo == TipoOperacao.DESFOQUE_SISTEMA]
    assert len(op_desfoque) == 1
    cofre_path = Path(str(op_desfoque[0].detalhes["cofre_original_path"]))
    assert cofre_path.exists()
    assert cofre_path.read_bytes() != img_bytes  # cifrado em repouso!

    # Fornecedor não acede ao original no cofre (403); verificador acede e é auditado
    assert client.get(f"/api/conteudos/{cid}/original-cofre", headers=h_forn).status_code == 403
    dl_orig = client.get(f"/api/conteudos/{cid}/original-cofre", headers=h_verif)
    assert dl_orig.status_code == 200
    assert dl_orig.content == img_bytes

    aud = db_session.execute(
        select(Auditoria).where(Auditoria.acao == "acesso_cofre_cifrado")
    ).scalars().all()
    assert len(aud) >= 1


def test_arquivar_reabrir_bloqueado_e_reutilizar_arquivo(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-15 / RF-17: valida arquivamento, reutilização em arquivo e reabertura de bloqueado."""
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)
    h_resp = autenticar_header(client, utilizadores_demo["editor_responsavel"].email)
    h_arq = autenticar_header(client, utilizadores_demo["arquivo"].email)

    img = gerar_imagem_sintetica_bytes(etiqueta="ARQ-REUSE")
    cid = client.post(
        "/api/conteudos",
        headers=h_forn,
        files={"ficheiro": ("foto_real_arq.jpg", img, "image/jpeg")},
        data={
            "titulo": "Conteúdo para Arquivo",
            "tipo_media": "imagem",
            "data_captacao": datetime.now(UTC).isoformat(),
            "local_captacao": "Cais do Funchal",
            "local_geral": "Madeira",
            "origem_declarada": "captado",
        },
    ).json()["conteudo"]["id"]

    # Aprovar -> Publicar numa peça -> Arquivar
    assert client.post(f"/api/conteudos/{cid}/parecer", headers=h_verif, json={"decisao": "aprovar"}).status_code == 200
    pid = client.post("/api/pecas", headers=h_resp, json={"titulo": "Peça Original"}).json()["id"]
    assert client.post(f"/api/pecas/{pid}/conteudos", headers=h_resp, json={"conteudo_id": cid}).status_code == 200
    assert client.post(f"/api/pecas/{pid}/publicar", headers=h_resp).status_code == 200

    arq_resp = client.post(f"/api/conteudos/{cid}/arquivar", headers=h_arq)
    assert arq_resp.status_code == 200
    assert arq_resp.json()["estado"] == EstadoConteudo.ARQUIVADO.value

    # Reutilizar conteúdo arquivado numa nova peça preservando proveniência (RF-15)
    reut = client.post(
        f"/api/conteudos/{cid}/reutilizar",
        headers=h_arq,
        json={"titulo_derivado": "Nova Reportagem de Arquivo", "motivo_reutilizacao": "Contexto histórico"},
    )
    assert reut.status_code == 201, reut.text
    nova_peca = reut.json()
    assert nova_peca["estado"] == EstadoPeca.RASCUNHO.value
    assert any(item["conteudo_id"] == cid for item in nova_peca["conteudos"])

    # Invalidar conteúdo -> reutilização fica bloqueada (409) -> reabrir para Em verificação
    inv = client.post(
        f"/api/conteudos/{cid}/invalidar",
        headers=h_verif,
        json={"motivo": "Revisão temporária", "confirmacao": True},
    )
    assert inv.status_code == 200
    assert (
        client.post(
            f"/api/conteudos/{cid}/reutilizar",
            headers=h_arq,
            json={"titulo_derivado": "Tentativa Bloqueada"},
        ).status_code
        == 409
    )

    reabrir = client.post(
        f"/api/conteudos/{cid}/reabrir",
        headers=h_verif,
        json={"justificacao_correcao": "Registo corrigido e validado com a redação"},
    )
    assert reabrir.status_code == 200
    assert reabrir.json()["estado"] == EstadoConteudo.EM_VERIFICACAO.value
