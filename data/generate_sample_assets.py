"""
Auto-generates lightweight synthetic sample assets (WAV crash audio, dashcam/triage PNGs,
and 100 Hz IMU telemetry CSVs) on first run so RAKSHAK-AI runs 100% offline out of the box.
"""

from __future__ import annotations

import csv
import math
import os
import wave
from pathlib import Path
from typing import Dict, List

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ASSETS_DIR = Path(__file__).resolve().parent / "generated"
SAMPLE_RATE = 16000


def _write_wav(path: Path, samples: np.ndarray, sr: int = SAMPLE_RATE) -> None:
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _generate_audio_assets(out_dir: Path, rng: np.random.Generator) -> List[Path]:
    t = np.linspace(0.0, 3.0, SAMPLE_RATE * 3, endpoint=False)
    created: List[Path] = []

    # 1. Severe highway rear-end crash in heavy rain
    rain_noise = 0.08 * rng.normal(0.0, 1.0, size=t.shape)
    skid_mask = (t >= 0.6) & (t < 1.25)
    skid_freq = 1400.0 - 700.0 * np.clip((t - 0.6) / 0.65, 0.0, 1.0)
    skid = np.where(skid_mask, 0.22 * np.sin(2 * np.pi * skid_freq * t), 0.0)
    impact_env = np.where(t >= 1.25, np.exp(-(t - 1.25) * 14.0), 0.0)
    impact = impact_env * (
        0.75 * rng.normal(0.0, 1.0, size=t.shape)
        + 0.35 * np.sin(2 * np.pi * 185.0 * t)
        + 0.25 * np.sin(2 * np.pi * 4200.0 * t)
    )
    glass_env = np.where((t >= 1.32) & (t < 1.85), np.exp(-(t - 1.32) * 8.0), 0.0)
    glass = glass_env * 0.30 * np.sin(2 * np.pi * 5600.0 * t + rng.normal(0, 0.4, t.shape))
    p1 = out_dir / "severe_crash_wet.wav"
    _write_wav(p1, rain_noise + skid + impact + glass)
    created.append(p1)

    # 2. Two-wheeler skid & metallic rollover crash
    engine = 0.09 * np.sin(2 * np.pi * 110.0 * t) * (t < 1.1)
    scrape = np.where((t >= 0.85) & (t < 1.9), 0.32 * rng.normal(0.0, 1.0, t.shape) * np.exp(-(t - 0.85) * 1.8), 0.0)
    bike_impact = np.where(t >= 1.1, np.exp(-(t - 1.1) * 11.0), 0.0) * (
        0.65 * rng.normal(0.0, 1.0, t.shape) + 0.30 * np.sin(2 * np.pi * 240.0 * t)
    )
    p2 = out_dir / "two_wheeler_skid_crash.wav"
    _write_wav(p2, 0.03 * rng.normal(0.0, 1.0, t.shape) + engine + scrape + bike_impact)
    created.append(p2)

    # 3. Speed breaker thud (false alarm)
    cruise = 0.05 * np.sin(2 * np.pi * 85.0 * t) + 0.02 * rng.normal(0.0, 1.0, t.shape)
    thud1 = np.where(t >= 1.0, np.exp(-(t - 1.0) * 18.0) * 0.40 * np.sin(2 * np.pi * 62.0 * (t - 1.0)), 0.0)
    thud2 = np.where(t >= 1.28, np.exp(-(t - 1.28) * 18.0) * 0.36 * np.sin(2 * np.pi * 58.0 * (t - 1.28)), 0.0)
    p3 = out_dir / "speed_breaker_thud.wav"
    _write_wav(p3, cruise + thud1 + thud2)
    created.append(p3)

    # 4. Horn + brake screech (near-miss)
    horn = np.where((t >= 0.5) & (t < 1.3), 0.28 * (np.sin(2 * np.pi * 410.0 * t) + 0.8 * np.sin(2 * np.pi * 515.0 * t)), 0.0)
    brake = np.where((t >= 0.9) & (t < 2.1), 0.22 * np.sin(2 * np.pi * 2350.0 * t), 0.0)
    p4 = out_dir / "horn_and_brake_screech.wav"
    _write_wav(p4, 0.03 * rng.normal(0.0, 1.0, t.shape) + horn + brake)
    created.append(p4)

    return created


