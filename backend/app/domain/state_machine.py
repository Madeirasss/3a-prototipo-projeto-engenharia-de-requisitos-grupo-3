"""Máquina de estados única e autoritativa do Conteúdo (12 estados, 18 transições).

Rastreabilidade: Secção 2.4 do relatório (Figura 1 e tabela de transições corrigida),
RF-01, RF-10, RF-12, RF-14, RF-18, RF-20, RF-21, RF-23, RF-24, RF-27, RN-4, RN-8.

Regra de arquitetura: NENHUM módulo externo pode alterar ``conteudo.estado`` diretamente;
todas as transições passam obrigatoriamente por este módulo.
"""

from dataclasses import dataclass
from enum import StrEnum

from app.models.conteudo import Conteudo
from app.models.enums import EstadoConteudo, PerfilNome


class EventoTransicao(StrEnum):
    """Eventos das 18 transições da tabela de estados da secção 2.4."""

    SUBMETER = "submeter"
    ENVIAR_PARA_ANALISE = "enviar_para_analise"
    SERVICO_INDISPONIVEL = "servico_indisponivel"
    REPETIR_ANALISE = "repetir_analise"
    ANALISE_CONCLUIDA = "analise_concluida"
    ABRIR_PARA_VERIFICAR = "abrir_para_verificar"
    PEDIR_INFORMACAO = "pedir_informacao"
    REENVIAR = "reenviar"
    APROVAR = "aprovar"
    REJEITAR = "rejeitar"
    ARQUIVAR = "arquivar"
    REGISTAR_OPERACAO = "registar_operacao"
    OPERACAO_REGISTADA_NOVO_FICHEIRO = "operacao_registada_novo_ficheiro"
    OPERACAO_REGISTADA_METADADOS = "operacao_registada_metadados"
    AUTORIZAR_PUBLICACAO = "autorizar_publicacao"
    INVALIDAR = "invalidar"
    REABRIR = "reabrir"


class TransicaoInvalidaError(ValueError):
    """Erro lançado quando uma transição ou guarda da máquina de estados não é cumprida."""

    def __init__(self, mensagem: str, acao_sugerida: str = "") -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.acao_sugerida = acao_sugerida


@dataclass(frozen=True)
class ContextoTransicao:
    """Contexto avaliado pelas guardas da máquina de estados."""

    perfil_ator: PerfilNome | None = None
    motivo: str | None = None
    justificacao: str | None = None
    confirmacao_explicita: bool = False
    tem_lacunas_por_explicar: bool = False
    conteudo_suspeito: bool = False
    peca_associada: bool = False
    peca_concluida: bool = False
    informacao_fornecida: bool = False
    registo_corrigido: bool = False
    servico_ia_disponivel: bool = True


# Tabela canónica das 17 transições explícitas de estado -> estado
# (a 1.ª transição "(início) -> Recebido" é tratada por criar_estado_inicial_submissao,
# e a 17.ª "Qualquer estado exceto Bloqueado -> Bloqueado" é gerada para os 11 estados.)
TRANSICOES_BASE: dict[tuple[EstadoConteudo, EventoTransicao], EstadoConteudo] = {
    (EstadoConteudo.RECEBIDO, EventoTransicao.ENVIAR_PARA_ANALISE): EstadoConteudo.EM_ANALISE_IA,
    (
        EstadoConteudo.EM_ANALISE_IA,
        EventoTransicao.SERVICO_INDISPONIVEL,
    ): EstadoConteudo.ANALISE_PENDENTE,
    (
        EstadoConteudo.ANALISE_PENDENTE,
        EventoTransicao.REPETIR_ANALISE,
    ): EstadoConteudo.EM_ANALISE_IA,
    (
        EstadoConteudo.EM_ANALISE_IA,
        EventoTransicao.ANALISE_CONCLUIDA,
    ): EstadoConteudo.PENDENTE_VERIFICACAO,
    (
        EstadoConteudo.PENDENTE_VERIFICACAO,
        EventoTransicao.ABRIR_PARA_VERIFICAR,
    ): EstadoConteudo.EM_VERIFICACAO,
    (
        EstadoConteudo.EM_VERIFICACAO,
        EventoTransicao.PEDIR_INFORMACAO,
    ): EstadoConteudo.DEVOLVIDO_FORNECEDOR,
    (
        EstadoConteudo.DEVOLVIDO_FORNECEDOR,
        EventoTransicao.REENVIAR,
    ): EstadoConteudo.PENDENTE_VERIFICACAO,
    (EstadoConteudo.EM_VERIFICACAO, EventoTransicao.APROVAR): EstadoConteudo.APROVADO,
    (EstadoConteudo.EM_VERIFICACAO, EventoTransicao.REJEITAR): EstadoConteudo.REJEITADO,
    (EstadoConteudo.REJEITADO, EventoTransicao.ARQUIVAR): EstadoConteudo.ARQUIVADO,
    (EstadoConteudo.APROVADO, EventoTransicao.REGISTAR_OPERACAO): EstadoConteudo.EM_EDICAO,
    (
        EstadoConteudo.EM_EDICAO,
        EventoTransicao.OPERACAO_REGISTADA_NOVO_FICHEIRO,
    ): EstadoConteudo.APROVADO,
    (
        EstadoConteudo.EM_EDICAO,
        EventoTransicao.OPERACAO_REGISTADA_METADADOS,
    ): EstadoConteudo.PENDENTE_VERIFICACAO,
    (EstadoConteudo.APROVADO, EventoTransicao.AUTORIZAR_PUBLICACAO): EstadoConteudo.PUBLICADO,
    (EstadoConteudo.PUBLICADO, EventoTransicao.ARQUIVAR): EstadoConteudo.ARQUIVADO,
    (EstadoConteudo.BLOQUEADO, EventoTransicao.REABRIR): EstadoConteudo.EM_VERIFICACAO,
}

