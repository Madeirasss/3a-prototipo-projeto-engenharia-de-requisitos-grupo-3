"""Router de conteúdos: submissão, verificação, edição/derivação, invalidação e peças afetadas.

Rastreabilidade: RF-01, RF-09, RF-10, RF-12, RF-14, RF-15, RF-18, RF-19, RF-20, RF-21,
RF-24, RF-25, RF-31, RNF-01, RNF-02, RNF-08, RD-06, RI-01, RI-05.
"""

import uuid
import unicodedata
from datetime import datetime
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.domain.auth import extrair_ip_pedido, registar_auditoria
from app.domain.rbac import (
    ContextoAutenticado,
    aplicar_filtro_menor_privilegio_conteudos,
    exigir_perfis,
    obter_contexto_autenticado,
    recusar_acesso_com_auditoria,
    verificar_acesso_conteudo,
)
from app.domain.storage import ler_ficheiro_storage
from app.models.conteudo import Conteudo
from app.models.enums import (
    EstadoConteudo,
    NivelRiscoFonte,
    OrigemDeclarada,
    PerfilNome,
    TipoMedia,
    TipoOperacao,
)
from app.models.operacao import Operacao
from app.schemas.conteudo import (
    ConteudoDetalheOut,
    ConteudoResumoOut,
    ExplicarIncoerenciaRequest,
    IncoerenciaOut,
    InvalidacaoRequest,
    InvalidacaoResponse,
    OperacaoEdicaoResponse,
    ParecerRequest,
    PecasAfetadasResponse,
    ReabrirConteudoRequest,
    ReenvioFornecedorRequest,
    ReutilizarArquivoRequest,
    SubmissaoResponse,
    VistaVerificacaoOut,
)
from app.schemas.peca import PecaOut
from app.services.arquivo_service import (
    arquivar_conteudo,
    reabrir_conteudo_bloqueado,
    reutilizar_conteudo_arquivo,
)
from app.services.edicao_service import registar_operacao_edicao
from app.services.invalidacao_service import (
    identificar_derivados_e_pecas_afetadas,
    invalidar_e_propagar,
)
from app.services.serializacao import serializar_conteudo_detalhe, serializar_conteudo_resumo
from app.services.submissao_service import executar_analise_ia_conteudo, submeter_conteudo
from app.services.verificacao_service import (
    abrir_ou_consultar_vista_verificacao,
    explicar_incoerencia,
    reenviar_conteudo_devolvido,
    registar_parecer,
)


def _nome_ficheiro_header(nome: str) -> str:
    """Normaliza nomes Unicode para cabeçalhos HTTP Latin-1."""
    nome_ascii = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode("ascii")
    nome_seguro = "".join(
        caractere if caractere.isascii() and caractere not in {'"', "/", "\\", "\r", "\n"} else "_"
        for caractere in nome_ascii
    ).strip("._ ")
    return nome_seguro or "ficheiro"

router = APIRouter(prefix="/api/conteudos", tags=["Conteúdos e Cadeia (RF-01..RF-25)"])


def _obter_conteudo_ou_404(db: Session, conteudo_id: uuid.UUID) -> Conteudo:
    conteudo = db.get(Conteudo, conteudo_id)
    if conteudo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "motivo": "Conteúdo não encontrado.",
                "acao_sugerida": "Verifique o identificador do conteúdo e volte a tentar.",
            },
        )
    return conteudo