def _draw_dashcam_frame(profile: str, out_path: Path, rng: np.random.Generator) -> None:
    w, h = 640, 360
    if profile == "night_two_wheeler":
        sky_col, road_col = (12, 14, 24), (24, 26, 34)
    elif profile == "fog_truck_cutin":
        sky_col, road_col = (155, 165, 175), (90, 95, 102)
    elif profile == "monsoon_rear_end":
        sky_col, road_col = (72, 82, 96), (38, 42, 48)
    else:
        sky_col, road_col = (135, 185, 235), (65, 68, 72)

    img = Image.new("RGB", (w, h), sky_col)
    draw = ImageDraw.Draw(img)

    # Road trapezoid
    draw.polygon([(0, h), (w, h), (410, 170), (230, 170)], fill=road_col)
    # Lane markings
    draw.line([(320, 175), (320, h)], fill=(220, 220, 180), width=4)
    draw.line([(230, 170), (20, h)], fill=(235, 235, 235), width=3)
    draw.line([(410, 170), (620, h)], fill=(235, 235, 235), width=3)

    if profile == "monsoon_rear_end":
        # Close truck ahead in lane
        draw.rectangle([215, 125, 425, 285], fill=(165, 58, 46), outline=(220, 220, 220), width=2)
        draw.rectangle([225, 138, 415, 230], fill=(195, 135, 55))
        # Bright brake tail lamps
        draw.rectangle([224, 252, 255, 268], fill=(255, 40, 40))
        draw.rectangle([385, 252, 416, 268], fill=(255, 40, 40))
        # Rain streaks
        for _ in range(160):
            rx = int(rng.integers(0, w))
            ry = int(rng.integers(0, h))
            draw.line([(rx, ry), (rx - 4, ry + 16)], fill=(185, 200, 220), width=1)
    elif profile == "night_two_wheeler":
        # Dim headlight cone
        draw.polygon([(260, 360), (380, 360), (470, 185), (170, 185)], fill=(55, 58, 48))
        # Fallen motorcycle silhouette on right shoulder
        draw.ellipse([365, 235, 415, 285], outline=(160, 160, 170), width=5)
        draw.ellipse([435, 240, 485, 290], outline=(160, 160, 170), width=5)
        draw.rectangle([390, 225, 465, 258], fill=(130, 40, 40))
    elif profile == "fog_truck_cutin":
        # Angled truck cutting in
        draw.rectangle([260, 138, 465, 265], fill=(120, 128, 135), outline=(90, 95, 100), width=2)
        draw.rectangle([270, 235, 295, 250], fill=(235, 95, 45))
        fog = Image.new("RGB", (w, h), (185, 192, 198))
        img = Image.blend(img, fog, alpha=0.45)
    else:
        # Clear day speed-breaker & distant SUV
        for x in range(110, 530, 36):
            draw.rectangle([x, 295, x + 20, 312], fill=(245, 205, 45))
        draw.rectangle([285, 175, 355, 220], fill=(60, 95, 140), outline=(220, 225, 230), width=2)

    img.save(out_path)


def _draw_triage_patient_frame(out_path: Path) -> None:
    w, h = 480, 360
    img = Image.new("RGB", (w, h), (42, 46, 52))
    draw = ImageDraw.Draw(img)
    # Road surface & patient silhouette for responder CV triage
    draw.rectangle([40, 70, 440, 320], fill=(62, 65, 70))
    # Torso (shirt)
    draw.rounded_rectangle([145, 135, 335, 285], radius=24, fill=(75, 115, 165))
    # Head
    draw.ellipse([205, 65, 275, 135], fill=(210, 168, 138))
    # Simulated active bleeding region on forehead & lower limb/chest area
    draw.ellipse([228, 80, 252, 102], fill=(185, 18, 22))
    draw.polygon([(185, 210), (245, 195), (260, 245), (195, 255)], fill=(175, 15, 25))
    img = img.filter(ImageFilter.GaussianBlur(radius=0.8))
    img.save(out_path)


