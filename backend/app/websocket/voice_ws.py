"""Real-time WebSocket endpoint: WS /ws/voice/{conversation_id}."""

import asyncio
import base64
import json
import logging

# pyrefly: ignore[missing-import]
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.api.deps import (
    get_conversation_service,
    get_vad_service,
    get_voice_pipeline,
)
from app.audio.utils import pcm16_to_wav_bytes
from app.audio.vad import StreamingUtteranceBuffer
from app.core.config import get_settings
from app.database.session import get_session_factory
# pyrefly: ignore[missing-import]
from app.websocket.manager import VoiceSession

logger = logging.getLogger(__name__)

router = APIRouter()


@router.websocket("/ws/voice/{conversation_id}")
async def voice_websocket(websocket: WebSocket, conversation_id: str) -> None:
    """
    Bidirectional real-time voice WebSocket.

    Client -> Server messages:
      - Binary frames: raw 16kHz mono 16-bit signed PCM audio chunks (for server-side VAD)
      - JSON messages:
          { "type": "config", "tts_provider": "...", "tts_voice": "..." }
          { "type": "audio_utterance", "data": "<base64 WAV>", "mime_type": "audio/wav" }
          { "type": "commit_audio" }              # Force-process buffered PCM audio
          { "type": "text_message", "text": "..." }
          { "type": "interrupt" }                 # Barge-in / stop AI speech immediately
          { "type": "ping" }

    Server -> Client messages:
      - { "type": "ready", "payload": { "conversation_id": "...", "vad_provider": "..." } }
      - { "type": "state", "turn_id": N, "payload": { "state": "idle|listening|..." } }
      - { "type": "vad", "payload": { "event": "speech_start|speech_continue|utterance_end" } }
      - { "type": "emotion", "turn_id": N, "payload": EmotionResult }
      - { "type": "transcription", "turn_id": N, "payload": { "text": "...", "is_final": true } }
      - { "type": "response_delta", "turn_id": N, "payload": { "delta": "..." } }
      - { "type": "audio_chunk", "turn_id": N, "payload": { "index": 0, "mime_type": "...", "data": "<base64>" } }
      - { "type": "response_done", "turn_id": N, "payload": { ... } }
      - { "type": "interrupted", "turn_id": N, "payload": { "reason": "user_barge_in" } }
      - { "type": "error", "turn_id": N, "payload": { "code": "...", "message": "..." } }
    """
    await websocket.accept()
    settings = get_settings()
    session = VoiceSession(conversation_id=conversation_id, websocket=websocket)
    vad = get_vad_service()
    utterance_buffer = StreamingUtteranceBuffer(vad=vad, settings=settings)
    pipeline = get_voice_pipeline()
    conv_service = get_conversation_service()
    session_factory = get_session_factory()

    # Ensure conversation exists in DB
    try:
        async with session_factory() as db:
            await conv_service.ensure_exists(db, conversation_id)
    except Exception as exc:
        logger.warning("Could not verify conversation %s on WS connect: %s", conversation_id, exc)

    await session.send_json(
        {
            "type": "ready",
            "payload": {
                "conversation_id": conversation_id,
                "vad_provider": vad.provider,
                "sample_rate": settings.audio_sample_rate,
            },
        }
    )

    async def launch_audio_turn(audio_bytes: bytes, filename: str = "utterance.wav") -> None:
        await session.interrupt()
        turn_id, cancel_event = session.next_turn()

        async def _runner() -> None:
            async with session_factory() as db:
                try:
                    await pipeline.process_audio_turn(
                        db=db,
                        conversation_id=conversation_id,
                        audio_bytes=audio_bytes,
                        turn_id=turn_id,
                        send_event=session.send_json,
                        cancel_event=cancel_event,
                        tts_provider=session.tts_provider,
                        tts_voice=session.tts_voice,
                        filename=filename,
                    )
                except asyncio.CancelledError:
                    logger.debug("Turn %s cancelled by interruption.", turn_id)
                except Exception as exc:
                    logger.exception("Unhandled error in voice turn %s", turn_id)
                    await session.send_json(
                        {
                            "type": "error",
                            "turn_id": turn_id,
                            "payload": {"code": "turn_error", "message": str(exc)},
                        }
                    )

        session.active_task = asyncio.create_task(_runner())

    async def launch_text_turn(text: str) -> None:
        await session.interrupt()
        turn_id, cancel_event = session.next_turn()

        async def _runner() -> None:
            async with session_factory() as db:
                try:
                    await pipeline.process_text_turn(
                        db=db,
                        conversation_id=conversation_id,
                        user_text=text,
                        turn_id=turn_id,
                        send_event=session.send_json,
                        cancel_event=cancel_event,
                        tts_provider=session.tts_provider,
                        tts_voice=session.tts_voice,
                    )
                except asyncio.CancelledError:
                    logger.debug("Text turn %s cancelled.", turn_id)
                except Exception as exc:
                    logger.exception("Unhandled error in text turn %s", turn_id)
                    await session.send_json(
                        {
                            "type": "error",
                            "turn_id": turn_id,
                            "payload": {"code": "turn_error", "message": str(exc)},
                        }
                    )

        session.active_task = asyncio.create_task(_runner())

    try:
        while True:
            message = await websocket.receive()

            if message.get("type") == "websocket.disconnect":
                break

            # Raw PCM16 binary streaming audio frame (server-side VAD)
            if message.get("bytes") is not None:
                pcm_chunk: bytes = message["bytes"]
                event, utterance_pcm = utterance_buffer.add_chunk(pcm_chunk)
                if event == "speech_start":
                    # Automatic server-side barge-in when user speaks during AI response
                    if session.active_task and not session.active_task.done():
                        await session.interrupt()
                        await session.send_json(
                            {
                                "type": "interrupted",
                                "turn_id": session.turn_id,
                                "payload": {"reason": "user_barge_in"},
                            }
                        )
                    await session.send_json({"type": "vad", "payload": {"event": "speech_start"}})
                    await session.send_json(
                        {"type": "state", "turn_id": session.turn_id, "payload": {"state": "listening"}}
                    )
                elif event == "utterance_end" and utterance_pcm:
                    await session.send_json({"type": "vad", "payload": {"event": "utterance_end"}})
                    wav_bytes = pcm16_to_wav_bytes(utterance_pcm, sample_rate=settings.audio_sample_rate)
                    await launch_audio_turn(wav_bytes, filename="utterance.wav")
                continue

            # JSON control & data messages
            raw_text = message.get("text")
            if not raw_text:
                continue

            try:
                data = json.loads(raw_text)
            except json.JSONDecodeError:
                await session.send_json(
                    {
                        "type": "error",
                        "payload": {"code": "invalid_json", "message": "Expected valid JSON message."},
                    }
                )
                continue

            msg_type = data.get("type", "")

            if msg_type == "ping":
                await session.send_json({"type": "pong"})

            elif msg_type == "config":
                session.tts_provider = data.get("tts_provider") or None
                session.tts_voice = data.get("tts_voice") or None
                await session.send_json(
                    {
                        "type": "config_ack",
                        "payload": {
                            "tts_provider": session.tts_provider,
                            "tts_voice": session.tts_voice,
                        },
                    }
                )

            elif msg_type == "interrupt":
                utterance_buffer.reset()
                had_active = await session.interrupt()
                await session.send_json(
                    {
                        "type": "interrupted",
                        "turn_id": session.turn_id,
                        "payload": {"reason": "user_stop", "cancelled_active": had_active},
                    }
                )
                await session.send_json(
                    {"type": "state", "turn_id": session.turn_id, "payload": {"state": "interrupted"}}
                )

            elif msg_type == "commit_audio":
                utterance_pcm = utterance_buffer.flush()
                if utterance_pcm:
                    wav_bytes = pcm16_to_wav_bytes(utterance_pcm, sample_rate=settings.audio_sample_rate)
                    await launch_audio_turn(wav_bytes, filename="utterance.wav")
                else:
                    await session.send_json(
                        {"type": "state", "turn_id": session.turn_id, "payload": {"state": "idle"}}
                    )

            elif msg_type == "audio_utterance":
                b64_data = data.get("data", "")
                if not b64_data:
                    await session.send_json(
                        {
                            "type": "error",
                            "payload": {"code": "empty_audio", "message": "audio_utterance data is empty."},
                        }
                    )
                    continue
                try:
                    audio_bytes = base64.b64decode(b64_data)
                except Exception:
                    await session.send_json(
                        {
                            "type": "error",
                            "payload": {"code": "invalid_base64", "message": "Invalid base64 audio data."},
                        }
                    )
                    continue

                mime = (data.get("mime_type") or "audio/wav").lower()
                ext = "webm" if "webm" in mime else ("ogg" if "ogg" in mime else "wav")
                await launch_audio_turn(audio_bytes, filename=f"utterance.{ext}")

            elif msg_type == "text_message":
                text = (data.get("text") or "").strip()
                if text:
                    await launch_text_turn(text)

            else:
                await session.send_json(
                    {
                        "type": "error",
                        "payload": {
                            "code": "unknown_message_type",
                            "message": f"Unsupported WebSocket message type: '{msg_type}'.",
                        },
                    }
                )

    except WebSocketDisconnect:
        logger.info("Voice WebSocket disconnected for conversation %s.", conversation_id)
    finally:
        await session.interrupt()
