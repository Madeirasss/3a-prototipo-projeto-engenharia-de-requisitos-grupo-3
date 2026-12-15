"""Ponto de entrada FastAPI da API GIC (OpenAPI automático e tratamento de erros RI-06).

Rastreabilidade: Secção 2.5, RI-06, RI-08, RNF-17, RNF-18.
"""

import logging
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import inspect, text

from app.config import get_settings
from app.database import SessionLocal, engine
from app.domain.state_machine import TransicaoInvalidaError
from app.routers import admin, auth, conteudos, direcao, fontes, notificacoes, pecas, publico
from app.seed import executar_seed

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("gic.api")


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    """Garante dados iniciais idempotentes no arranque se a BD estiver vazia (RP-04)."""
    em_teste = bool(os.environ.get("PYTEST_CURRENT_TEST")) or bool(application.dependency_overrides)
    if settings.auto_seed and not em_teste:
        try:
            if inspect(engine).has_table("utilizadores"):
                executar_seed()
            else:
                logger.warning(
                    "Tabela 'utilizadores' ausente; execute 'alembic upgrade head' antes de arrancar."
                )
        except Exception:
            logger.exception("Falha ao executar auto-seed idempotente no arranque.")
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
    description=(
        "API REST do Sistema de Gestão e Integridade de Conteúdos Digitais (GIC). "
        "Documentada automaticamente via OpenAPI (RI-08) e única interface de acesso "
        "aos dados pelo portal web."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(TransicaoInvalidaError)
async def handle_transicao_invalida(
    _request: Request, exc: TransicaoInvalidaError
) -> JSONResponse:
    """Converte erros da máquina de estados em respostas HTTP 409 claras em PT-PT (RI-06)."""
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": {
                "motivo": exc.mensagem,
                "acao_sugerida": exc.acao_sugerida
                or "Verifique o estado atual do conteúdo e tente novamente.",
            }
        },
    )


@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Formata erros de validação de entrada em português sem expor dados internos (RI-06)."""
    campos = [
        ".".join(str(p) for p in err.get("loc", []) if p != "body") for err in exc.errors()
    ]
    resumo = ", ".join(c for c in campos if c) or "dados enviados"
    return JSONResponse(
        status_code=422,
        content={
            "detail": {
                "motivo": f"Dados inválidos ou em falta nos campos: {resumo}.",
                "acao_sugerida": "Corrija os campos assinalados e volte a submeter o formulário.",
            }
        },
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
    """Captura falhas imprevistas sem expor stacktraces nem detalhes internos (RI-06)."""
    if isinstance(exc, HTTPException):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    logger.exception("Erro interno não tratado na API GIC")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": {
                "motivo": "Ocorreu um erro interno ao processar o pedido.",
                "acao_sugerida": "Tente novamente mais tarde ou contacte o administrador de TI.",
            }
        },
    )


@app.get("/api/health", tags=["Sistema"])
def healthcheck() -> dict[str, str]:
    """Verifica disponibilidade da API e conectividade à base de dados PostgreSQL."""
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {"estado": "ok", "servico": "gic-api"}


app.include_router(auth.router)
app.include_router(fontes.router)
app.include_router(conteudos.router)
app.include_router(pecas.router)
app.include_router(publico.router)
app.include_router(admin.router)
app.include_router(direcao.router)
app.include_router(notificacoes.router)
