"""Emotion-aware chat response generation endpoint (JSON and SSE streaming)."""

import json
import time

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm import LLMService
from app.api.deps import get_conversation_service, get_llm_service, get_memory_service
from app.core.config import get_settings
from app.database.session import get_db
from app.schemas.chat import ChatRespondRequest, ChatRespondResponse
from app.services.conversation_service import ConversationService
from app.services.memory_service import MemoryService

router = APIRouter(prefix="/chat", tags=["Chat & LLM"])


@router.post("/respond", response_model=ChatRespondResponse)
async def chat_respond(
    payload: ChatRespondRequest,
    db: AsyncSession = Depends(get_db),
    llm: LLMService = Depends(get_llm_service),
    conv_service: ConversationService = Depends(get_conversation_service),
    memory_service: MemoryService = Depends(get_memory_service),
):
    """
    Generate an emotion-adapted response using conversation context.

    Supports both standard JSON and Server-Sent Events streaming (`stream: true`).
    """
    settings = get_settings()
    await conv_service.ensure_exists(db, payload.conversation_id)
    history = await conv_service.get_recent_history(
        db, payload.conversation_id, limit=settings.conversation_context_limit
    )
    memories = await memory_service.get_active_memory_texts(db)

    effective_emotion = "neutral" if payload.emotion_is_uncertain else payload.emotion

    user_msg = await conv_service.add_message(
        db=db,
        conversation_id=payload.conversation_id,
        role="user",
        content=payload.message,
        detected_emotion=payload.emotion,
        effective_emotion=effective_emotion,
        emotion_confidence=payload.emotion_confidence,
        emotion_intensity=payload.emotion_intensity,
        emotion_is_uncertain=payload.emotion_is_uncertain,
    )

    if payload.stream:
        started = time.perf_counter()

        async def event_stream():
            parts: list[str] = []
            async for delta in llm.stream(
                user_message=payload.message,
                history=history,
                detected_emotion=payload.emotion,
                effective_emotion=effective_emotion,
                confidence=payload.emotion_confidence,
                intensity=payload.emotion_intensity,
                is_uncertain=payload.emotion_is_uncertain,
                personal_memories=memories,
            ):
                parts.append(delta)
                yield f"data: {json.dumps({'type': 'delta', 'delta': delta})}\n\n"

            full_text = "".join(parts).strip()
            latency_ms = round((time.perf_counter() - started) * 1000.0, 1)
            assistant_msg = await conv_service.add_message(
                db=db,
                conversation_id=payload.conversation_id,
                role="assistant",
                content=full_text,
                effective_emotion=effective_emotion,
                latency_ms=latency_ms,
            )
            yield (
                "data: "
                + json.dumps(
                    {
                        "type": "done",
                        "user_message_id": user_msg.id,
                        "assistant_message_id": assistant_msg.id,
                        "text": full_text,
                        "effective_emotion": effective_emotion,
                        "latency_ms": latency_ms,
                    }
                )
                + "\n\n"
            )

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    started = time.perf_counter()
    response_text = await llm.generate(
        user_message=payload.message,
        history=history,
        detected_emotion=payload.emotion,
        effective_emotion=effective_emotion,
        confidence=payload.emotion_confidence,
        intensity=payload.emotion_intensity,
        is_uncertain=payload.emotion_is_uncertain,
        personal_memories=memories,
    )
    latency_ms = round((time.perf_counter() - started) * 1000.0, 1)

    assistant_msg = await conv_service.add_message(
        db=db,
        conversation_id=payload.conversation_id,
        role="assistant",
        content=response_text,
        effective_emotion=effective_emotion,
        latency_ms=latency_ms,
    )

    return ChatRespondResponse(
        conversation_id=payload.conversation_id,
        user_message_id=user_msg.id,
        assistant_message_id=assistant_msg.id,
        response_text=response_text,
        effective_emotion=effective_emotion,
        model=settings.llm_model,
        latency_ms=latency_ms,
    )
