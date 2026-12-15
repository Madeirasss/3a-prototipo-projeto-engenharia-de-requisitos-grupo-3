"""Gestão de parâmetros configuráveis pelo administrador sem alterar código.

Rastreabilidade: RNF-16, RD-09, QA-3, RF-10, RF-19, RF-29.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.sistema import ConfiguracaoSistema

CONFIGURACOES_INICIAIS: dict[str, tuple[str, str]] = {
    "limiar_probabilidade_ia": (
        "0.5",
        "Limiar acima do qual um conteúdo é marcado como Suspeito pela análise de IA (0.0 a 1.0).",
    ),
    "intervalo_maximo_horas": (
        "72",
        "Intervalo máximo em horas sem explicação entre a captação e a submissão/1.ª edição (RF-19).",
    ),
    "formatos_aceites": (
        "jpg,jpeg,png,mp4",
        "Lista separada por vírgulas de extensões de ficheiro aceites na submissão (RD-09).",
    ),
    "organizacao_responsavel": (
        get_settings().organizacao_responsavel,
        "Nome da organização responsável apresentado no resumo público de origem (RF-29).",
    ),
}


def garantir_configuracoes_padrao(db: Session) -> None:
    """Insere de forma idempotente as configurações iniciais caso não existam."""
    agora = datetime.now(UTC)
    alterou = False
    for chave, (valor, descricao) in CONFIGURACOES_INICIAIS.items():
        existente = db.get(ConfiguracaoSistema, chave)
        if existente is None:
            db.add(
                ConfiguracaoSistema(
                    chave=chave,
                    valor=valor,
                    descricao=descricao,
                    atualizado_em=agora,
                )
            )
            alterou = True
    if alterou:
        db.flush()


def obter_valor_config(db: Session, chave: str) -> str:
    """Lê valor de configuração da BD com fallback para o valor inicial."""
    reg = db.get(ConfiguracaoSistema, chave)
    if reg is not None:
        return reg.valor
    if chave in CONFIGURACOES_INICIAIS:
        return CONFIGURACOES_INICIAIS[chave][0]
    raise KeyError(f"Chave de configuração desconhecida: {chave}")


def obter_limiar_ia(db: Session) -> float:
    """Devolve o limiar configurável de probabilidade de IA (RNF-16)."""
    try:
        valor = float(obter_valor_config(db, "limiar_probabilidade_ia"))
        return min(max(valor, 0.0), 1.0)
    except ValueError:
        return 0.5


def obter_intervalo_maximo_horas(db: Session) -> float:
    """Devolve o intervalo máximo configurável em horas para deteção de lacunas (RF-19, RNF-16)."""
    try:
        valor = float(obter_valor_config(db, "intervalo_maximo_horas"))
        return max(valor, 1.0)
    except ValueError:
        return 72.0


def obter_formatos_aceites(db: Session) -> set[str]:
    """Devolve o conjunto normalizado de extensões aceites (RD-09, RNF-16)."""
    bruto = obter_valor_config(db, "formatos_aceites")
    return {ext.strip().lower().lstrip(".") for ext in bruto.split(",") if ext.strip()}


def obter_organizacao_responsavel(db: Session) -> str:
    """Devolve o nome da organização responsável para o resumo público (RF-29)."""
    return obter_valor_config(db, "organizacao_responsavel")


def atualizar_configuracao(
    db: Session,
    *,
    chave: str,
    valor: str,
    atualizado_por_id: uuid.UUID,
) -> ConfiguracaoSistema:
    """Valida e persiste uma atualização de configuração feita pelo administrador (RNF-16)."""
    if chave not in CONFIGURACOES_INICIAIS:
        raise ValueError(f"Configuração «{chave}» não é suportada.")

    valor_limpo = valor.strip()
    if chave == "limiar_probabilidade_ia":
        num = float(valor_limpo)
        if not (0.0 <= num <= 1.0):
            raise ValueError("O limiar de probabilidade de IA deve estar entre 0.0 e 1.0.")
        valor_limpo = f"{num:.2f}"
    elif chave == "intervalo_maximo_horas":
        horas = float(valor_limpo)
        if horas <= 0:
            raise ValueError("O intervalo máximo em horas deve ser superior a zero.")
        valor_limpo = str(int(horas) if horas.is_integer() else horas)
    elif chave == "formatos_aceites":
        exts = [e.strip().lower().lstrip(".") for e in valor_limpo.split(",") if e.strip()]
        if not exts:
            raise ValueError("Indique pelo menos um formato aceite (ex.: jpg,jpeg,png,mp4).")
        valor_limpo = ",".join(dict.fromkeys(exts))
    elif chave == "organizacao_responsavel":
        if not valor_limpo:
            raise ValueError("O nome da organização responsável não pode estar vazio.")

    reg = db.get(ConfiguracaoSistema, chave)
    agora = datetime.now(UTC)
    if reg is None:
        reg = ConfiguracaoSistema(
            chave=chave,
            valor=valor_limpo,
            descricao=CONFIGURACOES_INICIAIS[chave][1],
            atualizado_por_id=atualizado_por_id,
            atualizado_em=agora,
        )
        db.add(reg)
    else:
        reg.valor = valor_limpo
        reg.atualizado_por_id = atualizado_por_id
        reg.atualizado_em = agora
    db.flush()
    return reg
