"""Testes unitários da máquina de estados do Conteúdo (12 estados, 18 transições).

Rastreabilidade: Secção 2.4 do relatório (Figura 1 e tabela de transições corrigida),
RF-01, RF-10, RF-12, RF-14, RF-18, RF-20, RF-23, RF-24.
"""

import pytest

from app.domain.state_machine import (
    ContextoTransicao,
    EventoTransicao,
    TransicaoInvalidaError,
    criar_estado_inicial_derivado,
    criar_estado_inicial_submissao,
    validar_transicao,
)
from app.models.enums import EstadoConteudo, PerfilNome


def test_sm_existem_exatamente_12_estados() -> None:
    """Secção 2.4: o enum EstadoConteudo tem exatamente os 12 estados especificados."""
    assert len(EstadoConteudo) == 12
    esperados = {
        "Recebido",
        "Em análise IA",
        "Análise pendente",
        "Pendente de verificação",
        "Em verificação",
        "Devolvido ao fornecedor",
        "Aprovado",
        "Rejeitado",
        "Em edição",
        "Publicado",
        "Arquivado",
        "Bloqueado",
    }
    assert {e.value for e in EstadoConteudo} == esperados


def test_sm_fluxo_completo_submissao_analise_verificacao_edicao_publicacao_arquivo() -> None:
    """Valida todas as transições válidas da tabela da secção 2.4."""
    assert criar_estado_inicial_submissao() == EstadoConteudo.RECEBIDO
    assert criar_estado_inicial_derivado() == EstadoConteudo.PENDENTE_VERIFICACAO

    # Recebido -> Em análise IA -> Análise pendente -> Em análise IA -> Pendente de verificação
    e = validar_transicao(EstadoConteudo.RECEBIDO, EventoTransicao.ENVIAR_PARA_ANALISE)
    assert e == EstadoConteudo.EM_ANALISE_IA

    e = validar_transicao(e, EventoTransicao.SERVICO_INDISPONIVEL)
    assert e == EstadoConteudo.ANALISE_PENDENTE

    e = validar_transicao(
        e, EventoTransicao.REPETIR_ANALISE, ContextoTransicao(servico_ia_disponivel=True)
    )
    assert e == EstadoConteudo.EM_ANALISE_IA

    e = validar_transicao(e, EventoTransicao.ANALISE_CONCLUIDA)
    assert e == EstadoConteudo.PENDENTE_VERIFICACAO

    # Pendente -> Em verificação -> Devolvido -> Pendente -> Em verificação -> Aprovado
    e = validar_transicao(
        e,
        EventoTransicao.ABRIR_PARA_VERIFICAR,
        ContextoTransicao(perfil_ator=PerfilNome.VERIFICADOR),
    )
    assert e == EstadoConteudo.EM_VERIFICACAO

    e = validar_transicao(
        e, EventoTransicao.PEDIR_INFORMACAO, ContextoTransicao(motivo="Falta contexto da captação")
    )
    assert e == EstadoConteudo.DEVOLVIDO_FORNECEDOR

    e = validar_transicao(
        e, EventoTransicao.REENVIAR, ContextoTransicao(informacao_fornecida=True)
    )
    assert e == EstadoConteudo.PENDENTE_VERIFICACAO

    e = validar_transicao(
        e,
        EventoTransicao.ABRIR_PARA_VERIFICAR,
        ContextoTransicao(perfil_ator=PerfilNome.VERIFICADOR),
    )
    e = validar_transicao(e, EventoTransicao.APROVAR, ContextoTransicao())
    assert e == EstadoConteudo.APROVADO

    # Edição com novo ficheiro (volta a Aprovado) e só metadados (volta a Pendente)
    em_edicao = validar_transicao(
        e,
        EventoTransicao.REGISTAR_OPERACAO,
        ContextoTransicao(perfil_ator=PerfilNome.EDITOR_IMAGEM),
    )
    assert em_edicao == EstadoConteudo.EM_EDICAO
    assert (
        validar_transicao(em_edicao, EventoTransicao.OPERACAO_REGISTADA_NOVO_FICHEIRO)
        == EstadoConteudo.APROVADO
    )
    assert (
        validar_transicao(em_edicao, EventoTransicao.OPERACAO_REGISTADA_METADADOS)
        == EstadoConteudo.PENDENTE_VERIFICACAO
    )

    # Aprovado -> Publicado -> Arquivado
    pub = validar_transicao(
        EstadoConteudo.APROVADO,
        EventoTransicao.AUTORIZAR_PUBLICACAO,
        ContextoTransicao(perfil_ator=PerfilNome.EDITOR_RESPONSAVEL, peca_associada=True),
    )
    assert pub == EstadoConteudo.PUBLICADO
    assert (
        validar_transicao(pub, EventoTransicao.ARQUIVAR, ContextoTransicao(peca_concluida=True))
        == EstadoConteudo.ARQUIVADO
    )

    # Rejeitado -> Arquivado
    rej = validar_transicao(
        EstadoConteudo.EM_VERIFICACAO,
        EventoTransicao.REJEITAR,
        ContextoTransicao(motivo="Origem não confirmada"),
    )
    assert rej == EstadoConteudo.REJEITADO
    assert validar_transicao(rej, EventoTransicao.ARQUIVAR) == EstadoConteudo.ARQUIVADO