@router.post("", response_model=SubmissaoResponse, status_code=status.HTTP_201_CREATED)
async def post_submeter_conteudo(
    ficheiro: UploadFile = File(...),
    titulo: str = Form(...),
    tipo_media: TipoMedia = Form(...),
    data_captacao: datetime = Form(...),
    local_captacao: str = Form(...),
    local_geral: str | None = Form(default=None),
    origem_declarada: OrigemDeclarada = Form(default=OrigemDeclarada.NAO_DECLARADA),
    ferramenta_declarada: str | None = Form(default=None),
    operacoes_previas_declaradas: str | None = Form(default=None),
    fonte_id: uuid.UUID | None = Form(default=None),
    criar_nova_fonte: bool = Form(default=False),
    nivel_risco_fonte: NivelRiscoFonte = Form(default=NivelRiscoFonte.MEDIO),
    conteudo_sensivel_cofre: bool = Form(default=False),
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.FORNECEDOR)),
    db: Session = Depends(get_db),
) -> SubmissaoResponse:
    """Submete imagem/vídeo, valida, calcula SHA-256, grava em Recebido e analisa com IA (RF-01, RF-09, RF-10)."""
    dados = await ficheiro.read()
    return submeter_conteudo(
        db=db,
        utilizador=ctx.utilizador,
        nome_ficheiro=ficheiro.filename or "ficheiro",
        dados_ficheiro=dados,
        titulo=titulo,
        tipo_media=tipo_media,
        data_captacao=data_captacao,
        local_captacao=local_captacao,
        local_geral=local_geral,
        origem_declarada=origem_declarada,
        ferramenta_declarada=ferramenta_declarada,
        operacoes_previas_declaradas=operacoes_previas_declaradas,
        fonte_id=fonte_id,
        criar_nova_fonte=criar_nova_fonte,
        nivel_risco_fonte=nivel_risco_fonte,
        conteudo_sensivel_cofre=conteudo_sensivel_cofre,
    )


@router.get("", response_model=list[ConteudoResumoOut])
def get_listar_conteudos(
    request: Request,
    estado: EstadoConteudo | None = Query(default=None),
    suspeito: bool | None = Query(default=None),
    tipo_media: TipoMedia | None = Query(default=None),
    pesquisa: str | None = Query(default=None),
    ctx: ContextoAutenticado = Depends(obter_contexto_autenticado),
    db: Session = Depends(get_db),
) -> list[ConteudoResumoOut]:
    """Lista conteúdos filtrados pelo menor privilégio no servidor (RF-31, RNF-08).

    Administrador e Direção não têm acesso a conteúdos de fontes (403 + auditoria).
    """
    if ctx.utilizador.perfil in (PerfilNome.ADMINISTRADOR, PerfilNome.DIRECAO):
        recusar_acesso_com_auditoria(
            db=db,
            utilizador=ctx.utilizador,
            request=request,
            motivo=(
                f"O perfil «{ctx.utilizador.perfil.value}» não tem acesso a conteúdos "
                "de fontes (princípio do menor privilégio, RF-31)."
            ),
        )

    stmt = select(Conteudo).order_by(Conteudo.criado_em.desc())
    stmt = aplicar_filtro_menor_privilegio_conteudos(stmt, ctx.utilizador)
    if estado is not None:
        stmt = stmt.where(Conteudo.estado == estado)
    if suspeito is not None:
        stmt = stmt.where(Conteudo.suspeito == suspeito)
    if tipo_media is not None:
        stmt = stmt.where(Conteudo.tipo_media == tipo_media)
    if pesquisa and pesquisa.strip():
        termo = f"%{pesquisa.strip()}%"
        stmt = stmt.where(Conteudo.titulo.ilike(termo))

    conteudos = db.execute(stmt).scalars().all()
    return [serializar_conteudo_resumo(db, c, ctx.utilizador) for c in conteudos]


@router.get("/{conteudo_id}", response_model=ConteudoDetalheOut)
def get_detalhe_conteudo(
    conteudo_id: uuid.UUID,
    request: Request,
    ctx: ContextoAutenticado = Depends(obter_contexto_autenticado),
    db: Session = Depends(get_db),
) -> ConteudoDetalheOut:
    """Consulta detalhe de um conteúdo verificando menor privilégio e RD-06 no servidor."""
    conteudo = _obter_conteudo_ou_404(db, conteudo_id)
    verificar_acesso_conteudo(db, ctx.utilizador, conteudo, request)
    return serializar_conteudo_detalhe(db, conteudo, ctx.utilizador)


