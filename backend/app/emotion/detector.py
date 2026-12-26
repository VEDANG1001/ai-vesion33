"""Pretrained Hugging Face Speech Emotion Recognition + acoustic prosody fusion."""

import asyncio
import logging
from typing import Dict

import httpx
import numpy as np

from app.audio.utils import decode_audio_to_float32, float32_to_wav_bytes
from app.core.config import Settings
from app.emotion.features import extract_acoustic_features
from app.emotion.taxonomy import EMOTION_CATEGORIES, RAW_LABEL_PROJECTION
from app.schemas.emotion import AcousticFeatures, EmotionLabel, EmotionResult

logger = logging.getLogger(__name__)


class EmotionDetectorService:
    """
    Hybrid Speech Emotion Recognition engine:
      1. Runs a pretrained Hugging Face Wav2Vec2 / SER audio classification model
         locally (when torch/transformers are installed) or via HF Inference API.
      2. Extracts real vocal prosody features (pitch, pitch slope, RMS energy,
         peak intensity, speaking rate proxy, spectral centroid).
      3. Projects raw labels into the 9 MoodAI emotion categories and gently fuses
         prosody cues to disambiguate pairs like happy/excited, angry/frustrated,
         neutral/calm, and detect rising-intonation confusion.
      4. Enforces honest confidence gating: low-confidence results are marked
         `is_uncertain=True` and mapped to `effective_emotion="neutral"`.
    """

    def __init__(self, settings: Settings):
        self.settings = settings
        self._pipeline = None
        self._load_attempted = False
        self._load_error: str | None = None

    def _try_load_local_model(self):
        if self._load_attempted:
            return self._pipeline
        self._load_attempted = True

        if not self.settings.ser_enabled:
            self._load_error = "SER_ENABLED is false."
            return None

        try:
            from transformers import pipeline  # type: ignore

            device = -1
            if self.settings.ser_device.startswith("cuda"):
                device = 0

            logger.info("Loading Hugging Face SER model '%s'...", self.settings.ser_model_name)
            self._pipeline = pipeline(
                task="audio-classification",
                model=self.settings.ser_model_name,
                device=device,
                token=self.settings.hf_token or None,
            )
            logger.info("Loaded SER model '%s' successfully.", self.settings.ser_model_name)
        except Exception as exc:
            self._load_error = str(exc)
            logger.warning(
                "Local Hugging Face SER model '%s' could not be loaded (%s). "
                "Install requirements-ml.txt or configure HF_TOKEN for HF Inference API.",
                self.settings.ser_model_name,
                exc,
            )
            self._pipeline = None
        return self._pipeline

    async def detect(self, audio_bytes: bytes) -> EmotionResult:
        """Analyze vocal audio bytes and return emotion, confidence, intensity, and features."""
        def _decode_and_extract() -> tuple[np.ndarray, int, AcousticFeatures]:
            decoded, sr = decode_audio_to_float32(audio_bytes, target_sr=self.settings.audio_sample_rate)
            feats = extract_acoustic_features(decoded, sr)
            return decoded, sr, feats

        samples, sample_rate, features = await asyncio.to_thread(_decode_and_extract)

        if features.duration_seconds < self.settings.ser_min_audio_seconds:
            return self._uncertain_neutral(
                features=features,
                source="acoustic_only",
                note="Audio clip too short for reliable emotion recognition; treating as neutral.",
            )

        raw_scores: list[dict] | None = None
        source: str = "acoustic_only"
        note: str | None = None

        # 1. Try local pretrained Hugging Face model
        ser_pipe = await asyncio.to_thread(self._try_load_local_model)
        if ser_pipe is not None:
            try:
                raw_scores = await asyncio.to_thread(
                    ser_pipe,
                    {"raw": samples, "sampling_rate": sample_rate},
                    top_k=None,
                )
                source = "huggingface_local"
            except Exception as exc:
                logger.warning("Local SER inference failed: %s", exc)
                note = f"Local SER inference error: {exc}"

        # 2. Try Hugging Face Inference API if token or custom endpoint is configured
        if raw_scores is None and (self.settings.hf_token or self.settings.huggingface_inference_api_url):
            api_scores = await self._call_hf_inference_api(samples, sample_rate)
            if api_scores:
                raw_scores = api_scores
                source = "huggingface_api"

        # 3. Project raw probabilities into MoodAI's 9 emotion taxonomy
        if raw_scores:
            probs = self._project_raw_scores(raw_scores)
            probs = self._fuse_acoustic_cues(probs, features, weight=0.22)
        else:
            probs = self._acoustic_prior(features)
            source = "acoustic_only"
            note = (
                "Pretrained Hugging Face SER model is not loaded; "
                "using acoustic prosody signals only (confidence capped). "
                "Install backend/requirements-ml.txt or set HF_TOKEN to enable full Wav2Vec2 SER."
            )

        # Pick top emotion and compute calibrated confidence & intensity
        top_emotion: EmotionLabel = max(probs, key=probs.get)  # type: ignore[arg-type]
        confidence = float(probs[top_emotion])

        # Cap confidence when running without pretrained SER weights
        if source == "acoustic_only":
            confidence = min(confidence, 0.42)

        intensity = self._estimate_intensity(features, confidence)
        is_uncertain = confidence < self.settings.ser_confidence_threshold
        effective_emotion: EmotionLabel = "neutral" if is_uncertain else top_emotion

        if is_uncertain and note is None:
            note = (
                f"Low confidence ({confidence:.2f} < {self.settings.ser_confidence_threshold:.2f}); "
                "treating vocal emotion as uncertain/neutral."
            )

        return EmotionResult(
            emotion=top_emotion,
            effective_emotion=effective_emotion,
            confidence=round(confidence, 3),
            intensity=round(intensity, 3),
            is_uncertain=is_uncertain,
            model_name=self.settings.ser_model_name if source != "acoustic_only" else "acoustic-prosody-analyzer",
            source=source,  # type: ignore[arg-type]
            probabilities={k: round(float(v), 4) for k, v in probs.items()},
            acoustic_features=features,
            note=note,
        )

    async def _call_hf_inference_api(self, samples: np.ndarray, sample_rate: int) -> list[dict] | None:
        url = (
            self.settings.huggingface_inference_api_url
            or f"https://api-inference.huggingface.co/models/{self.settings.ser_model_name}"
        )
        wav_bytes = float32_to_wav_bytes(samples, sample_rate)
        headers = {"Content-Type": "audio/wav"}
        if self.settings.hf_token:
            headers["Authorization"] = f"Bearer {self.settings.hf_token}"

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(url, headers=headers, content=wav_bytes)
                if resp.status_code == 200:
                    data = resp.json()
                    if isinstance(data, list) and data and "label" in data[0]:
                        return data
                logger.warning("HF Inference API returned HTTP %s: %s", resp.status_code, resp.text[:200])
        except Exception as exc:
            logger.warning("HF Inference API call failed: %s", exc)
        return None

    def _project_raw_scores(self, raw_scores: list[dict]) -> Dict[EmotionLabel, float]:
        probs: Dict[EmotionLabel, float] = {label: 0.0 for label in EMOTION_CATEGORIES}
        for item in raw_scores:
            raw_label = str(item.get("label", "")).strip().lower()
            score = float(item.get("score", 0.0))
            if score <= 0:
                continue

            mapping = RAW_LABEL_PROJECTION.get(raw_label)
            if mapping is None:
                # Try substring match for model labels like "LABEL_angry" or "emotion_hap"
                for key, val in RAW_LABEL_PROJECTION.items():
                    if key in raw_label:
                        mapping = val
                        break
            if mapping is None:
                probs["neutral"] += score
                continue

            for target_label, weight in mapping.items():
                probs[target_label] += score * weight

        total = sum(probs.values())
        if total <= 1e-6:
            probs["neutral"] = 1.0
            return probs
        return {k: v / total for k, v in probs.items()}

    def _acoustic_prior(self, f: AcousticFeatures) -> Dict[EmotionLabel, float]:
        """Compute a gentle vocal-feature probability distribution over the 9 categories."""
        scores: Dict[EmotionLabel, float] = {label: 0.08 for label in EMOTION_CATEGORIES}
        scores["neutral"] = 0.32

        high_energy = f.rms_energy > 0.075
        low_energy = f.rms_energy < 0.030
        fast_rate = f.speech_rate_proxy > 4.2
        slow_rate = 0.0 < f.speech_rate_proxy < 2.3
        high_pitch_var = f.pitch_std_hz > 42.0
        rising_pitch = f.pitch_slope > 28.0
        bright_voice = f.spectral_centroid_hz > 1800.0

        if high_energy and fast_rate and high_pitch_var:
            scores["excited"] += 0.24
            scores["happy"] += 0.14
        if high_energy and bright_voice and not rising_pitch:
            scores["angry"] += 0.18
            scores["frustrated"] += 0.16
        if low_energy and slow_rate:
            scores["sad"] += 0.20
            scores["calm"] += 0.18
        if rising_pitch and (slow_rate or f.pitch_std_hz > 30.0):
            scores["confused"] += 0.22
        if fast_rate and high_pitch_var and not high_energy:
            scores["anxious"] += 0.20
        if not high_energy and not low_energy and f.pitch_std_hz < 25.0:
            scores["calm"] += 0.16
            scores["neutral"] += 0.14

        total = sum(scores.values())
        return {k: v / total for k, v in scores.items()}

    def _fuse_acoustic_cues(
        self,
        model_probs: Dict[EmotionLabel, float],
        features: AcousticFeatures,
        weight: float = 0.22,
    ) -> Dict[EmotionLabel, float]:
        acoustic = self._acoustic_prior(features)
        fused: Dict[EmotionLabel, float] = {
            k: (1.0 - weight) * model_probs[k] + weight * acoustic[k]
            for k in EMOTION_CATEGORIES
        }
        total = sum(fused.values())
        return {k: v / total for k, v in fused.items()}

    def _estimate_intensity(self, features: AcousticFeatures, confidence: float) -> float:
        energy_norm = min(features.rms_energy / 0.16, 1.0)
        pitch_var_norm = min(features.pitch_std_hz / 75.0, 1.0)
        rate_norm = min(features.speech_rate_proxy / 6.0, 1.0)
        vocal_arousal = 0.45 * energy_norm + 0.30 * pitch_var_norm + 0.25 * rate_norm
        return float(max(0.05, min(1.0, 0.55 * vocal_arousal + 0.45 * confidence)))

    def _uncertain_neutral(
        self, features: AcousticFeatures, source: str, note: str
    ) -> EmotionResult:
        probs: Dict[EmotionLabel, float] = {label: 0.0 for label in EMOTION_CATEGORIES}
        probs["neutral"] = 1.0
        return EmotionResult(
            emotion="neutral",
            effective_emotion="neutral",
            confidence=0.0,
            intensity=round(min(features.rms_energy / 0.15, 0.5), 3),
            is_uncertain=True,
            model_name=self.settings.ser_model_name if source != "acoustic_only" else "acoustic-prosody-analyzer",
            source=source,  # type: ignore[arg-type]
            probabilities=probs,
            acoustic_features=features,
            note=note,
        )
