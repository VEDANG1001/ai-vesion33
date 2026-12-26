"""Speech emotion detection endpoint."""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.api.deps import get_emotion_detector
from app.core.config import get_settings
from app.emotion.detector import EmotionDetectorService
from app.schemas.emotion import EmotionResult

router = APIRouter(prefix="/emotion", tags=["Emotion Recognition"])


@router.post("/detect", response_model=EmotionResult)
async def detect_emotion(
    file: UploadFile = File(..., description="Audio file (WAV/FLAC/OGG/WebM) containing user speech."),
    detector: EmotionDetectorService = Depends(get_emotion_detector),
) -> EmotionResult:
    """Analyze vocal emotion, confidence, intensity, and acoustic prosody features from audio."""
    settings = get_settings()
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded audio file is empty.",
        )
    if len(audio_bytes) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Audio file exceeds maximum size of {settings.max_upload_mb} MB.",
        )
    return await detector.detect(audio_bytes)
