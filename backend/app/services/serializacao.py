"""Conversão de modelos ORM para DTOs Pydantic com aplicação de regras de privacidade (RD-06, RI-02).

Rastreabilidade: RD-01..RD-06, RI-02, RF-18, RF-23, RF-29.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.rbac import pode_ver_localizacao_exata
from app.models.analise_ia import AnaliseIA
from app.models.conteudo import Conteudo, Derivacao
from app.models.enums import ClassificacaoIA, TipoOperacao
from app.models.incoerencia import Incoerencia
from app.models.operacao import Operacao
from app.models.peca import Peca
from app.models.utilizador import Utilizador
from app.schemas.conteudo import (
    AnaliseIAOut,
    ConteudoDetalheOut,
    ConteudoResumoOut,
    DerivacaoResumoOut,
    FonteOut,
    IncoerenciaOut,
    OperacaoOut,
)
from app.schemas.peca import PecaConteudoItemOut, PecaOut, PecaParticipanteOut

ROTULOS_CLASSIFICACAO_IA: dict[ClassificacaoIA, str] = {
    ClassificacaoIA.CAPTADO: "Captado (sem indícios de IA)",
    ClassificacaoIA.ALTERADO_IA: "Alterado por IA",
    ClassificacaoIA.GERADO_IA: "Gerado por IA",
}

ROTULOS_OPERACAO_PUBLICA: dict[TipoOperacao, str] = {
    TipoOperacao.SUBMISSAO: "Recolha e registo inicial",
    TipoOperacao.RECORTE: "Recorte de enquadramento",
    TipoOperacao.AJUSTE: "Ajuste visual (cor/luz)",
    TipoOperacao.CONVERSAO: "Conversão de formato",
    TipoOperacao.UPLOAD_DERIVADO: "Edição gráfica/montagem",
    TipoOperacao.METADADOS: "Atualização editorial de metadados",
    TipoOperacao.DESFOQUE_SISTEMA: "Proteção de privacidade (desfoque)",
}


def serializar_analise_ia(analise: AnaliseIA) -> AnaliseIAOut:
    return AnaliseIAOut(
        id=analise.id,
        probabilidade_ia=analise.probabilidade_ia,
        limiar_aplicado=analise.limiar_aplicado,
        classificacao=analise.classificacao,
        indicacao_textual=ROTULOS_CLASSIFICACAO_IA[analise.classificacao],
        conteudo_sensivel=analise.conteudo_sensivel,
        modelo_nome=analise.modelo_nome,
        modelo_versao=analise.modelo_versao,
        detalhes=analise.detalhes or {},
        duracao_ms=analise.duracao_ms,
        analisado_em=analise.analisado_em,
    )


def serializar_operacao(op: Operacao) -> OperacaoOut:
    return OperacaoOut(
        id=op.id,
        ordem=op.ordem,
        tipo=op.tipo,
        autor_id=op.autor_id,
        autor_nome=op.autor.nome if op.autor else None,
        autor_sistema=op.autor_sistema,
        data_hora=op.data_hora,
        detalhes=op.detalhes or {},
        hash_antes=op.hash_antes,
        hash_depois=op.hash_depois,
        registo_anterior_id=op.registo_anterior_id,
        hash_anterior=op.hash_anterior,
        hash_registo=op.hash_registo,
        assinatura=op.assinatura,
    )


def serializar_conteudo_resumo(
    db: Session,
    conteudo: Conteudo,
    utilizador: Utilizador,
) -> ConteudoResumoOut:
    ultima_ia = db.execute(
        select(AnaliseIA)
        .where(AnaliseIA.conteudo_id == conteudo.id)
        .order_by(AnaliseIA.analisado_em.desc())
        .limit(1)
    ).scalar_one_or_none()

    local_visivel = (
        conteudo.local_captacao if pode_ver_localizacao_exata(utilizador, conteudo) else None
    )
    fonte_out = FonteOut.model_validate(conteudo.fonte) if conteudo.fonte else None

    return ConteudoResumoOut(
        id=conteudo.id,
        titulo=conteudo.titulo,
        nome_ficheiro_original=conteudo.nome_ficheiro_original,
        tipo_media=conteudo.tipo_media,
        mime_type=conteudo.mime_type,
        tamanho_bytes=conteudo.tamanho_bytes,
        hash_sha256=conteudo.hash_sha256,
        data_captacao=conteudo.data_captacao,
        local_captacao=local_visivel,
        local_geral=conteudo.local_geral,
        origem_declarada=conteudo.origem_declarada,
        estado=conteudo.estado,
        suspeito=conteudo.suspeito,
        bloqueado_por_propagacao=conteudo.bloqueado_por_propagacao,
        fonte=fonte_out,
        submetido_por_id=conteudo.submetido_por_id,
        ultima_analise_ia=serializar_analise_ia(ultima_ia) if ultima_ia else None,
        criado_em=conteudo.criado_em,
    )


def serializar_conteudo_detalhe(
    db: Session,
    conteudo: Conteudo,
    utilizador: Utilizador,
) -> ConteudoDetalheOut:
    resumo = serializar_conteudo_resumo(db, conteudo, utilizador)

    operacoes = db.execute(
        select(Operacao).where(Operacao.conteudo_id == conteudo.id).order_by(Operacao.ordem.asc())
    ).scalars().all()
    analises = db.execute(
        select(AnaliseIA)
        .where(AnaliseIA.conteudo_id == conteudo.id)
        .order_by(AnaliseIA.analisado_em.desc())
    ).scalars().all()
    incoerencias = db.execute(
        select(Incoerencia)
        .where(Incoerencia.conteudo_id == conteudo.id)
        .order_by(Incoerencia.detetada_em.desc())
    ).scalars().all()

    origens_rows = db.execute(
        select(Conteudo)
        .join(Derivacao, Derivacao.origem_id == Conteudo.id)
        .where(Derivacao.derivado_id == conteudo.id)
    ).scalars().all()
    derivados_rows = db.execute(
        select(Conteudo)
        .join(Derivacao, Derivacao.derivado_id == Conteudo.id)
        .where(Derivacao.origem_id == conteudo.id)
    ).scalars().all()

    tem_original_cofre = conteudo.armazenado_em_cofre or any(
        op.tipo == TipoOperacao.DESFOQUE_SISTEMA
        and bool((op.detalhes or {}).get("cofre_original_path"))
        for op in operacoes
    )

    return ConteudoDetalheOut(
        **resumo.model_dump(),
        ferramenta_declarada=conteudo.ferramenta_declarada,
        operacoes_previas_declaradas=conteudo.operacoes_previas_declaradas,
        motivo_bloqueio=conteudo.motivo_bloqueio,
        bloqueado_por_id=conteudo.bloqueado_por_id,
        bloqueado_em=conteudo.bloqueado_em,
        armazenado_em_cofre=conteudo.armazenado_em_cofre,
        tem_original_cofre=tem_original_cofre,
        origens=[
            DerivacaoResumoOut(
                conteudo_id=c.id,
                titulo=c.titulo,
                estado=c.estado,
                suspeito=c.suspeito,
                nivel=1,
            )
            for c in origens_rows
        ],
        derivados=[
            DerivacaoResumoOut(
                conteudo_id=c.id,
                titulo=c.titulo,
                estado=c.estado,
                suspeito=c.suspeito,
                nivel=1,
            )
            for c in derivados_rows
        ],
        operacoes=[serializar_operacao(o) for o in operacoes],
        analises_ia=[serializar_analise_ia(a) for a in analises],
        incoerencias=[IncoerenciaOut.model_validate(i) for i in incoerencias],
    )


def serializar_peca(peca: Peca) -> PecaOut:
    conteudos_items = [
        PecaConteudoItemOut(
            conteudo_id=assoc.conteudo.id,
            titulo=assoc.conteudo.titulo,
            tipo_media=assoc.conteudo.tipo_media,
            estado=assoc.conteudo.estado,
            suspeito=assoc.conteudo.suspeito,
            bloqueado_por_propagacao=assoc.conteudo.bloqueado_por_propagacao,
            direto=assoc.direto,
            associado_em=assoc.associado_em,
        )
        for assoc in sorted(peca.associacoes, key=lambda a: (not a.direto, a.associado_em))
    ]
    participantes_items = [
        PecaParticipanteOut(
            utilizador_id=part.utilizador.id,
            nome=part.utilizador.nome,
            email=part.utilizador.email,
        )
        for part in peca.participantes
    ]
    return PecaOut(
        id=peca.id,
        titulo=peca.titulo,
        descricao=peca.descricao,
        estado=peca.estado,
        responsavel_id=peca.responsavel_id,
        responsavel_nome=peca.responsavel.nome,
        autorizado_por_id=peca.autorizado_por_id,
        publicado_em=peca.publicado_em,
        criado_em=peca.criado_em,
        conteudos=conteudos_items,
        participantes=participantes_items,
    )
