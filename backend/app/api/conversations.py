"""Conversation CRUD endpoints."""

from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_conversation_service
from app.database.session import get_db
from app.schemas.conversation import (
    ConversationCreate,
    ConversationDetail,
    ConversationSummary,
    DeleteResponse,
    MessageResponse,
)
from app.services.conversation_service import ConversationService

router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.post("", response_model=ConversationDetail, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    payload: ConversationCreate | None = None,
    db: AsyncSession = Depends(get_db),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationDetail:
    """Create a new conversation session."""
    title = payload.title if payload else "New Conversation"
    conv = await service.create(db, title=title)
    return ConversationDetail(
        id=conv.id,
        title=conv.title,
        last_emotion=conv.last_emotion,
        summary=conv.summary,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[],
    )


@router.get("", response_model=List[ConversationSummary])
async def list_conversations(
    db: AsyncSession = Depends(get_db),
    service: ConversationService = Depends(get_conversation_service),
) -> List[ConversationSummary]:
    """List all conversations ordered by most recently updated."""
    rows = await service.list_all(db)
    return [
        ConversationSummary(
            id=conv.id,
            title=conv.title,
            last_emotion=conv.last_emotion,
            message_count=count,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
        )
        for conv, count in rows
    ]


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationDetail:
    """Fetch a conversation and its full message history."""
    conv = await service.get(db, conversation_id)
    return ConversationDetail(
        id=conv.id,
        title=conv.title,
        last_emotion=conv.last_emotion,
        summary=conv.summary,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[MessageResponse.model_validate(m) for m in conv.messages],
    )


@router.delete("/{conversation_id}", response_model=DeleteResponse)
async def delete_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
    service: ConversationService = Depends(get_conversation_service),
) -> DeleteResponse:
    """Delete a conversation and all associated messages."""
    await service.delete(db, conversation_id)
    return DeleteResponse(deleted=True, id=conversation_id)
