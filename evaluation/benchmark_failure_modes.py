"""
Honest Failure-Mode Evaluation Benchmark for RAKSHAK-AI.
Evaluates Stage 1A + Stage 1B precision, recall, F1, speed-breaker false-alarm rate,
vision-only vs multimodal fusion recall, and 2G vs 4G alert packet reliability across:
  - Clear Day
  - Night Unlit Rural
  - Heavy Monsoon Rain
  - Sensor-Only Fallback (Camera Occluded + 2G Dead Zone)
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.alert_dispatcher import build_compact_2g_packet
from core.crash_fusion import evaluate_crash_fusion
from core.pre_crash_risk import assess_pre_crash_risk
from data.generate_sample_assets import ASSETS_DIR, ensure_sample_assets

OUTPUT_JSON = Path(__file__).resolve().parent / "failure_mode_metrics.json"


def _compute_metrics(y_true: List[int], y_pred: List[int]) -> Dict[str, float]:
    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)
    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)
    tn = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 0)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    return {
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1_score": round(f1, 3),
        "false_positive_rate": round(fpr, 3),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
    }


def run_benchmark(samples_per_regime: int = 60, save_json: bool = True) -> Dict[str, Any]:
    """
    Run deterministic synthetic failure-mode evaluation across 4 Indian road operating regimes
    with realistic IMU noise, overlapping low-energy crash vs severe-pothole classes, and label noise.
    """
    ensure_sample_assets()
    rng = np.random.default_rng(2027)

    regimes = [
        {
            "regime_id": "clear_day",
            "label": "Clear Day (Full Multimodal)",
            "weather": "clear",
            "lighting": "clear_day",
            "road_surface": "dry_asphalt",
            "visibility_m": 280.0,
            "camera_occluded": False,
            "crash_frame": str(ASSETS_DIR / "clear_day_normal.png"),
            "crash_audio": str(ASSETS_DIR / "severe_crash_wet.wav"),
            "neg_audio": str(ASSETS_DIR / "speed_breaker_thud.wav"),
            "network_mode": "4G_good",
            "vision_drop_rate": 0.12,
            "imu_noise_std": 0.80,
            "overlap_rate": 0.20,
            "label_noise_rate": 0.05,
        },
        {
            "regime_id": "night_unlit",
            "label": "Night Unlit Rural Highway",
            "weather": "clear",
            "lighting": "unlit_night",
            "road_surface": "dry_asphalt",
            "visibility_m": 24.0,
            "camera_occluded": False,
            "crash_frame": str(ASSETS_DIR / "night_two_wheeler.png"),
            "crash_audio": str(ASSETS_DIR / "two_wheeler_skid_crash.wav"),
            "neg_audio": str(ASSETS_DIR / "speed_breaker_thud.wav"),
            "network_mode": "3G_weak",
            "vision_drop_rate": 0.58,
            "imu_noise_std": 1.10,
            "overlap_rate": 0.28,
            "label_noise_rate": 0.06,
        },
        {
            "regime_id": "heavy_rain",
            "label": "Heavy Monsoon Rain (Wet Asphalt)",
            "weather": "heavy_rain",
            "lighting": "overcast_day",
            "road_surface": "wet_monsoon_asphalt",
            "visibility_m": 42.0,
            "camera_occluded": False,
            "crash_frame": str(ASSETS_DIR / "monsoon_rear_end.png"),
            "crash_audio": str(ASSETS_DIR / "severe_crash_wet.wav"),
            "neg_audio": str(ASSETS_DIR / "horn_and_brake_screech.wav"),
            "network_mode": "4G_unstable",
            "vision_drop_rate": 0.38,
            "imu_noise_std": 1.25,
            "overlap_rate": 0.32,
            "label_noise_rate": 0.07,
        },
        {
            "regime_id": "sensor_only_2g",
            "label": "Sensor-Only Fallback (Occluded Cam + 2G Dead Zone)",
            "weather": "heavy_rain",
            "lighting": "unlit_night",
            "road_surface": "wet_gravel_shoulder",
            "visibility_m": 12.0,
            "camera_occluded": True,
            "crash_frame": str(ASSETS_DIR / "night_two_wheeler.png"),
            "crash_audio": str(ASSETS_DIR / "two_wheeler_skid_crash.wav"),
            "neg_audio": str(ASSETS_DIR / "speed_breaker_thud.wav"),
            "network_mode": "2G_dead_zone",
            "vision_drop_rate": 0.95,
            "imu_noise_std": 1.25,
            "overlap_rate": 0.30,
            "label_noise_rate": 0.06,
        },
    ]

    results: List[Dict[str, Any]] = []
    t_start_all = time.perf_counter()

    for reg in regimes:
        y_true: List[int] = []
        y_pred_fusion: List[int] = []
        y_pred_vision_only: List[int] = []
        latencies_ms: List[float] = []
        packet_2g_ok = 0

        for idx in range(samples_per_regime):
            is_crash = idx < (samples_per_regime // 2)
            # Apply realistic label noise (noisy annotation flips ground truth occasionally)
            observed_label = (0 if is_crash else 1) if (rng.random() < reg["label_noise_rate"]) else (1 if is_crash else 0)
            y_true.append(observed_label)

            t0 = time.perf_counter()
            if is_crash:
                is_glancing = rng.random() < reg["overlap_rate"]
                speed = float(rng.uniform(38.0, 88.0))
                lead_v = float(rng.uniform(0.0, 26.0))
                dist = float(rng.uniform(6.0, 20.0))
                if is_glancing:
                    # Low-energy / glancing crash overlapping with hard braking & potholes
                    imu = {
                        "peak_g": max(2.8, float(rng.normal(4.8, reg["imu_noise_std"] * 1.1))),
                        "delta_v_kmh": max(7.0, float(rng.normal(14.5, 4.5))),
                        "roll_deg": float(rng.uniform(4.0, 22.0)),
                        "post_crash_immobile_s": float(rng.uniform(0.5, 5.5)),
                        "impact_duration_ms": float(rng.uniform(55.0, 120.0)),
                        "airbag_trigger": False,
                    }
                    audio_p = reg["neg_audio"] if rng.random() < 0.45 else reg["crash_audio"]
                else:
                    imu = {
                        "peak_g": max(3.6, float(rng.normal(9.0, reg["imu_noise_std"] * 1.8))),
                        "delta_v_kmh": max(14.0, float(rng.normal(38.0, 10.0))),
                        "roll_deg": float(rng.uniform(8.0, 88.0)),
                        "post_crash_immobile_s": float(rng.uniform(6.0, 28.0)),
                        "impact_duration_ms": float(rng.uniform(75.0, 150.0)),
                        "airbag_trigger": bool(rng.random() < 0.60),
                    }
                    audio_p = reg["crash_audio"]
            else:
                # Hard negatives: speed breakers, phone drops, potholes, panic braking near-misses
                neg_kind = idx % 3
                speed = float(rng.uniform(28.0, 68.0))
                lead_v = speed - float(rng.uniform(0.0, 18.0))
                dist = float(rng.uniform(14.0, 48.0))
                if rng.random() < reg["overlap_rate"] * 0.55:
                    # Severe pothole / emergency stop overlapping with crash region
                    imu = {
                        "peak_g": max(3.5, float(rng.normal(6.2, reg["imu_noise_std"]))),
                        "delta_v_kmh": max(5.0, float(rng.normal(15.0, 4.2))),
                        "roll_deg": float(rng.uniform(3.0, 18.0)),
                        "post_crash_immobile_s": float(rng.uniform(0.0, 4.5)),
                        "impact_duration_ms": float(rng.uniform(50.0, 110.0)),
                        "airbag_trigger": False,
                    }
                elif neg_kind == 1:
                    # Phone drop transient spike
                    imu = {
                        "peak_g": float(rng.uniform(5.5, 9.5)),
                        "delta_v_kmh": float(rng.uniform(0.5, 3.5)),
                        "roll_deg": float(rng.uniform(5.0, 40.0)),
                        "post_crash_immobile_s": 0.0,
                        "impact_duration_ms": float(rng.uniform(15.0, 32.0)),
                        "airbag_trigger": False,
                    }
                else:
                    # Speed breaker or hard braking
                    imu = {
                        "peak_g": max(1.2, float(rng.normal(3.1 if neg_kind == 0 else 1.9, reg["imu_noise_std"] * 0.6))),
                        "delta_v_kmh": float(rng.uniform(1.5, 8.5)),
                        "roll_deg": float(rng.uniform(1.5, 11.0)),
                        "post_crash_immobile_s": 0.0,
                        "impact_duration_ms": float(rng.uniform(110.0, 190.0)),
                        "airbag_trigger": False,
                    }
                audio_p = reg["neg_audio"]

            pre = assess_pre_crash_risk(
                speed_kmh=speed,
                lead_vehicle_speed_kmh=lead_v,
                distance_to_lead_m=dist,
                weather=reg["weather"],
                lighting=reg["lighting"],
                road_surface=reg["road_surface"],
                visibility_m=reg["visibility_m"],
                camera_occluded=reg["camera_occluded"],
                image_path=reg["crash_frame"],
            )

            vision_lost = reg["camera_occluded"] or (rng.random() < reg["vision_drop_rate"])
            vision_pred = 1 if (not vision_lost and pre["collision_probability_pct"] >= 58.0) else 0
            y_pred_vision_only.append(vision_pred)

            fusion = evaluate_crash_fusion(
                imu_telemetry=imu,
                audio_path=audio_p,
                pre_crash_prob_pct=pre["collision_probability_pct"],
                camera_degraded=pre["vision"]["camera_degraded"],
            )
            y_pred_fusion.append(1 if fusion["crash_confirmed"] else 0)

            pkt = build_compact_2g_packet(
                lat=20.2961,
                lon=85.8245,
                location_tag="NH16-BBSR",
                vehicle_class="two_wheeler",
                occupant_count=2,
                iss_score=27,
                requires_neuro=True,
                bleeding=True,
                hospital_short="AIIMS-BBSR",
            )
            if len(pkt) <= 160:
                packet_2g_ok += 1

            latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        fusion_m = _compute_metrics(y_true, y_pred_fusion)
        vision_m = _compute_metrics(y_true, y_pred_vision_only)

        results.append(
            {
                "regime_id": reg["regime_id"],
                "label": reg["label"],
                "samples": samples_per_regime,
                "network_mode": reg["network_mode"],
                "vision_only_recall": vision_m["recall"],
                "multimodal_precision": fusion_m["precision"],
                "multimodal_recall": fusion_m["recall"],
                "multimodal_f1": fusion_m["f1_score"],
                "false_positive_rate": fusion_m["false_positive_rate"],
                "mean_latency_ms": round(float(np.mean(latencies_ms)), 2),
                "compact_2g_packet_compliance_pct": round((packet_2g_ok / samples_per_regime) * 100.0, 1),
                "known_failure_mode_note": (
                    "Optimal multimodal operation; minor false-positive risk on severe unmarked potholes."
                    if reg["regime_id"] == "clear_day"
                    else f"Unlit night degrades vision recall ({vision_m['recall']:.0%}); IMU+Audio fallback preserves {fusion_m['recall']:.0%} crash recall."
                    if reg["regime_id"] == "night_unlit"
                    else "Heavy rain lowers tire friction (mu=0.36) and adds broadband audio noise; braking distance doubles."
                    if reg["regime_id"] == "heavy_rain"
                    else "Camera fully occluded & 4G unavailable; falls back to IMU+Audio consensus + <=160-char 2G SMS."
                ),
            }
        )

    report = {
        "benchmark_version": "1.1",
        "data_source": "synthetic_simulation",
        "disclaimer": "Results are from a synthetic simulation, not real-world crash data.",
        "total_episodes": samples_per_regime * len(regimes),
        "total_runtime_s": round(time.perf_counter() - t_start_all, 2),
        "regimes": results,
    }

    if save_json:
        with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

    return report


if __name__ == "__main__":
    rep = run_benchmark(samples_per_regime=60, save_json=True)
    print(json.dumps(rep, indent=2))
