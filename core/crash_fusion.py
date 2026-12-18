"""
Stage 1B: Multimodal Post-Crash Confirmation Module.
Fuses Audio Mel-spectrogram crash classification with IMU G-force/rollover
telemetry and handles camera-occluded / night sensor-only fallbacks.
"""

from __future__ import annotations

import csv
import math
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

try:
    import librosa  # type: ignore
    HAS_LIBROSA = True
except Exception:
    HAS_LIBROSA = False

try:
    from sklearn.linear_model import LogisticRegression  # type: ignore
    HAS_SKLEARN = True
except Exception:
    HAS_SKLEARN = False


_AUDIO_MODEL: Optional[Any] = None


def _load_wav_mono(audio_path: str) -> Tuple[np.ndarray, int]:
    if HAS_LIBROSA:
        y, sr = librosa.load(audio_path, sr=16000, mono=True)
        return y.astype(np.float32), int(sr)
    with wave.open(audio_path, "rb") as wf:
        sr = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        if wf.getnchannels() > 1:
            samples = samples.reshape(-1, wf.getnchannels()).mean(axis=1)
        return samples, sr


def extract_audio_features(audio_path: Optional[str]) -> Dict[str, Any]:
    """
    Extract Mel-spectrogram band energies, spectral centroid, impulsive crest factor,
    and high-frequency crash energy ratio (>2.2 kHz metal/glass vs <200 Hz speed-breaker thud).
    """
    if not audio_path or not Path(audio_path).exists():
        return {
            "audio_available": False,
            "rms_peak": 0.0,
            "crest_factor": 1.0,
            "high_freq_ratio": 0.0,
            "low_freq_thud_ratio": 0.0,
            "spectral_centroid_hz": 0.0,
            "mel_bands_mean": [0.0] * 8,
            "feature_backend": "none",
        }

    y, sr = _load_wav_mono(audio_path)
    if len(y) < 256:
        y = np.pad(y, (0, 256 - len(y)))

    rms_all = float(np.sqrt(np.mean(y ** 2)) + 1e-6)
    peak = float(np.max(np.abs(y)))
    crest_factor = peak / rms_all

    # Windowed peak RMS (50 ms frames)
    win = max(1, int(0.05 * sr))
    n_win = max(1, len(y) // win)
    frames = y[: n_win * win].reshape(n_win, win)
    frame_rms = np.sqrt(np.mean(frames ** 2, axis=1))
    rms_peak = float(np.max(frame_rms))

    if HAS_LIBROSA:
        mel = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=32, fmax=8000)
        log_mel = librosa.power_to_db(mel + 1e-9)
        mel_bands = np.mean(log_mel.reshape(8, 4, -1), axis=(1, 2)).tolist()
        centroid = float(np.mean(librosa.feature.spectral_centroid(y=y, sr=sr)))
        backend = "librosa_mel_spectrogram"
    else:
        # FFT power spectrum grouped into 8 log-spaced Mel-like bands
        fft_mag = np.abs(np.fft.rfft(y)) ** 2
        freqs = np.fft.rfftfreq(len(y), d=1.0 / sr)
        edges = np.geomspace(40.0, min(8000.0, sr / 2.0), 9)
        mel_bands = []
        for i in range(8):
            mask = (freqs >= edges[i]) & (freqs < edges[i + 1])
            band_pow = float(np.mean(fft_mag[mask])) if np.any(mask) else 1e-9
            mel_bands.append(round(10.0 * math.log10(band_pow + 1e-9), 2))
        centroid = float(np.sum(freqs * fft_mag) / (np.sum(fft_mag) + 1e-9))
        backend = "numpy_fft_mel_fallback"

    fft_pow = np.abs(np.fft.rfft(y)) ** 2
    freqs = np.fft.rfftfreq(len(y), d=1.0 / sr)
    total_pow = float(np.sum(fft_pow)) + 1e-9
    high_freq_ratio = float(np.sum(fft_pow[freqs >= 2200.0]) / total_pow)
    low_thud_ratio = float(np.sum(fft_pow[freqs <= 200.0]) / total_pow)

    return {
        "audio_available": True,
        "rms_peak": round(rms_peak, 4),
        "crest_factor": round(crest_factor, 2),
        "high_freq_ratio": round(high_freq_ratio, 3),
        "low_freq_thud_ratio": round(low_thud_ratio, 3),
        "spectral_centroid_hz": round(centroid, 1),
        "mel_bands_mean": [round(float(v), 2) for v in mel_bands],
        "feature_backend": backend,
    }


