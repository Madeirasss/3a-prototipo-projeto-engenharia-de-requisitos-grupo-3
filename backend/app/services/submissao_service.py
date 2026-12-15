"""Serviço de submissão atómica de conteúdos (UC-01 corrigido) e análise local por IA (UC-03).

Rastreabilidade: RF-01, RF-02, RF-03, RF-04, RF-07, RF-08, RF-09, RF-10, RF-12, RF-13, RF-16,
SD-01, RD-01..RD-04, RNF-05, RNF-06, RNF-16.
"""

import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.ai import ErroDetetorIA, ResultadoDetecao, obter_detetor_ia
from app.domain.ai.sensibilidade import aplicar_desfoque_imagem
from app.domain.chain import acrescentar_operacao
from app.domain.config_service import (
    garantir_configuracoes_padrao,
    obter_formatos_aceites,
    obter_limiar_ia,
)
from app.domain.crypto import calcular_sha256_bytes
from app.domain.state_machine import (
    ContextoTransicao,
    EventoTransicao,
    criar_estado_inicial_submissao,
    transicionar_estado,
)
from app.domain.storage import (
    FicheiroInvalidoError,
    guardar_ficheiro_storage,
    remover_ficheiro_seguro,
    validar_ficheiro_submetido,
)
from app.models.analise_ia import AnaliseIA
from app.models.conteudo import Conteudo
from app.models.enums import (
    EstadoConteudo,
    GravidadeIncoerencia,
    NivelRiscoFonte,
    OrigemDeclarada,
    TipoIncoerencia,
    TipoMedia,
    TipoOperacao,
)
from app.models.fonte import Fonte
from app.models.incoerencia import Incoerencia
from app.models.utilizador import Utilizador
from app.schemas.conteudo import SubmissaoResponse
from app.services.fontes_service import criar_fonte_confidencial
from app.services.serializacao import serializar_conteudo_resumo

logger = logging.getLogger("gic.services.submissao")


def _invocar_detetor_com_repeticao(caminho: Path, tipo_media: TipoMedia) -> ResultadoDetecao:
    """Invoca ``DetetorIA`` com 1 repetição automática antes de passar a Análise pendente (RF-12)."""
    detetor = obter_detetor_ia()
    ultimo_erro: Exception | None = None
    for tentativa in range(1, 3):
        try:
            resultado = detetor.analisar(caminho, tipo_media)
            if not (0.0 <= resultado.probabilidade_ia <= 1.0):
                raise ErroDetetorIA("Probabilidade devolvida pelo modelo fora do intervalo [0, 1].")
            return resultado
        except Exception as exc:
            ultimo_erro = exc
            logger.warning(
                "Falha na análise de IA local (tentativa %d/2) para %s: %s",
                tentativa,
                caminho.name,
                exc,
            )
    raise ErroDetetorIA(str(ultimo_erro) if ultimo_erro else "Serviço de IA indisponível.")


