"""Serviços de domínio de autenticação, passwords Argon2, sessões e auditoria.

Rastreabilidade: RF-31, RF-33, RNF-06, RNF-07, RNF-08, UC-14.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.sistema import Auditoria
from app.models.utilizador import Sessao, Utilizador

_password_hasher = PasswordHasher()


def hash_password(password_plano: str) -> str:
    """Calcula hash adaptativo Argon2 da password (RNF-06)."""
    return _password_hasher.hash(password_plano)


def verificar_password(password_hash: str, password_plano: str) -> bool:
    """Verifica password em texto limpo contra hash Argon2 armazenado."""
    try:
        return _password_hasher.verify(password_hash, password_plano)
    except VerifyMismatchError:
        return False


def registar_auditoria(
    db: Session,
    *,
    acao: str,
    resultado: str,
    utilizador: Utilizador | None = None,
    utilizador_id: uuid.UUID | None = None,
    perfil: str | None = None,
    recurso: str | None = None,
    detalhes: dict[str, Any] | None = None,
    ip_origem: str | None = None,
) -> Auditoria:
    """Regista evento na trilha de auditoria sem nunca incluir identidades de fontes (RF-33, RNF-05)."""
    registo = Auditoria(
        data_hora=datetime.now(UTC),
        utilizador_id=utilizador.id if utilizador else utilizador_id,
        perfil=utilizador.perfil.value if utilizador else perfil,
        acao=acao,
        recurso=recurso,
        resultado=resultado,
        detalhes=detalhes or {},
        ip_origem=ip_origem,
    )
    db.add(registo)
    db.flush()
    return registo


def extrair_ip_pedido(request: Request | None) -> str | None:
    """Extrai o endereço IP de origem para fins de auditoria de segurança."""
    if request is None:
        return None
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


def criar_sessao_e_token(db: Session, utilizador: Utilizador) -> tuple[str, Sessao]:
    """Cria sessão na BD e emite token JWT associado a ``jti`` (RF-31, RNF-07)."""
    settings = get_settings()
    agora = datetime.now(UTC)
    jti = uuid.uuid4().hex
    expira_em = agora + timedelta(hours=settings.session_max_lifetime_hours)

    sessao = Sessao(
        utilizador_id=utilizador.id,
        token_jti=jti,
        criado_em=agora,
        ultima_atividade_em=agora,
        expira_em=expira_em,
        ativa=True,
    )
    db.add(sessao)
    db.flush()

    payload = {
        "sub": str(utilizador.id),
        "perfil": utilizador.perfil.value,
        "jti": jti,
        "iat": int(agora.timestamp()),
        "exp": int(expira_em.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, sessao


def autenticar_utilizador(
    db: Session,
    email: str,
    password: str,
    request: Request | None = None,
) -> tuple[str, Utilizador, Sessao]:
    """Executa UC-14: valida credenciais, bloqueia após 5 falhas, regista auditoria."""
    settings = get_settings()
    ip = extrair_ip_pedido(request)
    email_norm = email.strip().lower()
    agora = datetime.now(UTC)

    utilizador = db.execute(
        select(Utilizador).where(Utilizador.email == email_norm)
    ).scalar_one_or_none()

    if utilizador is None:
        registar_auditoria(
            db,
            acao="autenticacao",
            resultado="recusado",
            recurso="/api/auth/login",
            detalhes={"motivo": "credenciais_invalidas"},
            ip_origem=ip,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "motivo": "Credenciais inválidas.",
                "acao_sugerida": "Verifique o endereço de e-mail e a palavra-passe e tente novamente.",
            },
        )

    # UC-14 E2: Utilizador desativado
    if not utilizador.ativo:
        registar_auditoria(
            db,
            acao="autenticacao",
            resultado="recusado",
            utilizador=utilizador,
            recurso="/api/auth/login",
            detalhes={"motivo": "conta_desativada"},
            ip_origem=ip,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "motivo": "Esta conta de utilizador encontra-se desativada.",
                "acao_sugerida": "Contacte o administrador de TI para reativação.",
            },
        )

    # RNF-07 / UC-14 E1: Bloqueio temporário ativo
    if utilizador.bloqueado_ate and utilizador.bloqueado_ate > agora:
        minutos_restantes = max(1, int((utilizador.bloqueado_ate - agora).total_seconds() // 60) + 1)
        registar_auditoria(
            db,
            acao="autenticacao",
            resultado="recusado",
            utilizador=utilizador,
            recurso="/api/auth/login",
            detalhes={"motivo": "conta_bloqueada_temporariamente"},
            ip_origem=ip,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail={
                "motivo": (
                    "Conta bloqueada temporariamente devido a tentativas de autenticação "
                    f"falhadas consecutivas. Tente novamente dentro de aproximadamente "
                    f"{minutos_restantes} minuto(s)."
                ),
                "acao_sugerida": "Aguarde o fim do período de bloqueio ou contacte o administrador.",
            },
        )

    if not verificar_password(utilizador.password_hash, password):
        utilizador.tentativas_falhadas += 1
        detalhes_falha: dict[str, Any] = {
            "motivo": "password_incorreta",
            "tentativas_falhadas": utilizador.tentativas_falhadas,
        }
        if utilizador.tentativas_falhadas >= settings.max_login_attempts:
            utilizador.bloqueado_ate = agora + timedelta(minutes=settings.account_lockout_minutes)
            detalhes_falha["bloqueado_temporariamente"] = True
            registar_auditoria(
                db,
                acao="bloqueio_conta_autenticacao",
                resultado="recusado",
                utilizador=utilizador,
                recurso="/api/auth/login",
                detalhes=detalhes_falha,
                ip_origem=ip,
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail={
                    "motivo": (
                        f"Conta bloqueada temporariamente por {settings.account_lockout_minutes} "
                        f"minutos após {settings.max_login_attempts} tentativas falhadas seguidas."
                    ),
                    "acao_sugerida": "Aguarde o desbloqueio automático ou contacte o administrador.",
                },
            )

        registar_auditoria(
            db,
            acao="autenticacao",
            resultado="recusado",
            utilizador=utilizador,
            recurso="/api/auth/login",
            detalhes=detalhes_falha,
            ip_origem=ip,
        )
        db.commit()
        restantes = settings.max_login_attempts - utilizador.tentativas_falhadas
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "motivo": "Credenciais inválidas.",
                "acao_sugerida": (
                    f"Verifique a palavra-passe. Restam {restantes} tentativa(s) "
                    "antes do bloqueio temporário da conta."
                ),
            },
        )

    # Sucesso: repor contador de falhas e abrir sessão
    utilizador.tentativas_falhadas = 0
    utilizador.bloqueado_ate = None
    token, sessao = criar_sessao_e_token(db, utilizador)

    registar_auditoria(
        db,
        acao="autenticacao",
        resultado="sucesso",
        utilizador=utilizador,
        recurso="/api/auth/login",
        detalhes={"sessao_id": str(sessao.id)},
        ip_origem=ip,
    )
    db.commit()
    return token, utilizador, sessao


def validar_token_e_sessao(db: Session, token: str) -> tuple[Utilizador, Sessao]:
    """Valida JWT, verifica sessão ativa e timeout de 30 min de inatividade (RNF-07, RF-31)."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "motivo": "Sessão inválida ou expirada.",
                "acao_sugerida": "Inicie sessão novamente.",
            },
        ) from exc

    jti = payload.get("jti")
    sub = payload.get("sub")
    if not jti or not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "motivo": "Token de autenticação incompleto.",
                "acao_sugerida": "Inicie sessão novamente.",
            },
        )

    sessao = db.execute(select(Sessao).where(Sessao.token_jti == jti)).scalar_one_or_none()
    if sessao is None or not sessao.ativa:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "motivo": "A sessão foi encerrada ou já não é válida.",
                "acao_sugerida": "Inicie sessão novamente.",
            },
        )

    agora = datetime.now(UTC)
    if sessao.expira_em <= agora:
        sessao.ativa = False
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "motivo": "A sessão atingiu o tempo máximo de validade.",
                "acao_sugerida": "Inicie sessão novamente.",
            },
        )

    inatividade = agora - sessao.ultima_atividade_em
    if inatividade > timedelta(minutes=settings.session_idle_timeout_minutes):
        sessao.ativa = False
        registar_auditoria(
            db,
            acao="sessao_expirada_inatividade",
            resultado="recusado",
            utilizador_id=sessao.utilizador_id,
            detalhes={"inatividade_segundos": int(inatividade.total_seconds())},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "motivo": (
                    f"Sessão terminada por inatividade superior a "
                    f"{settings.session_idle_timeout_minutes} minutos (RNF-07)."
                ),
                "acao_sugerida": "Inicie sessão novamente para continuar.",
            },
        )

    utilizador = db.get(Utilizador, uuid.UUID(sub))
    if utilizador is None or not utilizador.ativo:
        sessao.ativa = False
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "motivo": "Utilizador inativo ou inexistente.",
                "acao_sugerida": "Contacte o administrador de TI.",
            },
        )

    # Atualiza timestamp de última atividade
    sessao.ultima_atividade_em = agora
    db.commit()
    return utilizador, sessao
