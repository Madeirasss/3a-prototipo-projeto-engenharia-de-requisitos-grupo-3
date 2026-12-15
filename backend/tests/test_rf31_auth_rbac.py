"""Testes de aceitação para RF-31 (Autenticação e menor privilégio), UC-14, RNF-06, RNF-07, RNF-08, RNF-09.

Critério RF-31: sem autenticação nenhuma funcionalidade interna é acessível;
o jornalista de teste só vê os seus conteúdos e os das peças em que participa;
pedidos sem permissão são recusados no servidor (403 + registo na auditoria).
"""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.sistema import Auditoria
from app.models.utilizador import Sessao, Utilizador
from tests.conftest import autenticar_header


def test_rf31_sem_autenticacao_endpoints_internos_recusados(client: TestClient) -> None:
    """RF-31: nenhuma funcionalidade interna é acessível sem autenticação."""
    for method, url in [
        ("GET", "/api/auth/me"),
        ("GET", "/api/admin/utilizadores"),
        ("GET", "/api/admin/auditoria"),
        ("GET", "/api/admin/configuracoes"),
        ("GET", "/api/notificacoes"),
    ]:
        resp = client.request(method, url)
        assert resp.status_code == 401, f"Endpoint {url} deveria exigir autenticação"


def test_rf31_password_guardada_com_argon2(
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RNF-06: credenciais guardadas com função de hash adaptativa (Argon2)."""
    for u in utilizadores_demo.values():
        assert u.password_hash.startswith("$argon2")
        assert "GicDemo2026!" not in u.password_hash


def test_rf31_bloqueio_temporario_apos_5_falhas_seguidas(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-31 / RNF-07 / UC-14 E1: bloqueia conta temporariamente após 5 falhas seguidas."""
    email = utilizadores_demo["fornecedor1"].email
    for tentativa in range(1, 5):
        resp = client.post("/api/auth/login", json={"email": email, "password": "Errada!"})
        assert resp.status_code == 401, f"Tentativa {tentativa} deveria devolver 401"

    # 5.ª falha bloqueia a conta (423 Locked)
    resp5 = client.post("/api/auth/login", json={"email": email, "password": "Errada!"})
    assert resp5.status_code == 423

    # Mesmo com password correta enquanto bloqueado, recusa com 423
    resp_correta = client.post("/api/auth/login", json={"email": email, "password": "GicDemo2026!"})
    assert resp_correta.status_code == 423

    # Registo presente na trilha de auditoria (RF-33)
    auditoria = db_session.execute(
        select(Auditoria).where(Auditoria.acao == "bloqueio_conta_autenticacao")
    ).scalars().all()
    assert len(auditoria) >= 1


def test_rf31_expiracao_sessao_apos_30_min_inatividade(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-31 / RNF-07: sessão inativa superior a 30 minutos expira no servidor."""
    headers = autenticar_header(client, utilizadores_demo["verificador"].email)
    assert client.get("/api/auth/me", headers=headers).status_code == 200

    # Simula 31 minutos de inatividade na BD
    sessao = db_session.execute(
        select(Sessao).where(Sessao.utilizador_id == utilizadores_demo["verificador"].id)
    ).scalar_one()
    sessao.ultima_atividade_em = datetime.now(UTC) - timedelta(minutes=31)
    db_session.commit()

    resp = client.get("/api/auth/me", headers=headers)
    assert resp.status_code == 401
    assert "inatividade" in resp.json()["detail"]["motivo"].lower()


def test_rf31_logout_encerra_sessao(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """UC-14 A1: terminar sessão invalida imediatamente o token."""
    headers = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_rf31_pedido_sem_permissao_recusado_403_e_auditado(
    client: TestClient,
    db_session: Session,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-31 / RNF-08 / RF-33: jornalista não acede a rotas de administrador (403 + auditoria)."""
    headers = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    resp = client.get("/api/admin/auditoria", headers=headers)
    assert resp.status_code == 403

    registos = db_session.execute(
        select(Auditoria).where(
            Auditoria.acao == "acesso_recusado",
            Auditoria.utilizador_id == utilizadores_demo["fornecedor1"].id,
        )
    ).scalars().all()
    assert len(registos) == 1
    assert registos[0].resultado == "recusado"


def test_rf32_rnf09_admin_gere_utilizadores_pseudonimiza_e_protege_ultimo_admin(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-32 / RNF-09: impede desativar último admin e suporta pseudonimização RGPD."""
    headers_admin = autenticar_header(client, utilizadores_demo["administrador"].email)
    admin_id = str(utilizadores_demo["administrador"].id)

    # Impede desativar o único administrador
    resp_ultimo = client.patch(
        f"/api/admin/utilizadores/{admin_id}",
        headers=headers_admin,
        json={"ativo": False},
    )
    assert resp_ultimo.status_code == 409

    # Pseudonimiza fornecedor2 e impede login subsequente (UC-14 E2)
    f2_id = str(utilizadores_demo["fornecedor2"].id)
    resp_pseudo = client.patch(
        f"/api/admin/utilizadores/{f2_id}",
        headers=headers_admin,
        json={"pseudonimizar": True},
    )
    assert resp_pseudo.status_code == 200
    dados = resp_pseudo.json()
    assert dados["pseudonimizado"] is True
    assert dados["ativo"] is False
    assert "Bruno" not in dados["nome"]

    # Login com e-mail pseudonimizado falha
    resp_login = client.post(
        "/api/auth/login",
        json={"email": dados["email"], "password": "GicDemo2026!"},
    )
    assert resp_login.status_code == 403
