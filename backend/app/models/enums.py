"""Enumerações de domínio do GIC alinhadas com o relatório da 2.ª entrega.

Rastreabilidade: Secção 2.4 (12 estados), Secção 4.1 (7 perfis), RD-01..RD-05, RF-19.
"""

from enum import StrEnum


class PerfilNome(StrEnum):
    """Perfis internos definidos na secção 4.1 do relatório (RF-31, RN-10)."""

    FORNECEDOR = "fornecedor"
    EDITOR_IMAGEM = "editor_imagem"
    VERIFICADOR = "verificador"
    EDITOR_RESPONSAVEL = "editor_responsavel"
    ADMINISTRADOR = "administrador"
    ARQUIVO = "arquivo"
    DIRECAO = "direcao"


class EstadoConteudo(StrEnum):
    """Os 12 estados exatos da secção 2.4 do relatório (diagrama de estados corrigido)."""

    RECEBIDO = "Recebido"
    EM_ANALISE_IA = "Em análise IA"
    ANALISE_PENDENTE = "Análise pendente"
    PENDENTE_VERIFICACAO = "Pendente de verificação"
    EM_VERIFICACAO = "Em verificação"
    DEVOLVIDO_FORNECEDOR = "Devolvido ao fornecedor"
    APROVADO = "Aprovado"
    REJEITADO = "Rejeitado"
    EM_EDICAO = "Em edição"
    PUBLICADO = "Publicado"
    ARQUIVADO = "Arquivado"
    BLOQUEADO = "Bloqueado"


class TipoMedia(StrEnum):
    """Tipos de média previstos no modelo de dados (RD-01, RF-01, RF-05)."""

    IMAGEM = "imagem"
    VIDEO = "video"
    AUDIO = "audio"
    TEXTO = "texto"


class OrigemDeclarada(StrEnum):
    """Classificação de origem declarada pelo fornecedor (RF-07, RI-02)."""

    CAPTADO = "captado"
    ALTERADO_IA = "alterado_ia"
    GERADO_IA = "gerado_ia"
    NAO_DECLARADA = "nao_declarada"


class ClassificacaoIA(StrEnum):
    """Indicação textual de IA exigida por RI-02 e RL-04 (nunca só cor)."""

    CAPTADO = "captado"
    ALTERADO_IA = "alterado_ia"
    GERADO_IA = "gerado_ia"


class NivelRiscoFonte(StrEnum):
    """Indicador de risco de uma fonte confidencial (RD-03, RF-09)."""

    BAIXO = "baixo"
    MEDIO = "medio"
    ALTO = "alto"


class TipoOperacao(StrEnum):
    """Tipos de operação append-only na cadeia de proveniência (RD-02, RF-14, RF-16)."""

    SUBMISSAO = "submissao"
    ANALISE_IA = "analise_ia"
    ABERTURA_VERIFICACAO = "abertura_verificacao"
    PARECER_APROVADO = "parecer_aprovado"
    PARECER_REJEITADO = "parecer_rejeitado"
    PARECER_DEVOLVIDO = "parecer_devolvido"
    REENVIO_FORNECEDOR = "reenvio_fornecedor"
    RECORTE = "recorte"
    AJUSTE = "ajuste"
    CONVERSAO = "conversao"
    UPLOAD_DERIVADO = "upload_derivado"
    METADADOS = "metadados"
    AUTORIZACAO_PUBLICACAO = "autorizacao_publicacao"
    ARQUIVAMENTO = "arquivamento"
    INVALIDACAO = "invalidacao"
    PROPAGACAO_SUSPEITO = "propagacao_suspeito"
    REABERTURA = "reabertura"
    DESFOQUE_SISTEMA = "desfoque_sistema"


class TipoIncoerencia(StrEnum):
    """Tipos de incoerência detetados automaticamente (RF-19, RF-15, UC-06)."""

    ACESSO_NAO_AUTORIZADO = "acesso_nao_autorizado"
    INTERVALO_POR_EXPLICAR = "intervalo_por_explicar"
    DIVERGENCIA_ORIGEM_IA = "divergencia_origem_ia"
    METADADOS_INCOMPATIVEIS = "metadados_incompativeis"
    QUEBRA_CADEIA = "quebra_cadeia"
    TENTATIVA_CONTEUDO_BLOQUEADO = "tentativa_conteudo_bloqueado"


class GravidadeIncoerencia(StrEnum):
    """Gravidade da incoerência para validação de aprovação (RF-20)."""

    AVISO = "aviso"
    CRITICA = "critica"


class EstadoPeca(StrEnum):
    """Estados mínimos da entidade Peça no GIC (RF-23)."""

    RASCUNHO = "rascunho"
    PUBLICADA = "publicada"
    EM_REVISAO = "em_revisao"
