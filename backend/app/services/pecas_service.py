"""Serviço de gestão mínima de Peças, autorização de publicação (UC-07) e Resumo Público (UC-10).

Rastreabilidade: RF-23, RF-29, RF-30, RD-06, RI-04, RNF-05, RNF-14, RL-04.
"""

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.domain.chain import acrescentar_operacao
from app.domain.config_service import garantir_configuracoes_padrao, obter_organizacao_responsavel
from app.domain.state_machine import (
    ContextoTransicao,
    EventoTransicao,
    transicionar_estado,
)
from app.models.analise_ia import AnaliseIA
from app.models.conteudo import Conteudo
from app.models.enums import (
    ClassificacaoIA,
    EstadoConteudo,
    EstadoPeca,
    OrigemDeclarada,
    TipoOperacao,
)
from app.models.operacao import Operacao
from app.models.peca import Peca, PecaConteudo, PecaParticipante, ResumoPublico
from app.models.utilizador import Utilizador
from app.schemas.peca import (
    PecaCreate,
    PecaOut,
    PublicacaoResponse,
    ResumoPublicoConteudoOut,
    ResumoPublicoPecaOut,
)
from app.services.serializacao import (
    ROTULOS_CLASSIFICACAO_IA,
    ROTULOS_OPERACAO_PUBLICA,
    serializar_peca,
)


def _obter_antecessores_recursivo(db: Session, conteudo_id: uuid.UUID) -> list[uuid.UUID]:
    """Obtém todos os conteúdos de origem (antecessores) sem entrar em ciclos (RF-23, RD-05)."""
    sql = text(
        """
        WITH RECURSIVE origens (id, caminho) AS (
            SELECT d.origem_id, ARRAY[CAST(:cid AS uuid), d.origem_id]
            FROM derivacoes d
            WHERE d.derivado_id = CAST(:cid AS uuid)
            UNION ALL
            SELECT d.origem_id, o.caminho || d.origem_id
            FROM derivacoes d
            JOIN origens o ON d.derivado_id = o.id
            WHERE NOT (d.origem_id = ANY(o.caminho))
        )
        SELECT DISTINCT id FROM origens
        """
    )
    rows: list[object] = list(db.execute(sql, {"cid": str(conteudo_id)}).scalars().all())
    return [uuid.UUID(str(r)) for r in rows if str(r) != str(conteudo_id)]


def criar_peca(db: Session, *, responsavel: Utilizador, payload: PecaCreate) -> PecaOut:
    """Cria uma nova peça editorial mínima com participantes opcionais (RF-23, RF-31)."""
    peca = Peca(
        titulo=payload.titulo.strip(),
        descricao=payload.descricao.strip() if payload.descricao else None,
        estado=EstadoPeca.RASCUNHO,
        responsavel_id=responsavel.id,
    )
    db.add(peca)
    db.flush()

    for part_id in dict.fromkeys(payload.participantes_ids):
        user = db.get(Utilizador, part_id)
        if user is not None:
            db.add(PecaParticipante(peca_id=peca.id, utilizador_id=user.id))

    db.commit()
    db.refresh(peca)
    return serializar_peca(peca)


def associar_conteudo_peca(
    db: Session,
    *,
    peca: Peca,
    conteudo_id: uuid.UUID,
) -> PecaOut:
    """Associa um conteúdo a uma peça e liga automaticamente aos conteúdos de origem (RF-23)."""
    conteudo = db.get(Conteudo, conteudo_id)
    if conteudo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "motivo": "O conteúdo indicado não existe.",
                "acao_sugerida": "Selecione um conteúdo válido da lista.",
            },
        )

    if conteudo.estado == EstadoConteudo.BLOQUEADO or conteudo.bloqueado_por_propagacao:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "motivo": (
                    f"Não é possível associar o conteúdo «{conteudo.titulo}» ({conteudo.id}) "
                    "porque se encontra bloqueado ou afetado por bloqueio propagado (RF-24)."
                ),
                "acao_sugerida": "Selecione um conteúdo aprovado e não bloqueado.",
            },
        )

    existente = db.get(PecaConteudo, (peca.id, conteudo.id))
    if existente is None:
        db.add(PecaConteudo(peca_id=peca.id, conteudo_id=conteudo.id, direto=True))
    else:
        existente.direto = True

    # RF-23: liga automaticamente a peça aos conteúdos de origem de um derivado
    for origem_id in _obter_antecessores_recursivo(db, conteudo.id):
        if db.get(PecaConteudo, (peca.id, origem_id)) is None:
            db.add(PecaConteudo(peca_id=peca.id, conteudo_id=origem_id, direto=False))

    db.commit()
    db.refresh(peca)
    return serializar_peca(peca)