def _get_audio_classifier() -> Optional[Any]:
    global _AUDIO_MODEL
    if not HAS_SKLEARN:
        return None
    if _AUDIO_MODEL is not None:
        return _AUDIO_MODEL

    rng = np.random.default_rng(2027)
    # Features: [rms_peak, crest_factor, high_freq_ratio, low_freq_thud_ratio, spectral_centroid_hz / 1000]
    crash_samples = np.column_stack([
        rng.uniform(0.28, 0.72, 120),
        rng.uniform(5.2, 13.0, 120),
        rng.uniform(0.18, 0.55, 120),
        rng.uniform(0.05, 0.25, 120),
        rng.uniform(1.8, 4.5, 120),
    ])
    non_crash_samples = np.column_stack([
        rng.uniform(0.08, 0.30, 120),
        rng.uniform(2.2, 5.4, 120),
        rng.uniform(0.01, 0.16, 120),
        rng.uniform(0.35, 0.82, 120),
        rng.uniform(0.15, 1.5, 120),
    ])
    X = np.vstack([crash_samples, non_crash_samples])
    y = np.array([1] * 120 + [0] * 120)
    clf = LogisticRegression(random_state=42)
    clf.fit(X, y)
    _AUDIO_MODEL = clf
    return _AUDIO_MODEL


