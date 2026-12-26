"""Voice Activity Detection (Silero VAD, WebRTC VAD, and RMS energy fallback)."""

import logging
from typing import Literal

import numpy as np

from app.core.config import Settings

logger = logging.getLogger(__name__)


class VoiceActivityDetector:
    """Detects speech activity on streaming 16kHz PCM audio frames."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.sample_rate = settings.audio_sample_rate
        self.provider: Literal["webrtc", "silero", "energy"] = settings.vad_provider
        self._webrtc_vad = None
        self._silero_model = None
        self._torch = None
        self._init_backend()

    def _init_backend(self) -> None:
        if self.provider == "silero":
            try:
                import torch  # type: ignore

                model, _ = torch.hub.load(
                    repo_or_dir="snakers4/silero-vad",
                    model="silero_vad",
                    force_reload=False,
                    onnx=False,
                )
                self._torch = torch
                self._silero_model = model
                logger.info("Initialized Silero VAD.")
                return
            except Exception as exc:
                logger.warning("Silero VAD unavailable (%s); falling back to WebRTC/energy VAD.", exc)

        if self.provider in ("webrtc", "silero"):
            try:
                import webrtcvad  # type: ignore

                self._webrtc_vad = webrtcvad.Vad(self.settings.vad_aggressiveness)
                self.provider = "webrtc"
                logger.info("Initialized WebRTC VAD (aggressiveness=%s).", self.settings.vad_aggressiveness)
                return
            except Exception as exc:
                logger.warning("WebRTC VAD unavailable (%s); falling back to energy VAD.", exc)

        self.provider = "energy"
        logger.info("Initialized adaptive RMS energy VAD (threshold=%.4f).", self.settings.vad_energy_threshold)

    def is_speech(self, pcm16_bytes: bytes, sample_rate: int | None = None) -> bool:
        """Return True if the provided 16-bit mono PCM chunk contains speech."""
        sr = sample_rate or self.sample_rate
        if not pcm16_bytes or len(pcm16_bytes) < 64:
            return False

        # Silero VAD expects float32 waveform of 512 samples at 16kHz
        if self._silero_model is not None and self._torch is not None:
            try:
                samples = np.frombuffer(
                    pcm16_bytes[: len(pcm16_bytes) - (len(pcm16_bytes) % 2)],
                    dtype="<i2",
                ).astype(np.float32) / 32768.0
                if samples.size >= 512:
                    window = samples[:512]
                    prob = self._silero_model(self._torch.from_numpy(window), sr).item()
                    return prob >= 0.5
            except Exception as exc:
                logger.debug("Silero frame check failed: %s", exc)

        # WebRTC VAD expects 10/20/30ms frames at 8/16/32/48kHz
        if self._webrtc_vad is not None and sr in (8000, 16000, 32000, 48000):
            frame_bytes = int(sr * 0.03) * 2  # 30ms frame in bytes
            if len(pcm16_bytes) >= frame_bytes:
                speech_frames = 0
                total_frames = 0
                for offset in range(0, len(pcm16_bytes) - frame_bytes + 1, frame_bytes):
                    frame = pcm16_bytes[offset : offset + frame_bytes]
                    total_frames += 1
                    try:
                        if self._webrtc_vad.is_speech(frame, sr):
                            speech_frames += 1
                    except Exception:
                        pass
                if total_frames > 0:
                    return (speech_frames / total_frames) >= 0.4

        # Adaptive RMS energy fallback
        usable = len(pcm16_bytes) - (len(pcm16_bytes) % 2)
        if usable == 0:
            return False
        samples = np.frombuffer(pcm16_bytes[:usable], dtype="<i2").astype(np.float32) / 32768.0
        rms = float(np.sqrt(np.mean(samples ** 2)))
        return rms >= self.settings.vad_energy_threshold


class StreamingUtteranceBuffer:
    """Buffers streaming PCM16 audio and emits complete utterances using VAD silence detection."""

    def __init__(self, vad: VoiceActivityDetector, settings: Settings):
        self.vad = vad
        self.sample_rate = settings.audio_sample_rate
        self.bytes_per_ms = int(self.sample_rate * 2 / 1000)
        self.silence_limit_ms = settings.vad_silence_ms
        self.min_speech_ms = settings.vad_min_speech_ms
        self.max_utterance_bytes = settings.ws_max_utterance_seconds * self.sample_rate * 2

        self._buffer = bytearray()
        self._in_speech = False
        self._speech_ms = 0.0
        self._silence_ms = 0.0

    @property
    def in_speech(self) -> bool:
        return self._in_speech

    def reset(self) -> None:
        self._buffer.clear()
        self._in_speech = False
        self._speech_ms = 0.0
        self._silence_ms = 0.0

    def flush(self) -> bytes | None:
        """Force-emit any buffered speech audio."""
        if not self._buffer or self._speech_ms < self.min_speech_ms:
            self.reset()
            return None
        audio = bytes(self._buffer)
        self.reset()
        return audio

    def add_chunk(self, pcm16_chunk: bytes) -> tuple[str, bytes | None]:
        """
        Ingest a PCM16 chunk and return (event, utterance_bytes).

        Events:
          - "speech_start": user just started speaking
          - "speech_continue": user is speaking
          - "utterance_end": silence threshold reached; utterance_bytes contains PCM16 audio
          - "silence": no speech active
        """
        if not pcm16_chunk:
            return "silence", None

        chunk_ms = len(pcm16_chunk) / max(self.bytes_per_ms, 1)
        speaking = self.vad.is_speech(pcm16_chunk, self.sample_rate)

        if speaking:
            was_silent = not self._in_speech
            self._in_speech = True
            self._speech_ms += chunk_ms
            self._silence_ms = 0.0
            self._buffer.extend(pcm16_chunk)

            if len(self._buffer) >= self.max_utterance_bytes:
                audio = bytes(self._buffer)
                self.reset()
                return "utterance_end", audio

            return ("speech_start" if was_silent else "speech_continue"), None

        if self._in_speech:
            self._buffer.extend(pcm16_chunk)
            self._silence_ms += chunk_ms
            if self._silence_ms >= self.silence_limit_ms:
                if self._speech_ms >= self.min_speech_ms:
                    audio = bytes(self._buffer)
                    self.reset()
                    return "utterance_end", audio
                self.reset()
                return "silence", None
            return "speech_continue", None

        return "silence", None
