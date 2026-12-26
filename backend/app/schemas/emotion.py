"""Schemas for speech emotion recognition and acoustic features."""

from typing import Dict, Literal

from pydantic import BaseModel, Field

EmotionLabel = Literal[
    "happy",
    "sad",
    "angry",
    "frustrated",
    "excited",
    "calm",
    "anxious",
    "confused",
    "neutral",
]


class AcousticFeatures(BaseModel):
    """Extracted vocal prosody and energy features."""

    duration_seconds: float = Field(..., ge=0.0)
    rms_energy: float = Field(..., ge=0.0)
    peak_intensity: float = Field(..., ge=0.0)
    pitch_mean_hz: float = Field(default=0.0, ge=0.0)
    pitch_std_hz: float = Field(default=0.0, ge=0.0)
    pitch_slope: float = Field(default=0.0, description="Pitch rise/fall trend across utterance.")
    speech_rate_proxy: float = Field(default=0.0, ge=0.0, description="Syllable-envelope rate estimate.")
    zero_crossing_rate: float = Field(default=0.0, ge=0.0)
    spectral_centroid_hz: float = Field(default=0.0, ge=0.0)


class EmotionResult(BaseModel):
    """Structured output returned by the emotion recognition pipeline."""

    emotion: EmotionLabel = Field(..., description="Top detected vocal emotion category.")
    effective_emotion: EmotionLabel = Field(
        ..., description="Emotion passed to the LLM/TTS after confidence gating."
    )
    confidence: float = Field(..., ge=0.0, le=1.0, description="Model confidence score (0-1).")
    intensity: float = Field(..., ge=0.0, le=1.0, description="Estimated vocal emotional intensity (0-1).")
    is_uncertain: bool = Field(
        default=False,
        description="True when confidence falls below threshold; treated as neutral/uncertain.",
    )
    model_name: str = Field(..., description="Pretrained model or acoustic analyzer used.")
    source: Literal["huggingface_local", "huggingface_api", "acoustic_only"] = "huggingface_local"
    probabilities: Dict[EmotionLabel, float] = Field(default_factory=dict)
    acoustic_features: AcousticFeatures | None = None
    note: str | None = None