def parse_imu_csv(csv_path: str) -> Dict[str, Any]:
    """Parse a 100 Hz IMU CSV file into peak G-force, delta-v, roll/pitch angles, and immobility."""
    times: List[float] = []
    ax_list: List[float] = []
    ay_list: List[float] = []
    az_list: List[float] = []
    roll_rates: List[float] = []
    pitch_rates: List[float] = []
    speeds: List[float] = []

    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            times.append(float(row["time_s"]))
            ax_list.append(float(row["acc_x_g"]))
            ay_list.append(float(row["acc_y_g"]))
            az_list.append(float(row["acc_z_g"]))
            roll_rates.append(abs(float(row["gyro_roll_dps"])))
            pitch_rates.append(abs(float(row["gyro_pitch_dps"])))
            speeds.append(float(row["speed_kmh"]))

    ax = np.array(ax_list)
    ay = np.array(ay_list)
    az = np.array(az_list) - 1.0  # subtract gravity baseline
    total_g = np.sqrt(ax ** 2 + ay ** 2 + az ** 2)
    planar_g = np.sqrt(ax ** 2 + ay ** 2)

    dt = float(np.median(np.diff(times))) if len(times) > 1 else 0.01
    roll_deg = float(np.sum(roll_rates) * dt * 0.55)
    pitch_deg = float(np.sum(pitch_rates) * dt * 0.55)

    v_start = float(np.mean(speeds[:20])) if len(speeds) >= 20 else (speeds[0] if speeds else 0.0)
    v_end = float(np.mean(speeds[-40:])) if len(speeds) >= 40 else (speeds[-1] if speeds else 0.0)
    delta_v = max(0.0, v_start - v_end)

    immobile_samples = sum(1 for s in speeds[len(speeds) // 2 :] if s < 2.5)
    post_crash_immobile_s = immobile_samples * dt * 8.0  # scaled window for scenario horizon
    peak_val = float(np.max(total_g))
    high_g_samples = int(np.sum(total_g > max(1.5, 0.5 * peak_val)))
    impact_duration_ms = round(high_g_samples * dt * 1000.0, 1)

    return {
        "peak_g": round(peak_val, 2),
        "planar_peak_g": round(float(np.max(planar_g)), 2),
        "delta_v_kmh": round(delta_v, 1),
        "roll_deg": round(min(180.0, roll_deg), 1),
        "pitch_deg": round(min(90.0, pitch_deg), 1),
        "post_crash_immobile_s": round(post_crash_immobile_s, 1),
        "impact_duration_ms": impact_duration_ms,
        "airbag_trigger": bool(np.max(planar_g) > 7.5 and delta_v >= 15.0),
    }


def evaluate_crash_fusion(
    imu_telemetry: Dict[str, Any],
    audio_path: Optional[str] = None,
    pre_crash_prob_pct: float = 0.0,
    camera_degraded: bool = False,
    imu_csv_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Fuse Audio Mel-spectrogram classification + IMU G-force/rollover + Stage 1A cue
    to confirm true crashes while rejecting speed breakers & hard-braking near-misses.
    """
    if imu_csv_path and Path(imu_csv_path).exists():
        parsed = parse_imu_csv(imu_csv_path)
        imu = {**imu_telemetry, **parsed}
    else:
        imu = dict(imu_telemetry)

    peak_g = float(imu.get("peak_g", 0.0))
    delta_v_kmh = float(imu.get("delta_v_kmh", 0.0))
    roll_deg = float(imu.get("roll_deg", 0.0))
    immobile_s = float(imu.get("post_crash_immobile_s", 0.0))
    impact_duration_ms = float(imu.get("impact_duration_ms", 90.0))
    airbag_trigger = bool(imu.get("airbag_trigger", False))

    audio_feat = extract_audio_features(audio_path)
    if audio_feat["audio_available"]:
        clf = _get_audio_classifier()
        vec = np.array(
            [[
                audio_feat["rms_peak"],
                audio_feat["crest_factor"],
                audio_feat["high_freq_ratio"],
                audio_feat["low_freq_thud_ratio"],
                audio_feat["spectral_centroid_hz"] / 1000.0,
            ]],
            dtype=np.float32,
        )
        if clf is not None:
            audio_crash_prob = float(clf.predict_proba(vec)[0][1])
            audio_backend = "SklearnLogReg_Mel"
        else:
            logit = (
                4.2 * (audio_feat["rms_peak"] - 0.24)
                + 0.48 * (audio_feat["crest_factor"] - 4.8)
                + 5.5 * (audio_feat["high_freq_ratio"] - 0.16)
                - 3.4 * (audio_feat["low_freq_thud_ratio"] - 0.30)
            )
            audio_crash_prob = 1.0 / (1.0 + math.exp(-logit))
            audio_backend = "CalibratedMelHeuristic"
    else:
        audio_crash_prob = 0.0
        audio_backend = "no_audio"

    # IMU crash probability: high peak G + sustained delta-v / rollover / immobility
    imu_logit = (
        0.65 * (peak_g - 5.0)
        + 0.10 * (delta_v_kmh - 18.0)
        + 0.055 * max(0.0, roll_deg - 28.0)
        + 0.16 * min(20.0, immobile_s)
        + (2.2 if airbag_trigger else 0.0)
        - 0.8
    )
    imu_crash_prob = 1.0 / (1.0 + math.exp(-max(-15.0, min(15.0, imu_logit))))

    # Speed-breaker & phone-drop anti-false-alarm guards
    is_speed_breaker_signature = (
        peak_g < 4.5
        and delta_v_kmh < 10.0
        and roll_deg < 15.0
        and immobile_s < 2.0
        and not airbag_trigger
        and audio_feat.get("low_freq_thud_ratio", 0.0) > 0.35
    )

    # Phone drop: sharp transient high-G spike (>=4.5g) without vehicle delta-v or immobility
    is_phone_drop_signature = (
        not is_speed_breaker_signature
        and not airbag_trigger
        and peak_g >= 4.5
        and delta_v_kmh < 6.0
        and immobile_s < 2.0
        and (impact_duration_ms <= 40.0 or pre_crash_prob_pct < 45.0)
    )

    # Multimodal adaptive fusion weights
    vision_prob = pre_crash_prob_pct / 100.0
    if camera_degraded:
        # Sensor-only fallback: downweight degraded camera, boost IMU + Audio consensus
        w_imu, w_audio, w_vision = 0.62, 0.32, 0.06
        fusion_mode = "SENSOR_ONLY_FALLBACK_NIGHT_RAIN"
    else:
        w_imu, w_audio, w_vision = 0.50, 0.32, 0.18
        fusion_mode = "MULTIMODAL_VISION_AUDIO_IMU"

    if not audio_feat["audio_available"]:
        w_imu += w_audio * 0.8
        w_vision += w_audio * 0.2
        w_audio = 0.0

    fused_prob = w_imu * imu_crash_prob + w_audio * audio_crash_prob + w_vision * vision_prob

    if is_speed_breaker_signature or is_phone_drop_signature:
        fused_prob = min(fused_prob, 0.20)

    confirmed = bool(
        (fused_prob >= 0.62 or (imu_crash_prob >= 0.80 and audio_crash_prob >= 0.55) or airbag_trigger)
        and not is_speed_breaker_signature
        and not is_phone_drop_signature
    )

    if confirmed:
        classification = "CONFIRMED_CRASH"
    elif is_phone_drop_signature:
        classification = "FALSE_ALARM_PHONE_DROP"
    elif is_speed_breaker_signature:
        classification = "FALSE_ALARM_SPEED_BREAKER"
    elif pre_crash_prob_pct >= 55.0 and peak_g < 3.5:
        classification = "NEAR_MISS_PRE_CRASH_ONLY"
    else:
        classification = "NO_CRASH_DETECTED"

    return {
        "crash_confirmed": confirmed,
        "classification": classification,
        "fused_confidence_pct": round(fused_prob * 100.0, 1),
        "imu_crash_prob_pct": round(imu_crash_prob * 100.0, 1),
        "audio_crash_prob_pct": round(audio_crash_prob * 100.0, 1),
        "fusion_mode": fusion_mode,
        "audio_backend": audio_backend,
        "speed_breaker_filtered": is_speed_breaker_signature,
        "phone_drop_filtered": is_phone_drop_signature,
        "imu_summary": {
            "peak_g": peak_g,
            "delta_v_kmh": delta_v_kmh,
            "roll_deg": roll_deg,
            "post_crash_immobile_s": immobile_s,
            "impact_duration_ms": impact_duration_ms,
            "airbag_trigger": airbag_trigger,
        },
        "audio_features": audio_feat,
    }
