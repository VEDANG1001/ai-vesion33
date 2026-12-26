"""Consent-based persistent personal memory service."""

from datetime import datetime, timezone
from typing import List

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.memory import PersonalMemory, UserPreference


class MemoryService:
    """Manages opt-in personal memory consent and user-approved memory facts."""

    SCOPE = "default"

    async def get_preferences(self, db: AsyncSession) -> UserPreference:
        stmt = select(UserPreference).where(UserPreference.id == self.SCOPE)
        result = await db.execute(stmt)
        prefs = result.scalar_one_or_none()
        if prefs is None:
            prefs = UserPreference(id=self.SCOPE, personal_memory_enabled=False)
            db.add(prefs)
            await db.commit()
            await db.refresh(prefs)
        return prefs

    async def set_consent(self, db: AsyncSession, enabled: bool) -> UserPreference:
        prefs = await self.get_preferences(db)
        prefs.personal_memory_enabled = enabled
        prefs.consent_updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(prefs)
        return prefs

    async def list_memories(self, db: AsyncSession) -> List[PersonalMemory]:
        stmt = (
            select(PersonalMemory)
            .where(PersonalMemory.user_scope == self.SCOPE)
            .order_by(PersonalMemory.created_at.desc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def get_active_memory_texts(self, db: AsyncSession) -> List[str]:
        """Return memory facts only when the user has explicitly opted in."""
        prefs = await self.get_preferences(db)
        if not prefs.personal_memory_enabled:
            return []
        memories = await self.list_memories(db)
        return [f"[{m.category}] {m.content}" for m in memories]

    async def add_memory(self, db: AsyncSession, category: str, content: str) -> PersonalMemory:
        item = PersonalMemory(
            user_scope=self.SCOPE,
            category=category.strip() or "general",
            content=content.strip(),
        )
        db.add(item)
        await db.commit()
        await db.refresh(item)
        return item

    async def delete_memory(self, db: AsyncSession, memory_id: str) -> None:
        stmt = select(PersonalMemory).where(
            PersonalMemory.id == memory_id,
            PersonalMemory.user_scope == self.SCOPE,
        )
        result = await db.execute(stmt)
        item = result.scalar_one_or_none()
        if item is None:
            raise NotFoundError(f"Memory '{memory_id}' not found.")
        await db.delete(item)
        await db.commit()

    async def clear_all_memories(self, db: AsyncSession) -> None:
        await db.execute(delete(PersonalMemory).where(PersonalMemory.user_scope == self.SCOPE))
        await db.commit()

