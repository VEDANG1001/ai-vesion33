"""Consent-based persistent personal memory endpoints."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_memory_service
from app.database.session import get_db
from app.schemas.conversation import DeleteResponse
from app.schemas.memory import (
    MemoryConsentUpdate,
    MemoryCreate,
    MemoryItem,
    MemoryStateResponse,
)
from app.services.memory_service import MemoryService

router = APIRouter(prefix="/memory", tags=["Personal Memory (Consent-Based)"])


@router.get("", response_model=MemoryStateResponse)
async def get_memory_state(
    db: AsyncSession = Depends(get_db),
    service: MemoryService = Depends(get_memory_service),
) -> MemoryStateResponse:
    """Return consent status and all stored personal memory entries."""
    prefs = await service.get_preferences(db)
    memories = await service.list_memories(db)
    return MemoryStateResponse(
        enabled=prefs.personal_memory_enabled,
        consent_updated_at=prefs.consent_updated_at,
        memories=[MemoryItem.model_validate(m) for m in memories],
    )


@router.put("/consent", response_model=MemoryStateResponse)
async def update_memory_consent(
    payload: MemoryConsentUpdate,
    db: AsyncSession = Depends(get_db),
    service: MemoryService = Depends(get_memory_service),
) -> MemoryStateResponse:
    """Enable or disable persistent personal memory with explicit user consent."""
    prefs = await service.set_consent(db, payload.enabled)
    memories = await service.list_memories(db)
    return MemoryStateResponse(
        enabled=prefs.personal_memory_enabled,
        consent_updated_at=prefs.consent_updated_at,
        memories=[MemoryItem.model_validate(m) for m in memories],
    )


@router.post("", response_model=MemoryItem, status_code=status.HTTP_201_CREATED)
async def add_memory(
    payload: MemoryCreate,
    db: AsyncSession = Depends(get_db),
    service: MemoryService = Depends(get_memory_service),
) -> MemoryItem:
    """Add an explicit user-approved memory fact."""
    item = await service.add_memory(db, category=payload.category, content=payload.content)
    return MemoryItem.model_validate(item)


@router.delete("/{memory_id}", response_model=DeleteResponse)
async def delete_memory(
    memory_id: str,
    db: AsyncSession = Depends(get_db),
    service: MemoryService = Depends(get_memory_service),
) -> DeleteResponse:
    """Delete a single personal memory entry."""
    await service.delete_memory(db, memory_id)
    return DeleteResponse(deleted=True, id=memory_id)


@router.delete("", status_code=status.HTTP_200_OK)
async def clear_memories(
    db: AsyncSession = Depends(get_db),
    service: MemoryService = Depends(get_memory_service),
) -> dict:
    """Clear all stored personal memories."""
    await service.clear_all_memories(db)
    return {"cleared": True}
