"""Validação de formatos/integridade e gestão do armazenamento local (/originais e /cofre).

Rastreabilidade: RF-01, RF-02 (UC-01 E1), RF-04 (UC-01 E4), RD-07, RD-09, RNF-06.
"""

import io
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

import cv2
from PIL import Image, UnidentifiedImageError

from app.config import get_settings
from app.domain.crypto import cifrar_para_cofre, decifrar_do_cofre
from app.models.enums import TipoMedia


class FicheiroInvalidoError(ValueError):
    """Erro de validação de formato ou integridade do ficheiro (UC-01 E1 / RF-02)."""

    def __init__(self, motivo: str, acao_sugerida: str) -> None:
        super().__init__(motivo)
        self.motivo = motivo
        self.acao_sugerida = acao_sugerida


@dataclass(frozen=True)
class FicheiroValidado:
    extensao: str
    mime_type: str
    tipo_media: TipoMedia
    tamanho_bytes: int


def validar_ficheiro_submetido(
    *,
    nome_ficheiro: str,
    dados: bytes,
    tipo_media: TipoMedia,
    formatos_aceites: set[str],
) -> FicheiroValidado:
    """Valida extensão configurável, tamanho, assinatura e integridade real do ficheiro (RF-02)."""
    settings = get_settings()
    if not dados:
        raise FicheiroInvalidoError(
            "O ficheiro enviado está vazio (0 bytes).",
            "Selecione um ficheiro de imagem (JPEG/PNG) ou vídeo (MP4) válido.",
        )

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(dados) > max_bytes:
        raise FicheiroInvalidoError(
            f"O ficheiro excede o tamanho máximo permitido de {settings.max_upload_size_mb} MB.",
            "Reduza a dimensão do ficheiro ou envie um excerto mais curto.",
        )

    ext = Path(nome_ficheiro or "").suffix.lower().lstrip(".")
    if not ext or ext not in formatos_aceites:
        lista = ", ".join(sorted(formatos_aceites))
        raise FicheiroInvalidoError(
            f"Formato de ficheiro «.{ext or 'sem extensão'}» não suportado. "
            f"Formatos aceites: {lista}.",
            f"Converta o ficheiro para um dos formatos aceites ({lista}) e tente novamente.",
        )

    if tipo_media == TipoMedia.IMAGEM:
        if ext not in {"jpg", "jpeg", "png"}:
            raise FicheiroInvalidoError(
                f"O tipo indicado é «imagem», mas a extensão «.{ext}» não corresponde a imagem aceite.",
                "Escolha um ficheiro JPEG/PNG ou ajuste o tipo de média.",
            )
        try:
            with Image.open(io.BytesIO(dados)) as img:
                formato_real = (img.format or "").upper()
                img.verify()
        except (UnidentifiedImageError, OSError, SyntaxError) as exc:
            raise FicheiroInvalidoError(
                "O ficheiro de imagem está corrompido ou não corresponde a uma imagem válida.",
                "Verifique a integridade do ficheiro original e volte a submeter.",
            ) from exc

        if formato_real not in {"JPEG", "PNG"}:
            raise FicheiroInvalidoError(
                f"O conteúdo interno do ficheiro ({formato_real or 'desconhecido'}) "
                "não é uma imagem JPEG ou PNG válida.",
                "Submeta uma imagem genuína em formato JPEG ou PNG.",
            )
        mime = "image/jpeg" if formato_real == "JPEG" else "image/png"
        return FicheiroValidado(
            extensao="jpg" if formato_real == "JPEG" else "png",
            mime_type=mime,
            tipo_media=TipoMedia.IMAGEM,
            tamanho_bytes=len(dados),
        )

    if tipo_media == TipoMedia.VIDEO:
        if ext != "mp4":
            raise FicheiroInvalidoError(
                f"O tipo indicado é «vídeo», mas a extensão «.{ext}» não corresponde a MP4.",
                "Submeta um ficheiro de vídeo no formato MP4.",
            )
        # Validação ISO BMFF (box 'ftyp' presente nos primeiros 32 bytes) + abertura OpenCV
        if len(dados) < 16 or b"ftyp" not in dados[:32]:
            raise FicheiroInvalidoError(
                "O ficheiro enviado não possui um cabeçalho MP4 válido.",
                "Certifique-se de que o vídeo está codificado em MP4 e volte a tentar.",
            )
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
            tmp.write(dados)
            caminho_tmp = Path(tmp.name)
        try:
            cap = cv2.VideoCapture(str(caminho_tmp))
            try:
                ok = cap.isOpened()
                if ok:
                    leu_frame, _ = cap.read()
                    ok = bool(leu_frame)
            finally:
                cap.release()
        finally:
            caminho_tmp.unlink(missing_ok=True)
        if not ok:
            raise FicheiroInvalidoError(
                "O ficheiro MP4 está corrompido ou não contém fotogramas legíveis.",
                "Exporte novamente o vídeo em MP4 (H.264/mp4v) e volte a submeter.",
            )
        return FicheiroValidado(
            extensao="mp4",
            mime_type="video/mp4",
            tipo_media=TipoMedia.VIDEO,
            tamanho_bytes=len(dados),
        )

    raise FicheiroInvalidoError(
        f"O protótipo aceita atualmente apenas submissões de imagem (JPEG/PNG) e vídeo (MP4); "
        f"recebido «{tipo_media.value}».",
        "Selecione um ficheiro de imagem ou vídeo.",
    )


def guardar_ficheiro_storage(
    *,
    dados: bytes,
    extensao: str,
    prefixo_nome: str = "",
    no_cofre: bool = False,
) -> Path:
    """Guarda ficheiro em /storage/originais ou cifrado em /storage/cofre (RNF-06, RD-07)."""
    settings = get_settings()
    ident = uuid.uuid4().hex
    nome_base = f"{prefixo_nome}_{ident}" if prefixo_nome else ident
    if no_cofre:
        destino = settings.storage_cofre_dir / f"{nome_base}.{extensao}.enc"
        destino.write_bytes(cifrar_para_cofre(dados))
        return destino

    destino = settings.storage_originais_dir / f"{nome_base}.{extensao}"
    destino.write_bytes(dados)
    return destino


def ler_ficheiro_storage(caminho: Path, *, do_cofre: bool = False) -> bytes:
    """Lê bytes do ficheiro a partir de /storage/originais ou decifra de /storage/cofre."""
    bruto = caminho.read_bytes()
    return decifrar_do_cofre(bruto) if do_cofre else bruto


def remover_ficheiro_seguro(caminho: Path | None) -> None:
    """Remove ficheiro em caso de rollback atómico sem lançar erro (RF-04)."""
    if caminho is not None:
        try:
            caminho.unlink(missing_ok=True)
        except OSError:
            pass
