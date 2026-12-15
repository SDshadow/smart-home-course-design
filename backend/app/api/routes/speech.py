from fastapi import APIRouter, Depends, Request

from app.api.deps import require_permission
from app.core.errors import ValidationError
from app.data.models import User
from app.strategy import speech

router = APIRouter(prefix="/speech", tags=["speech"])

MAX_AUDIO_BYTES = 10 * 1024 * 1024


@router.get("/status")
async def speech_status(user: User = Depends(require_permission("view"))) -> dict:
    available = speech.is_available()
    return {
        "available": available,
        "engine": "vosk" if available else None,
        "model": speech.model_name() if available else None,
    }


@router.post("/transcribe")
async def transcribe(
    request: Request,
    user: User = Depends(require_permission("view")),
) -> dict:
    audio = await request.body()
    if not audio:
        raise ValidationError("缺少音频数据")
    if len(audio) > MAX_AUDIO_BYTES:
        raise ValidationError("音频文件过大")
    return await speech.transcribe(audio)
