"""Health check and AI provider status endpoints."""

from fastapi import APIRouter

from app import __version__
from app.core.config import get_settings

router = APIRouter(tags=["Health & Status"])


@router.get("/health")
async def health_check() -> dict:
    """Return service health and active AI provider readiness (no secrets exposed)."""
    settings = get_settings()
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": __version__,
        "providers": {
            "llm": {
                "provider": settings.llm_provider,
                "model": settings.llm_model,
                "configured": (
                    bool(settings.effective_gemini_key)
                    if settings.llm_provider == "gemini"
                    else settings.has_openai_key
                ),
            },
            "stt": {
                "provider": settings.stt_provider,
                "model": (
                    settings.gemini_stt_model
                    if settings.stt_provider == "gemini"
                    else (
                        settings.stt_model
                        if settings.stt_provider == "openai_whisper"
                        else settings.faster_whisper_model
                    )
                ),
                "configured": (
                    bool(settings.effective_gemini_key)
                    if settings.stt_provider == "gemini"
                    else (
                        settings.has_openai_key
                        if settings.stt_provider == "openai_whisper"
                        else True
                    )
                ),
            },
            "ser": {
                "enabled": settings.ser_enabled,
                "model": settings.ser_model_name,
                "confidence_threshold": settings.ser_confidence_threshold,
                "hf_api_configured": bool(settings.hf_token or settings.huggingface_inference_api_url),
            },
            "tts": {
                "provider": settings.tts_provider,
                "default_voice": (
                    settings.edge_tts_voice
                    if settings.tts_provider == "edge"
                    else settings.tts_default_voice
                ),
                "edge_configured": True,
                "openai_configured": settings.has_openai_key,
                "elevenlabs_configured": settings.has_elevenlabs_key,
                "cartesia_configured": settings.has_cartesia_key,
            },
            "vad": {
                "provider": settings.vad_provider,
                "silence_ms": settings.vad_silence_ms,
                "min_speech_ms": settings.vad_min_speech_ms,
            },
        },
    }
