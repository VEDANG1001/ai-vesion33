"""Emotion taxonomy, voice delivery profiles, and SER label projection."""

from app.schemas.audio import VoiceProfile
from app.schemas.emotion import EmotionLabel

EMOTION_CATEGORIES: tuple[EmotionLabel, ...] = (
    "happy",
    "sad",
    "angry",
    "frustrated",
    "excited",
    "calm",
    "anxious",
    "confused",
    "neutral",
)

# Maps common pretrained Hugging Face SER labels (Wav2Vec2 SUPERB, XLSR, SpeechBrain, RAVDESS)
# into probability weights across the 9 MoodAI emotion categories.
RAW_LABEL_PROJECTION: dict[str, dict[EmotionLabel, float]] = {
    "hap": {"happy": 0.72, "excited": 0.22, "calm": 0.06},
    "happy": {"happy": 0.72, "excited": 0.22, "calm": 0.06},
    "joy": {"happy": 0.65, "excited": 0.30, "calm": 0.05},
    "exc": {"excited": 0.75, "happy": 0.25},
    "excited": {"excited": 0.75, "happy": 0.25},
    "sad": {"sad": 0.80, "calm": 0.10, "anxious": 0.10},
    "sadness": {"sad": 0.80, "calm": 0.10, "anxious": 0.10},
    "ang": {"angry": 0.68, "frustrated": 0.32},
    "angry": {"angry": 0.68, "frustrated": 0.32},
    "anger": {"angry": 0.68, "frustrated": 0.32},
    "fru": {"frustrated": 0.75, "angry": 0.20, "anxious": 0.05},
    "frustrated": {"frustrated": 0.75, "angry": 0.20, "anxious": 0.05},
    "dis": {"frustrated": 0.60, "angry": 0.30, "neutral": 0.10},
    "disgust": {"frustrated": 0.60, "angry": 0.30, "neutral": 0.10},
    "fea": {"anxious": 0.78, "confused": 0.14, "sad": 0.08},
    "fear": {"anxious": 0.78, "confused": 0.14, "sad": 0.08},
    "fearful": {"anxious": 0.78, "confused": 0.14, "sad": 0.08},
    "anx": {"anxious": 0.82, "confused": 0.18},
    "anxious": {"anxious": 0.82, "confused": 0.18},
    "sur": {"excited": 0.45, "confused": 0.40, "happy": 0.15},
    "surprise": {"excited": 0.45, "confused": 0.40, "happy": 0.15},
    "surprised": {"excited": 0.45, "confused": 0.40, "happy": 0.15},
    "cal": {"calm": 0.82, "neutral": 0.18},
    "calm": {"calm": 0.82, "neutral": 0.18},
    "neu": {"neutral": 0.78, "calm": 0.22},
    "neutral": {"neutral": 0.78, "calm": 0.22},
    "con": {"confused": 0.85, "anxious": 0.15},
    "confused": {"confused": 0.85, "anxious": 0.15},
}

# Subtle, non-exaggerated emotion-adaptive TTS voice settings
VOICE_PROFILES: dict[EmotionLabel, VoiceProfile] = {
    "happy": VoiceProfile(
        emotion="happy",
        speed=1.04,
        stability=0.45,
        similarity_boost=0.78,
        style=0.32,
        instructions="Speak in a warm, upbeat, cheerful, and natural conversational tone without exaggerating.",
    ),
    "excited": VoiceProfile(
        emotion="excited",
        speed=1.08,
        stability=0.40,
        similarity_boost=0.78,
        style=0.40,
        instructions="Speak with lively, genuine enthusiasm and brisk natural pacing, staying grounded and clear.",
    ),
    "sad": VoiceProfile(
        emotion="sad",
        speed=0.92,
        stability=0.68,
        similarity_boost=0.75,
        style=0.18,
        instructions="Speak softly, gently, and empathetically with a calm, comforting pace.",
    ),
    "angry": VoiceProfile(
        emotion="angry",
        speed=0.95,
        stability=0.80,
        similarity_boost=0.75,
        style=0.08,
        instructions="Speak calmly, steadily, and respectfully with measured pacing to de-escalate.",
    ),
    "frustrated": VoiceProfile(
        emotion="frustrated",
        speed=0.96,
        stability=0.74,
        similarity_boost=0.76,
        style=0.10,
        instructions="Speak patiently, clearly, and calmly, focusing helpfully on solving the issue.",
    ),
    "calm": VoiceProfile(
        emotion="calm",
        speed=0.95,
        stability=0.75,
        similarity_boost=0.76,
        style=0.10,
        instructions="Speak in a relaxed, smooth, steady, and grounded tone.",
    ),
    "anxious": VoiceProfile(
        emotion="anxious",
        speed=0.93,
        stability=0.76,
        similarity_boost=0.76,
        style=0.12,
        instructions="Speak gently, clearly, and reassuringly at an unhurried, steady pace.",
    ),
    "confused": VoiceProfile(
        emotion="confused",
        speed=0.90,
        stability=0.72,
        similarity_boost=0.78,
        style=0.12,
        instructions="Speak clearly, patiently, and slightly slower, articulating each step simply.",
    ),
    "neutral": VoiceProfile(
        emotion="neutral",
        speed=1.00,
        stability=0.58,
        similarity_boost=0.75,
        style=0.15,
        instructions="Speak naturally, clearly, and conversationally, like a helpful AI assistant.",
    ),
}


def get_voice_profile(emotion: EmotionLabel, intensity: float = 0.5) -> VoiceProfile:
    """Return an emotion-adapted voice profile subtly scaled by vocal intensity."""
    base = VOICE_PROFILES.get(emotion, VOICE_PROFILES["neutral"])
    scale = 0.6 + 0.4 * max(0.0, min(1.0, intensity))
    speed_delta = (base.speed - 1.0) * scale
    return base.model_copy(
        update={
            "speed": round(max(0.80, min(1.20, 1.0 + speed_delta)), 2),
            "style": round(max(0.05, min(0.55, base.style * scale)), 2),
        }
    )
