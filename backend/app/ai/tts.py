"""Emotion-adaptive Text-to-Speech supporting OpenAI TTS, ElevenLabs, and Cartesia."""

import logging

import httpx
from openai import AsyncOpenAI

from app.core.config import Settings
from app.core.exceptions import ConfigurationError, ProviderError
from app.emotion.taxonomy import get_voice_profile
from app.schemas.emotion import EmotionLabel

logger = logging.getLogger(__name__)


class TTSService:
    """Synthesizes natural, emotion-adapted speech audio from text."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._openai_client: AsyncOpenAI | None = None

    def _get_openai_client(self) -> AsyncOpenAI:
        if not self.settings.has_openai_key:
            raise ConfigurationError(
                "OPENAI_API_KEY is required for OpenAI Text-to-Speech. "
                "Set OPENAI_API_KEY in backend/.env or switch TTS_PROVIDER.",
                code="tts_missing_api_key",
            )
        if self._openai_client is None:
            kwargs: dict = {"api_key": self.settings.openai_api_key}
            if self.settings.openai_base_url:
                kwargs["base_url"] = self.settings.openai_base_url
            self._openai_client = AsyncOpenAI(**kwargs)
        return self._openai_client

    async def synthesize(
        self,
        text: str,
        emotion: EmotionLabel = "neutral",
        intensity: float = 0.5,
        voice: str | None = None,
        provider: str | None = None,
        speed_override: float | None = None,
    ) -> tuple[bytes, str]:
        """
        Synthesize speech audio for text with emotion-adaptive delivery.

        Returns (audio_bytes, mime_type).
        """
        clean_text = (text or "").strip()
        if not clean_text:
            return b"", "audio/mpeg"

        selected_provider = (provider or self.settings.tts_provider).lower()
        profile = get_voice_profile(emotion, intensity)
        speed = speed_override if speed_override is not None else profile.speed

        if selected_provider == "edge":
            audio = await self._synthesize_edge(clean_text, profile, voice, speed)
            return audio, "audio/mpeg"

        if selected_provider == "elevenlabs":
            audio = await self._synthesize_elevenlabs(clean_text, profile, voice)
            return audio, "audio/mpeg"

        if selected_provider == "cartesia":
            audio = await self._synthesize_cartesia(clean_text, profile, voice)
            return audio, "audio/wav"

        audio = await self._synthesize_openai(clean_text, profile, voice, speed)
        return audio, "audio/mpeg"

    async def _synthesize_edge(self, text: str, profile, voice: str | None, speed: float) -> bytes:
        """Free neural Text-to-Speech via Microsoft Edge TTS with emotion-adaptive rate & pitch."""
        try:
            import edge_tts  # type: ignore
        except ImportError as exc:
            raise ConfigurationError(
                "edge-tts is not installed. Run `pip install edge-tts` in backend/.venv.",
                code="tts_missing_dependency",
            ) from exc

        # Use configured Edge neural voice (ignore OpenAI short preset names like 'alloy')
        chosen_voice = voice if (voice and "Neural" in voice) else self.settings.edge_tts_voice
        if not chosen_voice:
            chosen_voice = "en-US-AriaNeural"

        rate_pct = int(round((speed - 1.0) * 100))
        rate_str = f"{rate_pct:+d}%"

        pitch_map = {
            "happy": "+4Hz",
            "excited": "+8Hz",
            "sad": "-6Hz",
            "angry": "-3Hz",
            "frustrated": "-2Hz",
            "calm": "-3Hz",
            "anxious": "-2Hz",
            "confused": "+2Hz",
            "neutral": "+0Hz",
        }
        pitch_str = pitch_map.get(profile.emotion, "+0Hz")

        volume_map = {
            "sad": "-10%",
            "calm": "-5%",
            "excited": "+6%",
            "happy": "+4%",
        }
        volume_str = volume_map.get(profile.emotion, "+0%")

        try:
            communicate = edge_tts.Communicate(
                text=text,
                voice=chosen_voice,
                rate=rate_str,
                pitch=pitch_str,
                volume=volume_str,
            )
            chunks: list[bytes] = []
            async for chunk in communicate.stream():
                if chunk.get("type") == "audio":
                    chunks.append(chunk["data"])
            return b"".join(chunks)
        except Exception as exc:
            logger.exception("Edge TTS synthesis failed.")
            raise ProviderError(
                f"Edge TTS error: {exc}",
                code="tts_provider_error",
            ) from exc

    async def _synthesize_openai(
        self, text: str, profile, voice: str | None, speed: float
    ) -> bytes:
        client = self._get_openai_client()
        chosen_voice = voice or self.settings.tts_default_voice or "alloy"

        params: dict = {
            "model": self.settings.openai_tts_model,
            "voice": chosen_voice,
            "input": text,
            "response_format": "mp3",
            "speed": max(0.25, min(4.0, speed)),
        }
        # gpt-4o-mini-tts supports natural delivery instructions
        if "gpt-4o" in self.settings.openai_tts_model and profile.instructions:
            params["instructions"] = profile.instructions

        try:
            response = await client.audio.speech.create(**params)
            return response.read()
        except Exception as exc:
            logger.exception("OpenAI TTS synthesis failed.")
            raise ProviderError(
                f"OpenAI TTS error: {exc}",
                code="tts_provider_error",
            ) from exc

    async def _synthesize_elevenlabs(self, text: str, profile, voice: str | None) -> bytes:
        if not self.settings.has_elevenlabs_key:
            raise ConfigurationError(
                "ELEVENLABS_API_KEY is required when TTS_PROVIDER=elevenlabs.",
                code="tts_missing_api_key",
            )
        voice_id = voice or self.settings.elevenlabs_voice_id
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
        headers = {
            "xi-api-key": self.settings.elevenlabs_api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        }
        payload = {
            "text": text,
            "model_id": self.settings.elevenlabs_model_id,
            "voice_settings": {
                "stability": profile.stability,
                "similarity_boost": profile.similarity_boost,
                "style": profile.style,
                "use_speaker_boost": True,
                "speed": max(0.7, min(1.2, profile.speed)),
            },
        }
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                return resp.content
        except Exception as exc:
            logger.exception("ElevenLabs TTS synthesis failed.")
            raise ProviderError(
                f"ElevenLabs TTS error: {exc}",
                code="tts_provider_error",
            ) from exc

    async def _synthesize_cartesia(self, text: str, profile, voice: str | None) -> bytes:
        if not self.settings.has_cartesia_key:
            raise ConfigurationError(
                "CARTESIA_API_KEY is required when TTS_PROVIDER=cartesia.",
                code="tts_missing_api_key",
            )
        voice_id = voice or self.settings.cartesia_voice_id
        url = "https://api.cartesia.ai/tts/bytes"
        headers = {
            "X-API-Key": self.settings.cartesia_api_key,
            "Cartesia-Version": "2024-06-10",
            "Content-Type": "application/json",
        }
        payload = {
            "model_id": self.settings.cartesia_model_id,
            "transcript": text,
            "voice": {
                "mode": "id",
                "id": voice_id,
                "__experimental_controls": {
                    "speed": self._map_cartesia_speed(profile.speed),
                    "emotion": self._map_cartesia_emotion(profile.emotion),
                },
            },
            "output_format": {
                "container": "wav",
                "encoding": "pcm_s16le",
                "sample_rate": 24000,
            },
        }
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                return resp.content
        except Exception as exc:
            logger.exception("Cartesia TTS synthesis failed.")
            raise ProviderError(
                f"Cartesia TTS error: {exc}",
                code="tts_provider_error",
            ) from exc

    @staticmethod
    def _map_cartesia_speed(speed: float) -> str:
        if speed < 0.92:
            return "slow"
        if speed > 1.05:
            return "fast"
        return "normal"

    @staticmethod
    def _map_cartesia_emotion(emotion: str) -> list[str]:
        mapping = {
            "happy": ["positivity:high"],
            "excited": ["positivity:high", "surprise:low"],
            "sad": ["sadness:low"],
            "angry": ["positivity:low"],
            "frustrated": ["curiosity:low"],
            "calm": ["positivity:low"],
            "anxious": ["positivity:low"],
            "confused": ["curiosity:low"],
            "neutral": [],
        }
        return mapping.get(emotion, [])
