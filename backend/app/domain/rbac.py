"""Controlo de acesso baseado em perfis e princípio do menor privilégio no servidor.

Rastreabilidade: RF-31, RF-33, RNF-08, RD-06, RN-10, UC-14, Secção 4.1.
Todas as decisões de permissão ocorrem no servidor; recusas devolvem HTTP 403 e
geram registo obrigatório na trilha de auditoria.
"""

from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import exists, false, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql import Select

from app.database import get_db
from app.domain.auth import extrair_ip_pedido, registar_auditoria, validar_token_e_sessao
from app.models.conteudo import Conteudo
from app.models.enums import EstadoConteudo, PerfilNome
from app.models.peca import PecaConteudo, PecaParticipante
from app.models.utilizador import Sessao, Utilizador

_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class ContextoAutenticado:
    """Utilizador e sessão validados no servidor para o pedido corrente."""

    utilizador: Utilizador
    sessao: Sessao


def obter_contexto_autenticado(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> ContextoAutenticado:
    """Exige autenticação Bearer obrigatória em todas as funcionalidades internas (RF-31)."""
    token: str | None = None
    if credentials and credentials.scheme.lower() == "bearer":
        token = credentials.credentials
    elif "token" in request.query_params:
        # Suporte opcional para elementos <img>/<video> que abrem stream autenticado
        token = request.query_params["token"]

    if not token:
        registar_auditoria(
            db,
            acao="acesso_sem_autenticacao",
            resultado="recusado",
            recurso=str(request.url.path),
            detalhes={"metodo": request.method},
            ip_origem=extrair_ip_pedido(request),
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "motivo": "Autenticação obrigatória para aceder a funcionalidades internas do GIC.",
                "acao_sugerida": "Inicie sessão com as suas credenciais internas.",
            },
        )

    utilizador, sessao = validar_token_e_sessao(db, token)
    return ContextoAutenticado(utilizador=utilizador, sessao=sessao)


def exigir_perfis(*perfis_permitidos: PerfilNome) -> Callable[..., ContextoAutenticado]:
    """Dependência FastAPI que impõe perfis autorizados no servidor e audita recusas 403 (RNF-08)."""

    def _dependencia(
        request: Request,
        ctx: ContextoAutenticado = Depends(obter_contexto_autenticado),
        db: Session = Depends(get_db),
    ) -> ContextoAutenticado:
        if ctx.utilizador.perfil not in perfis_permitidos:
            recusar_acesso_com_auditoria(
                db=db,
                utilizador=ctx.utilizador,
                request=request,
                motivo=(
                    f"O perfil «{ctx.utilizador.perfil.value}» não tem permissão "
                    "para executar esta operação."
                ),
                detalhes={
                    "perfis_exigidos": [p.value for p in perfis_permitidos],
                    "metodo": request.method,
                },
            )
        return ctx

    return _dependencia


def recusar_acesso_com_auditoria(
    *,
    db: Session,
    utilizador: Utilizador,
    request: Request | None,
    motivo: str,
    recurso: str | None = None,
    detalhes: dict[str, object] | None = None,
) -> None:
    """Regista tentativa recusada na trilha de auditoria e lança HTTP 403 (RNF-08, RI-06)."""
    caminho = recurso or (str(request.url.path) if request else "desconhecido")
    registar_auditoria(
        db,
        acao="acesso_recusado",
        resultado="recusado",
        utilizador=utilizador,
        recurso=caminho,
        detalhes={"motivo": motivo, **(detalhes or {})},
        ip_origem=extrair_ip_pedido(request),
    )
    db.commit()
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={
            "motivo": motivo,
            "acao_sugerida": (
                "Utilize uma conta com o perfil adequado ou solicite acesso ao editor responsável."
            ),
        },
    )


