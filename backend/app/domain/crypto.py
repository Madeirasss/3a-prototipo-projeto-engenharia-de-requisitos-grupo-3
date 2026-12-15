"""Primitivas criptográficas do GIC: SHA-256, assinatura digital Ed25519 e cofre cifrado.

Rastreabilidade: RF-01 (SHA-256), RF-16 / RNF-10 (Ed25519), RNF-06 / RD-07 (cofre cifrado).
"""

import base64
import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from app.config import get_settings


def calcular_sha256_bytes(dados: bytes) -> str:
    """Calcula o resumo SHA-256 hexadecimal de um conjunto de bytes."""
    return hashlib.sha256(dados).hexdigest()


def calcular_sha256_ficheiro(caminho: Path) -> str:
    """Calcula o resumo SHA-256 hexadecimal de um ficheiro em blocos (streaming)."""
    h = hashlib.sha256()
    with caminho.open("rb") as f:
        for bloco in iter(lambda: f.read(65536), b""):
            h.update(bloco)
    return h.hexdigest()


def serializar_canonico(dados: dict[str, Any]) -> bytes:
    """Serializa um dicionário em JSON canónico determinístico para hash/assinatura."""
    return json.dumps(dados, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


@lru_cache
def _obter_chave_ed25519() -> Ed25519PrivateKey:
    """Carrega chave privada Ed25519 de env ou gera/persiste localmente em STORAGE_ROOT/keys."""
    settings = get_settings()
    if settings.ed25519_private_key_pem.strip():
        pem = settings.ed25519_private_key_pem.replace("\\n", "\n").encode("utf-8")
        chave = serialization.load_pem_private_key(pem, password=None)
        if not isinstance(chave, Ed25519PrivateKey):
            raise ValueError("ED25519_PRIVATE_KEY_PEM não contém uma chave Ed25519 válida.")
        return chave

    key_file = settings.storage_keys_dir / "ed25519_private.pem"
    if key_file.exists():
        chave_carregada = serialization.load_pem_private_key(key_file.read_bytes(), password=None)
        if isinstance(chave_carregada, Ed25519PrivateKey):
            return chave_carregada

    nova_chave = Ed25519PrivateKey.generate()
    pem_bytes = nova_chave.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    key_file.write_bytes(pem_bytes)
    return nova_chave


def obter_chave_publica_ed25519() -> Ed25519PublicKey:
    """Devolve a chave pública Ed25519 correspondente à chave privada configurada."""
    return _obter_chave_ed25519().public_key()


def assinar_hash_ed25519(hash_hex: str) -> str:
    """Assina um hash hexadecimal com Ed25519 e devolve a assinatura em base64."""
    assinatura = _obter_chave_ed25519().sign(hash_hex.encode("ascii"))
    return base64.b64encode(assinatura).decode("ascii")


def verificar_assinatura_ed25519(hash_hex: str, assinatura_b64: str) -> bool:
    """Verifica uma assinatura Ed25519 em base64 para o hash indicado."""
    try:
        assinatura = base64.b64decode(assinatura_b64.encode("ascii"))
        obter_chave_publica_ed25519().verify(assinatura, hash_hex.encode("ascii"))
        return True
    except (InvalidSignature, ValueError):
        return False


@lru_cache
def _obter_fernet_cofre() -> Fernet:
    """Obtém instância Fernet (AES-128-CBC + HMAC-SHA256) para cifra em repouso do cofre (RNF-06)."""
    settings = get_settings()
    if settings.cofre_encryption_key.strip():
        return Fernet(settings.cofre_encryption_key.strip().encode("ascii"))

    key_file = settings.storage_keys_dir / "cofre_fernet.key"
    if key_file.exists():
        return Fernet(key_file.read_bytes().strip())

    chave = Fernet.generate_key()
    key_file.write_bytes(chave)
    return Fernet(chave)


def cifrar_para_cofre(dados: bytes) -> bytes:
    """Cifra bytes em repouso antes de gravar em /storage/cofre (RNF-06, RD-07)."""
    return _obter_fernet_cofre().encrypt(dados)


def decifrar_do_cofre(dados_cifrados: bytes) -> bytes:
    """Decifra bytes previamente guardados em /storage/cofre (RNF-06, RD-07)."""
    return _obter_fernet_cofre().decrypt(dados_cifrados)


def limpar_cache_chaves() -> None:
    """Utilitário para testes reiniciarem o cache de chaves quando STORAGE_ROOT muda."""
    _obter_chave_ed25519.cache_clear()
    _obter_fernet_cofre.cache_clear()
