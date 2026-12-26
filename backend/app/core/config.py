"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import List, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment settings for MoodAI."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "MoodAI"
    app_env: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    # CORS
    cors_origins: str = "http://localhost:4200,http://localhost:80,http://localhost"

    # Database
    database_url: str = "postgresql+asyncpg://moodai:moodai_password@localhost:5432/moodai"

    # LLM
    llm_provider: Literal["openai", "gemini"] = "openai"
    openai_api_key: str = ""
    openai_base_url: str = ""
    gemini_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    llm_max_tokens: int = Field(default=350, ge=32, le=4096)
    conversation_context_limit: int = Field(default=20, ge=2, le=100)

    # Speech-to-Text
    stt_provider: Literal["openai_whisper", "gemini", "faster_whisper"] = "openai_whisper"
    stt_model: str = "whisper-1"
    gemini_stt_model: str = "gemini-3.5-flash-lite"
    stt_language: str = ""
    faster_whisper_model: str = "base"
    faster_whisper_device: str = "cpu"
    faster_whisper_compute_type: str = "int8"

    # Speech Emotion Recognition
    ser_enabled: bool = True
    ser_model_name: str = "superb/wav2vec2-base-superb-er"
    ser_device: str = "cpu"
    ser_confidence_threshold: float = Field(default=0.45, ge=0.0, le=1.0)
    ser_min_audio_seconds: float = Field(default=0.35, ge=0.1, le=5.0)
    hf_token: str = ""
    huggingface_inference_api_url: str = ""

    # Voice Activity Detection
    vad_provider: Literal["webrtc", "silero", "energy"] = "webrtc"
    vad_aggressiveness: int = Field(default=2, ge=0, le=3)
    vad_energy_threshold: float = Field(default=0.015, ge=0.001, le=0.5)
    vad_silence_ms: int = Field(default=700, ge=200, le=5000)
    vad_min_speech_ms: int = Field(default=250, ge=50, le=3000)

    # Text-to-Speech
    tts_provider: Literal["edge", "openai", "elevenlabs", "cartesia"] = "edge"
    tts_default_voice: str = "en-US-AriaNeural"
    edge_tts_voice: str = "en-US-AriaNeural"
    openai_tts_model: str = "gpt-4o-mini-tts"

    elevenlabs_api_key: str = ""
    elevenlabs_voice_id: str = "21m00Tcm4TlvDq8ikWAM"
    elevenlabs_model_id: str = "eleven_turbo_v2_5"

    cartesia_api_key: str = ""
    cartesia_voice_id: str = "a0e99841-438c-4a64-b679-ae501e7d6091"
    cartesia_model_id: str = "sonic-english"

    # Audio & WebSocket limits
    audio_sample_rate: int = 16000
    max_upload_mb: int = 25
    ws_max_utterance_seconds: int = 60

    @field_validator("openai_base_url", "stt_language", "hf_token", "huggingface_inference_api_url", mode="before")
    @classmethod
    def strip_optional_str(cls, value: str | None) -> str:
        return (value or "").strip()

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def has_openai_key(self) -> bool:
        return bool(self.openai_api_key and not self.openai_api_key.startswith("your_"))

    @property
    def has_gemini_key(self) -> bool:
        return bool(self.gemini_api_key and not self.gemini_api_key.startswith("your_"))

    @property
    def effective_gemini_key(self) -> str:
        """Return GEMINI_API_KEY (or fall back to OPENAI_API_KEY if it holds a Gemini AQ. key)."""
        if self.has_gemini_key:
            return self.gemini_api_key
        if self.has_openai_key and self.openai_api_key.startswith(("AQ.", "AIza")):
            return self.openai_api_key
        return ""

    @property
    def has_elevenlabs_key(self) -> bool:
        return bool(self.elevenlabs_api_key and not self.elevenlabs_api_key.startswith("your_"))

    @property
    def has_cartesia_key(self) -> bool:
        return bool(self.cartesia_api_key and not self.cartesia_api_key.startswith("your_"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()