def _generate_imu_csv(scenario_id: str, out_path: Path, rng: np.random.Generator) -> None:
    # 100 Hz for 4.0 seconds (400 samples)
    dt = 0.01
    n = 400
    profiles: Dict[str, Dict[str, float]] = {
        "monsoon_highway_rear_end": {"peak_g": 11.4, "roll": 12.0, "pitch": 18.5, "v0": 78.0, "v1": 0.0},
        "night_rural_two_wheeler_rollover": {"peak_g": 8.9, "roll": 84.0, "pitch": 32.0, "v0": 64.0, "v1": 0.0},
        "speed_breaker_false_alarm": {"peak_g": 2.9, "roll": 4.5, "pitch": 9.0, "v0": 42.0, "v1": 39.0},
        "near_miss_fog_truck_cutin": {"peak_g": 1.6, "roll": 3.0, "pitch": 6.5, "v0": 68.0, "v1": 28.0},
    }
    cfg = profiles[scenario_id]

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["time_s", "acc_x_g", "acc_y_g", "acc_z_g", "gyro_roll_dps", "gyro_pitch_dps", "speed_kmh"])
        for i in range(n):
            t = i * dt
            # Impact centered around t = 1.25s
            pulse = math.exp(-((t - 1.25) ** 2) / (2 * (0.045 ** 2)))
            ax = -cfg["peak_g"] * pulse + float(rng.normal(0, 0.06))
            ay = 0.35 * cfg["peak_g"] * pulse + float(rng.normal(0, 0.05))
            az = 1.0 + (0.4 * cfg["peak_g"] * pulse if "speed_breaker" in scenario_id else 0.15 * cfg["peak_g"] * pulse) + float(rng.normal(0, 0.05))
            roll_rate = cfg["roll"] * 3.0 * pulse + float(rng.normal(0, 0.8))
            pitch_rate = cfg["pitch"] * 2.5 * pulse + float(rng.normal(0, 0.8))
            if t < 1.0:
                spd = cfg["v0"]
            elif t < 1.5:
                frac = (t - 1.0) / 0.5
                spd = cfg["v0"] + (cfg["v1"] - cfg["v0"]) * frac
            else:
                spd = cfg["v1"]
            writer.writerow([f"{t:.2f}", f"{ax:.4f}", f"{ay:.4f}", f"{az:.4f}", f"{roll_rate:.2f}", f"{pitch_rate:.2f}", f"{max(0.0, spd):.2f}"])


def ensure_sample_assets(force: bool = False) -> Dict[str, List[str]]:
    """Generate all sample WAV, PNG, and IMU CSV files if missing (idempotent)."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    sentinel = ASSETS_DIR / ".assets_ready"
    if sentinel.exists() and not force:
        return {
            "assets_dir": [str(ASSETS_DIR)],
            "status": ["cached"],
        }

    rng = np.random.default_rng(2027)
    audio_files = _generate_audio_assets(ASSETS_DIR, rng)

    frame_profiles = [
        "monsoon_rear_end",
        "night_two_wheeler",
        "clear_day_normal",
        "fog_truck_cutin",
    ]
    frame_files: List[Path] = []
    for prof in frame_profiles:
        fp = ASSETS_DIR / f"{prof}.png"
        _draw_dashcam_frame(prof, fp, rng)
        frame_files.append(fp)

    triage_fp = ASSETS_DIR / "triage_patient_sample.png"
    _draw_triage_patient_frame(triage_fp)
    frame_files.append(triage_fp)

    imu_files: List[Path] = []
    for sid in [
        "monsoon_highway_rear_end",
        "night_rural_two_wheeler_rollover",
        "speed_breaker_false_alarm",
        "near_miss_fog_truck_cutin",
    ]:
        cp = ASSETS_DIR / f"imu_{sid}.csv"
        _generate_imu_csv(sid, cp, rng)
        imu_files.append(cp)

    sentinel.write_text("RAKSHAK-AI synthetic assets ready\n", encoding="utf-8")
    return {
        "assets_dir": [str(ASSETS_DIR)],
        "audio_files": [p.name for p in audio_files],
        "frame_files": [p.name for p in frame_files],
        "imu_files": [p.name for p in imu_files],
        "status": ["generated"],
    }


if __name__ == "__main__":
    summary = ensure_sample_assets(force=True)
    print("Generated RAKSHAK-AI sample assets:", summary)
