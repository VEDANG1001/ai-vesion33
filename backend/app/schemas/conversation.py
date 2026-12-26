"""Schemas for conversation and message management."""

from datetime import datetime
from typing import Any, List

from pydantic import BaseModel, ConfigDict, Field


class MessageResponse(BaseModel):
    """Serialized conversation message."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    conversation_id: str
    role: str
    content: str
    detected_emotion: str | None = None
    effective_emotion: str | None = None
    emotion_confidence: float | None = None
    emotion_intensity: float | None = None
    emotion_is_uncertain: bool = False
    acoustic_features: dict[str, Any] | None = None
    was_interrupted: bool = False
    latency_ms: float | None = None
    created_at: datetime


class ConversationCreate(BaseModel):
    """Request body to start a new conversation."""

    title: str = Field(default="New Conversation", min_length=1, max_length=200)


class ConversationSummary(BaseModel):
    """Lightweight conversation listing item."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    last_emotion: str | None = None
    message_count: int = 0
    created_at: datetime
    updated_at: datetime


class ConversationDetail(BaseModel):
    """Full conversation with ordered messages."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    last_emotion: str | None = None
    summary: str | None = None
    created_at: datetime
    updated_at: datetime
    messages: List[MessageResponse] = Field(default_factory=list)


class DeleteResponse(BaseModel):
    """Confirmation payload after deleting a resource."""

    deleted: bool = True
    id: str

