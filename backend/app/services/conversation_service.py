"""Conversation and message persistence service."""

from datetime import datetime, timezone
from typing import Any, List

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.conversation import Conversation
from app.models.message import Message


class ConversationService:
    """Handles conversation CRUD, history retrieval, and turn persistence."""

    async def create(self, db: AsyncSession, title: str = "New Conversation") -> Conversation:
        conv = Conversation(title=title.strip() or "New Conversation")
        db.add(conv)
        await db.commit()
        await db.refresh(conv)
        return conv

    async def list_all(self, db: AsyncSession) -> list[tuple[Conversation, int]]:
        count_subq = (
            select(Message.conversation_id, func.count(Message.id).label("msg_count"))
            .group_by(Message.conversation_id)
            .subquery()
        )
        stmt = (
            select(Conversation, func.coalesce(count_subq.c.msg_count, 0))
            .outerjoin(count_subq, Conversation.id == count_subq.c.conversation_id)
            .order_by(desc(Conversation.updated_at))
        )
        result = await db.execute(stmt)
        return [(row[0], int(row[1])) for row in result.all()]

    async def get(self, db: AsyncSession, conversation_id: str) -> Conversation:
        stmt = select(Conversation).where(Conversation.id == conversation_id)
        result = await db.execute(stmt)
        conv = result.scalar_one_or_none()
        if conv is None:
            raise NotFoundError(f"Conversation '{conversation_id}' not found.")
        return conv

    async def ensure_exists(self, db: AsyncSession, conversation_id: str) -> Conversation:
        stmt = select(Conversation).where(Conversation.id == conversation_id)
        result = await db.execute(stmt)
        conv = result.scalar_one_or_none()
        if conv is None:
            conv = Conversation(id=conversation_id, title="Voice Session")
            db.add(conv)
            await db.commit()
            await db.refresh(conv)
        return conv

    async def delete(self, db: AsyncSession, conversation_id: str) -> None:
        conv = await self.get(db, conversation_id)
        await db.delete(conv)
        await db.commit()

    async def get_recent_history(
        self, db: AsyncSession, conversation_id: str, limit: int = 20
    ) -> List[dict[str, str]]:
        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(desc(Message.created_at))
            .limit(limit)
        )
        result = await db.execute(stmt)
        rows = list(reversed(result.scalars().all()))
        return [{"role": m.role, "content": m.content} for m in rows]

    async def add_message(
        self,
        db: AsyncSession,
        conversation_id: str,
        role: str,
        content: str,
        detected_emotion: str | None = None,
        effective_emotion: str | None = None,
        emotion_confidence: float | None = None,
        emotion_intensity: float | None = None,
        emotion_is_uncertain: bool = False,
        acoustic_features: dict[str, Any] | None = None,
        was_interrupted: bool = False,
        latency_ms: float | None = None,
    ) -> Message:
        conv = await self.get(db, conversation_id)
        msg = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            detected_emotion=detected_emotion,
            effective_emotion=effective_emotion,
            emotion_confidence=emotion_confidence,
            emotion_intensity=emotion_intensity,
            emotion_is_uncertain=emotion_is_uncertain,
            acoustic_features=acoustic_features,
            was_interrupted=was_interrupted,
            latency_ms=latency_ms,
        )
        db.add(msg)

        if role == "user" and conv.title in ("New Conversation", "Voice Session"):
            snippet = " ".join(content.strip().split())
            if snippet:
                conv.title = snippet[:60] + ("..." if len(snippet) > 60 else "")

        if role == "user" and effective_emotion:
            conv.last_emotion = effective_emotion
        conv.updated_at = datetime.now(timezone.utc)

        await db.commit()
        await db.refresh(msg)
        return msg
