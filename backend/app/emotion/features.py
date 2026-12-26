"""Acoustic prosody feature extractor (pitch, energy, intensity, speech rate, spectrum)."""

import logging

import numpy as np

from app.schemas.emotion import AcousticFeatures

logger = logging.getLogger(__name__)


def extract_acoustic_features(samples: np.ndarray, sample_rate: int = 16000) -> AcousticFeatures:
    """
    Extract interpretable vocal prosody features from a mono float32 waveform.

    Uses librosa when available for high-accuracy pitch/spectral estimation and falls
    back cleanly to pure NumPy/SciPy autocorrelation & FFT estimators.
    """
    if samples.size == 0:
        return AcousticFeatures(
            duration_seconds=0.0,
            rms_energy=0.0,
            peak_intensity=0.0,
        )

    duration = float(samples.size) / float(max(sample_rate, 1))
    rms_energy = float(np.sqrt(np.mean(np.square(samples))))
    peak_intensity = float(np.max(np.abs(samples)))

    # Zero crossing rate
    zcr = float(np.mean(np.abs(np.diff(np.signbit(samples)))))

    # Syllable-envelope proxy for speaking rate (peaks in smoothed amplitude envelope)
    speech_rate_proxy = _estimate_speech_rate_proxy(samples, sample_rate)

    # Pitch (F0) & spectral centroid
    pitch_mean, pitch_std, pitch_slope = _estimate_pitch_stats(samples, sample_rate)
    spectral_centroid = _estimate_spectral_centroid(samples, sample_rate)

    return AcousticFeatures(
        duration_seconds=round(duration, 3),
        rms_energy=round(rms_energy, 5),
        peak_intensity=round(peak_intensity, 5),
        pitch_mean_hz=round(pitch_mean, 2),
        pitch_std_hz=round(pitch_std, 2),
        pitch_slope=round(pitch_slope, 4),
        speech_rate_proxy=round(speech_rate_proxy, 2),
        zero_crossing_rate=round(zcr, 5),
        spectral_centroid_hz=round(spectral_centroid, 1),
    )


def _estimate_speech_rate_proxy(samples: np.ndarray, sample_rate: int) -> float:
    """Count energy-envelope modulation peaks per second as a speaking-rate estimate."""
    hop = max(int(sample_rate * 0.02), 1)
    if samples.size < hop * 4:
        return 0.0

    num_frames = samples.size // hop
    frames = samples[: num_frames * hop].reshape(num_frames, hop)
    envelope = np.sqrt(np.mean(frames ** 2, axis=1))
    if envelope.max() <= 1e-4:
        return 0.0

    norm_env = envelope / envelope.max()
    # Simple moving average smoothing
    kernel = np.ones(3) / 3.0
    smoothed = np.convolve(norm_env, kernel, mode="same")
    threshold = max(0.25, float(np.mean(smoothed)) * 1.1)

    peaks = 0
    for i in range(1, len(smoothed) - 1):
        if smoothed[i] > threshold and smoothed[i] >= smoothed[i - 1] and smoothed[i] >= smoothed[i + 1]:
            peaks += 1

    duration = max(samples.size / float(sample_rate), 0.1)
    return float(peaks) / duration


def _estimate_pitch_stats(samples: np.ndarray, sample_rate: int) -> tuple[float, float, float]:
    """Estimate F0 mean, std, and linear slope (positive slope suggests questioning/confusion)."""
    # Try librosa.yin if installed
    try:
        import librosa  # type: ignore

        f0 = librosa.yin(samples, fmin=65, fmax=450, sr=sample_rate)
        voiced = f0[np.isfinite(f0) & (f0 > 70) & (f0 < 430)]
        if voiced.size >= 4:
            x = np.linspace(0.0, 1.0, num=voiced.size)
            slope = float(np.polyfit(x, voiced, 1)[0])
            return float(np.mean(voiced)), float(np.std(voiced)), slope
    except Exception:
        pass

    # Pure NumPy frame-wise autocorrelation pitch estimator
    frame_len = int(sample_rate * 0.04)  # 40ms
    hop_len = int(sample_rate * 0.02)    # 20ms
    min_lag = max(int(sample_rate / 420), 1)
    max_lag = max(int(sample_rate / 70), min_lag + 1)

    pitches: list[float] = []
    energy_floor = max(0.008, float(np.sqrt(np.mean(samples ** 2))) * 0.45)

    for start in range(0, max(samples.size - frame_len, 0), hop_len):
        frame = samples[start : start + frame_len]
        if float(np.sqrt(np.mean(frame ** 2))) < energy_floor:
            continue
        frame = frame - np.mean(frame)
        corr = np.correlate(frame, frame, mode="full")[frame_len - 1 :]
        if corr[0] <= 1e-6 or max_lag >= corr.size:
            continue
        search = corr[min_lag:max_lag]
        if search.size == 0:
            continue
        peak_idx = int(np.argmax(search)) + min_lag
        if corr[peak_idx] / corr[0] > 0.35:
            pitches.append(float(sample_rate) / float(peak_idx))

    if len(pitches) < 3:
        return 0.0, 0.0, 0.0

    arr = np.array(pitches, dtype=np.float32)
    x = np.linspace(0.0, 1.0, num=arr.size)
    slope = float(np.polyfit(x, arr, 1)[0])
    return float(np.mean(arr)), float(np.std(arr)), slope


def _estimate_spectral_centroid(samples: np.ndarray, sample_rate: int) -> float:
    """Estimate mean spectral centroid (vocal brightness/intensity) in Hz."""
    if samples.size < 256:
        return 0.0
    window = np.hanning(min(samples.size, 4096))
    segment = samples[: window.size] * window
    spectrum = np.abs(np.fft.rfft(segment))
    freqs = np.fft.rfftfreq(window.size, d=1.0 / sample_rate)
    mag_sum = float(np.sum(spectrum))
    if mag_sum <= 1e-8:
        return 0.0
    return float(np.sum(freqs * spectrum) / mag_sum)