def executar_analise_ia_conteudo(db: Session, conteudo: Conteudo) -> bool:
    """Executa UC-03 sobre um conteúdo já persistido em ``Recebido`` ou ``Análise pendente``.

    Devolve ``True`` se a análise concluiu (estado ``Pendente de verificação``) ou
    ``False`` se o serviço falhou (estado ``Análise pendente`` — UC-01 E2 / RF-12).
    """
    garantir_configuracoes_padrao(db)

    if conteudo.estado == EstadoConteudo.RECEBIDO:
        transicionar_estado(conteudo, EventoTransicao.ENVIAR_PARA_ANALISE)
    elif conteudo.estado == EstadoConteudo.ANALISE_PENDENTE:
        transicionar_estado(
            conteudo,
            EventoTransicao.REPETIR_ANALISE,
            ContextoTransicao(servico_ia_disponivel=True),
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "motivo": (
                    f"A análise de IA só pode ser executada nos estados «Recebido» ou "
                    f"«Análise pendente» (estado atual: «{conteudo.estado.value}»)."
                ),
                "acao_sugerida": "Verifique o estado do conteúdo antes de solicitar nova análise.",
            },
        )
    db.commit()

    try:
        resultado = _invocar_detetor_com_repeticao(
            Path(conteudo.caminho_ficheiro), conteudo.tipo_media
        )
    except ErroDetetorIA as exc:
        transicionar_estado(conteudo, EventoTransicao.SERVICO_INDISPONIVEL)
        acrescentar_operacao(
            db,
            conteudo_id=conteudo.id,
            tipo=TipoOperacao.ANALISE_IA,
            autor_sistema="sistema_ia",
            detalhes={"estado_analise": "pendente", "motivo_falha": str(exc)},
            hash_antes=conteudo.hash_sha256,
            hash_depois=conteudo.hash_sha256,
        )
        db.commit()
        return False

    limiar = obter_limiar_ia(db)
    classificacao = resultado.classificar(limiar)

    analise = AnaliseIA(
        conteudo_id=conteudo.id,
        probabilidade_ia=resultado.probabilidade_ia,
        limiar_aplicado=limiar,
        classificacao=classificacao,
        conteudo_sensivel=resultado.conteudo_sensivel,
        modelo_nome=resultado.modelo_nome,
        modelo_versao=resultado.modelo_versao,
        detalhes=resultado.detalhes,
        duracao_ms=resultado.duracao_ms,
        analisado_em=datetime.now(UTC),
    )
    db.add(analise)

    # RF-10 / RF-13 / RN-8: marca Suspeito se probabilidade > limiar, NUNCA bloqueia automaticamente
    if resultado.probabilidade_ia > limiar:
        conteudo.suspeito = True
        if conteudo.origem_declarada == OrigemDeclarada.CAPTADO:
            db.add(
                Incoerencia(
                    conteudo_id=conteudo.id,
                    tipo=TipoIncoerencia.DIVERGENCIA_ORIGEM_IA,
                    gravidade=GravidadeIncoerencia.AVISO,
                    descricao=(
                        f"O fornecedor declarou «captado», mas o modelo {resultado.modelo_nome} "
                        f"estimou probabilidade de IA de {resultado.probabilidade_ia * 100:.1f}% "
                        f"(limiar: {limiar * 100:.1f}%)."
                    ),
                    resolvida=False,
                )
            )

    acrescentar_operacao(
        db,
        conteudo_id=conteudo.id,
        tipo=TipoOperacao.ANALISE_IA,
        autor_sistema=resultado.modelo_nome,
        detalhes={
            "probabilidade_ia": resultado.probabilidade_ia,
            "limiar_aplicado": limiar,
            "classificacao": classificacao.value,
            "suspeito": conteudo.suspeito,
            "conteudo_sensivel": resultado.conteudo_sensivel,
            "modelo_versao": resultado.modelo_versao,
        },
        hash_antes=conteudo.hash_sha256,
        hash_depois=conteudo.hash_sha256,
    )

    # RF-05 / RC6: desfoque automático de conteúdo sensível + original cifrado no cofre
    if (
        resultado.conteudo_sensivel
        and conteudo.tipo_media == TipoMedia.IMAGEM
        and not conteudo.armazenado_em_cofre
    ):
        caminho_trabalho = Path(conteudo.caminho_ficheiro)
        if caminho_trabalho.exists():
            dados_originais = caminho_trabalho.read_bytes()
            extensao = caminho_trabalho.suffix.lstrip(".") or "jpg"
            caminho_cofre = guardar_ficheiro_storage(
                dados=dados_originais,
                extensao=extensao,
                prefixo_nome=f"orig_{conteudo.id}",
                no_cofre=True,
            )
            zonas_raw = resultado.detalhes.get("zonas_desfoque", [])
            caixas: list[tuple[int, int, int, int]] = []
            if isinstance(zonas_raw, list):
                for z in zonas_raw:
                    if isinstance(z, dict) and {"x", "y", "largura", "altura"} <= set(z):
                        caixas.append(
                            (int(z["x"]), int(z["y"]), int(z["largura"]), int(z["altura"]))
                        )
            dados_desfocados, zonas_aplicadas = aplicar_desfoque_imagem(
                dados=dados_originais,
                caixas=caixas,
                mime_type=conteudo.mime_type,
            )
            caminho_trabalho.write_bytes(dados_desfocados)
            hash_desfocado = calcular_sha256_bytes(dados_desfocados)
            acrescentar_operacao(
                db,
                conteudo_id=conteudo.id,
                tipo=TipoOperacao.DESFOQUE_SISTEMA,
                autor_sistema="sistema_privacidade",
                detalhes={
                    "desfoque_aplicado": True,
                    "zonas_desfoque": zonas_aplicadas,
                    "cofre_original_path": str(caminho_cofre),
                    "hash_original": conteudo.hash_sha256,
                },
                hash_antes=conteudo.hash_sha256,
                hash_depois=hash_desfocado,
            )

    transicionar_estado(conteudo, EventoTransicao.ANALISE_CONCLUIDA)
    db.commit()
    return True


