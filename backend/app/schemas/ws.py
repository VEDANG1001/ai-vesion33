"""Structured WebSocket protocol definitions for WS /ws/voice/{conversation_id}."""

from typing import Any, Literal

from pydantic import BaseModel, Field

UIState = Literal[
    "idle",
    "listening",
    "processing",
    "detecting_emotion",
    "thinking",
    "speaking",
    "interrupted",
    "error",
]


class WSEvent(BaseModel):
    """Base envelope sent from backend to frontend over WebSocket."""

    type: str
    turn_id: int | None = None
    payload: dict[str, Any] = Field(default_factory=dict)

