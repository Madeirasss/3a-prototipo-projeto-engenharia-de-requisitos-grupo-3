"""Deteção local de rostos/conteúdo sensível e desfoque automático de privacidade (RF-05 / RF-11, RC6).

Execução 100% local com OpenCV (Haar Cascade) e Pillow (GaussianBlur), sem envio de
ficheiros para serviços externos (RP-05, RP-06).
"""

import io
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageFilter

_CASCADE_PATH = str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml")
_FACE_CASCADE: cv2.CascadeClassifier | None = None


def _obter_classificador_rostos() -> cv2.CascadeClassifier:
    global _FACE_CASCADE
    if _FACE_CASCADE is None:
        _FACE_CASCADE = cv2.CascadeClassifier(_CASCADE_PATH)
    return _FACE_CASCADE


def detetar_rostos_pil(imagem: Image.Image) -> list[tuple[int, int, int, int]]:
    """Deteta rostos numa imagem PIL e devolve lista de caixas ``(x, y, w, h)``."""
    rgb = np.array(imagem.convert("RGB"))
    cinzentos = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    classificador = _obter_classificador_rostos()
    if classificador.empty():
        return []
    detecoes = classificador.detectMultiScale(
        cinzentos,
        scaleFactor=1.1,
        minNeighbors=4,
        minSize=(24, 24),
    )
    return [(int(x), int(y), int(w), int(h)) for (x, y, w, h) in detecoes]


def detetar_rostos_imagem(caminho: Path) -> list[tuple[int, int, int, int]]:
    """Abre uma imagem em disco e devolve caixas ``(x, y, w, h)`` de rostos detetados."""
    if not caminho.exists():
        return []
    with Image.open(caminho) as img:
        return detetar_rostos_pil(img)


def aplicar_desfoque_imagem(
    *,
    dados: bytes,
    caixas: list[tuple[int, int, int, int]],
    mime_type: str,
) -> tuple[bytes, list[dict[str, int]]]:
    """Aplica desfoque gaussiano nas zonas sensíveis da imagem e devolve os bytes e caixas usadas.

    Quando não há coordenadas explícitas (ex.: sinalização manual ou detetor determinístico),
    aplica desfoque de proteção numa zona central segura para preservar a privacidade.
    """
    with Image.open(io.BytesIO(dados)) as orig:
        img = orig.convert("RGB")
        largura, altura = img.size

        zonas: list[tuple[int, int, int, int]] = list(caixas)
        if not zonas:
            zw = max(1, int(largura * 0.5))
            zh = max(1, int(altura * 0.5))
            zx = (largura - zw) // 2
            zy = (altura - zh) // 2
            zonas = [(zx, zy, zw, zh)]

        zonas_aplicadas: list[dict[str, int]] = []
        for x, y, w, h in zonas:
            pad_x = int(w * 0.15)
            pad_y = int(h * 0.15)
            x0 = max(0, x - pad_x)
            y0 = max(0, y - pad_y)
            x1 = min(largura, x + w + pad_x)
            y1 = min(altura, y + h + pad_y)
            if x1 <= x0 or y1 <= y0:
                continue
            recorte = img.crop((x0, y0, x1, y1)).filter(ImageFilter.GaussianBlur(radius=24))
            img.paste(recorte, (x0, y0))
            zonas_aplicadas.append({"x": x0, "y": y0, "largura": x1 - x0, "altura": y1 - y0})

        buf = io.BytesIO()
        if mime_type == "image/png":
            img.save(buf, format="PNG")
        else:
            img.save(buf, format="JPEG", quality=92)
        return buf.getvalue(), zonas_aplicadas
