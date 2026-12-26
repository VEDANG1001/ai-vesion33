"""Schemas for consent-based persistent personal memory."""

from datetime import datetime
from typing import List

from pydantic import BaseModel, ConfigDict, Field


class MemoryConsentUpdate(BaseModel):
    """Toggle opt-in persistent personal memory."""

    enabled: bool


class MemoryCreate(BaseModel):
    """Create a user-approved personal memory entry."""

    category: str = Field(default="general", max_length=48)
    content: str = Field(..., min_length=1, max_length=500)


class MemoryItem(BaseModel):
    """Serialized personal memory entry."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    category: str
    content: str
    created_at: datetime


class MemoryStateResponse(BaseModel):
    """Full consent status and stored memories."""

    enabled: bool
    consent_updated_at: datetime | None = None
    memories: List[MemoryItem] = Field(default_factory=list)

