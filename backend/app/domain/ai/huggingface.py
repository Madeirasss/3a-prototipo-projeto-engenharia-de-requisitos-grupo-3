"""Implementação real de ``DetetorIA`` com modelo Hugging Face local em CPU + FFmpeg.

Rastreabilidade: RF-10, RF-12, RF-13, RI-07, RD-04, RP-05, RP-06, RNF-03.
Modelo padrão: ``Ateeqq/ai-vs-human-image-detector`` (Apache-2.0, SigLIP).
Alternativa compatível via AI_MODEL_NAME: ``dima806/ai_vs_real_image_detection`` (Apache-2.0, ViT).
Execução 100% local em CPU — nenhum ficheiro é enviado para APIs externas (RP-06).
"""

import logging
import shutil
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from pathlib import Path
from typing import Any

import cv2
import imageio_ffmpeg
import torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForImageClassification

from app.domain.ai.base import DetetorIA, ErroDetetorIA, ResultadoDetecao
from app.domain.ai.sensibilidade import detetar_rostos_pil

logger = logging.getLogger("gic.ai.huggingface")

_PALAVRAS_CHAVE_IA = ("ai", "fake", "artificial", "generated", "deepfake", "synthetic", "edited")


class DetetorHuggingFace(DetetorIA):
    """Classificador local de imagens e vídeos usando Hugging Face Transformers em CPU."""

    def __init__(
        self,
        *,
        model_name: str = "Ateeqq/ai-vs-human-image-detector",
        timeout_seconds: int = 45,
        max_video_frames: int = 5,
    ) -> None:
        self.model_name = model_name
        self.timeout_seconds = timeout_seconds
        self.max_video_frames = max(1, max_video_frames)
        self._lock = threading.Lock()
        self._processor: Any = None
        self._model: Any = None
        self._model_version = "local-cpu"

    def _carregar_modelo(self) -> tuple[Any, Any]:
        """Carrega o modelo pré-treinado localmente (lazy-loading thread-safe em CPU)."""
        if self._model is not None and self._processor is not None:
            return self._processor, self._model

        with self._lock:
            if self._model is None or self._processor is None:
                logger.info("A carregar modelo local Hugging Face em CPU: %s", self.model_name)
                try:
                    self._processor = AutoImageProcessor.from_pretrained(self.model_name)
                    self._model = AutoModelForImageClassification.from_pretrained(self.model_name)
                    self._model.to("cpu")
                    self._model.eval()
                    rev = getattr(self._model.config, "_commit_hash", None)
                    self._model_version = str(rev)[:12] if rev else "hf-local"
                except Exception as exc:
                    raise ErroDetetorIA(
                        f"Não foi possível carregar o modelo local «{self.model_name}»: {exc}"
                    ) from exc
        return self._processor, self._model

    def _inferir_pil(self, imagem: Image.Image) -> tuple[float, dict[str, float]]:
        """Executa inferência em CPU sobre uma imagem PIL e devolve probabilidade de IA."""
        processor, model = self._carregar_modelo()
        rgb = imagem.convert("RGB")
        inputs = processor(images=rgb, return_tensors="pt")
        with torch.no_grad():
            outputs = model(**inputs)
            probs = torch.softmax(outputs.logits, dim=-1)[0].cpu().tolist()

        id2label: dict[int, str] = {
            int(k): str(v) for k, v in getattr(model.config, "id2label", {}).items()
        }
        etiquetas: dict[str, float] = {}
        prob_ia = 0.0
        encontrou_classe_ia = False

        for idx, p in enumerate(probs):
            label = id2label.get(idx, str(idx))
            etiquetas[label] = round(float(p), 4)
            label_norm = label.strip().lower()
            if any(
                label_norm == kw
                or label_norm.startswith(f"{kw}_")
                or label_norm.endswith(f"_{kw}")
                or kw in label_norm.split()
                for kw in _PALAVRAS_CHAVE_IA
            ):
                prob_ia += float(p)
                encontrou_classe_ia = True

        if not encontrou_classe_ia and len(probs) >= 2:
            # Fallback seguro se id2label não tiver rótulo explícito
            prob_ia = float(probs[0])

        prob_ia = round(min(max(prob_ia, 0.0), 1.0), 4)
        return prob_ia, etiquetas

    def _executar_com_timeout(self, fn: Any) -> Any:
        """Aplica timeout configurável para evitar bloqueios em CPU (RF-12 / E2)."""
        with ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(fn)
            try:
                return fut.result(timeout=self.timeout_seconds)
            except FuturesTimeoutError as exc:
                raise ErroDetetorIA(
                    f"A análise de IA excedeu o tempo limite de {self.timeout_seconds} s."
                ) from exc

    def analisar_imagem(self, caminho: Path) -> ResultadoDetecao:
        """Analisa localmente uma imagem JPEG/PNG com o modelo Hugging Face."""
        self._carregar_modelo()
        inicio = time.perf_counter()

        def _run() -> tuple[float, dict[str, float], list[tuple[int, int, int, int]]]:
            with Image.open(caminho) as img:
                prob, etq = self._inferir_pil(img)
                rostos = detetar_rostos_pil(img)
                return prob, etq, rostos

        try:
            prob_ia, etiquetas, rostos = self._executar_com_timeout(_run)
        except ErroDetetorIA:
            raise
        except Exception as exc:
            raise ErroDetetorIA(f"Falha na análise de imagem local: {exc}") from exc

        duracao_ms = max(1, int((time.perf_counter() - inicio) * 1000))
        zonas_desfoque = [
            {"x": x, "y": y, "largura": w, "altura": h} for (x, y, w, h) in rostos
        ]
        return ResultadoDetecao(
            probabilidade_ia=prob_ia,
            conteudo_sensivel=len(rostos) > 0,
            modelo_nome=self.model_name,
            modelo_versao=self._model_version,
            duracao_ms=duracao_ms,
            detalhes={
                "etiquetas": etiquetas,
                "rostos_detetados": len(rostos),
                "zonas_desfoque": zonas_desfoque,
                "dispositivo": "cpu",
            },
        )

    def _extrair_frames_ffmpeg(self, caminho: Path, destino: Path) -> list[Path]:
        """Extrai frames do vídeo MP4 usando FFmpeg (binário de sistema ou imageio-ffmpeg)."""
        ffmpeg_bin = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
        padrao_saida = destino / "frame_%03d.jpg"
        cmd = [
            ffmpeg_bin,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(caminho),
            "-vf",
            "fps=1",
            "-vframes",
            str(self.max_video_frames),
            str(padrao_saida),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20, check=False)
        if proc.returncode != 0:
            return []
        return sorted(destino.glob("frame_*.jpg"))

    def _extrair_frames_opencv(self, caminho: Path) -> list[Image.Image]:
        """Fallback de extração de frames via OpenCV caso FFmpeg não extraia frames."""
        cap = cv2.VideoCapture(str(caminho))
        if not cap.isOpened():
            return []
        try:
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
            passo = max(1, total // self.max_video_frames)
            frames: list[Image.Image] = []
            idx = 0
            while len(frames) < self.max_video_frames:
                cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
                ok, frame = cap.read()
                if not ok:
                    break
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frames.append(Image.fromarray(rgb))
                idx += passo
            return frames
        finally:
            cap.release()

    def analisar_video(self, caminho: Path) -> ResultadoDetecao:
        """Extrai frames de um vídeo MP4 com FFmpeg/OpenCV e agrega a probabilidade de IA."""
        self._carregar_modelo()
        inicio = time.perf_counter()

        def _run() -> tuple[float, float, list[float], str, int]:
            with tempfile.TemporaryDirectory(prefix="gic_frames_") as tmp_dir:
                ficheiros = self._extrair_frames_ffmpeg(caminho, Path(tmp_dir))
                metodo = "ffmpeg"
                imagens: list[Image.Image] = []
                if ficheiros:
                    for fp in ficheiros:
                        with Image.open(fp) as im:
                            imagens.append(im.convert("RGB").copy())
                else:
                    metodo = "opencv"
                    imagens = self._extrair_frames_opencv(caminho)

                if not imagens:
                    raise ErroDetetorIA("Não foi possível extrair nenhum frame do ficheiro de vídeo.")

                probs: list[float] = []
                total_rostos = 0
                for im in imagens:
                    p, _ = self._inferir_pil(im)
                    probs.append(p)
                    total_rostos += len(detetar_rostos_pil(im))

                prob_max = round(max(probs), 4)
                prob_media = round(sum(probs) / len(probs), 4)
                return prob_max, prob_media, probs, metodo, total_rostos

        try:
            prob_max, prob_media, probs, metodo, total_rostos = self._executar_com_timeout(_run)
        except ErroDetetorIA:
            raise
        except Exception as exc:
            raise ErroDetetorIA(f"Falha na análise de vídeo local: {exc}") from exc

        duracao_ms = max(1, int((time.perf_counter() - inicio) * 1000))
        return ResultadoDetecao(
            probabilidade_ia=prob_max,
            conteudo_sensivel=total_rostos > 0,
            modelo_nome=self.model_name,
            modelo_versao=self._model_version,
            duracao_ms=duracao_ms,
            detalhes={
                "metodo_extracao": metodo,
                "frames_analisados": len(probs),
                "rostos_detetados": total_rostos,
                "probabilidade_maxima": prob_max,
                "probabilidade_media": prob_media,
                "probabilidades_frames": probs,
                "dispositivo": "cpu",
            },
        )