# Adiciona "Qualquer estado exceto Bloqueado --[Invalidar]--> Bloqueado" (Secção 2.4 / UC-08 PRE-2)
TABELA_TRANSICOES: dict[tuple[EstadoConteudo, EventoTransicao], EstadoConteudo] = {
    **TRANSICOES_BASE,
    **{
        (estado, EventoTransicao.INVALIDAR): EstadoConteudo.BLOQUEADO
        for estado in EstadoConteudo
        if estado != EstadoConteudo.BLOQUEADO
    },
}


def criar_estado_inicial_submissao() -> EstadoConteudo:
    """Transição #1: (início) --[Submeter / ficheiro e formato válidos]--> Recebido."""
    return EstadoConteudo.RECEBIDO


def criar_estado_inicial_derivado() -> EstadoConteudo:
    """Estado inicial de conteúdo derivado criado no UC-04 / RF-14 (nasce Pendente)."""
    return EstadoConteudo.PENDENTE_VERIFICACAO


def _avaliar_guardas(
    estado_atual: EstadoConteudo,
    evento: EventoTransicao,
    ctx: ContextoTransicao,
) -> None:
    """Valida todas as guardas definidas na tabela de transições da secção 2.4."""
    if evento == EventoTransicao.REPETIR_ANALISE and not ctx.servico_ia_disponivel:
        raise TransicaoInvalidaError(
            "Não é possível repetir a análise enquanto o serviço de IA estiver indisponível.",
            "Aguarde que o serviço de IA local volte a ficar disponível e tente novamente.",
        )

    if evento == EventoTransicao.ABRIR_PARA_VERIFICAR:
        if ctx.perfil_ator != PerfilNome.VERIFICADOR:
            raise TransicaoInvalidaError(
                "Apenas um utilizador com perfil de verificador pode abrir o conteúdo para verificação.",
                "Inicie sessão com uma conta de verificador.",
            )

    if evento == EventoTransicao.PEDIR_INFORMACAO:
        if not (ctx.motivo and ctx.motivo.strip()):
            raise TransicaoInvalidaError(
                "É obrigatório indicar o pedido de informação ao devolver o conteúdo ao fornecedor.",
                "Descreva claramente que informação adicional é necessária.",
            )

    if evento == EventoTransicao.REENVIAR and not ctx.informacao_fornecida:
        raise TransicaoInvalidaError(
            "É necessário fornecer informação adicional para reenviar o conteúdo para verificação.",
            "Preencha os esclarecimentos solicitados pelo verificador.",
        )

    if evento == EventoTransicao.APROVAR:
        if ctx.tem_lacunas_por_explicar:
            raise TransicaoInvalidaError(
                "Não é possível aprovar o conteúdo enquanto existirem incoerências ou lacunas sem explicação.",
                "Explique as incoerências detetadas ou rejeite/devolva o conteúdo.",
            )
        if ctx.conteudo_suspeito and not (ctx.justificacao and ctx.justificacao.strip()):
            raise TransicaoInvalidaError(
                "Este conteúdo está marcado como Suspeito e exige uma justificação explícita no parecer.",
                "Indique a justificação da sua decisão antes de aprovar.",
            )

    if evento == EventoTransicao.REJEITAR:
        if not (ctx.motivo and ctx.motivo.strip()):
            raise TransicaoInvalidaError(
                "É obrigatório indicar um motivo ao rejeitar um conteúdo.",
                "Escreva o motivo da rejeição e volte a submeter o parecer.",
            )

    if evento == EventoTransicao.REGISTAR_OPERACAO:
        if ctx.perfil_ator != PerfilNome.EDITOR_IMAGEM:
            raise TransicaoInvalidaError(
                "Apenas um editor de imagem e vídeo autorizado pode registar operações de edição.",
                "Utilize uma conta com perfil editor_imagem.",
            )

    if evento == EventoTransicao.AUTORIZAR_PUBLICACAO:
        if ctx.perfil_ator != PerfilNome.EDITOR_RESPONSAVEL:
            raise TransicaoInvalidaError(
                "Apenas um editor responsável pode autorizar a publicação de conteúdos.",
                "Solicite autorização a um editor responsável.",
            )
        if not ctx.peca_associada:
            raise TransicaoInvalidaError(
                "O conteúdo tem de estar associado a uma peça para ser publicado.",
                "Associe o conteúdo a uma peça antes de autorizar a publicação.",
            )

    if evento == EventoTransicao.ARQUIVAR and estado_atual == EstadoConteudo.PUBLICADO:
        if not ctx.peca_concluida:
            raise TransicaoInvalidaError(
                "Um conteúdo publicado só pode ser arquivado depois de a peça estar concluída.",
                "Conclua a peça antes de arquivar.",
            )

    if evento == EventoTransicao.INVALIDAR:
        if ctx.perfil_ator not in (PerfilNome.VERIFICADOR, PerfilNome.EDITOR_RESPONSAVEL):
            raise TransicaoInvalidaError(
                "Apenas um verificador ou editor responsável pode invalidar e bloquear um conteúdo.",
                "Contacte a equipa de verificação ou o editor responsável.",
            )
        if not ctx.confirmacao_explicita:
            raise TransicaoInvalidaError(
                "A invalidação é uma ação crítica e exige confirmação explícita (RI-05).",
                "Confirme explicitamente a ação de bloqueio antes de continuar.",
            )
        if not (ctx.motivo and ctx.motivo.strip()):
            raise TransicaoInvalidaError(
                "É obrigatório indicar o motivo da invalidação antes de bloquear o conteúdo (RI-05).",
                "Escreva o motivo do bloqueio e confirme novamente.",
            )

    if evento == EventoTransicao.REABRIR and not ctx.registo_corrigido:
        raise TransicaoInvalidaError(
            "Um conteúdo bloqueado só pode ser reaberto após registo corretivo confirmado.",
            "Crie primeiro o registo corretivo antes de reabrir para verificação.",
        )


