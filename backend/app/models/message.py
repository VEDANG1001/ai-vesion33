"""Message ORM model with vocal emotion metadata."""

import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

if TYPE_CHECKING:
    from app.models.conversation import Conversation


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Message(Base):
    """Stores a single user or assistant turn with optional emotion signals."""

    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    conversation_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)  # user | assistant | system
    content: Mapped[str] = mapped_column(Text, nullable=False)

    # Emotion recognition metadata (for user turns or adapted assistant turns)
    detected_emotion: Mapped[str | None] = mapped_column(String(32), nullable=True)
    effective_emotion: Mapped[str | None] = mapped_column(String(32), nullable=True)
    emotion_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    emotion_intensity: Mapped[float | None] = mapped_column(Float, nullable=True)
    emotion_is_uncertain: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    acoustic_features: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    # Turn metadata
    was_interrupted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )

    conversation: Mapped["Conversation"] = relationship("Conversation", back_populates="messages")