_SEVERIDADE_IA: dict[ClassificacaoIA, int] = {
    ClassificacaoIA.CAPTADO: 0,
    ClassificacaoIA.ALTERADO_IA: 1,
    ClassificacaoIA.GERADO_IA: 2,
}

_ORIGEM_PARA_CLASSIFICACAO_IA: dict[OrigemDeclarada, ClassificacaoIA] = {
    OrigemDeclarada.GERADO_IA: ClassificacaoIA.GERADO_IA,
    OrigemDeclarada.ALTERADO_IA: ClassificacaoIA.ALTERADO_IA,
}


def _resolver_indicacao_ia_publica(db: Session, conteudo: Conteudo) -> str:
    """Resolve a indicação textual de IA, herdando a classificação mais severa dos antecessores."""
    candidatas: list[ClassificacaoIA] = []

    declarada = _ORIGEM_PARA_CLASSIFICACAO_IA.get(conteudo.origem_declarada)
    if declarada is not None:
        candidatas.append(declarada)

    ultima_ia = db.execute(
        select(AnaliseIA)
        .where(AnaliseIA.conteudo_id == conteudo.id)
        .order_by(AnaliseIA.analisado_em.desc())
        .limit(1)
    ).scalar_one_or_none()
    if ultima_ia is not None:
        candidatas.append(ultima_ia.classificacao)
    else:
        for ant_id in _obter_antecessores_recursivo(db, conteudo.id):
            analise_ant = db.execute(
                select(AnaliseIA)
                .where(AnaliseIA.conteudo_id == ant_id)
                .order_by(AnaliseIA.analisado_em.desc())
                .limit(1)
            ).scalar_one_or_none()
            if analise_ant is not None:
                candidatas.append(analise_ant.classificacao)
            ant_conteudo = db.get(Conteudo, ant_id)
            if ant_conteudo is not None:
                decl_ant = _ORIGEM_PARA_CLASSIFICACAO_IA.get(ant_conteudo.origem_declarada)
                if decl_ant is not None:
                    candidatas.append(decl_ant)

    if not candidatas:
        return ROTULOS_CLASSIFICACAO_IA[ClassificacaoIA.CAPTADO]

    mais_severa = max(candidatas, key=lambda c: _SEVERIDADE_IA[c])
    return ROTULOS_CLASSIFICACAO_IA[mais_severa]


def _construir_resumo_publico(
    db: Session,
    *,
    conteudo: Conteudo,
    peca: Peca,
    organizacao: str,
) -> ResumoPublico:
    """Gera snapshot do resumo público sem NUNCA incluir identidades ou localização exata (RF-29)."""
    if conteudo.fonte_id is not None:
        origem_geral = "Recebido de fonte confidencial verificada pela redação"
    elif conteudo.origem_declarada == OrigemDeclarada.CAPTADO:
        origem_geral = "Captado por equipa jornalística ou colaborador verificado"
    elif conteudo.origem_declarada == OrigemDeclarada.ALTERADO_IA:
        origem_geral = "Material captado e posteriormente alterado com apoio de IA"
    elif conteudo.origem_declarada == OrigemDeclarada.GERADO_IA:
        origem_geral = "Material gerado integralmente por sistemas de inteligência artificial"
    else:
        origem_geral = "Origem revista e aprovada pela equipa de verificação editorial"

    # Operações em termos gerais de toda a cadeia (sem nomes, IDs nem hashes internos)
        ids_cadeia = [conteudo.id, *_obter_antecessores_recursivo(db, conteudo.id)]
        ops = db.execute(
            select(Operacao)
            .where(Operacao.conteudo_id.in_(ids_cadeia))
            .order_by(Operacao.data_hora.asc(), Operacao.ordem.asc())
        ).scalars().all()
        rotulos_ops: list[str] = []
        for op in ops:
            rotulo = ROTULOS_OPERACAO_PUBLICA.get(op.tipo)
            if rotulo and rotulo not in rotulos_ops:
                rotulos_ops.append(rotulo)
        if not rotulos_ops:
            rotulos_ops = ["Registo e verificação editorial"]

    indicacao_ia = _resolver_indicacao_ia_publica(db, conteudo)

    # RD-06: NUNCA usar conteudo.local_captacao; usar apenas local_geral se existir
    regiao_segura = conteudo.local_geral if conteudo.local_geral else None

    existente = db.execute(
        select(ResumoPublico).where(ResumoPublico.conteudo_id == conteudo.id)
    ).scalar_one_or_none()
    agora = datetime.now(UTC)
    if existente is not None:
        existente.peca_id = peca.id
        existente.origem_geral = origem_geral
        existente.operacoes_gerais = rotulos_ops
        existente.indicacao_ia = indicacao_ia
        existente.organizacao_responsavel = organizacao
        existente.regiao_geral = regiao_segura
        existente.gerado_em = agora
        return existente

    resumo = ResumoPublico(
        conteudo_id=conteudo.id,
        peca_id=peca.id,
        origem_geral=origem_geral,
        operacoes_gerais=rotulos_ops,
        indicacao_ia=indicacao_ia,
        organizacao_responsavel=organizacao,
        regiao_geral=regiao_segura,
        gerado_em=agora,
    )
    db.add(resumo)
    return resumo


