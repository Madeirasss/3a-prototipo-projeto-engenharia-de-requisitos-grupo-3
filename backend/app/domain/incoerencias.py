"""Detetor automático de incoerências da cadeia de proveniência (RF-19, UC-06, RNF-10).

Rastreabilidade: RF-19, RF-20, RF-08, RF-16, RNF-10, RNF-16, UC-06.
Deteta:
1. Quebra na cadeia de hashes ou assinaturas Ed25519 (gravidade CRÍTICA).
2. Intervalo por explicar entre a data de captação e a submissão/1.ª edição > limiar configurável.
3. Divergência entre origem declarada «captado» e análise de IA acima do limiar.
4. Metadados EXIF incompatíveis com a origem declarada «captado».
"""

from datetime import UTC
from pathlib import Path

from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.chain import ResultadoIntegridadeCadeia, verificar_integridade_cadeia
from app.domain.config_service import obter_intervalo_maximo_horas
from app.models.analise_ia import AnaliseIA
from app.models.conteudo import Conteudo
from app.models.enums import (
    EstadoConteudo,
    GravidadeIncoerencia,
    OrigemDeclarada,
    TipoIncoerencia,
    TipoMedia,
    TipoOperacao,
)
from app.models.incoerencia import Incoerencia
from app.models.operacao import Operacao

_FERRAMENTAS_IA_EXIF = (
    "midjourney",
    "dall-e",
    "dalle",
    "stable diffusion",
    "comfyui",
    "automatic1111",
    "firefly",
    "runway",
    "sora",
)


def _garantir_incoerencia(
    db: Session,
    *,
    conteudo: Conteudo,
    tipo: TipoIncoerencia,
    gravidade: GravidadeIncoerencia,
    descricao: str,
) -> Incoerencia:
    """Cria uma incoerência se ainda não existir uma do mesmo tipo para o conteúdo."""
    existente = db.execute(
        select(Incoerencia).where(
            Incoerencia.conteudo_id == conteudo.id,
            Incoerencia.tipo == tipo,
        )
    ).scalars().first()
    if existente is not None:
        return existente

    nova = Incoerencia(
        conteudo_id=conteudo.id,
        tipo=tipo,
        gravidade=gravidade,
        descricao=descricao,
        resolvida=False,
    )
    db.add(nova)
    db.flush()
    return nova


def _detetar_software_ia_exif(caminho: Path) -> str | None:
    """Inspeciona tags EXIF Software/ImageDescription em busca de ferramentas de IA."""
    if not caminho.exists():
        return None
    try:
        with Image.open(caminho) as img:
            exif = img.getexif()
            if not exif:
                return None
            # Tag 305 = Software, Tag 270 = ImageDescription
            for tag_id in (305, 270):
                valor = str(exif.get(tag_id, "")).strip()
                if valor:
                    v_low = valor.lower()
                    for assinatura in _FERRAMENTAS_IA_EXIF:
                        if assinatura in v_low:
                            return valor
    except Exception:
        return None
    return None


def executar_detecao_incoerencias(
    db: Session,
    conteudo: Conteudo,
) -> tuple[ResultadoIntegridadeCadeia, list[Incoerencia]]:
    """Executa UC-06/RF-19 e RNF-10 sempre que um conteúdo é aberto para verificação."""
    operacoes = list(
        db.execute(
            select(Operacao)
            .where(Operacao.conteudo_id == conteudo.id)
            .order_by(Operacao.ordem.asc())
        ).scalars().all()
    )

    # 1. Verificação criptográfica da cadeia de hashes + assinaturas Ed25519 (RNF-10)
    integridade = verificar_integridade_cadeia(operacoes)
    if not integridade.integra:
        _garantir_incoerencia(
            db,
            conteudo=conteudo,
            tipo=TipoIncoerencia.QUEBRA_CADEIA,
            gravidade=GravidadeIncoerencia.CRITICA,
            descricao="Quebra detetada na cadeia de hashes/assinaturas: "
            + " | ".join(integridade.erros),
        )

    # 2. Intervalo por explicar entre captação e submissão/primeira edição (RF-19, RNF-16)
    intervalo_max = obter_intervalo_maximo_horas(db)
    op_ref = next(
        (
            o
            for o in operacoes
            if o.tipo
            in (
                TipoOperacao.RECORTE,
                TipoOperacao.AJUSTE,
                TipoOperacao.CONVERSAO,
                TipoOperacao.UPLOAD_DERIVADO,
            )
        ),
        operacoes[0] if operacoes else None,
    )
    if op_ref is not None:
        captacao_utc = conteudo.data_captacao.astimezone(UTC)
        ref_utc = op_ref.data_hora.astimezone(UTC)
        diferenca_horas = abs((ref_utc - captacao_utc).total_seconds()) / 3600.0
        if diferenca_horas > intervalo_max:
            _garantir_incoerencia(
                db,
                conteudo=conteudo,
                tipo=TipoIncoerencia.INTERVALO_POR_EXPLICAR,
                gravidade=GravidadeIncoerencia.AVISO,
                descricao=(
                    f"Intervalo de {diferenca_horas:.1f} horas entre a data de captação e o "
                    f"registo «{op_ref.tipo.value}» excede o limiar configurável de "
                    f"{intervalo_max:.0f} horas sem explicação."
                ),
            )

    # 3. Divergência entre origem declarada «captado» e probabilidade de IA acima do limiar (RF-08)
    ultima_analise = db.execute(
        select(AnaliseIA)
        .where(AnaliseIA.conteudo_id == conteudo.id)
        .order_by(AnaliseIA.analisado_em.desc())
        .limit(1)
    ).scalar_one_or_none()
    if (
        ultima_analise is not None
        and conteudo.estado != EstadoConteudo.APROVADO
        and conteudo.origem_declarada == OrigemDeclarada.CAPTADO
        and ultima_analise.probabilidade_ia > ultima_analise.limiar_aplicado
    ):
        conteudo.suspeito = True
        _garantir_incoerencia(
            db,
            conteudo=conteudo,
            tipo=TipoIncoerencia.DIVERGENCIA_ORIGEM_IA,
            gravidade=GravidadeIncoerencia.AVISO,
            descricao=(
                f"Divergência entre declaração e análise automática: o fornecedor declarou "
                f"«captado», mas o modelo de IA estimou {ultima_analise.probabilidade_ia * 100:.1f}% "
                f"(limiar: {ultima_analise.limiar_aplicado * 100:.1f}%)."
            ),
        )

    # 4. Metadados EXIF incompatíveis com origem declarada «captado» (RF-19)
    if (
        conteudo.tipo_media == TipoMedia.IMAGEM
        and conteudo.estado != EstadoConteudo.APROVADO
        and conteudo.origem_declarada == OrigemDeclarada.CAPTADO
        and not conteudo.armazenado_em_cofre
    ):
        software_ia = _detetar_software_ia_exif(Path(conteudo.caminho_ficheiro))
        if software_ia:
            conteudo.suspeito = True
            _garantir_incoerencia(
                db,
                conteudo=conteudo,
                tipo=TipoIncoerencia.METADADOS_INCOMPATIVEIS,
                gravidade=GravidadeIncoerencia.AVISO,
                descricao=(
                    f"Metadados EXIF do ficheiro referem «{software_ia}», incompatível com a "
                    "origem declarada «captado»."
                ),
            )

    db.flush()
    todas = list(
        db.execute(
            select(Incoerencia)
            .where(Incoerencia.conteudo_id == conteudo.id)
            .order_by(Incoerencia.detetada_em.desc())
        ).scalars().all()
    )
    return integridade, todas
