"""Router público de consulta de origem (SEM autenticação nem registo do leitor).

Rastreabilidade: RF-29, RF-30, RI-04, RD-06, RNF-05, RNF-14, RL-04, UC-10.
"""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.domain.config_service import garantir_configuracoes_padrao, obter_organizacao_responsavel
from app.models.enums import EstadoConteudo, EstadoPeca
from app.models.peca import Peca, PecaConteudo, ResumoPublico
from app.schemas.peca import ResumoPublicoConteudoOut, ResumoPublicoPecaOut
from app.services.pecas_service import obter_resumo_publico_conteudo, obter_resumo_publico_peca

router = APIRouter(prefix="/api/publico", tags=["Consulta Pública de Origem (UC-10 / RF-29)"])


@router.get("/conteudos/{conteudo_id}", response_model=ResumoPublicoConteudoOut)
def get_resumo_publico_conteudo(
    conteudo_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ResumoPublicoConteudoOut:
    """Consulta pública direta da origem de um conteúdo sem login nem identidades (RF-29, RF-30)."""
    return obter_resumo_publico_conteudo(db, conteudo_id)


@router.get("/pecas/{peca_id}", response_model=ResumoPublicoPecaOut)
def get_resumo_publico_peca(
    peca_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ResumoPublicoPecaOut:
    """Consulta pública direta da origem dos conteúdos de uma peça publicada (RF-29, RI-04)."""
    return obter_resumo_publico_peca(db, peca_id)


@router.get("/pecas", response_model=list[ResumoPublicoPecaOut])
def listar_pecas_publicadas_publico(
    pesquisa: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[ResumoPublicoPecaOut]:
    """Lista pública de peças publicadas sem dados internos e sem queries N+1 (RF-29, RI-04)."""
    garantir_configuracoes_padrao(db)
    organizacao = obter_organizacao_responsavel(db)

    stmt = (
        select(Peca)
        .options(selectinload(Peca.associacoes).selectinload(PecaConteudo.conteudo))
        .where(Peca.estado == EstadoPeca.PUBLICADA)
        .order_by(Peca.publicado_em.desc())
        .offset(offset)
        .limit(limit)
    )
    if pesquisa and pesquisa.strip():
        stmt = stmt.where(Peca.titulo.ilike(f"%{pesquisa.strip()}%"))

    pecas = db.execute(stmt).scalars().all()
    ids_conteudos = {
        assoc.conteudo_id for peca in pecas for assoc in peca.associacoes if assoc.direto
    }
    resumos_por_conteudo: dict[uuid.UUID, ResumoPublico] = {}
    if ids_conteudos:
        resumos = db.execute(
            select(ResumoPublico).where(ResumoPublico.conteudo_id.in_(ids_conteudos))
        ).scalars().all()
        resumos_por_conteudo = {r.conteudo_id: r for r in resumos}

    saida: list[ResumoPublicoPecaOut] = []
    for peca in pecas:
        conteudos_out: list[ResumoPublicoConteudoOut] = []
        for assoc in peca.associacoes:
            if not assoc.direto:
                continue
            c = assoc.conteudo
            if c.estado == EstadoConteudo.BLOQUEADO or c.bloqueado_por_propagacao:
                conteudos_out.append(
                    ResumoPublicoConteudoOut(
                        conteudo_id=c.id,
                        estado_publico="retirado",
                        titulo=None,
                        tipo_media=c.tipo_media,
                        mensagem_estado=(
                            "Conteúdo retirado: este material foi bloqueado pela redação por não "
                            "cumprir os critérios de integridade e veracidade."
                        ),
                        origem_geral=None,
                        operacoes_gerais=[],
                        indicacao_ia=None,
                        organizacao_responsavel=organizacao,
                        regiao_geral=None,
                        publicado_em=None,
                    )
                )
                continue

            resumo = resumos_por_conteudo.get(c.id)
            if resumo is None or c.estado not in (
                EstadoConteudo.PUBLICADO,
                EstadoConteudo.ARQUIVADO,
            ):
                conteudos_out.append(
                    ResumoPublicoConteudoOut(
                        conteudo_id=c.id,
                        estado_publico="nao_verificado",
                        titulo=None,
                        tipo_media=c.tipo_media,
                        mensagem_estado=(
                            "Origem não verificada: este conteúdo ainda não concluiu o processo "
                            "de verificação e publicação editorial."
                        ),
                        origem_geral=None,
                        operacoes_gerais=[],
                        indicacao_ia=None,
                        organizacao_responsavel=organizacao,
                        regiao_geral=None,
                        publicado_em=None,
                    )
                )
                continue

            conteudos_out.append(
                ResumoPublicoConteudoOut(
                    conteudo_id=c.id,
                    estado_publico="verificado",
                    titulo=c.titulo,
                    tipo_media=c.tipo_media,
                    mensagem_estado="Origem verificada e publicada pela redação.",
                    origem_geral=resumo.origem_geral,
                    operacoes_gerais=list(resumo.operacoes_gerais),
                    indicacao_ia=resumo.indicacao_ia,
                    organizacao_responsavel=resumo.organizacao_responsavel,
                    regiao_geral=resumo.regiao_geral,
                    publicado_em=resumo.gerado_em,
                )
            )

        saida.append(
            ResumoPublicoPecaOut(
                peca_id=peca.id,
                estado_publico="publicada",
                titulo=peca.titulo,
                mensagem_estado="Resumo público de proveniência dos conteúdos desta peça.",
                organizacao_responsavel=organizacao,
                publicado_em=peca.publicado_em,
                conteudos=conteudos_out,
            )
        )
    return saida