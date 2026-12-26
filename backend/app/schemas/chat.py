"""Schemas for emotion-aware chat response generation."""

from pydantic import BaseModel, Field

from app.schemas.emotion import EmotionLabel


class ChatRespondRequest(BaseModel):
    """Request body for POST /api/v1/chat/respond."""

    conversation_id: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1, max_length=8000)
    emotion: EmotionLabel = "neutral"
    emotion_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    emotion_intensity: float = Field(default=0.0, ge=0.0, le=1.0)
    emotion_is_uncertain: bool = True
    stream: bool = False


class ChatRespondResponse(BaseModel):
    """Structured response from emotion-aware LLM generation."""

    conversation_id: str
    user_message_id: str
    assistant_message_id: str
    response_text: str
    effective_emotion: EmotionLabel
    model: str
    latency_ms: float