@router.get("/{conteudo_id}/ficheiro")
def get_descarregar_ficheiro(
    conteudo_id: uuid.UUID,
    request: Request,
    ctx: ContextoAutenticado = Depends(obter_contexto_autenticado),
    db: Session = Depends(get_db),
) -> Response:
    """Devolve o ficheiro de média; recusa descarga se Bloqueado (RF-24) ou sem permissão (RF-31)."""
    conteudo = _obter_conteudo_ou_404(db, conteudo_id)
    verificar_acesso_conteudo(db, ctx.utilizador, conteudo, request)

    # RF-24: conteúdo bloqueado não pode ser descarregado nem reutilizado
    if conteudo.estado == EstadoConteudo.BLOQUEADO:
        registar_auditoria(
            db,
            acao="descarga_bloqueada",
            resultado="recusado",
            utilizador=ctx.utilizador,
            recurso=f"/api/conteudos/{conteudo.id}/ficheiro",
            detalhes={"motivo_bloqueio": conteudo.motivo_bloqueio},
            ip_origem=extrair_ip_pedido(request),
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "motivo": (
                    "Descarga impedida: este conteúdo foi invalidado e encontra-se no estado Bloqueado (RF-24)."
                ),
                "acao_sugerida": "Consulte o registo de invalidação e a lista de peças afetadas.",
            },
        )

    # RD-07 / RNF-06: acesso ao cofre cifrado restrito a perfis autorizados e auditado
    if conteudo.armazenado_em_cofre:
        if ctx.utilizador.perfil not in (PerfilNome.VERIFICADOR, PerfilNome.EDITOR_RESPONSAVEL):
            recusar_acesso_com_auditoria(
                db=db,
                utilizador=ctx.utilizador,
                request=request,
                motivo="Acesso ao cofre cifrado reservado apenas a perfis autorizados (RD-07).",
            )
        registar_auditoria(
            db,
            acao="acesso_cofre_cifrado",
            resultado="sucesso",
            utilizador=ctx.utilizador,
            recurso=f"/api/conteudos/{conteudo.id}/ficheiro",
            ip_origem=extrair_ip_pedido(request),
        )
        db.commit()

    caminho = Path(conteudo.caminho_ficheiro)
    if not caminho.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "motivo": "O ficheiro físico associado não foi encontrado no armazenamento.",
                "acao_sugerida": "Contacte o administrador de TI.",
            },
        )

    dados = ler_ficheiro_storage(caminho, do_cofre=conteudo.armazenado_em_cofre)
    return Response(
        content=dados,
        media_type=conteudo.mime_type,
        headers={
            "Content-Disposition": f'inline; filename="{_nome_ficheiro_header(conteudo.nome_ficheiro_original)}"',
            "X-Content-SHA256": conteudo.hash_sha256,
        },
    )


@router.post("/{conteudo_id}/reanalisar", response_model=ConteudoResumoOut)
def post_reanalisar_ia(
    conteudo_id: uuid.UUID,
    request: Request,
    ctx: ContextoAutenticado = Depends(
        exigir_perfis(
            PerfilNome.VERIFICADOR,
            PerfilNome.EDITOR_RESPONSAVEL,
            PerfilNome.FORNECEDOR,
        )
    ),
    db: Session = Depends(get_db),
) -> ConteudoResumoOut:
    """Repete análise automática de IA em conteúdos no estado «Análise pendente» (RF-12)."""
    conteudo = _obter_conteudo_ou_404(db, conteudo_id)
    verificar_acesso_conteudo(db, ctx.utilizador, conteudo, request)
    executar_analise_ia_conteudo(db, conteudo)
    db.refresh(conteudo)
    return serializar_conteudo_resumo(db, conteudo, ctx.utilizador)