def submeter_conteudo(
    db: Session,
    *,
    utilizador: Utilizador,
    nome_ficheiro: str,
    dados_ficheiro: bytes,
    titulo: str,
    tipo_media: TipoMedia,
    data_captacao: datetime,
    local_captacao: str,
    local_geral: str | None = None,
    origem_declarada: OrigemDeclarada = OrigemDeclarada.NAO_DECLARADA,
    ferramenta_declarada: str | None = None,
    operacoes_previas_declaradas: str | None = None,
    fonte_id: uuid.UUID | None = None,
    criar_nova_fonte: bool = False,
    nivel_risco_fonte: NivelRiscoFonte = NivelRiscoFonte.MEDIO,
    conteudo_sensivel_cofre: bool = False,
    executar_ia: bool = True,
) -> SubmissaoResponse:
    """Executa UC-01 corrigido (RF-01..RF-04, RF-09) e dispara UC-03 (RF-10) após commit."""
    garantir_configuracoes_padrao(db)
    formatos = obter_formatos_aceites(db)

    # 1. Validação real de formato e integridade (UC-01 E1 / RF-02)
    try:
        validado = validar_ficheiro_submetido(
            nome_ficheiro=nome_ficheiro,
            dados=dados_ficheiro,
            tipo_media=tipo_media,
            formatos_aceites=formatos,
        )
    except FicheiroInvalidoError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"motivo": exc.motivo, "acao_sugerida": exc.acao_sugerida},
        ) from exc

    # 2. Cálculo SHA-256 e deteção de duplicado (UC-01 E3 / RF-03)
    hash_sha256 = calcular_sha256_bytes(dados_ficheiro)
    existente = db.execute(
        select(Conteudo).where(Conteudo.hash_sha256 == hash_sha256)
    ).scalar_one_or_none()
    if existente is not None:
        return SubmissaoResponse(
            duplicado=True,
            mensagem=(
                f"Este ficheiro já foi submetido anteriormente (ID: {existente.id}, "
                f"estado atual: {existente.estado.value}). Foi ligada a referência ao conteúdo existente."
            ),
            estado_inicial=existente.estado,
            conteudo=serializar_conteudo_resumo(db, existente, utilizador),
        )

    # 3. Validar/resolver fonte confidencial (RF-09)
    fonte_resolvida: Fonte | None = None
    if fonte_id is not None:
        fonte_resolvida = db.get(Fonte, fonte_id)
        if fonte_resolvida is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "motivo": "A fonte confidencial selecionada não existe.",
                    "acao_sugerida": "Selecione um pseudónimo existente ou crie uma nova fonte.",
                },
            )

    # 4. Gravação atómica: ficheiro + Conteudo (Recebido) + 1.º registo da cadeia (UC-01 E4 / RF-04)
    caminho_guardado: Path | None = None
    try:
        if fonte_resolvida is None and criar_nova_fonte:
            fonte_resolvida = criar_fonte_confidencial(db, nivel_risco=nivel_risco_fonte)

        prefixo = Path(nome_ficheiro).stem[:40].replace(" ", "_")
        caminho_guardado = guardar_ficheiro_storage(
            dados=dados_ficheiro,
            extensao=validado.extensao,
            prefixo_nome=prefixo,
            no_cofre=conteudo_sensivel_cofre,
        )

        data_capt_utc = (
            data_captacao.replace(tzinfo=UTC)
            if data_captacao.tzinfo is None
            else data_captacao.astimezone(UTC)
        )

        conteudo = Conteudo(
            titulo=titulo.strip() or nome_ficheiro,
            nome_ficheiro_original=nome_ficheiro,
            caminho_ficheiro=str(caminho_guardado),
            armazenado_em_cofre=conteudo_sensivel_cofre,
            tipo_media=validado.tipo_media,
            mime_type=validado.mime_type,
            tamanho_bytes=validado.tamanho_bytes,
            hash_sha256=hash_sha256,
            data_captacao=data_capt_utc,
            local_captacao=local_captacao.strip(),
            local_geral=local_geral.strip() if local_geral and local_geral.strip() else None,
            origem_declarada=origem_declarada,
            ferramenta_declarada=(
                ferramenta_declarada.strip() if ferramenta_declarada else None
            ),
            operacoes_previas_declaradas=(
                operacoes_previas_declaradas.strip() if operacoes_previas_declaradas else None
            ),
            estado=criar_estado_inicial_submissao(),
            suspeito=False,
            fonte_id=fonte_resolvida.id if fonte_resolvida else None,
            submetido_por_id=utilizador.id,
        )
        db.add(conteudo)
        db.flush()

        # 1.º registo da cadeia (autor, data, origem, hash) assinado Ed25519 (RF-01, RF-16)
        acrescentar_operacao(
            db,
            conteudo_id=conteudo.id,
            tipo=TipoOperacao.SUBMISSAO,
            autor_id=utilizador.id,
            detalhes={
                "origem_declarada": conteudo.origem_declarada.value,
                "tipo_media": conteudo.tipo_media.value,
                "fonte_pseudonimo": fonte_resolvida.pseudonimo if fonte_resolvida else None,
                "data_captacao": data_capt_utc.isoformat(),
                "ferramenta_declarada": conteudo.ferramenta_declarada,
            },
            hash_antes=None,
            hash_depois=hash_sha256,
        )

        db.commit()
    except HTTPException:
        db.rollback()
        remover_ficheiro_seguro(caminho_guardado)
        raise
    except Exception as exc:
        db.rollback()
        remover_ficheiro_seguro(caminho_guardado)
        logger.exception("Erro atómico na gravação da submissão (UC-01 E4)")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "motivo": "Não foi possível gravar a submissão; nenhum registo parcial foi criado.",
                "acao_sugerida": "Tente novamente dentro de alguns instantes.",
            },
        ) from exc

    estado_inicial = EstadoConteudo.RECEBIDO

    # 5. Só APÓS guardar em Recebido dispara a análise automática de IA (UC-01 corrigido / SD-01)
    if executar_ia and not conteudo.armazenado_em_cofre:
        analise_ok = executar_analise_ia_conteudo(db, conteudo)
        db.refresh(conteudo)
        if analise_ok:
            mensagem = (
                "Conteúdo submetido, registado com SHA-256 e analisado localmente com sucesso. "
                f"Estado atual: {conteudo.estado.value}."
            )
        else:
            mensagem = (
                "Conteúdo submetido e guardado em segurança (sem perda de dados), "
                "mas o serviço de IA local está indisponível. O estado ficou em "
                "«Análise pendente» para repetição posterior."
            )
    else:
        db.refresh(conteudo)
        mensagem = "Conteúdo submetido e registado no estado Recebido."

    return SubmissaoResponse(
        duplicado=False,
        mensagem=mensagem,
        estado_inicial=estado_inicial,
        conteudo=serializar_conteudo_resumo(db, conteudo, utilizador),
    )
