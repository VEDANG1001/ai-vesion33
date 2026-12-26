"""Audio transcription (STT) and emotion-adaptive synthesis (TTS) endpoints."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status

from app.ai.tts import TTSService
from app.api.deps import get_stt_service, get_tts_service
from app.audio.stt import SpeechToTextService
from app.core.config import get_settings
from app.schemas.audio import SynthesizeRequest, TranscriptionResponse

router = APIRouter(prefix="/audio", tags=["Audio (STT & TTS)"])


@router.post("/transcribe", response_model=TranscriptionResponse)
async def transcribe_audio(
    file: UploadFile = File(..., description="Speech audio file to transcribe."),
    language: str | None = Form(default=None, description="Optional ISO-639-1 language hint."),
    stt: SpeechToTextService = Depends(get_stt_service),
) -> TranscriptionResponse:
    """Convert uploaded speech audio to text via Whisper."""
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
    return await stt.transcribe(
        audio_bytes=audio_bytes,
        filename=file.filename or "utterance.wav",
        language=language,
    )


@router.post("/synthesize")
async def synthesize_speech(
    payload: SynthesizeRequest,
    tts: TTSService = Depends(get_tts_service),
) -> Response:
    """Synthesize natural emotion-adapted speech audio from text."""
    audio_bytes, mime_type = await tts.synthesize(
        text=payload.text,
        emotion=payload.emotion,
        intensity=payload.emotion_intensity,
        voice=payload.voice,
        provider=payload.provider,
        speed_override=payload.speed_override,
    )
    return Response(
        content=audio_bytes,
        media_type=mime_type,
        headers={
            "Cache-Control": "no-store",
            "X-MoodAI-Emotion": payload.emotion,
        },
    )