def publicar_peca(
    db: Session,
    *,
    peca: Peca,
    editor_responsavel: Utilizador,
) -> PublicacaoResponse:
    """Autoriza a publicação só se TODOS os conteúdos estiverem Aprovados e não Bloqueados (RF-23)."""
    garantir_configuracoes_padrao(db)

    if not peca.associacoes:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "motivo": "Não é possível publicar uma peça sem conteúdos associados.",
                "acao_sugerida": "Associe pelo menos um conteúdo aprovado à peça antes de publicar.",
            },
        )

    # Validação rigorosa de TODOS os conteúdos associados (indica exatamente qual impede!)
    impeditivos: list[dict[str, str]] = []
    for assoc in peca.associacoes:
        c = assoc.conteudo
        if c.estado == EstadoConteudo.BLOQUEADO:
            impeditivos.append(
                {
                    "conteudo_id": str(c.id),
                    "titulo": c.titulo,
                    "estado": c.estado.value,
                    "motivo": "Conteúdo bloqueado (invalidado).",
                }
            )
        elif c.bloqueado_por_propagacao:
            impeditivos.append(
                {
                    "conteudo_id": str(c.id),
                    "titulo": c.titulo,
                    "estado": c.estado.value,
                    "motivo": "Conteúdo derivado afetado por bloqueio propagado (aguarda nova verificação).",
                }
            )
        elif assoc.direto and c.estado not in (
            EstadoConteudo.APROVADO,
            EstadoConteudo.PUBLICADO,
        ):
            if c.estado == EstadoConteudo.ARQUIVADO:
                foi_publicado = db.execute(
                    select(Operacao.id)
                    .where(
                        Operacao.conteudo_id == c.id,
                        Operacao.tipo == TipoOperacao.AUTORIZACAO_PUBLICACAO,
                    )
                    .limit(1)
                ).first()
                if foi_publicado is not None:
                    continue
            impeditivos.append(
                {
                    "conteudo_id": str(c.id),
                    "titulo": c.titulo,
                    "estado": c.estado.value,
                    "motivo": (
                        f"Estado atual «{c.estado.value}»; requer estado «Aprovado» para publicação."
                    ),
                }
            )

    if impeditivos:
        nomes = "; ".join(
            f"«{item['titulo']}» (ID: {item['conteudo_id']}, estado: {item['estado']})"
            for item in impeditivos
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "motivo": (
                    f"Publicação recusada: nem todos os conteúdos associados estão aprovados "
                    f"e desbloqueados. Conteúdo(s) impeditivo(s): {nomes}."
                ),
                "acao_sugerida": (
                    "Aguarde a verificação/aprovação ou remova o(s) conteúdo(s) indicado(s) da peça."
                ),
                "conteudos_impeditivos": impeditivos,
            },
        )

    organizacao = obter_organizacao_responsavel(db)
    agora = datetime.now(UTC)
    resumos_gerados = 0

    for assoc in peca.associacoes:
        c = assoc.conteudo
        if assoc.direto and c.estado == EstadoConteudo.APROVADO:
            transicionar_estado(
                c,
                EventoTransicao.AUTORIZAR_PUBLICACAO,
                ContextoTransicao(
                    perfil_ator=editor_responsavel.perfil,
                    peca_associada=True,
                ),
            )
            acrescentar_operacao(
                db,
                conteudo_id=c.id,
                tipo=TipoOperacao.AUTORIZACAO_PUBLICACAO,
                autor_id=editor_responsavel.id,
                detalhes={"peca_id": str(peca.id), "peca_titulo": peca.titulo},
                hash_antes=c.hash_sha256,
                hash_depois=c.hash_sha256,
            )
        if assoc.direto:
            _construir_resumo_publico(db, conteudo=c, peca=peca, organizacao=organizacao)
            resumos_gerados += 1

    peca.estado = EstadoPeca.PUBLICADA
    peca.autorizado_por_id = editor_responsavel.id
    peca.publicado_em = agora
    db.commit()
    db.refresh(peca)

    return PublicacaoResponse(
        mensagem=(
            f"Peça «{peca.titulo}» publicada com sucesso. Foram gerados "
            f"{resumos_gerados} resumo(s) público(s) de origem."
        ),
        peca=serializar_peca(peca),
        resumos_publicos_gerados=resumos_gerados,
    )