@router.post("/{conteudo_id}/abrir-verificacao", response_model=VistaVerificacaoOut)
def post_abrir_verificacao(
    conteudo_id: uuid.UUID,
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.VERIFICADOR)),
    db: Session = Depends(get_db),
) -> VistaVerificacaoOut:
    """Abre vista única do verificador, regista abertura e executa integridade/incoerências (RF-18, RF-19, RNF-10)."""
    conteudo = _obter_conteudo_ou_404(db, conteudo_id)
    return abrir_ou_consultar_vista_verificacao(
        db, conteudo=conteudo, verificador=ctx.utilizador, registar_abertura=True
    )


@router.get("/{conteudo_id}/verificacao", response_model=VistaVerificacaoOut)
def get_vista_verificacao(
    conteudo_id: uuid.UUID,
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.VERIFICADOR)),
    db: Session = Depends(get_db),
) -> VistaVerificacaoOut:
    """Obtém vista única consolidada de verificação em < 5 s (RF-18, RI-01, RNF-02)."""
    conteudo = _obter_conteudo_ou_404(db, conteudo_id)
    return abrir_ou_consultar_vista_verificacao(
        db, conteudo=conteudo, verificador=ctx.utilizador, registar_abertura=False
    )


@router.post(
    "/{conteudo_id}/incoerencias/{incoerencia_id}/explicar",
    response_model=IncoerenciaOut,
)
def post_explicar_incoerencia(
    conteudo_id: uuid.UUID,
    incoerencia_id: uuid.UUID,
    payload: ExplicarIncoerenciaRequest,
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.VERIFICADOR)),
    db: Session = Depends(get_db),
) -> IncoerenciaOut:
    """Regista explicação fundamentada para uma lacuna não crítica (RF-20)."""
    conteudo = _obter_conteudo_ou_404(db, conteudo_id)
    inc = explicar_incoerencia(
        db,
        conteudo=conteudo,
        incoerencia_id=incoerencia_id,
        verificador=ctx.utilizador,
        explicacao=payload.explicacao,
    )
    return IncoerenciaOut.model_validate(inc)


@router.post("/{conteudo_id}/parecer", response_model=VistaVerificacaoOut)
def post_registar_parecer(
    conteudo_id: uuid.UUID,
    payload: ParecerRequest,
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.VERIFICADOR)),
    db: Session = Depends(get_db),
) -> VistaVerificacaoOut:
    """Regista parecer do verificador: aprovar, rejeitar com motivo ou devolver (RF-18, RF-20)."""
    conteudo = _obter_conteudo_ou_404(db, conteudo_id)
    return registar_parecer(
        db,
        conteudo=conteudo,
        verificador=ctx.utilizador,
        payload=payload,
    )


@router.post("/{conteudo_id}/reenviar", response_model=ConteudoResumoOut)
def post_reenviar_fornecedor(
    conteudo_id: uuid.UUID,
    payload: ReenvioFornecedorRequest,
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.FORNECEDOR)),
    db: Session = Depends(get_db),
) -> ConteudoResumoOut:
    """Permite ao fornecedor reenviar conteúdo devolvido com informação adicional (RF-21)."""
    conteudo = _obter_conteudo_ou_404(db, conteudo_id)
    atualizado = reenviar_conteudo_devolvido(
        db, conteudo=conteudo, fornecedor=ctx.utilizador, payload=payload
    )
    return serializar_conteudo_resumo(db, atualizado, ctx.utilizador)


