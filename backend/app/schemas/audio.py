"""Schemas for audio transcription and speech synthesis endpoints."""

from pydantic import BaseModel, Field

from app.schemas.emotion import EmotionLabel


class TranscriptionResponse(BaseModel):
    """Speech-to-text output."""

    text: str
    language: str | None = None
    duration_seconds: float | None = None
    provider: str
    model: str


class SynthesizeRequest(BaseModel):
    """Request body for POST /api/v1/audio/synthesize."""

    text: str = Field(..., min_length=1, max_length=4000)
    emotion: EmotionLabel = "neutral"
    emotion_intensity: float = Field(default=0.5, ge=0.0, le=1.0)
    voice: str | None = None
    provider: str | None = None
    speed_override: float | None = Field(default=None, ge=0.5, le=1.5)


class VoiceProfile(BaseModel):
    """Emotion-adaptive TTS delivery profile."""

    emotion: EmotionLabel
    speed: float = Field(default=1.0, ge=0.5, le=1.5)
    stability: float = Field(default=0.5, ge=0.0, le=1.0)
    similarity_boost: float = Field(default=0.75, ge=0.0, le=1.0)
    style: float = Field(default=0.15, ge=0.0, le=1.0)
    instructions: str = ""
