"""Serviço de registo de operações de edição e criação de conteúdos derivados (UC-04).

Rastreabilidade: RF-14, RF-15, RF-16, RD-02, RD-05, Secção 2.4.
Suporta recorte real de imagem com Pillow no servidor, ajuste visual, conversão de formato,
upload de ficheiro derivado e atualização apenas de metadados.
"""

import io
from pathlib import Path
from typing import Any

from fastapi import HTTPException, Request, status
from PIL import Image, ImageEnhance
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.auth import extrair_ip_pedido, registar_auditoria
from app.domain.chain import acrescentar_operacao
from app.domain.config_service import garantir_configuracoes_padrao, obter_formatos_aceites
from app.domain.crypto import calcular_sha256_bytes
from app.domain.state_machine import (
    ContextoTransicao,
    EventoTransicao,
    criar_estado_inicial_derivado,
    transicionar_estado,
)
from app.domain.storage import (
    FicheiroInvalidoError,
    guardar_ficheiro_storage,
    ler_ficheiro_storage,
    remover_ficheiro_seguro,
    validar_ficheiro_submetido,
)
from app.models.conteudo import Conteudo, Derivacao
from app.models.enums import (
    EstadoConteudo,
    GravidadeIncoerencia,
    PerfilNome,
    TipoIncoerencia,
    TipoMedia,
    TipoOperacao,
)
from app.models.incoerencia import Incoerencia
from app.models.utilizador import Utilizador
from app.schemas.conteudo import OperacaoEdicaoResponse
from app.services.serializacao import serializar_conteudo_resumo, serializar_operacao


def _executar_edicao_pillow(
    *,
    conteudo: Conteudo,
    tipo_operacao: TipoOperacao,
    crop_x: int | None,
    crop_y: int | None,
    crop_w: int | None,
    crop_h: int | None,
    ajuste_brilho: float | None,
    escala_cinzentos: bool,
    formato_destino: str | None,
) -> tuple[bytes, str, str, dict[str, Any]]:
    """Executa transformação real de imagem no servidor com Pillow (RF-14)."""
    if conteudo.tipo_media != TipoMedia.IMAGEM:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "motivo": (
                    f"A edição automática no servidor ({tipo_operacao.value}) aplica-se a imagens. "
                    "Para vídeos, envie o novo ficheiro editado."
                ),
                "acao_sugerida": "Selecione o modo de envio de novo ficheiro derivado.",
            },
        )

    dados_origem = ler_ficheiro_storage(
        Path(conteudo.caminho_ficheiro), do_cofre=conteudo.armazenado_em_cofre
    )
    with Image.open(io.BytesIO(dados_origem)) as img_orig:
        img = img_orig.copy()
        largura_orig, altura_orig = img.size
        detalhes: dict[str, Any] = {
            "dimensoes_originais": [largura_orig, altura_orig],
        }

        if tipo_operacao == TipoOperacao.RECORTE:
            if None in (crop_x, crop_y, crop_w, crop_h):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={
                        "motivo": "Coordenadas de recorte incompletas (x, y, largura, altura).",
                        "acao_sugerida": "Indique x, y, largura e altura válidos dentro da imagem.",
                    },
                )
            assert crop_x is not None and crop_y is not None
            assert crop_w is not None and crop_h is not None
            if (
                crop_x < 0
                or crop_y < 0
                or crop_w <= 0
                or crop_h <= 0
                or crop_x + crop_w > largura_orig
                or crop_y + crop_h > altura_orig
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={
                        "motivo": (
                            f"As coordenadas de recorte ({crop_x}, {crop_y}, {crop_w}x{crop_h}) "
                            f"excedem as dimensões da imagem ({largura_orig}x{altura_orig})."
                        ),
                        "acao_sugerida": "Ajuste as coordenadas dentro dos limites da imagem.",
                    },
                )
            img = img.crop((crop_x, crop_y, crop_x + crop_w, crop_y + crop_h))
            detalhes["recorte"] = {
                "x": crop_x,
                "y": crop_y,
                "largura": crop_w,
                "altura": crop_h,
            }

        elif tipo_operacao == TipoOperacao.AJUSTE:
            if escala_cinzentos:
                img = img.convert("L").convert("RGB")
                detalhes["escala_cinzentos"] = True
            if ajuste_brilho is not None:
                fator = min(max(ajuste_brilho, 0.2), 2.5)
                img = ImageEnhance.Brightness(img.convert("RGB")).enhance(fator)
                detalhes["brilho"] = fator
            if not escala_cinzentos and ajuste_brilho is None:
                # Ajuste padrão ligeiro caso o utilizador não indique fator específico
                img = ImageEnhance.Contrast(img.convert("RGB")).enhance(1.15)
                detalhes["contraste"] = 1.15

        fmt_dest = (formato_destino or ("png" if conteudo.mime_type == "image/png" else "jpg")).lower()
        if tipo_operacao == TipoOperacao.CONVERSAO:
            if fmt_dest not in ("jpg", "jpeg", "png"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={
                        "motivo": "Formato de destino inválido para conversão (aceite: jpg ou png).",
                        "acao_sugerida": "Escolha «jpg» ou «png» como formato de destino.",
                    },
                )
            detalhes["formato_destino"] = fmt_dest

        buf = io.BytesIO()
        if fmt_dest in ("jpg", "jpeg"):
            img.convert("RGB").save(buf, format="JPEG", quality=92)
            ext = "jpg"
            mime = "image/jpeg"
        else:
            img.save(buf, format="PNG")
            ext = "png"
            mime = "image/png"

        detalhes["dimensoes_finais"] = list(img.size)
        return buf.getvalue(), ext, mime, detalhes


