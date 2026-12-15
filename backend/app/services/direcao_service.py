"""Cálculo de indicadores agregados para a Direção (RF-17 / RF-35, RNG-07)."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.analise_ia import AnaliseIA
from app.models.conteudo import Conteudo
from app.models.enums import EstadoConteudo, EstadoPeca, OrigemDeclarada, TipoOperacao
from app.models.operacao import Operacao
from app.models.peca import Peca, PecaConteudo, ResumoPublico
from app.schemas.direcao import (
    DistribuicaoEstadoOut,
    IndicadoresAdocaoOut,
    IndicadoresConteudosOut,
    IndicadoresDesempenhoOut,
    IndicadoresDirecaoOut,
)

META_ADOCAO_PCT = 90.0
META_VERIFICACAO_MINUTOS = 5.0
META_RASTREIO_SEGUNDOS = 60.0


def _em_periodo(valor: datetime, desde: datetime, ate: datetime) -> bool:
    """Compara datas UTC, incluindo valores sem fuso devolvidos por SQLite."""
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=UTC)
    return desde <= valor <= ate


def obter_indicadores_direcao(
    db: Session,
    *,
    periodo_dias: int = 30,
) -> IndicadoresDirecaoOut:
    """Calcula métricas para a janela indicada sem devolver informação identificável."""
    ate = datetime.now(UTC)
    desde = ate - timedelta(days=periodo_dias)

    todas_pecas = db.execute(select(Peca)).scalars().all()
    pecas = [
        peca
        for peca in todas_pecas
        if _em_periodo(peca.criado_em, desde, ate)
        or (
            peca.publicado_em is not None
            and _em_periodo(peca.publicado_em, desde, ate)
        )
    ]
    publicadas = [
        peca
        for peca in pecas
        if peca.estado == EstadoPeca.PUBLICADA
        and peca.publicado_em is not None
        and _em_periodo(peca.publicado_em, desde, ate)
    ]
    pecas_rascunho = sum(
        1
        for peca in pecas
        if peca.estado == EstadoPeca.RASCUNHO and _em_periodo(peca.criado_em, desde, ate)
    )

    pecas_com_resumo = {
        peca_id
        for peca_id in db.execute(
            select(ResumoPublico.peca_id)
            .where(ResumoPublico.gerado_em >= desde, ResumoPublico.gerado_em <= ate)
            .distinct()
        ).scalars()
        if peca_id is not None
    }
    pecas_com_origem = 0
    for peca in publicadas:
        if peca.id in pecas_com_resumo:
            pecas_com_origem += 1
            continue
        conteudos_diretos = [assoc.conteudo for assoc in peca.associacoes if assoc.direto]
        if conteudos_diretos and all(
            conteudo.origem_declarada != OrigemDeclarada.NAO_DECLARADA
            or conteudo.fonte_id is not None
            for conteudo in conteudos_diretos
        ):
            pecas_com_origem += 1

    percentagem_adocao = (
        round(pecas_com_origem / len(publicadas) * 100.0, 1) if publicadas else 0.0
    )

    operacoes_verificacao = db.execute(
        select(Operacao.conteudo_id, Operacao.tipo, Operacao.data_hora)
        .where(
            Operacao.tipo.in_(
                [
                    TipoOperacao.ABERTURA_VERIFICACAO,
                    TipoOperacao.PARECER_APROVADO,
                    TipoOperacao.PARECER_REJEITADO,
                    TipoOperacao.PARECER_DEVOLVIDO,
                ]
            )
        )
        .order_by(Operacao.conteudo_id.asc(), Operacao.ordem.asc())
    ).all()

    abertura_por_conteudo: dict[uuid.UUID, datetime] = {}
    duracoes_verificacao_segundos: list[float] = []
    for conteudo_id, tipo, data_hora in operacoes_verificacao:
        if tipo == TipoOperacao.ABERTURA_VERIFICACAO:
            abertura_por_conteudo[conteudo_id] = data_hora
        elif conteudo_id in abertura_por_conteudo:
            inicio = abertura_por_conteudo.pop(conteudo_id)
            if inicio.tzinfo is None:
                inicio = inicio.replace(tzinfo=UTC)
            if data_hora.tzinfo is None:
                data_hora = data_hora.replace(tzinfo=UTC)
            delta = (data_hora - inicio).total_seconds()
            if _em_periodo(data_hora, desde, ate) and delta >= 0:
                duracoes_verificacao_segundos.append(delta)

    if duracoes_verificacao_segundos:
        media_verificacao_segundos = round(
            sum(duracoes_verificacao_segundos) / len(duracoes_verificacao_segundos), 2
        )
        media_verificacao_minutos = round(media_verificacao_segundos / 60.0, 2)
        cumpre_meta_verificacao: bool | None = (
            media_verificacao_minutos <= META_VERIFICACAO_MINUTOS
        )
    else:
        media_verificacao_segundos = None
        media_verificacao_minutos = None
        cumpre_meta_verificacao = None

    filtro_analises = (AnaliseIA.analisado_em >= desde) & (AnaliseIA.analisado_em <= ate)
    total_analises_ia = int(
        db.execute(select(func.count(AnaliseIA.id)).where(filtro_analises)).scalar_one()
    )
    media_ia_raw: float | None = db.execute(
        select(func.avg(AnaliseIA.duracao_ms)).where(filtro_analises)
    ).scalar_one()
    media_ia_ms = round(float(media_ia_raw), 1) if media_ia_raw is not None else None

    filtro_conteudos = (Conteudo.criado_em >= desde) & (Conteudo.criado_em <= ate)
    total_conteudos = int(
        db.execute(select(func.count(Conteudo.id)).where(filtro_conteudos)).scalar_one()
    )
    suspeitos = int(
        db.execute(
            select(func.count(Conteudo.id)).where(
                filtro_conteudos,
                Conteudo.suspeito.is_(True),
            )
        ).scalar_one()
    )
    bloqueados = int(
        db.execute(
            select(func.count(Conteudo.id)).where(
                filtro_conteudos,
                Conteudo.estado == EstadoConteudo.BLOQUEADO,
            )
        ).scalar_one()
    )
    com_fonte = int(
        db.execute(
            select(func.count(Conteudo.id)).where(
                filtro_conteudos,
                Conteudo.fonte_id.is_not(None),
            )
        ).scalar_one()
    )
    em_cofre = int(
        db.execute(
            select(func.count(Conteudo.id)).where(
                filtro_conteudos,
                Conteudo.armazenado_em_cofre.is_(True),
            )
        ).scalar_one()
    )

    estados = db.execute(
        select(Conteudo.estado, func.count(Conteudo.id))
        .where(filtro_conteudos)
        .group_by(Conteudo.estado)
    ).all()
    contagem_por_estado = {estado: int(total) for estado, total in estados}
    distribuicao = [
        DistribuicaoEstadoOut(estado=estado.value, total=contagem_por_estado[estado])
        for estado in EstadoConteudo
        if contagem_por_estado.get(estado, 0) > 0
    ]

    media_submissao_publicacao_raw = None
    submissao_publicacao = db.execute(
        select(Operacao.data_hora, Peca.publicado_em)
        .join(PecaConteudo, PecaConteudo.conteudo_id == Operacao.conteudo_id)
        .join(Peca, Peca.id == PecaConteudo.peca_id)
        .where(
            Operacao.tipo == TipoOperacao.SUBMISSAO,
            PecaConteudo.direto.is_(True),
            Peca.estado == EstadoPeca.PUBLICADA,
            Peca.publicado_em >= desde,
            Peca.publicado_em <= ate,
        )
    ).all()
    duracoes_submissao_publicacao = []
    for submetida_em, publicada_em in submissao_publicacao:
        if publicada_em is None:
            continue
        if submetida_em.tzinfo is None:
            submetida_em = submetida_em.replace(tzinfo=UTC)
        if publicada_em.tzinfo is None:
            publicada_em = publicada_em.replace(tzinfo=UTC)
        duracao = (publicada_em - submetida_em).total_seconds()
        if duracao >= 0:
            duracoes_submissao_publicacao.append(duracao / 3600.0)
    if duracoes_submissao_publicacao:
        media_submissao_publicacao_raw = sum(duracoes_submissao_publicacao) / len(
            duracoes_submissao_publicacao
        )

    total_submissoes = int(
        db.execute(
            select(func.count(func.distinct(Operacao.conteudo_id))).where(
                Operacao.tipo == TipoOperacao.SUBMISSAO,
                Operacao.data_hora >= desde,
                Operacao.data_hora <= ate,
            )
        ).scalar_one()
    )

    return IndicadoresDirecaoOut(
        periodo_dias=periodo_dias,
        desde=desde,
        ate=ate,
        gerado_em=ate,
        adocao=IndicadoresAdocaoOut(
            total_pecas=len(pecas),
            pecas_publicadas=len(publicadas),
            pecas_rascunho=pecas_rascunho,
            pecas_publicadas_com_origem=pecas_com_origem,
            percentagem_adocao=percentagem_adocao,
            meta_adocao_pct=META_ADOCAO_PCT,
            cumpre_meta_adocao=percentagem_adocao >= META_ADOCAO_PCT,
        ),
        desempenho=IndicadoresDesempenhoOut(
            total_verificacoes_medidas=len(duracoes_verificacao_segundos),
            tempo_medio_verificacao_segundos=media_verificacao_segundos,
            tempo_medio_verificacao_minutos=media_verificacao_minutos,
            meta_verificacao_minutos=META_VERIFICACAO_MINUTOS,
            cumpre_meta_verificacao=cumpre_meta_verificacao,
            total_analises_ia=total_analises_ia,
            tempo_medio_analise_ia_ms=media_ia_ms,
            tempo_medio_submissao_publicacao_horas=(
                round(float(media_submissao_publicacao_raw), 1)
                if media_submissao_publicacao_raw is not None
                else None
            ),
            meta_rastreio_segundos=META_RASTREIO_SEGUNDOS,
        ),
        conteudos=IndicadoresConteudosOut(
            total=total_conteudos,
            total_submissoes=total_submissoes,
            suspeitos=suspeitos,
            bloqueados=bloqueados,
            com_fonte_confidencial=com_fonte,
            em_cofre_sensivel=em_cofre,
            distribuicao_por_estado=distribuicao,
        ),
    )
