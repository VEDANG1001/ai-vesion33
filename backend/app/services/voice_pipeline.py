"""Low-latency real-time voice orchestrator: parallel STT + SER -> LLM stream -> TTS stream."""

import asyncio
import base64
import logging
import re
import time
from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm import LLMService
from app.ai.tts import TTSService
from app.audio.stt import SpeechToTextService
from app.core.exceptions import MoodAIError
from app.emotion.detector import EmotionDetectorService
from app.emotion.taxonomy import get_voice_profile
from app.schemas.emotion import EmotionLabel, EmotionResult
from app.services.conversation_service import ConversationService
from app.services.memory_service import MemoryService

logger = logging.getLogger(__name__)

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")

SendEventFn = Callable[[dict], Awaitable[None]]


class VoicePipelineService:
    """Executes one complete emotion-aware voice turn with streaming and cancellation."""

    def __init__(
        self,
        stt: SpeechToTextService,
        emotion_detector: EmotionDetectorService,
        llm: LLMService,
        tts: TTSService,
        conversations: ConversationService,
        memories: MemoryService,
    ):
        self.stt = stt
        self.emotion_detector = emotion_detector
        self.llm = llm
        self.tts = tts
        self.conversations = conversations
        self.memories = memories

    async def process_audio_turn(
        self,
        db: AsyncSession,
        conversation_id: str,
        audio_bytes: bytes,
        turn_id: int,
        send_event: SendEventFn,
        cancel_event: asyncio.Event,
        tts_provider: str | None = None,
        tts_voice: str | None = None,
        filename: str = "utterance.wav",
    ) -> None:
        """
        Full pipeline for a spoken utterance:
          1. Run Speech-to-Text and Speech Emotion Recognition in PARALLEL.
          2. Persist user message & emotion metadata.
          3. Stream LLM response tokens while synthesizing TTS sentence-by-sentence.
          4. Respect instant barge-in cancellation at every await boundary.
        """
        started = time.perf_counter()

        await send_event({"type": "state", "turn_id": turn_id, "payload": {"state": "processing"}})
        await send_event({"type": "state", "turn_id": turn_id, "payload": {"state": "detecting_emotion"}})

        try:
            # Parallel STT + SER for lowest possible latency
            stt_task = asyncio.create_task(self.stt.transcribe(audio_bytes, filename=filename))
            ser_task = asyncio.create_task(self.emotion_detector.detect(audio_bytes))

            transcription, emotion_result = await asyncio.gather(stt_task, ser_task)
        except MoodAIError as exc:
            await send_event(
                {
                    "type": "error",
                    "turn_id": turn_id,
                    "payload": {"code": exc.code, "message": exc.message},
                }
            )
            await send_event({"type": "state", "turn_id": turn_id, "payload": {"state": "error"}})
            return
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("Parallel STT/SER stage failed.")
            await send_event(
                {
                    "type": "error",
                    "turn_id": turn_id,
                    "payload": {"code": "pipeline_error", "message": str(exc)},
                }
            )
            await send_event({"type": "state", "turn_id": turn_id, "payload": {"state": "error"}})
            return

        if cancel_event.is_set():
            return

        # Emit detected emotion update immediately
        await send_event(
            {
                "type": "emotion",
                "turn_id": turn_id,
                "payload": emotion_result.model_dump(),
            }
        )

        transcript_text = transcription.text.strip()
        if not transcript_text:
            await send_event(
                {
                    "type": "transcription",
                    "turn_id": turn_id,
                    "payload": {"text": "", "is_final": True, "empty": True},
                }
            )
            await send_event({"type": "state", "turn_id": turn_id, "payload": {"state": "idle"}})
            return

        await send_event(
            {
                "type": "transcription",
                "turn_id": turn_id,
                "payload": {
                    "text": transcript_text,
                    "is_final": True,
                    "language": transcription.language,
                    "provider": transcription.provider,
                },
            }
        )

        await self._run_llm_and_tts(
            db=db,
            conversation_id=conversation_id,
            user_text=transcript_text,
            emotion_result=emotion_result,
            turn_id=turn_id,
            started=started,
            send_event=send_event,
            cancel_event=cancel_event,
            tts_provider=tts_provider,
            tts_voice=tts_voice,
        )

    async def process_text_turn(
        self,
        db: AsyncSession,
        conversation_id: str,
        user_text: str,
        turn_id: int,
        send_event: SendEventFn,
        cancel_event: asyncio.Event,
        tts_provider: str | None = None,
        tts_voice: str | None = None,
    ) -> None:
        """Handle a typed text message over the same real-time LLM + TTS streaming pipeline."""
        started = time.perf_counter()
        neutral_emotion = EmotionResult(
            emotion="neutral",
            effective_emotion="neutral",
            confidence=0.0,
            intensity=0.0,
            is_uncertain=True,
            model_name="text-input",
            source="acoustic_only",
            note="Text input has no vocal signal; using neutral tone.",
        )
        await send_event(
            {
                "type": "transcription",
                "turn_id": turn_id,
                "payload": {"text": user_text, "is_final": True, "source": "text"},
            }
        )
        await self._run_llm_and_tts(
            db=db,
            conversation_id=conversation_id,
            user_text=user_text,
            emotion_result=neutral_emotion,
            turn_id=turn_id,
            started=started,
            send_event=send_event,
            cancel_event=cancel_event,
            tts_provider=tts_provider,
            tts_voice=tts_voice,
        )

    async def _run_llm_and_tts(
        self,
        db: AsyncSession,
        conversation_id: str,
        user_text: str,
        emotion_result: EmotionResult,
        turn_id: int,
        started: float,
        send_event: SendEventFn,
        cancel_event: asyncio.Event,
        tts_provider: str | None,
        tts_voice: str | None,
    ) -> None:
        # Load recent conversation history + optional consented personal memories
        history = await self.conversations.get_recent_history(
            db, conversation_id, limit=self.llm.settings.conversation_context_limit
        )
        memory_texts = await self.memories.get_active_memory_texts(db)

        user_msg = await self.conversations.add_message(
            db=db,
            conversation_id=conversation_id,
            role="user",
            content=user_text,
            detected_emotion=emotion_result.emotion,
            effective_emotion=emotion_result.effective_emotion,
            emotion_confidence=emotion_result.confidence,
            emotion_intensity=emotion_result.intensity,
            emotion_is_uncertain=emotion_result.is_uncertain,
            acoustic_features=(
                emotion_result.acoustic_features.model_dump()
                if emotion_result.acoustic_features
                else None
            ),
        )

        await send_event({"type": "state", "turn_id": turn_id, "payload": {"state": "thinking"}})

        effective_emotion: EmotionLabel = emotion_result.effective_emotion
        voice_profile = get_voice_profile(effective_emotion, emotion_result.intensity)

        full_response_parts: list[str] = []
        pending_sentence = ""
        audio_chunk_index = 0
        was_interrupted = False
        first_audio_sent = False

        tts_queue: asyncio.Queue[str | None] = asyncio.Queue()

        async def _tts_worker() -> None:
            nonlocal audio_chunk_index, first_audio_sent
            while True:
                sentence = await tts_queue.get()
                if sentence is None:
                    tts_queue.task_done()
                    break
                if cancel_event.is_set():
                    tts_queue.task_done()
                    break
                try:
                    audio_bytes, mime_type = await self.tts.synthesize(
                        text=sentence,
                        emotion=effective_emotion,
                        intensity=emotion_result.intensity,
                        voice=tts_voice,
                        provider=tts_provider,
                    )
                    if cancel_event.is_set() or not audio_bytes:
                        tts_queue.task_done()
                        break

                    if not first_audio_sent:
                        first_audio_sent = True
                        await send_event(
                            {"type": "state", "turn_id": turn_id, "payload": {"state": "speaking"}}
                        )

                    await send_event(
                        {
                            "type": "audio_chunk",
                            "turn_id": turn_id,
                            "payload": {
                                "index": audio_chunk_index,
                                "mime_type": mime_type,
                                "data": base64.b64encode(audio_bytes).decode("ascii"),
                                "text": sentence,
                                "voice_profile": voice_profile.model_dump(),
                            },
                        }
                    )
                    audio_chunk_index += 1
                except MoodAIError as exc:
                    await send_event(
                        {
                            "type": "error",
                            "turn_id": turn_id,
                            "payload": {"code": exc.code, "message": exc.message},
                        }
                    )
                except asyncio.CancelledError:
                    tts_queue.task_done()
                    raise
                except Exception as exc:
                    logger.warning("Sentence TTS failed: %s", exc)
                finally:
                    tts_queue.task_done()

        tts_task = asyncio.create_task(_tts_worker())

        try:
            async for delta in self.llm.stream(
                user_message=user_text,
                history=history,
                detected_emotion=emotion_result.emotion,
                effective_emotion=effective_emotion,
                confidence=emotion_result.confidence,
                intensity=emotion_result.intensity,
                is_uncertain=emotion_result.is_uncertain,
                personal_memories=memory_texts,
            ):
                if cancel_event.is_set():
                    was_interrupted = True
                    break

                full_response_parts.append(delta)
                pending_sentence += delta

                await send_event(
                    {
                        "type": "response_delta",
                        "turn_id": turn_id,
                        "payload": {"delta": delta},
                    }
                )

                # Flush completed sentences early so audio starts playing immediately
                parts = SENTENCE_SPLIT_RE.split(pending_sentence)
                if len(parts) > 1:
                    for completed in parts[:-1]:
                        cleaned = completed.strip()
                        if cleaned:
                            await tts_queue.put(cleaned)
                    pending_sentence = parts[-1]

            # Flush remaining trailing sentence fragment
            if not cancel_event.is_set() and pending_sentence.strip():
                await tts_queue.put(pending_sentence.strip())

            await tts_queue.put(None)
            if not cancel_event.is_set():
                await tts_task
            else:
                was_interrupted = True
                tts_task.cancel()
        except asyncio.CancelledError:
            was_interrupted = True
            tts_task.cancel()
        except MoodAIError as exc:
            tts_task.cancel()
            await send_event(
                {
                    "type": "error",
                    "turn_id": turn_id,
                    "payload": {"code": exc.code, "message": exc.message},
                }
            )
            await send_event({"type": "state", "turn_id": turn_id, "payload": {"state": "error"}})
            return
        except Exception as exc:
            tts_task.cancel()
            logger.exception("LLM+TTS streaming loop failed.")
            await send_event(
                {
                    "type": "error",
                    "turn_id": turn_id,
                    "payload": {"code": "llm_stream_error", "message": str(exc)},
                }
            )
            await send_event({"type": "state", "turn_id": turn_id, "payload": {"state": "error"}})
            return

        full_text = "".join(full_response_parts).strip()
        latency_ms = round((time.perf_counter() - started) * 1000.0, 1)

        if full_text:
            assistant_msg = await self.conversations.add_message(
                db=db,
                conversation_id=conversation_id,
                role="assistant",
                content=full_text,
                effective_emotion=effective_emotion,
                was_interrupted=was_interrupted,
                latency_ms=latency_ms,
            )
            assistant_message_id = assistant_msg.id
        else:
            assistant_message_id = None

        await send_event(
            {
                "type": "response_done",
                "turn_id": turn_id,
                "payload": {
                    "user_message_id": user_msg.id,
                    "assistant_message_id": assistant_message_id,
                    "text": full_text,
                    "effective_emotion": effective_emotion,
                    "was_interrupted": was_interrupted,
                    "latency_ms": latency_ms,
                },
            }
        )

        final_state = "interrupted" if was_interrupted else "idle"
        await send_event({"type": "state", "turn_id": turn_id, "payload": {"state": final_state}})