@router.post("/{conteudo_id}/operacoes", response_model=OperacaoEdicaoResponse)
async def post_registar_operacao(
    conteudo_id: uuid.UUID,
    request: Request,
    tipo_operacao: TipoOperacao = Form(...),
    descricao: str | None = Form(default=None),
    titulo_derivado: str | None = Form(default=None),
    crop_x: int | None = Form(default=None),
    crop_y: int | None = Form(default=None),
    crop_w: int | None = Form(default=None),
    crop_h: int | None = Form(default=None),
    ajuste_brilho: float | None = Form(default=None),
    escala_cinzentos: bool = Form(default=False),
    formato_destino: str | None = Form(default=None),
    novo_local_geral: str | None = Form(default=None),
    novo_ficheiro: UploadFile | None = File(default=None),
    ctx: ContextoAutenticado = Depends(obter_contexto_autenticado),
    db: Session = Depends(get_db),
) -> OperacaoEdicaoResponse:
    """Regista operação de edição e cria conteúdo derivado (RF-14) ou assinala incoerência (RF-15)."""
    conteudo = _obter_conteudo_ou_404(db, conteudo_id)
    bytes_novo = await novo_ficheiro.read() if novo_ficheiro is not None else None
    return registar_operacao_edicao(
        db=db,
        conteudo=conteudo,
        utilizador=ctx.utilizador,
        tipo_operacao=tipo_operacao,
        descricao=descricao,
        titulo_derivado=titulo_derivado,
        novo_ficheiro_nome=novo_ficheiro.filename if novo_ficheiro else None,
        novo_ficheiro_bytes=bytes_novo,
        crop_x=crop_x,
        crop_y=crop_y,
        crop_w=crop_w,
        crop_h=crop_h,
        ajuste_brilho=ajuste_brilho,
        escala_cinzentos=escala_cinzentos,
        formato_destino=formato_destino,
        novo_local_geral=novo_local_geral,
        request=request,
    )


@router.post("/{conteudo_id}/invalidar", response_model=InvalidacaoResponse)
def post_invalidar_conteudo(
    conteudo_id: uuid.UUID,
    payload: InvalidacaoRequest,
    request: Request,
    ctx: ContextoAutenticado = Depends(
        exigir_perfis(PerfilNome.VERIFICADOR, PerfilNome.EDITOR_RESPONSAVEL)
    ),
    db: Session = Depends(get_db),
) -> InvalidacaoResponse:
    """Invalida e bloqueia conteúdo, propaga Suspeito a derivados e lista peças afetadas (RF-24, RF-25, RI-05)."""
    conteudo = _obter_conteudo_ou_404(db, conteudo_id)
    return invalidar_e_propagar(
        db=db,
        conteudo=conteudo,
        ator=ctx.utilizador,
        payload=payload,
        request=request,
    )


@router.get("/{conteudo_id}/pecas-afetadas", response_model=PecasAfetadasResponse)
def get_pecas_afetadas(
    conteudo_id: uuid.UUID,
    ctx: ContextoAutenticado = Depends(
        exigir_perfis(PerfilNome.VERIFICADOR, PerfilNome.EDITOR_RESPONSAVEL)
    ),
    db: Session = Depends(get_db),
) -> PecasAfetadasResponse:
    """Identifica derivados e peças afetadas via consulta recursiva PostgreSQL sem ciclos (RF-25, RNF-01)."""
    _ = ctx
    return identificar_derivados_e_pecas_afetadas(db, conteudo_id=conteudo_id)


