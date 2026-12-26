"""Speech-to-Text service supporting OpenAI Whisper API and local faster-whisper."""

import asyncio
import base64
import io
import logging

import httpx
from openai import AsyncOpenAI

from app.core.config import Settings
from app.core.exceptions import ConfigurationError, ProviderError
from app.schemas.audio import TranscriptionResponse

logger = logging.getLogger(__name__)


class SpeechToTextService:
    """Converts speech audio bytes into transcribed text."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._openai_client: AsyncOpenAI | None = None
        self._faster_whisper_model = None

    def _get_openai_client(self) -> AsyncOpenAI:
        if not self.settings.has_openai_key:
            raise ConfigurationError(
                "OPENAI_API_KEY is required for OpenAI Whisper STT. "
                "Set OPENAI_API_KEY in backend/.env or switch STT_PROVIDER=faster_whisper.",
                code="stt_missing_api_key",
            )
        if self._openai_client is None:
            kwargs: dict = {"api_key": self.settings.openai_api_key}
            if self.settings.openai_base_url:
                kwargs["base_url"] = self.settings.openai_base_url
            self._openai_client = AsyncOpenAI(**kwargs)
        return self._openai_client

    def _get_faster_whisper_model(self):
        if self._faster_whisper_model is None:
            try:
                from faster_whisper import WhisperModel  # type: ignore
            except ImportError as exc:
                raise ConfigurationError(
                    "faster-whisper is not installed. Run `pip install -r requirements-ml.txt` "
                    "or set STT_PROVIDER=openai_whisper.",
                    code="stt_missing_dependency",
                ) from exc

            logger.info(
                "Loading faster-whisper model '%s' on %s (%s)...",
                self.settings.faster_whisper_model,
                self.settings.faster_whisper_device,
                self.settings.faster_whisper_compute_type,
            )
            self._faster_whisper_model = WhisperModel(
                self.settings.faster_whisper_model,
                device=self.settings.faster_whisper_device,
                compute_type=self.settings.faster_whisper_compute_type,
            )
        return self._faster_whisper_model

    async def transcribe(
        self,
        audio_bytes: bytes,
        filename: str = "utterance.wav",
        language: str | None = None,
    ) -> TranscriptionResponse:
        """Transcribe audio bytes using the configured real STT provider."""
        if not audio_bytes:
            return TranscriptionResponse(
                text="",
                language=language or None,
                duration_seconds=0.0,
                provider=self.settings.stt_provider,
                model=self.settings.stt_model,
            )

        lang = (language or self.settings.stt_language or "").strip() or None

        if self.settings.stt_provider == "gemini":
            return await self._transcribe_gemini(audio_bytes, filename, lang)

        if self.settings.stt_provider == "faster_whisper":
            return await self._transcribe_faster_whisper(audio_bytes, lang)

        return await self._transcribe_openai_whisper(audio_bytes, filename, lang)

    async def _transcribe_gemini(
        self, audio_bytes: bytes, filename: str, language: str | None
    ) -> TranscriptionResponse:
        gemini_key = self.settings.effective_gemini_key
        if not gemini_key:
            raise ConfigurationError(
                "GEMINI_API_KEY is required when STT_PROVIDER=gemini. "
                "Add your free Google Gemini key in backend/.env.",
                code="stt_missing_api_key",
            )

        lower = filename.lower()
        if lower.endswith(".mp3"):
            mime_type = "audio/mp3"
        elif lower.endswith(".webm"):
            mime_type = "audio/webm"
        elif lower.endswith(".ogg"):
            mime_type = "audio/ogg"
        elif lower.endswith(".m4a"):
            mime_type = "audio/mp4"
        else:
            mime_type = "audio/wav"

        prompt = (
            "Transcribe the spoken words accurately. Return ONLY the plain transcript text "
            "with no quotes, labels, timestamps, or commentary. If there is no speech, return empty text."
        )
        if language:
            prompt += f" Expected language: {language}."

        model = self.settings.gemini_stt_model or "gemini-3.5-flash-lite"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {
                            "inline_data": {
                                "mime_type": mime_type,
                                "data": base64.b64encode(audio_bytes).decode("ascii"),
                            }
                        },
                    ]
                }
            ],
            "generationConfig": {"temperature": 0.0},
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    url,
                    headers={"x-goog-api-key": gemini_key},
                    json=payload,
                )
                if resp.status_code >= 400:
                    raise ProviderError(
                        f"Gemini STT error (HTTP {resp.status_code}): {resp.text[:300]}",
                        code="stt_provider_error",
                    )
                data = resp.json()

            candidates = data.get("candidates") or []
            parts = (candidates[0].get("content") or {}).get("parts") or [] if candidates else []
            text = " ".join((p.get("text") or "").strip() for p in parts if p.get("text")).strip()
            return TranscriptionResponse(
                text=text,
                language=language,
                duration_seconds=None,
                provider="gemini",
                model=model,
            )
        except ProviderError:
            raise
        except Exception as exc:
            logger.exception("Gemini STT transcription failed.")
            raise ProviderError(
                f"Gemini STT provider error: {exc}",
                code="stt_provider_error",
            ) from exc

    async def _transcribe_openai_whisper(
        self, audio_bytes: bytes, filename: str, language: str | None
    ) -> TranscriptionResponse:
        client = self._get_openai_client()
        file_obj = io.BytesIO(audio_bytes)
        file_obj.name = filename

        params: dict = {
            "model": self.settings.stt_model,
            "file": file_obj,
            "response_format": "verbose_json",
        }
        if language:
            params["language"] = language

        try:
            result = await client.audio.transcriptions.create(**params)
            text = (getattr(result, "text", "") or "").strip()
            detected_lang = getattr(result, "language", language)
            duration = getattr(result, "duration", None)
            return TranscriptionResponse(
                text=text,
                language=detected_lang,
                duration_seconds=float(duration) if duration is not None else None,
                provider="openai_whisper",
                model=self.settings.stt_model,
            )
        except Exception as exc:
            logger.exception("OpenAI Whisper transcription failed.")
            raise ProviderError(
                f"Speech-to-Text provider error: {exc}",
                code="stt_provider_error",
            ) from exc

    async def _transcribe_faster_whisper(
        self, audio_bytes: bytes, language: str | None
    ) -> TranscriptionResponse:
        def _run() -> TranscriptionResponse:
            model = self._get_faster_whisper_model()
            segments, info = model.transcribe(
                io.BytesIO(audio_bytes),
                language=language,
                beam_size=1,
                vad_filter=True,
            )
            text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
            return TranscriptionResponse(
                text=text,
                language=getattr(info, "language", language),
                duration_seconds=float(getattr(info, "duration", 0.0)),
                provider="faster_whisper",
                model=self.settings.faster_whisper_model,
            )

        try:
            return await asyncio.to_thread(_run)
        except ConfigurationError:
            raise
        except Exception as exc:
            logger.exception("faster-whisper transcription failed.")
            raise ProviderError(
                f"Local Whisper STT error: {exc}",
                code="stt_provider_error",
            ) from exc