def registar_operacao_edicao(
    db: Session,
    *,
    conteudo: Conteudo,
    utilizador: Utilizador,
    tipo_operacao: TipoOperacao,
    descricao: str | None = None,
    titulo_derivado: str | None = None,
    novo_ficheiro_nome: str | None = None,
    novo_ficheiro_bytes: bytes | None = None,
    crop_x: int | None = None,
    crop_y: int | None = None,
    crop_w: int | None = None,
    crop_h: int | None = None,
    ajuste_brilho: float | None = None,
    escala_cinzentos: bool = False,
    formato_destino: str | None = None,
    novo_local_geral: str | None = None,
    request: Request | None = None,
) -> OperacaoEdicaoResponse:
    """Executa UC-04 / RF-14 e RF-15 com criação de derivado em Pendente de verificação."""
    # RF-15 (UC-04 E2): operação sobre conteúdo bloqueado -> recusa e assinala incoerência
    if conteudo.estado == EstadoConteudo.BLOQUEADO or conteudo.bloqueado_por_propagacao:
        motivo = (
            "Não é permitido editar um conteúdo bloqueado ou com bloqueio propagado de origem invalidada (RF-15)."
        )
        db.add(
            Incoerencia(
                conteudo_id=conteudo.id,
                tipo=TipoIncoerencia.TENTATIVA_CONTEUDO_BLOQUEADO,
                gravidade=GravidadeIncoerencia.CRITICA,
                descricao=(
                    f"Tentativa de operação «{tipo_operacao.value}» sobre conteúdo bloqueado "
                    f"por utilizador {utilizador.id} ({utilizador.perfil.value})."
                ),
                resolvida=False,
            )
        )
        registar_auditoria(
            db,
            acao="operacao_recusada_conteudo_bloqueado",
            resultado="recusado",
            utilizador=utilizador,
            recurso=f"/api/conteudos/{conteudo.id}/operacoes",
            detalhes={"tipo_operacao": tipo_operacao.value},
            ip_origem=extrair_ip_pedido(request),
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "motivo": motivo,
                "acao_sugerida": "Utilize outro conteúdo aprovado; a tentativa foi registada como incoerência.",
            },
        )

    # RF-15 (UC-04 E1): operação por utilizador sem acesso -> recusa 403 + incoerência + auditoria
    if utilizador.perfil != PerfilNome.EDITOR_IMAGEM:
        db.add(
            Incoerencia(
                conteudo_id=conteudo.id,
                tipo=TipoIncoerencia.ACESSO_NAO_AUTORIZADO,
                gravidade=GravidadeIncoerencia.CRITICA,
                descricao=(
                    f"Tentativa de operação «{tipo_operacao.value}» por utilizador sem perfil "
                    f"de edição (perfil: {utilizador.perfil.value}, ID: {utilizador.id})."
                ),
                resolvida=False,
            )
        )
        registar_auditoria(
            db,
            acao="acesso_recusado",
            resultado="recusado",
            utilizador=utilizador,
            recurso=f"/api/conteudos/{conteudo.id}/operacoes",
            detalhes={"tipo_operacao": tipo_operacao.value, "motivo": "perfil_sem_acesso_edicao"},
            ip_origem=extrair_ip_pedido(request),
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "motivo": (
                    f"O perfil «{utilizador.perfil.value}» não tem permissão para registar "
                    "operações de edição neste conteúdo (RF-15)."
                ),
                "acao_sugerida": (
                    "A tentativa foi assinalada como incoerência. Utilize uma conta editor_imagem."
                ),
            },
        )

    if tipo_operacao not in (
        TipoOperacao.RECORTE,
        TipoOperacao.AJUSTE,
        TipoOperacao.CONVERSAO,
        TipoOperacao.UPLOAD_DERIVADO,
        TipoOperacao.METADADOS,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "motivo": f"Tipo de operação de edição inválido: «{tipo_operacao.value}».",
                "acao_sugerida": "Escolha recorte, ajuste, conversao, upload_derivado ou metadados.",
            },
        )

    # Transita Aprovado -> Em edição (guarda exige estado Aprovado + editor_imagem)
    transicionar_estado(
        conteudo,
        EventoTransicao.REGISTAR_OPERACAO,
        ContextoTransicao(perfil_ator=utilizador.perfil),
    )

    hash_antes = conteudo.hash_sha256

    # Ramo A: apenas metadados (sem novo ficheiro) -> volta a Pendente de verificação (Secção 2.4)
    if tipo_operacao == TipoOperacao.METADADOS:
        detalhes_meta: dict[str, Any] = {"descricao": (descricao or "Atualização de metadados").strip()}
        if titulo_derivado and titulo_derivado.strip():
            detalhes_meta["titulo_anterior"] = conteudo.titulo
            conteudo.titulo = titulo_derivado.strip()
            detalhes_meta["titulo_novo"] = conteudo.titulo
        if novo_local_geral and novo_local_geral.strip():
            detalhes_meta["local_geral_anterior"] = conteudo.local_geral
            conteudo.local_geral = novo_local_geral.strip()
            detalhes_meta["local_geral_novo"] = conteudo.local_geral

        op = acrescentar_operacao(
            db,
            conteudo_id=conteudo.id,
            tipo=TipoOperacao.METADADOS,
            autor_id=utilizador.id,
            detalhes=detalhes_meta,
            hash_antes=hash_antes,
            hash_depois=conteudo.hash_sha256,
        )
        transicionar_estado(conteudo, EventoTransicao.OPERACAO_REGISTADA_METADADOS)
        db.commit()
        return OperacaoEdicaoResponse(
            mensagem=(
                "Operação de metadados registada na cadeia. O conteúdo regressou a "
                "«Pendente de verificação»."
            ),
            operacao=serializar_operacao(op),
            conteudo_original=serializar_conteudo_resumo(db, conteudo, utilizador),
            conteudo_derivado=None,
        )

    # Ramo B: gera novo ficheiro -> cria conteúdo derivado em Pendente de verificação; original volta a Aprovado
    garantir_configuracoes_padrao(db)
    if novo_ficheiro_bytes is not None:
        formatos = obter_formatos_aceites(db)
        try:
            validado = validar_ficheiro_submetido(
                nome_ficheiro=novo_ficheiro_nome or f"derivado.{conteudo.tipo_media.value}",
                dados=novo_ficheiro_bytes,
                tipo_media=conteudo.tipo_media,
                formatos_aceites=formatos,
            )
        except FicheiroInvalidoError as exc:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"motivo": exc.motivo, "acao_sugerida": exc.acao_sugerida},
            ) from exc
        dados_derivado = novo_ficheiro_bytes
        ext_derivado = validado.extensao
        mime_derivado = validado.mime_type
        detalhes_edicao: dict[str, Any] = {
            "modo": "upload_ficheiro_editado",
            "descricao": (descricao or f"Operação {tipo_operacao.value}").strip(),
        }
    else:
        dados_derivado, ext_derivado, mime_derivado, detalhes_edicao = _executar_edicao_pillow(
            conteudo=conteudo,
            tipo_operacao=tipo_operacao,
            crop_x=crop_x,
            crop_y=crop_y,
            crop_w=crop_w,
            crop_h=crop_h,
            ajuste_brilho=ajuste_brilho,
            escala_cinzentos=escala_cinzentos,
            formato_destino=formato_destino,
        )
        if descricao:
            detalhes_edicao["descricao"] = descricao.strip()

    hash_depois = calcular_sha256_bytes(dados_derivado)
    ja_existe = db.execute(
        select(Conteudo.id).where(Conteudo.hash_sha256 == hash_depois)
    ).scalar_one_or_none()
    if ja_existe is not None:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "motivo": (
                    "O ficheiro resultante da edição tem exatamente o mesmo hash SHA-256 "
                    f"de um conteúdo já existente (ID: {ja_existe})."
                ),
                "acao_sugerida": "Aplique uma alteração diferente para gerar um novo derivado.",
            },
        )

    caminho_derivado: Path | None = None
    try:
        caminho_derivado = guardar_ficheiro_storage(
            dados=dados_derivado,
            extensao=ext_derivado,
            prefixo_nome=f"deriv_{tipo_operacao.value}",
            no_cofre=conteudo.armazenado_em_cofre,
        )

        # Regista operação na cadeia do conteúdo original (hash antes e depois)
        op_original = acrescentar_operacao(
            db,
            conteudo_id=conteudo.id,
            tipo=tipo_operacao,
            autor_id=utilizador.id,
            detalhes=detalhes_edicao,
            hash_antes=hash_antes,
            hash_depois=hash_depois,
        )

        # Cria conteúdo derivado em Pendente de verificação (Secção 2.4 / RF-14)
        nome_derivado = (
            titulo_derivado.strip()
            if titulo_derivado and titulo_derivado.strip()
            else f"{conteudo.titulo} ({tipo_operacao.value})"
        )
        derivado = Conteudo(
            titulo=nome_derivado,
            nome_ficheiro_original=novo_ficheiro_nome
            or f"{Path(conteudo.nome_ficheiro_original).stem}_{tipo_operacao.value}.{ext_derivado}",
            caminho_ficheiro=str(caminho_derivado),
            armazenado_em_cofre=conteudo.armazenado_em_cofre,
            tipo_media=conteudo.tipo_media,
            mime_type=mime_derivado,
            tamanho_bytes=len(dados_derivado),
            hash_sha256=hash_depois,
            data_captacao=conteudo.data_captacao,
            local_captacao=conteudo.local_captacao,
            local_geral=conteudo.local_geral,
            origem_declarada=conteudo.origem_declarada,
            ferramenta_declarada=f"GIC Editor ({tipo_operacao.value})",
            operacoes_previas_declaradas=detalhes_edicao.get("descricao"),
            estado=criar_estado_inicial_derivado(),
            suspeito=conteudo.suspeito,
            fonte_id=conteudo.fonte_id,
            submetido_por_id=utilizador.id,
        )
        db.add(derivado)
        db.flush()

        # 1.º registo da cadeia do conteúdo derivado
        acrescentar_operacao(
            db,
            conteudo_id=derivado.id,
            tipo=tipo_operacao,
            autor_id=utilizador.id,
            detalhes={**detalhes_edicao, "origem_id": str(conteudo.id)},
            hash_antes=hash_antes,
            hash_depois=hash_depois,
        )

        # Relação N:N «deriva de» (RD-05)
        db.add(
            Derivacao(
                origem_id=conteudo.id,
                derivado_id=derivado.id,
                operacao_id=op_original.id,
            )
        )

        # Original regressa de Em edição -> Aprovado
        transicionar_estado(conteudo, EventoTransicao.OPERACAO_REGISTADA_NOVO_FICHEIRO)
        db.commit()
    except Exception:
        db.rollback()
        remover_ficheiro_seguro(caminho_derivado)
        raise

    return OperacaoEdicaoResponse(
        mensagem=(
            f"Operação «{tipo_operacao.value}» registada com sucesso. Foi criado o conteúdo "
            f"derivado «{derivado.titulo}» em «Pendente de verificação»."
        ),
        operacao=serializar_operacao(op_original),
        conteudo_original=serializar_conteudo_resumo(db, conteudo, utilizador),
        conteudo_derivado=serializar_conteudo_resumo(db, derivado, utilizador),
    )