@router.get("/{conteudo_id}/original-cofre")
def get_original_cofre(
    conteudo_id: uuid.UUID,
    request: Request,
    ctx: ContextoAutenticado = Depends(
        exigir_perfis(PerfilNome.VERIFICADOR, PerfilNome.EDITOR_RESPONSAVEL)
    ),
    db: Session = Depends(get_db),
) -> Response:
    """Decifra o ficheiro original sem desfoque guardado no cofre cifrado (RF-05, RD-07)."""
    conteudo = _obter_conteudo_ou_404(db, conteudo_id)
    if conteudo.estado == EstadoConteudo.BLOQUEADO:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "motivo": "Acesso impedido: o conteúdo encontra-se no estado Bloqueado (RF-24).",
                "acao_sugerida": "Reabra o conteúdo após correção antes de consultar o cofre.",
            },
        )

    caminho_cofre: Path | None = None
    if conteudo.armazenado_em_cofre:
        caminho_cofre = Path(conteudo.caminho_ficheiro)
    else:
        op_desfoque = db.execute(
            select(Operacao)
            .where(
                Operacao.conteudo_id == conteudo.id,
                Operacao.tipo == TipoOperacao.DESFOQUE_SISTEMA,
            )
            .order_by(Operacao.ordem.desc())
            .limit(1)
        ).scalar_one_or_none()
        if op_desfoque and isinstance(op_desfoque.detalhes, dict):
            raw_path = op_desfoque.detalhes.get("cofre_original_path")
            if isinstance(raw_path, str) and raw_path:
                caminho_cofre = Path(raw_path)

    if caminho_cofre is None or not caminho_cofre.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "motivo": "Não existe original sensível guardado no cofre para este conteúdo.",
                "acao_sugerida": "Consulte a versão de trabalho padrão.",
            },
        )

    registar_auditoria(
        db,
        acao="acesso_cofre_cifrado",
        resultado="sucesso",
        utilizador=ctx.utilizador,
        recurso=f"/api/conteudos/{conteudo.id}/original-cofre",
        ip_origem=extrair_ip_pedido(request),
    )
    db.commit()

    dados = ler_ficheiro_storage(caminho_cofre, do_cofre=True)
    return Response(
        content=dados,
        media_type=conteudo.mime_type,
        headers={
            "Content-Disposition": f'inline; filename="original_{_nome_ficheiro_header(conteudo.nome_ficheiro_original)}"',
            "X-Content-SHA256": conteudo.hash_sha256,
        },
    )


@router.post("/{conteudo_id}/arquivar", response_model=ConteudoResumoOut)
def post_arquivar_conteudo(
    conteudo_id: uuid.UUID,
    request: Request,
    ctx: ContextoAutenticado = Depends(
        exigir_perfis(PerfilNome.VERIFICADOR, PerfilNome.EDITOR_RESPONSAVEL, PerfilNome.ARQUIVO)
    ),
    db: Session = Depends(get_db),
) -> ConteudoResumoOut:
    """Transita um conteúdo Publicado ou Rejeitado para o estado Arquivado (Secção 10.2)."""
    conteudo = _obter_conteudo_ou_404(db, conteudo_id)
    return arquivar_conteudo(db, conteudo=conteudo, ator=ctx.utilizador, request=request)


@router.post("/{conteudo_id}/reabrir", response_model=ConteudoResumoOut)
def post_reabrir_conteudo(
    conteudo_id: uuid.UUID,
    payload: ReabrirConteudoRequest,
    request: Request,
    ctx: ContextoAutenticado = Depends(
        exigir_perfis(PerfilNome.VERIFICADOR, PerfilNome.EDITOR_RESPONSAVEL)
    ),
    db: Session = Depends(get_db),
) -> ConteudoResumoOut:
    """Reabre um conteúdo Bloqueado para Em verificação após registo corretivo (RF-17 / RF-27)."""
    conteudo = _obter_conteudo_ou_404(db, conteudo_id)
    return reabrir_conteudo_bloqueado(
        db, conteudo=conteudo, ator=ctx.utilizador, payload=payload, request=request
    )


@router.post("/{conteudo_id}/reutilizar", response_model=PecaOut, status_code=status.HTTP_201_CREATED)
def post_reutilizar_conteudo_arquivo(
    conteudo_id: uuid.UUID,
    payload: ReutilizarArquivoRequest,
    request: Request,
    ctx: ContextoAutenticado = Depends(
        exigir_perfis(PerfilNome.ARQUIVO, PerfilNome.EDITOR_RESPONSAVEL)
    ),
    db: Session = Depends(get_db),
) -> PecaOut:
    """Reutiliza conteúdo publicado/arquivado numa nova peça preservando a proveniência (RF-15 / RF-34)."""
    conteudo = _obter_conteudo_ou_404(db, conteudo_id)
    return reutilizar_conteudo_arquivo(
        db, conteudo=conteudo, ator=ctx.utilizador, payload=payload, request=request
    )
