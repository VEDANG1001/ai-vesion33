"""Shared dependency injection container for MoodAI services."""

from functools import lru_cache

from app.ai.llm import LLMService
from app.ai.tts import TTSService
from app.audio.stt import SpeechToTextService
from app.audio.vad import VoiceActivityDetector
from app.core.config import get_settings
from app.emotion.detector import EmotionDetectorService
from app.services.conversation_service import ConversationService
from app.services.memory_service import MemoryService
from app.services.voice_pipeline import VoicePipelineService


@lru_cache(maxsize=1)
def get_stt_service() -> SpeechToTextService:
    return SpeechToTextService(get_settings())


@lru_cache(maxsize=1)
def get_emotion_detector() -> EmotionDetectorService:
    return EmotionDetectorService(get_settings())


@lru_cache(maxsize=1)
def get_llm_service() -> LLMService:
    return LLMService(get_settings())


@lru_cache(maxsize=1)
def get_tts_service() -> TTSService:
    return TTSService(get_settings())


@lru_cache(maxsize=1)
def get_vad_service() -> VoiceActivityDetector:
    return VoiceActivityDetector(get_settings())


@lru_cache(maxsize=1)
def get_conversation_service() -> ConversationService:
    return ConversationService()


@lru_cache(maxsize=1)
def get_memory_service() -> MemoryService:
    return MemoryService()


@lru_cache(maxsize=1)
def get_voice_pipeline() -> VoicePipelineService:
    return VoicePipelineService(
        stt=get_stt_service(),
        emotion_detector=get_emotion_detector(),
        llm=get_llm_service(),
        tts=get_tts_service(),
        conversations=get_conversation_service(),
        memories=get_memory_service(),
    )