def aplicar_filtro_menor_privilegio_conteudos(
    stmt: Select[Conteudo],
    utilizador: Utilizador,
) -> Select[Conteudo]:
    """Filtra listagem de conteúdos consoante o princípio do menor privilégio (RF-31, Secção 4.1)."""
    perfil = utilizador.perfil

    if perfil == PerfilNome.FORNECEDOR:
        # Jornalista/fornecedor vê apenas os conteúdos que submeteu OU ligados a peças em que participa
        participa_na_peca = exists(
            select(1)
            .select_from(PecaConteudo)
            .join(PecaParticipante, PecaParticipante.peca_id == PecaConteudo.peca_id)
            .where(
                PecaConteudo.conteudo_id == Conteudo.id,
                PecaParticipante.utilizador_id == utilizador.id,
            )
        )
        return stmt.where(
            or_(Conteudo.submetido_por_id == utilizador.id, participa_na_peca)
        )

    if perfil == PerfilNome.EDITOR_IMAGEM:
        # Editor de imagem/vídeo vê conteúdos Aprovados, Em edição e derivados/pendentes que editou
        return stmt.where(
            or_(
                Conteudo.estado.in_(
                    [EstadoConteudo.APROVADO, EstadoConteudo.EM_EDICAO, EstadoConteudo.PUBLICADO]
                ),
                Conteudo.submetido_por_id == utilizador.id,
            )
        )

    if perfil == PerfilNome.VERIFICADOR:
        return stmt

    if perfil == PerfilNome.EDITOR_RESPONSAVEL:
        return stmt

    if perfil == PerfilNome.ARQUIVO:
        return stmt.where(
            Conteudo.estado.in_(
                [EstadoConteudo.PUBLICADO, EstadoConteudo.ARQUIVADO, EstadoConteudo.BLOQUEADO]
            )
        )

    # Administrador e Direção não veem conteúdos de fontes (Secção 4.1 / RF-31)
    return stmt.where(false())


def verificar_acesso_conteudo(
    db: Session,
    utilizador: Utilizador,
    conteudo: Conteudo,
    request: Request | None = None,
) -> None:
    """Valida acesso individual a um conteúdo; recusa com 403 + auditoria se não autorizado."""
    perfil = utilizador.perfil

    if perfil in (PerfilNome.ADMINISTRADOR, PerfilNome.DIRECAO):
        recusar_acesso_com_auditoria(
            db=db,
            utilizador=utilizador,
            request=request,
            motivo=(
                f"O perfil «{perfil.value}» não tem autorização para consultar conteúdos "
                "nem dados de fontes (menor privilégio, RF-31)."
            ),
            recurso=f"/api/conteudos/{conteudo.id}",
        )

    if perfil in (PerfilNome.VERIFICADOR, PerfilNome.EDITOR_RESPONSAVEL):
        return

    if perfil == PerfilNome.FORNECEDOR:
        if conteudo.submetido_por_id == utilizador.id:
            return
        participa = db.execute(
            select(1)
            .select_from(PecaConteudo)
            .join(PecaParticipante, PecaParticipante.peca_id == PecaConteudo.peca_id)
            .where(
                PecaConteudo.conteudo_id == conteudo.id,
                PecaParticipante.utilizador_id == utilizador.id,
            )
            .limit(1)
        ).first()
        if participa is not None:
            return
        recusar_acesso_com_auditoria(
            db=db,
            utilizador=utilizador,
            request=request,
            motivo=(
                "Não tem acesso a este conteúdo: apenas pode consultar conteúdos "
                "que submeteu ou que pertençam a peças em que participa."
            ),
            recurso=f"/api/conteudos/{conteudo.id}",
        )

    if perfil == PerfilNome.EDITOR_IMAGEM:
        if (
            conteudo.estado
            in (EstadoConteudo.APROVADO, EstadoConteudo.EM_EDICAO, EstadoConteudo.PUBLICADO)
            or conteudo.submetido_por_id == utilizador.id
        ):
            return
        recusar_acesso_com_auditoria(
            db=db,
            utilizador=utilizador,
            request=request,
            motivo="O editor de imagem/vídeo só pode aceder a conteúdos aprovados ou em edição.",
            recurso=f"/api/conteudos/{conteudo.id}",
        )

    if perfil == PerfilNome.ARQUIVO:
        if conteudo.estado in (
            EstadoConteudo.PUBLICADO,
            EstadoConteudo.ARQUIVADO,
            EstadoConteudo.BLOQUEADO,
        ):
            return
        recusar_acesso_com_auditoria(
            db=db,
            utilizador=utilizador,
            request=request,
            motivo="O perfil de arquivo apenas pode consultar conteúdos publicados ou arquivados.",
            recurso=f"/api/conteudos/{conteudo.id}",
        )


def pode_ver_localizacao_exata(utilizador: Utilizador, conteudo: Conteudo) -> bool:
    """Determina se o utilizador tem permissão para ver a localização exata da captação (RD-06)."""
    if utilizador.perfil in (PerfilNome.VERIFICADOR, PerfilNome.EDITOR_RESPONSAVEL):
        return True
    return utilizador.perfil == PerfilNome.FORNECEDOR and conteudo.submetido_por_id == utilizador.id
