"""Tracks active WebSocket sessions, turn IDs, and interruption cancellation state."""

import asyncio
import logging
from dataclasses import dataclass, field

from fastapi import WebSocket

logger = logging.getLogger(__name__)


@dataclass
class VoiceSession:
    """State for one connected WS /ws/voice/{conversation_id} client."""

    conversation_id: str
    websocket: WebSocket
    turn_id: int = 0
    active_task: asyncio.Task | None = None
    cancel_event: asyncio.Event | None = None
    tts_provider: str | None = None
    tts_voice: str | None = None
    send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    async def send_json(self, message: dict) -> None:
        async with self.send_lock:
            try:
                await self.websocket.send_json(message)
            except Exception as exc:
                logger.debug("Skipping WS send after disconnect: %s", exc)

    def next_turn(self) -> tuple[int, asyncio.Event]:
        self.turn_id += 1
        event = asyncio.Event()
        self.cancel_event = event
        return self.turn_id, event

    async def interrupt(self) -> bool:
        """Cancel any active LLM/TTS turn immediately."""
        had_active = False
        if self.cancel_event is not None and not self.cancel_event.is_set():
            self.cancel_event.set()
            had_active = True

        if self.active_task is not None and not self.active_task.done():
            had_active = True
            self.active_task.cancel()
            try:
                await self.active_task
            except (asyncio.CancelledError, Exception):
                pass
            self.active_task = None
        return had_active
