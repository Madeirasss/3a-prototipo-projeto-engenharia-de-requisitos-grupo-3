"""Testes de requisitos não funcionais (RNF-01, RNF-02, RNF-10) e idempotência do seed (RP-04).

Rastreabilidade: RNF-01 (< 60 s peças afetadas), RNF-02 (< 5 s página de verificação com 50 registos),
RNF-10 (integridade cadeia Ed25519), RP-04 (seed sintético idempotente).
"""

import time
import uuid
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.chain import acrescentar_operacao
from app.models.conteudo import Conteudo, Derivacao
from app.models.enums import EstadoConteudo, EstadoPeca, OrigemDeclarada, TipoMedia, TipoOperacao
from app.models.peca import Peca, PecaConteudo
from app.models.sistema import Auditoria, Notificacao
from app.models.utilizador import Utilizador
from app.seed import executar_seed, gerar_imagem_sintetica_bytes
from tests.conftest import autenticar_header


def test_rnf02_vista_verificacao_50_registos_menos_5_segundos(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RNF-02 / RNF-10: vista de verificação com cadeia de 50 registos assinados carrega em < 5 s."""
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)

    sub = client.post(
        "/api/conteudos",
        headers=h_forn,
        files={
            "ficheiro": (
                "foto_real_50ops.jpg",
                gerar_imagem_sintetica_bytes(etiqueta="BENCH-50"),
                "image/jpeg",
            )
        },
        data={
            "titulo": "Conteúdo Benchmark 50 Operações",
            "tipo_media": "imagem",
            "data_captacao": datetime.now(UTC).isoformat(),
            "local_captacao": "Funchal",
            "origem_declarada": "captado",
        },
    ).json()
    cid = uuid.UUID(sub["conteudo"]["id"])
    hash_c = sub["conteudo"]["hash_sha256"]

    # Acrescenta 48 operações adicionais assinadas Ed25519 (total = 50 registos na cadeia)
    for idx in range(48):
        acrescentar_operacao(
            db_session,
            conteudo_id=cid,
            tipo=TipoOperacao.METADADOS,
            autor_id=utilizadores_demo["editor_imagem"].id,
            detalhes={"revisao": idx + 1},
            hash_antes=hash_c,
            hash_depois=hash_c,
        )
    db_session.commit()

    tempos_ms: list[float] = []
    for _ in range(5):
        t0 = time.perf_counter()
        resp = client.get(f"/api/conteudos/{cid}/verificacao", headers=h_verif)
        elapsed_ms = (time.perf_counter() - t0) * 1000
        assert resp.status_code == 200
        body = resp.json()
        assert body["integridade_cadeia"]["integra"] is True
        assert body["integridade_cadeia"]["total_registos"] == 50
        tempos_ms.append(elapsed_ms)

    assert max(tempos_ms) < 5000.0, f"Tempo máximo excedeu 5 s: {tempos_ms}"


def test_rnf01_consulta_recursiva_grafo_profundo_e_ciclos_menos_60_segundos(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RNF-01 / RF-25: grafo com 25 níveis, ramificações, ciclos e 15 peças responde em < 60 s (p95)."""
    h_verif = autenticar_header(client, utilizadores_demo["verificador"].email)
    forn = utilizadores_demo["fornecedor1"]
    resp_u = utilizadores_demo["editor_responsavel"]
    agora = datetime.now(UTC)

    conteudos_ids: list[uuid.UUID] = []
    for i in range(26):
        c = Conteudo(
            titulo=f"Nó Benchmark {i}",
            nome_ficheiro_original=f"bench_{i}.jpg",
            caminho_ficheiro=f"/tmp/bench_{i}.jpg",
            tipo_media=TipoMedia.IMAGEM,
            mime_type="image/jpeg",
            tamanho_bytes=1024,
            hash_sha256=f"{i:064x}",
            data_captacao=agora,
            local_captacao="Funchal",
            origem_declarada=OrigemDeclarada.CAPTADO,
            estado=EstadoConteudo.PUBLICADO,
            submetido_por_id=forn.id,
        )
        db_session.add(c)
        db_session.flush()
        conteudos_ids.append(c.id)

    # Cadeia linear de 25 níveis + ramificações + ciclo de regresso à raiz
    for i in range(25):
        db_session.add(Derivacao(origem_id=conteudos_ids[i], derivado_id=conteudos_ids[i + 1]))
    db_session.add(Derivacao(origem_id=conteudos_ids[25], derivado_id=conteudos_ids[0]))
    db_session.add(Derivacao(origem_id=conteudos_ids[10], derivado_id=conteudos_ids[20]))

    for p_idx in range(15):
        peca = Peca(
            titulo=f"Peça Benchmark #{p_idx + 1}",
            estado=EstadoPeca.PUBLICADA,
            responsavel_id=resp_u.id,
            publicado_em=agora,
        )
        db_session.add(peca)
        db_session.flush()
        db_session.add(
            PecaConteudo(peca_id=peca.id, conteudo_id=conteudos_ids[p_idx + 5], direto=True)
        )
    db_session.commit()

    tempos_ms: list[float] = []
    for _ in range(10):
        t0 = time.perf_counter()
        r = client.get(f"/api/conteudos/{conteudos_ids[0]}/pecas-afetadas", headers=h_verif)
        elapsed_ms = (time.perf_counter() - t0) * 1000
        assert r.status_code == 200
        body = r.json()
        assert body["total_derivados"] == 25
        assert body["total_pecas_afetadas"] == 15
        tempos_ms.append(elapsed_ms)

    assert max(tempos_ms) < 60_000.0


def test_seed_idempotente_executa_duas_vezes_sem_duplicar(db_session: Session) -> None:
    """RP-04: script de seed gera cenário de demo completo e é idempotente."""
    executar_seed(db_session)
    total_pecas_1 = db_session.execute(select(func.count(Peca.id))).scalar_one()
    total_conteudos_1 = db_session.execute(select(func.count(Conteudo.id))).scalar_one()
    total_auditoria_1 = db_session.execute(select(func.count(Auditoria.id))).scalar_one()
    total_notifs_1 = db_session.execute(select(func.count(Notificacao.id))).scalar_one()

    assert total_pecas_1 >= 7  # 5 peças da cadeia de 3 níveis + 1 ciclo + 1 arquivo
    assert total_conteudos_1 >= 13
    assert total_auditoria_1 >= 3
    assert total_notifs_1 >= 1

    estados = set(db_session.execute(select(Conteudo.estado)).scalars().all())
    assert {
        EstadoConteudo.PENDENTE_VERIFICACAO,
        EstadoConteudo.DEVOLVIDO_FORNECEDOR,
        EstadoConteudo.APROVADO,
        EstadoConteudo.REJEITADO,
        EstadoConteudo.PUBLICADO,
        EstadoConteudo.ARQUIVADO,
    }.issubset(estados)

    # Segunda execução não duplica nada
    executar_seed(db_session)
    assert db_session.execute(select(func.count(Peca.id))).scalar_one() == total_pecas_1
    assert db_session.execute(select(func.count(Conteudo.id))).scalar_one() == total_conteudos_1
    assert db_session.execute(select(func.count(Auditoria.id))).scalar_one() == total_auditoria_1
    assert db_session.execute(select(func.count(Notificacao.id))).scalar_one() == total_notifs_1