def test_sm_invalidar_a_partir_de_qualquer_estado_exceto_bloqueado_e_reabrir() -> None:
    """Secção 2.4 / RF-24: Invalidar aplica-se a todos os 11 estados exceto Bloqueado."""
    ctx = ContextoTransicao(
        perfil_ator=PerfilNome.EDITOR_RESPONSAVEL,
        motivo="Conteúdo detetado como falso",
        confirmacao_explicita=True,
    )
    for estado in EstadoConteudo:
        if estado == EstadoConteudo.BLOQUEADO:
            with pytest.raises(TransicaoInvalidaError):
                validar_transicao(estado, EventoTransicao.INVALIDAR, ctx)
        else:
            assert validar_transicao(estado, EventoTransicao.INVALIDAR, ctx) == EstadoConteudo.BLOQUEADO

    # Bloqueado -> Em verificação via Reabrir
    reaberto = validar_transicao(
        EstadoConteudo.BLOQUEADO,
        EventoTransicao.REABRIR,
        ContextoTransicao(registo_corrigido=True),
    )
    assert reaberto == EstadoConteudo.EM_VERIFICACAO


def test_sm_guardas_obrigatorias_bloqueiam_transicoes_invalidas() -> None:
    """Valida guardas de RF-20, RF-24/RI-05, RF-14 e RF-23."""
    # Suspeito sem justificação não pode ser aprovado (RF-20)
    with pytest.raises(TransicaoInvalidaError):
        validar_transicao(
            EstadoConteudo.EM_VERIFICACAO,
            EventoTransicao.APROVAR,
            ContextoTransicao(conteudo_suspeito=True, justificacao=""),
        )

    # Com lacunas por explicar não pode ser aprovado (RF-20)
    with pytest.raises(TransicaoInvalidaError):
        validar_transicao(
            EstadoConteudo.EM_VERIFICACAO,
            EventoTransicao.APROVAR,
            ContextoTransicao(tem_lacunas_por_explicar=True),
        )

    # Invalidar sem confirmação explícita é recusado (RI-05)
    with pytest.raises(TransicaoInvalidaError):
        validar_transicao(
            EstadoConteudo.APROVADO,
            EventoTransicao.INVALIDAR,
            ContextoTransicao(
                perfil_ator=PerfilNome.VERIFICADOR,
                motivo="Falso",
                confirmacao_explicita=False,
            ),
        )

    # Publicar diretamente de Recebido é proibido
    with pytest.raises(TransicaoInvalidaError):
        validar_transicao(
            EstadoConteudo.RECEBIDO,
            EventoTransicao.AUTORIZAR_PUBLICACAO,
            ContextoTransicao(perfil_ator=PerfilNome.EDITOR_RESPONSAVEL, peca_associada=True),
        )