def validar_transicao(
    estado_atual: EstadoConteudo,
    evento: EventoTransicao,
    ctx: ContextoTransicao | None = None,
) -> EstadoConteudo:
    """Valida a transição e devolve o novo estado sem mutar objetos."""
    contexto = ctx or ContextoTransicao()

    if evento == EventoTransicao.INVALIDAR and estado_atual == EstadoConteudo.BLOQUEADO:
        raise TransicaoInvalidaError(
            "O conteúdo já se encontra no estado Bloqueado.",
            "Consulte o motivo do bloqueio existente ou a lista de peças afetadas.",
        )

    chave = (estado_atual, evento)
    if chave not in TABELA_TRANSICOES:
        raise TransicaoInvalidaError(
            f"Transição inválida: não é permitido executar «{evento.value}» "
            f"quando o conteúdo está no estado «{estado_atual.value}».",
            "Verifique o estado atual do conteúdo antes de executar esta ação.",
        )

    _avaliar_guardas(estado_atual, evento, contexto)
    return TABELA_TRANSICOES[chave]


def transicionar_estado(
    conteudo: Conteudo,
    evento: EventoTransicao,
    ctx: ContextoTransicao | None = None,
) -> EstadoConteudo:
    """Único ponto de mutação permitido para ``conteudo.estado`` em toda a aplicação."""
    novo_estado = validar_transicao(conteudo.estado, evento, ctx)
    conteudo.estado = novo_estado
    return novo_estado