def obter_resumo_publico_conteudo(
    db: Session,
    conteudo_id: uuid.UUID,
) -> ResumoPublicoConteudoOut:
    """Devolve o resumo público de origem sem login e sem expor dados privados (RF-29, RF-30)."""
    garantir_configuracoes_padrao(db)
    organizacao = obter_organizacao_responsavel(db)
    conteudo = db.get(Conteudo, conteudo_id)
    if conteudo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "motivo": "Conteúdo não encontrado.",
                "acao_sugerida": "Confirme a ligação pública utilizada.",
            },
        )

    # RF-30: conteúdo bloqueado -> "retirado" (sem dados internos)
    if conteudo.estado == EstadoConteudo.BLOQUEADO or conteudo.bloqueado_por_propagacao:
        return ResumoPublicoConteudoOut(
            conteudo_id=conteudo.id,
            estado_publico="retirado",
            titulo=None,
            tipo_media=conteudo.tipo_media,
            mensagem_estado=(
                "Conteúdo retirado: este material foi bloqueado pela redação por não cumprir "
                "os critérios de integridade e veracidade."
            ),
            origem_geral=None,
            operacoes_gerais=[],
            indicacao_ia=None,
            organizacao_responsavel=organizacao,
            regiao_geral=None,
            publicado_em=None,
        )

    resumo = db.execute(
        select(ResumoPublico).where(ResumoPublico.conteudo_id == conteudo.id)
    ).scalar_one_or_none()

    # RF-30: conteúdo ainda sem verificação / não publicado -> "origem não verificada"
    if resumo is None or conteudo.estado not in (
        EstadoConteudo.PUBLICADO,
        EstadoConteudo.ARQUIVADO,
    ):
        return ResumoPublicoConteudoOut(
            conteudo_id=conteudo.id,
            estado_publico="nao_verificado",
            titulo=None,
            tipo_media=conteudo.tipo_media,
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

    return ResumoPublicoConteudoOut(
        conteudo_id=conteudo.id,
        estado_publico="verificado",
        titulo=conteudo.titulo,
        tipo_media=conteudo.tipo_media,
        mensagem_estado="Origem verificada e publicada pela redação.",
        origem_geral=resumo.origem_geral,
        operacoes_gerais=list(resumo.operacoes_gerais),
        indicacao_ia=resumo.indicacao_ia,
        organizacao_responsavel=resumo.organizacao_responsavel,
        regiao_geral=resumo.regiao_geral,
        publicado_em=resumo.gerado_em,
    )


def obter_resumo_publico_peca(
    db: Session,
    peca_id: uuid.UUID,
) -> ResumoPublicoPecaOut:
    """Devolve resumo público de uma peça sem autenticação (RF-29, RF-30, RI-04)."""
    garantir_configuracoes_padrao(db)
    organizacao = obter_organizacao_responsavel(db)
    peca = db.get(Peca, peca_id)
    if peca is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "motivo": "Peça não encontrada.",
                "acao_sugerida": "Confirme a ligação pública utilizada.",
            },
        )

    if peca.estado != EstadoPeca.PUBLICADA:
        return ResumoPublicoPecaOut(
            peca_id=peca.id,
            estado_publico="nao_verificada",
            titulo=None,
            mensagem_estado="Esta peça ainda não foi publicada nem verificada na íntegra.",
            organizacao_responsavel=organizacao,
            publicado_em=None,
            conteudos=[],
        )

    conteudos_publicos = [
        obter_resumo_publico_conteudo(db, assoc.conteudo_id)
        for assoc in peca.associacoes
        if assoc.direto
    ]
    return ResumoPublicoPecaOut(
        peca_id=peca.id,
        estado_publico="publicada",
        titulo=peca.titulo,
        mensagem_estado="Resumo público de proveniência dos conteúdos desta peça.",
        organizacao_responsavel=organizacao,
        publicado_em=peca.publicado_em,
        conteudos=conteudos_publicos,
    )
