"""Audio decoding, conversion, resampling, and normalization helpers."""

import io
import logging
import wave

import numpy as np

from app.core.exceptions import AudioProcessingError

logger = logging.getLogger(__name__)


def decode_audio_to_float32(audio_bytes: bytes, target_sr: int = 16000) -> tuple[np.ndarray, int]:
    """
    Decode WAV/FLAC/OGG/PCM audio bytes to mono float32 waveform in [-1.0, 1.0].

    Tries soundfile first, then stdlib wave module, and finally librosa if installed.
    """
    if not audio_bytes:
        raise AudioProcessingError("Audio payload is empty.")

    samples: np.ndarray | None = None
    sample_rate: int = target_sr

    # 1. Try soundfile (handles WAV, FLAC, OGG cleanly)
    try:
        import soundfile as sf

        data, sr = sf.read(io.BytesIO(audio_bytes), dtype="float32", always_2d=True)
        samples = data.mean(axis=1)
        sample_rate = int(sr)
    except Exception:
        samples = None

    # 2. Try stdlib wave for standard PCM WAV
    if samples is None:
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
                channels = wf.getnchannels()
                sample_width = wf.getsampwidth()
                sample_rate = wf.getframerate()
                raw = wf.readframes(wf.getnframes())

            if sample_width == 2:
                arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            elif sample_width == 4:
                arr = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
            elif sample_width == 1:
                arr = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
            else:
                raise AudioProcessingError(f"Unsupported WAV sample width: {sample_width}")

            if channels > 1:
                arr = arr.reshape(-1, channels).mean(axis=1)
            samples = arr
        except AudioProcessingError:
            raise
        except Exception:
            samples = None

    # 3. Try librosa fallback (handles WebM/MP3/M4A if ffmpeg/audioread available)
    if samples is None:
        try:
            import librosa  # type: ignore

            samples, sample_rate = librosa.load(io.BytesIO(audio_bytes), sr=target_sr, mono=True)
            samples = samples.astype(np.float32)
        except Exception as exc:
            raise AudioProcessingError(
                f"Could not decode audio bytes. Send 16-bit PCM WAV or install ffmpeg/librosa. ({exc})"
            ) from exc

    if samples.size == 0:
        raise AudioProcessingError("Decoded audio contains zero samples.")

    if sample_rate != target_sr:
        samples = resample_audio(samples, sample_rate, target_sr)
        sample_rate = target_sr

    samples = np.clip(samples, -1.0, 1.0).astype(np.float32)
    return samples, sample_rate


def resample_audio(samples: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
    """Resample mono audio using scipy polyphase resampling with linear fallback."""
    if orig_sr == target_sr or samples.size == 0:
        return samples.astype(np.float32)

    try:
        from math import gcd

        from scipy.signal import resample_poly

        divisor = gcd(orig_sr, target_sr)
        up = target_sr // divisor
        down = orig_sr // divisor
        resampled = resample_poly(samples, up, down)
        return np.clip(resampled, -1.0, 1.0).astype(np.float32)
    except Exception:
        new_length = int(round(samples.size * (target_sr / orig_sr)))
        x_old = np.linspace(0.0, 1.0, num=samples.size, endpoint=False)
        x_new = np.linspace(0.0, 1.0, num=max(new_length, 1), endpoint=False)
        return np.interp(x_new, x_old, samples).astype(np.float32)


def pcm16_to_float32(pcm_bytes: bytes) -> np.ndarray:
    """Convert raw little-endian 16-bit signed PCM bytes to float32 [-1, 1]."""
    if not pcm_bytes:
        return np.zeros(0, dtype=np.float32)
    usable = len(pcm_bytes) - (len(pcm_bytes) % 2)
    return np.frombuffer(pcm_bytes[:usable], dtype="<i2").astype(np.float32) / 32768.0


def float32_to_pcm16(samples: np.ndarray) -> bytes:
    """Convert float32 [-1, 1] mono samples to raw little-endian 16-bit PCM bytes."""
    clipped = np.clip(samples, -1.0, 1.0)
    return (clipped * 32767.0).astype("<i2").tobytes()


def float32_to_wav_bytes(samples: np.ndarray, sample_rate: int = 16000) -> bytes:
    """Encode mono float32 waveform as standard 16-bit PCM WAV bytes."""
    pcm = float32_to_pcm16(samples)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm)
    return buffer.getvalue()


def pcm16_to_wav_bytes(pcm_bytes: bytes, sample_rate: int = 16000) -> bytes:
    """Wrap raw mono 16-bit PCM bytes in a WAV container."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buffer.getvalue()


def compute_duration_seconds(num_samples: int, sample_rate: int) -> float:
    """Return audio duration in seconds."""
    if sample_rate <= 0:
        return 0.0
    return float(num_samples) / float(sample_rate)
