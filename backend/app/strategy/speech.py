"""Offline speech-to-text backed by Vosk.

The browser Web Speech API delegates recognition to Google/Microsoft cloud
services; when that service is unreachable (common on mainland China
networks) Chromium reports a `network` error and voice commands cannot be
recognised. This module provides a local fallback that runs entirely on the
backend with a Vosk Chinese model, so voice input keeps working offline.
"""

from __future__ import annotations

import asyncio
import io
import json
import os
import re
import shutil
import subprocess
import wave
from pathlib import Path

from app.core.config import settings
from app.core.errors import DomainError, ValidationError

MODEL_DIR_NAME = "vosk-model-small-cn-0.22"
SAMPLE_RATE = 16000
MAX_AUDIO_SECONDS = 60


class SpeechUnavailableError(DomainError):
    status_code = 503

    def __init__(self, message: str = "离线语音识别模型尚未安装，无法使用本地识别") -> None:
        super().__init__(message, code="speech_unavailable")


_model = None
_model_lock = asyncio.Lock()


def model_dir() -> Path:
    configured = getattr(settings, "speech_model_dir", None)
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[2] / "models" / MODEL_DIR_NAME


def model_present() -> bool:
    path = model_dir()
    return path.is_dir() and (path / "am" / "final.mdl").is_file()


def is_available() -> bool:
    return model_present()


def model_name() -> str:
    return model_dir().name


def _ascii_safe_model_path() -> Path:
    """Vosk's Kaldi backend cannot open model files under a non-ASCII path on
    Windows (it reports "does not contain model files"). When the project sits
    under a Chinese directory, expose the model through an ASCII junction.
    """
    source = model_dir()
    if os.name != "nt" or all(ord(ch) < 128 for ch in str(source)):
        return source
    import tempfile

    base = Path(tempfile.gettempdir()) / "smart-home-speech-models"
    base.mkdir(parents=True, exist_ok=True)
    target = base / source.name
    if (target / "am" / "final.mdl").is_file():
        return target
    if target.exists():
        try:
            os.rmdir(target)
        except OSError:
            shutil.rmtree(target, ignore_errors=True)
    try:
        import _winapi

        _winapi.CreateJunction(str(source), str(target))
    except Exception:  # noqa: BLE001 - fall back to mklink / copy
        try:
            subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(target), str(source)],
                check=True,
                capture_output=True,
            )
        except Exception:  # noqa: BLE001 - last resort: copy the model
            shutil.rmtree(target, ignore_errors=True)
            shutil.copytree(source, target)
    return target


def normalize_text(text: str) -> str:
    """Vosk echoes Chinese words separated by spaces; join them for the parser."""
    text = (text or "").strip()
    return re.sub(
        r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff0-9])|(?<=[0-9])\s+(?=[\u4e00-\u9fff])",
        "",
        text,
    )


async def _get_model():
    global _model
    if _model is not None:
        return _model
    async with _model_lock:
        if _model is None:
            if not model_present():
                raise SpeechUnavailableError(
                    f"离线语音识别模型未找到（{model_dir()}），请先运行 tools/download_speech_model.ps1 下载"
                )
            import vosk

            vosk.SetLogLevel(-1)
            try:
                load_path = await asyncio.to_thread(_ascii_safe_model_path)
                _model = await asyncio.to_thread(vosk.Model, str(load_path))
            except Exception as exc:  # noqa: BLE001 - surface a friendly error
                raise SpeechUnavailableError(f"离线语音识别模型加载失败：{exc}") from exc
    return _model


def _transcribe_sync(model, wav_bytes: bytes) -> str:
    import vosk

    try:
        reader = wave.open(io.BytesIO(wav_bytes), "rb")
    except (wave.Error, EOFError) as exc:
        raise ValidationError("音频格式无法解析，需要 16kHz 单声道 16 位 WAV") from exc
    with reader:
        if reader.getnchannels() != 1 or reader.getsampwidth() != 2:
            raise ValidationError("音频需为单声道 16 位 PCM WAV")
        if reader.getframerate() != SAMPLE_RATE:
            raise ValidationError(f"音频采样率需为 {SAMPLE_RATE}Hz")
        duration_s = reader.getnframes() / float(SAMPLE_RATE)
        if duration_s <= 0.1:
            raise ValidationError("录音时间太短，请重新录音")
        if duration_s > MAX_AUDIO_SECONDS:
            raise ValidationError(f"录音不能超过 {MAX_AUDIO_SECONDS} 秒")

        recognizer = vosk.KaldiRecognizer(model, SAMPLE_RATE)
        chunks: list[str] = []
        while True:
            data = reader.readframes(4000)
            if not data:
                break
            if recognizer.AcceptWaveform(data):
                parsed = json.loads(recognizer.Result())
                if parsed.get("text"):
                    chunks.append(parsed["text"])
        final = json.loads(recognizer.FinalResult())
        if final.get("text"):
            chunks.append(final["text"])
    return normalize_text(" ".join(chunks))


async def transcribe(wav_bytes: bytes) -> dict:
    if not wav_bytes:
        raise ValidationError("缺少音频数据")
    model = await _get_model()
    text = await asyncio.to_thread(_transcribe_sync, model, wav_bytes)
    return {"text": text, "engine": "vosk"}
