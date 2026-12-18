"""
Pytest verification suite for RAKSHAK-AI:
- Phone drop rejected as false positive
- Speed breaker rejected as false positive
- Real crash accepted
- Multi-objective trauma routing bypasses closer under-equipped clinic
- Sandbox safety guard blocks real emergency numbers
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.alert_dispatcher import dispatch_emergency_alert
from core.crash_fusion import evaluate_crash_fusion
from core.occupant_safety import assess_occupant_safety
from core.pre_crash_risk import assess_pre_crash_risk
from core.trauma_router import route_ambulance_to_hospital
from data.generate_sample_assets import ASSETS_DIR, ensure_sample_assets


def setup_module() -> None:
    ensure_sample_assets()


def test_phone_drop_rejected_as_false_positive() -> None:
    """High transient G-spike from dropping a phone in cabin without delta-v/immobility must be rejected."""
    res = evaluate_crash_fusion(
        imu_telemetry={
            "peak_g": 8.4,
            "delta_v_kmh": 1.8,
            "roll_deg": 24.0,
            "post_crash_immobile_s": 0.0,
            "impact_duration_ms": 22.0,
            "airbag_trigger": False,
        },
        audio_path=str(ASSETS_DIR / "speed_breaker_thud.wav"),
        pre_crash_prob_pct=18.0,
        camera_degraded=False,
    )
    assert res["crash_confirmed"] is False
    assert res["phone_drop_filtered"] is True
    assert res["classification"] == "FALSE_ALARM_PHONE_DROP"


def test_speed_breaker_rejected_as_false_positive() -> None:
    """Driving over an unmarked speed breaker at cruise speed must be rejected as a false alarm."""
    res = evaluate_crash_fusion(
        imu_telemetry={
            "peak_g": 2.9,
            "delta_v_kmh": 4.2,
            "roll_deg": 4.5,
            "post_crash_immobile_s": 0.0,
            "impact_duration_ms": 175.0,
            "airbag_trigger": False,
        },
        audio_path=str(ASSETS_DIR / "speed_breaker_thud.wav"),
        pre_crash_prob_pct=20.0,
        camera_degraded=False,
        imu_csv_path=str(ASSETS_DIR / "imu_speed_breaker_false_alarm.csv"),
    )
    assert res["crash_confirmed"] is False
    assert res["speed_breaker_filtered"] is True
    assert res["classification"] == "FALSE_ALARM_SPEED_BREAKER"


def test_real_crash_accepted() -> None:
    """High-G deceleration + delta-v + crash audio + immobility must confirm a real crash."""
    pre = assess_pre_crash_risk(
        speed_kmh=78.0,
        lead_vehicle_speed_kmh=18.0,
        distance_to_lead_m=16.5,
        weather="heavy_rain",
        lighting="overcast_day",
        road_surface="wet_monsoon_asphalt",
        visibility_m=45.0,
        image_path=str(ASSETS_DIR / "monsoon_rear_end.png"),
    )
    assert pre["physics_baseline_pct"] > 50.0
    assert pre["calibrated_risk_pct"] > 50.0

    res = evaluate_crash_fusion(
        imu_telemetry={
            "peak_g": 11.4,
            "delta_v_kmh": 46.5,
            "roll_deg": 12.0,
            "post_crash_immobile_s": 18.0,
            "impact_duration_ms": 95.0,
            "airbag_trigger": True,
        },
        audio_path=str(ASSETS_DIR / "severe_crash_wet.wav"),
        pre_crash_prob_pct=pre["calibrated_risk_pct"],
        camera_degraded=pre["vision"]["camera_degraded"],
        imu_csv_path=str(ASSETS_DIR / "imu_monsoon_highway_rear_end.csv"),
    )
    assert res["crash_confirmed"] is True
    assert res["classification"] == "CONFIRMED_CRASH"


def test_routing_bypasses_closer_clinic() -> None:
    """
    For a severe neuro-critical crash right next to Capital Hospital (Level 2, no CT, no neurosurgeon),
    multi-objective routing must bypass the closer Capital Hospital for a Level 1 neuro-ready hospital.
    """
    routing = route_ambulance_to_hospital(
        crash_lat=20.2600,
        crash_lon=85.8250,
        iss_score=34,
        requires_neurosurgeon=True,
        requires_ct_scan=True,
        requires_blood_bank=True,
        weather="clear",
    )
    nearest_by_eta = min(routing["ranked_hospitals"], key=lambda h: h["eta_minutes"])
    recommended = routing["recommended_hospital"]

    assert nearest_by_eta["hospital_id"] == "HOSP_CAPITAL_BBSR"
    assert recommended["hospital_id"] != "HOSP_CAPITAL_BBSR"
    assert recommended["trauma_level"] == "Level 1"
    assert recommended["neurosurgeon_on_call"] is True
    assert recommended["ct_scan_available"] is True
    assert "Bypassed closer" in routing["selection_rationale"]


def test_alert_dispatcher_sandbox_blocks_emergency_numbers(monkeypatch) -> None:
    """Even if Twilio env vars are set, dialing 108/112/911 is strictly blocked into SANDBOX mode."""
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC_FAKE_SID")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "FAKE_TOKEN")
    monkeypatch.setenv("TWILIO_PHONE", "+15005550006")
    monkeypatch.setenv("TEST_PHONE_NUMBER", "+919999999999")

    safety = assess_occupant_safety(40.0, 10.0, 15.0, "two_wheeler", 1, helmet_worn=False)
    res = dispatch_emergency_alert(
        crash_confirmed=True,
        location_name="NH-16 Bhubaneswar",
        lat=20.29,
        lon=85.86,
        vehicle_class="two_wheeler",
        vehicle_label="Two-Wheeler",
        occupant_count=1,
        trauma_summary=safety,
        hospital_name="Apollo Hospitals",
        hospital_short="Apollo",
        eta_minutes=7.5,
        network_status="2G_dead_zone",
        bleeding_detected=True,
        destination_phone="108",
    )
    assert res["is_sandbox"] is True
    assert res["sandbox_badge"] == "SANDBOX"
    assert res["packet_2g_length"] <= 160


def test_smartphone_logger_csv_phone_drop_rejected(tmp_path: Path) -> None:
    """Smartphone sensor-logger CSV columns (Time (s), gFx, gFy, gFz) must parse and reject a brief phone drop."""
    csv_file = tmp_path / "phone_drop.csv"
    lines = ["Time (s),gFx,gFy,gFz\n"]
    for i in range(100):
        t = i * 0.01
        gx = 7.2 if i == 50 else 0.05
        lines.append(f"{t:.2f},{gx:.3f},0.050,1.020\n")
    csv_file.write_text("".join(lines), encoding="utf-8")

    res = evaluate_crash_fusion(
        imu_telemetry={},
        audio_path=str(ASSETS_DIR / "speed_breaker_thud.wav"),
        pre_crash_prob_pct=15.0,
        camera_degraded=False,
        imu_csv_path=str(csv_file),
    )
    assert res["crash_confirmed"] is False
    assert res["phone_drop_filtered"] is True


def test_traffic_mode_adjusts_eta_and_er_bed_lock_decrements_icu() -> None:
    """NH-16 flyover jam increases ETA, and ER Console bed lock decrements hospital ICU beds live."""
    from fastapi.testclient import TestClient
    from api import app

    rt_free = route_ambulance_to_hospital(20.2896, 85.8624, iss_score=34, requires_neurosurgeon=True, traffic_mode="free_flow")
    rt_jam = route_ambulance_to_hospital(20.2896, 85.8624, iss_score=34, requires_neurosurgeon=True, traffic_mode="rasulgarh_flyover_jam")
    assert rt_jam["recommended_hospital"]["eta_minutes"] > rt_free["recommended_hospital"]["eta_minutes"]

    client = TestClient(app)
    client.post("/api/v1/er/reset")
    before_hosp = {h["hospital_id"]: h["icu_beds_available"] for h in client.get("/hospitals").json()}

    target_id = "HOSP_APOLLO_BBSR"
    client.post(
        "/api/v1/er/notify",
        json={
            "dispatch_id": "test_dispatch_1",
            "hospital_id": target_id,
            "hospital_name": "Apollo Hospitals",
            "location_name": "NH-16 Rasulgarh",
            "eta_minutes": 8.0,
            "iss_score": 32,
            "priority": "P1_IMMEDIATE",
            "requires_ct_scan": True,
            "requires_neurosurgeon": True,
            "requires_blood_bank": True,
            "occupant_count": 2,
            "vehicle_label": "Budget Hatchback",
        },
    )
    lock_res = client.post("/api/v1/er/lock-bed", json={"dispatch_id": "test_dispatch_1", "hospital_id": target_id})
    assert lock_res.status_code == 200
    assert lock_res.json()["entry"]["bed_locked"] is True

    after_hosp = {h["hospital_id"]: h["icu_beds_available"] for h in client.get("/hospitals").json()}
    assert after_hosp[target_id] == before_hosp[target_id] - 1
    client.post("/api/v1/er/reset")


def test_multilingual_triage_includes_good_samaritan_shield() -> None:
    """ABCDE triage includes Good Samaritan Section 134A legal shield in English, Hindi, and Odia."""
    from core.responder_triage import run_bystander_triage

    for lang in ("en", "hi", "or"):
        res = run_bystander_triage("unconscious bleeding", language=lang)
        assert "134A" in res["good_samaritan_shield"]
        assert len(res["abcde_steps"]) == 5
