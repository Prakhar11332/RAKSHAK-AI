"""
RAKSHAK-AI FastAPI Backend
Exposes modular REST endpoints for Stage 1A Pre-Crash Risk, Stage 1B Crash Fusion,
Biomechanical Occupant Safety, Multi-Objective NH-16 Trauma Routing, Alert Dispatch,
Multilingual Responder Triage, End-to-End Pipeline Execution, and Failure-Mode Evaluation.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core.alert_dispatcher import dispatch_emergency_alert
from core.crash_fusion import evaluate_crash_fusion
from core.occupant_safety import assess_occupant_safety
from core.pre_crash_risk import assess_pre_crash_risk
from core.responder_triage import run_bystander_triage
from core.trauma_router import load_hospitals, route_ambulance_to_hospital
from data.generate_sample_assets import ASSETS_DIR, ensure_sample_assets
from data.sample_scenarios import get_scenario, list_scenarios
from evaluation.benchmark_failure_modes import OUTPUT_JSON as EVAL_JSON_PATH, run_benchmark

load_dotenv()
ensure_sample_assets()

app = FastAPI(
    title="RAKSHAK-AI Emergency Kernel API",
    description="Real-time Accident Kinesthetics, Survival & Hospital Allocation Kernel (NH-16 Bhubaneswar PoC)",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class PreCrashRequest(BaseModel):
    speed_kmh: float = Field(72.0, ge=0.0, le=220.0)
    lead_vehicle_speed_kmh: float = Field(20.0, ge=0.0, le=200.0)
    distance_to_lead_m: float = Field(18.0, gt=0.0, le=500.0)
    weather: str = "heavy_rain"
    lighting: str = "overcast_day"
    road_surface: str = "wet_monsoon_asphalt"
    visibility_m: float = Field(50.0, ge=1.0, le=1000.0)
    camera_occluded: bool = False
    sample_frame_name: Optional[str] = "monsoon_rear_end.png"
    lat: float = 20.2896
    lon: float = 85.8624
    bbox_expansion_rate: Optional[float] = None


class CrashFusionRequest(BaseModel):
    peak_g: float = 11.4
    delta_v_kmh: float = 46.5
    roll_deg: float = 12.0
    pitch_deg: float = 18.5
    post_crash_immobile_s: float = 18.0
    impact_duration_ms: float = 95.0
    airbag_trigger: bool = True
    pre_crash_prob_pct: float = 82.0
    camera_degraded: bool = False
    sample_audio_name: Optional[str] = "severe_crash_wet.wav"
    sample_imu_csv_name: Optional[str] = None


class OccupantSafetyRequest(BaseModel):
    delta_v_kmh: float = 46.5
    peak_g: float = 11.4
    roll_deg: float = 12.0
    vehicle_class: str = "budget_car_2star"
    occupant_count: int = Field(3, ge=1, le=60)
    seatbelt_worn: bool = False
    helmet_worn: bool = False
    airbags_deployed: bool = True
    occupant_age_avg: int = Field(34, ge=1, le=100)
    crash_confirmed: bool = True


class TraumaRouteRequest(BaseModel):
    crash_lat: float = 20.2896
    crash_lon: float = 85.8624
    iss_score: int = 25
    requires_neurosurgeon: bool = True
    requires_ct_scan: bool = True
    requires_blood_bank: bool = True
    weather: str = "heavy_rain"
    traffic_mode: str = "free_flow"
    hospital_overrides: Optional[Dict[str, Dict[str, Any]]] = None
    use_live_osm: bool = False


class AlertDispatchRequest(BaseModel):
    crash_confirmed: bool = True
    location_name: str = "NH-16 Rasulgarh Square, Bhubaneswar, Odisha"
    lat: float = 20.2896
    lon: float = 85.8624
    vehicle_class: str = "budget_car_2star"
    vehicle_label: str = "Budget Hatchback (2-Star Global NCAP)"
    occupant_count: int = 3
    trauma_summary: Dict[str, Any]
    hospital_name: str = "AIIMS Bhubaneswar"
    hospital_short: str = "AIIMS Bhubaneswar"
    eta_minutes: float = 11.5
    network_status: str = "4G_unstable"
    bleeding_detected: bool = True
    destination_phone: Optional[str] = None


class TriageRequest(BaseModel):
    bystander_text: str = "Front passenger unconscious, heavy forehead bleeding, fast breathing."
    language: str = "en"
    conscious: Optional[bool] = False
    visible_bleeding: Optional[bool] = True
    airway_obstructed: Optional[bool] = False
    breathing_rate_bpm: int = Field(28, ge=0, le=60)
    sample_patient_image: Optional[str] = "triage_patient_sample.png"


class PipelineRequest(BaseModel):
    scenario_id: str = "monsoon_highway_rear_end"
    language: str = "en"
    traffic_mode: str = "free_flow"
    hospital_overrides: Optional[Dict[str, Dict[str, Any]]] = None


class ErNotifyRequest(BaseModel):
    dispatch_id: str
    hospital_id: str
    hospital_name: str
    location_name: str
    eta_minutes: float
    iss_score: int
    priority: str
    requires_ct_scan: bool = False
    requires_neurosurgeon: bool = False
    requires_blood_bank: bool = False
    occupant_count: int = 1
    vehicle_label: str = "Vehicle"


class ErLockBedRequest(BaseModel):
    dispatch_id: str
    hospital_id: str


ER_DISPATCH_QUEUE: List[Dict[str, Any]] = []
LIVE_HOSPITAL_OVERRIDES: Dict[str, Dict[str, Any]] = {}


def _merged_hospital_overrides(req_overrides: Optional[Dict[str, Dict[str, Any]]]) -> Optional[Dict[str, Dict[str, Any]]]:
    merged: Dict[str, Dict[str, Any]] = {k: dict(v) for k, v in LIVE_HOSPITAL_OVERRIDES.items()}
    if req_overrides:
        for hid, ov in req_overrides.items():
            merged[hid] = {**merged.get(hid, {}), **ov}
    return merged or None


@app.get("/health")
def health_check() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": "RAKSHAK-AI",
        "twilio_configured": bool(os.getenv("TWILIO_ACCOUNT_SID") and os.getenv("TWILIO_AUTH_TOKEN")),
        "openweather_configured": bool(os.getenv("OPENWEATHER_API_KEY")),
        "assets_ready": (ASSETS_DIR / ".assets_ready").exists(),
    }


@app.get("/scenarios")
def api_list_scenarios() -> List[Dict[str, Any]]:
    return list_scenarios()


@app.get("/scenarios/{scenario_id}")
def api_get_scenario(scenario_id: str) -> Dict[str, Any]:
    try:
        return get_scenario(scenario_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/hospitals")
def api_get_hospitals() -> List[Dict[str, Any]]:
    return load_hospitals(overrides=_merged_hospital_overrides(None))


@app.post("/predict-risk")
@app.post("/api/v1/pre-crash-risk")
def api_pre_crash_risk(req: PreCrashRequest) -> Dict[str, Any]:
    img_path = str(ASSETS_DIR / req.sample_frame_name) if req.sample_frame_name else None
    return assess_pre_crash_risk(
        speed_kmh=req.speed_kmh,
        lead_vehicle_speed_kmh=req.lead_vehicle_speed_kmh,
        distance_to_lead_m=req.distance_to_lead_m,
        weather=req.weather,
        lighting=req.lighting,
        road_surface=req.road_surface,
        visibility_m=req.visibility_m,
        camera_occluded=req.camera_occluded,
        image_path=img_path,
        lat=req.lat,
        lon=req.lon,
        bbox_expansion_rate=req.bbox_expansion_rate,
    )


@app.post("/api/v1/pre-crash-risk/upload")
async def api_pre_crash_risk_upload(
    file: UploadFile = File(...),
    speed_kmh: float = Form(72.0),
    lead_vehicle_speed_kmh: float = Form(20.0),
    distance_to_lead_m: float = Form(18.0),
    weather: str = Form("heavy_rain"),
    lighting: str = Form("overcast_day"),
    road_surface: str = Form("wet_monsoon_asphalt"),
    visibility_m: float = Form(50.0),
) -> Dict[str, Any]:
    suffix = Path(file.filename or "frame.png").suffix or ".png"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name
    try:
        return assess_pre_crash_risk(
            speed_kmh=speed_kmh,
            lead_vehicle_speed_kmh=lead_vehicle_speed_kmh,
            distance_to_lead_m=distance_to_lead_m,
            weather=weather,
            lighting=lighting,
            road_surface=road_surface,
            visibility_m=visibility_m,
            camera_occluded=False,
            image_path=tmp_path,
        )
    finally:
        Path(tmp_path).unlink(missing_ok=True)


@app.post("/detect-crash")
@app.post("/api/v1/crash-fusion")
def api_crash_fusion(req: CrashFusionRequest) -> Dict[str, Any]:
    audio_path = str(ASSETS_DIR / req.sample_audio_name) if req.sample_audio_name else None
    imu_csv_path = str(ASSETS_DIR / req.sample_imu_csv_name) if req.sample_imu_csv_name else None
    return evaluate_crash_fusion(
        imu_telemetry={
            "peak_g": req.peak_g,
            "delta_v_kmh": req.delta_v_kmh,
            "roll_deg": req.roll_deg,
            "pitch_deg": req.pitch_deg,
            "post_crash_immobile_s": req.post_crash_immobile_s,
            "impact_duration_ms": req.impact_duration_ms,
            "airbag_trigger": req.airbag_trigger,
        },
        audio_path=audio_path,
        pre_crash_prob_pct=req.pre_crash_prob_pct,
        camera_degraded=req.camera_degraded,
        imu_csv_path=imu_csv_path,
    )


@app.post("/api/v1/crash-fusion/upload")
async def api_crash_fusion_upload(
    audio_file: Optional[UploadFile] = File(None),
    imu_csv: Optional[UploadFile] = File(None),
    peak_g: float = Form(9.0),
    delta_v_kmh: float = Form(35.0),
    roll_deg: float = Form(15.0),
    post_crash_immobile_s: float = Form(15.0),
    airbag_trigger: bool = Form(True),
    pre_crash_prob_pct: float = Form(70.0),
    camera_degraded: bool = Form(False),
) -> Dict[str, Any]:
    tmp_paths: List[Path] = []
    audio_p: Optional[str] = None
    imu_p: Optional[str] = None
    try:
        if audio_file is not None:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tf:
                tf.write(await audio_file.read())
                audio_p = tf.name
                tmp_paths.append(Path(audio_p))
        if imu_csv is not None:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tf:
                tf.write(await imu_csv.read())
                imu_p = tf.name
                tmp_paths.append(Path(imu_p))
        return evaluate_crash_fusion(
            imu_telemetry={
                "peak_g": peak_g,
                "delta_v_kmh": delta_v_kmh,
                "roll_deg": roll_deg,
                "post_crash_immobile_s": post_crash_immobile_s,
                "airbag_trigger": airbag_trigger,
            },
            audio_path=audio_p,
            pre_crash_prob_pct=pre_crash_prob_pct,
            camera_degraded=camera_degraded,
            imu_csv_path=imu_p,
        )
    finally:
        for p in tmp_paths:
            p.unlink(missing_ok=True)


@app.post("/api/v1/occupant-safety")
def api_occupant_safety(req: OccupantSafetyRequest) -> Dict[str, Any]:
    return assess_occupant_safety(**req.model_dump())


@app.post("/route")
@app.post("/api/v1/trauma-route")
def api_trauma_route(req: TraumaRouteRequest) -> Dict[str, Any]:
    payload = req.model_dump()
    payload["hospital_overrides"] = _merged_hospital_overrides(req.hospital_overrides)
    return route_ambulance_to_hospital(**payload)


@app.post("/dispatch")
@app.post("/api/v1/dispatch-alert")
def api_dispatch_alert(req: AlertDispatchRequest) -> Dict[str, Any]:
    return dispatch_emergency_alert(**req.model_dump())


@app.post("/api/v1/responder-triage")
def api_responder_triage(req: TriageRequest) -> Dict[str, Any]:
    img_path = str(ASSETS_DIR / req.sample_patient_image) if req.sample_patient_image else None
    return run_bystander_triage(
        bystander_text=req.bystander_text,
        language=req.language,
        conscious=req.conscious,
        visible_bleeding=req.visible_bleeding,
        airway_obstructed=req.airway_obstructed,
        breathing_rate_bpm=req.breathing_rate_bpm,
        patient_image_path=img_path,
    )


@app.post("/api/v1/run-pipeline")
def api_run_pipeline(req: PipelineRequest) -> Dict[str, Any]:
    try:
        sc = get_scenario(req.scenario_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    env = sc["environment"]
    veh = sc["vehicle"]
    imu = sc["imu_telemetry"]
    tri = sc["triage_observation"]

    frame_path = str(ASSETS_DIR / f"{sc['frame_profile']}.png")
    audio_path = str(ASSETS_DIR / f"{sc['audio_profile']}.wav")
    imu_csv_path = str(ASSETS_DIR / f"imu_{sc['scenario_id']}.csv")

    stage1a = assess_pre_crash_risk(
        speed_kmh=veh["speed_kmh"],
        lead_vehicle_speed_kmh=veh["lead_vehicle_speed_kmh"],
        distance_to_lead_m=veh["distance_to_lead_m"],
        weather=env["weather"],
        lighting=env["lighting"],
        road_surface=env["road_surface"],
        visibility_m=env["visibility_m"],
        camera_occluded=env["camera_occluded"],
        image_path=frame_path,
        lat=sc["lat"],
        lon=sc["lon"],
    )

    stage1b = evaluate_crash_fusion(
        imu_telemetry=imu,
        audio_path=audio_path,
        pre_crash_prob_pct=stage1a["collision_probability_pct"],
        camera_degraded=stage1a["vision"]["camera_degraded"],
        imu_csv_path=imu_csv_path,
    )

    safety = assess_occupant_safety(
        delta_v_kmh=stage1b["imu_summary"]["delta_v_kmh"],
        peak_g=stage1b["imu_summary"]["peak_g"],
        roll_deg=stage1b["imu_summary"]["roll_deg"],
        vehicle_class=veh["vehicle_class"],
        occupant_count=veh["occupant_count"],
        seatbelt_worn=veh["seatbelt_worn"],
        helmet_worn=veh["helmet_worn"],
        airbags_deployed=veh["airbags_deployed"],
        occupant_age_avg=veh["occupant_age_avg"],
        crash_confirmed=stage1b["crash_confirmed"],
    )

    routing = route_ambulance_to_hospital(
        crash_lat=sc["lat"],
        crash_lon=sc["lon"],
        iss_score=safety["iss_score"],
        requires_neurosurgeon=safety["requires_neurosurgeon"],
        requires_ct_scan=safety["requires_ct_scan"],
        requires_blood_bank=safety["requires_blood_bank"],
        weather=env["weather"],
        traffic_mode=req.traffic_mode,
        hospital_overrides=_merged_hospital_overrides(req.hospital_overrides),
    )

    rec = routing["recommended_hospital"]
    alert = dispatch_emergency_alert(
        crash_confirmed=stage1b["crash_confirmed"],
        location_name=sc["location_name"],
        lat=sc["lat"],
        lon=sc["lon"],
        vehicle_class=veh["vehicle_class"],
        vehicle_label=veh["vehicle_label"],
        occupant_count=veh["occupant_count"],
        trauma_summary=safety,
        hospital_name=rec["hospital_name"],
        hospital_short=rec["short_name"],
        eta_minutes=rec["eta_minutes"],
        network_status=env["network_status"],
        bleeding_detected=tri["visible_bleeding"],
    )

    text_key = f"bystander_text_{req.language if req.language in {'en', 'hi', 'or'} else 'en'}"
    triage = run_bystander_triage(
        bystander_text=tri[text_key],
        language=req.language,
        conscious=tri["conscious"],
        visible_bleeding=tri["visible_bleeding"],
        airway_obstructed=tri["airway_obstructed"],
        breathing_rate_bpm=tri["breathing_rate_bpm"],
        patient_image_path=str(ASSETS_DIR / "triage_patient_sample.png"),
    )

    return {
        "scenario": sc,
        "stage1a_pre_crash": stage1a,
        "stage1b_crash_fusion": stage1b,
        "occupant_safety": safety,
        "trauma_routing": routing,
        "alert_dispatch": alert,
        "responder_triage": triage,
    }


@app.get("/api/v1/evaluation/failure-modes")
def api_failure_mode_eval(refresh: bool = False) -> Dict[str, Any]:
    if not refresh and EVAL_JSON_PATH.exists():
        import json
        with open(EVAL_JSON_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return run_benchmark(samples_per_regime=60, save_json=True)


@app.post("/api/v1/er/notify")
def api_er_notify(req: ErNotifyRequest) -> Dict[str, Any]:
    from datetime import datetime, timezone

    existing = next((item for item in ER_DISPATCH_QUEUE if item["dispatch_id"] == req.dispatch_id), None)
    if existing is not None:
        return {"status": "already_queued", "entry": existing}

    entry = {
        **req.model_dump(),
        "er_status": "INCOMING_ALERT",
        "bed_locked": False,
        "ct_bay_prepped": False,
        "neuro_paged": False,
        "blood_reserved": False,
        "notified_at_utc": datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
    }
    ER_DISPATCH_QUEUE.insert(0, entry)
    return {"status": "queued", "entry": entry}


@app.get("/api/v1/er/queue")
def api_er_queue() -> Dict[str, Any]:
    return {
        "queue": ER_DISPATCH_QUEUE,
        "hospitals": load_hospitals(overrides=_merged_hospital_overrides(None)),
        "live_bed_locks": LIVE_HOSPITAL_OVERRIDES,
    }


@app.post("/api/v1/er/lock-bed")
def api_er_lock_bed(req: ErLockBedRequest) -> Dict[str, Any]:
    target_entry = next((item for item in ER_DISPATCH_QUEUE if item["dispatch_id"] == req.dispatch_id), None)
    if target_entry is None:
        raise HTTPException(status_code=404, detail=f"Unknown dispatch_id: {req.dispatch_id}")

    if not target_entry["bed_locked"]:
        current_hospitals = {h["hospital_id"]: h for h in load_hospitals(overrides=_merged_hospital_overrides(None))}
        hosp = current_hospitals.get(req.hospital_id)
        if hosp is None:
            raise HTTPException(status_code=404, detail=f"Unknown hospital_id: {req.hospital_id}")
        avail = int(hosp.get("icu_beds_available", 0))
        LIVE_HOSPITAL_OVERRIDES[req.hospital_id] = {
            **LIVE_HOSPITAL_OVERRIDES.get(req.hospital_id, {}),
            "icu_beds_available": max(0, avail - 1),
        }
        target_entry["bed_locked"] = True
        target_entry["er_status"] = "ER_BAY_LOCKED_AND_PREPPING"
        target_entry["ct_bay_prepped"] = bool(target_entry.get("requires_ct_scan"))
        target_entry["neuro_paged"] = bool(target_entry.get("requires_neurosurgeon"))
        target_entry["blood_reserved"] = bool(target_entry.get("requires_blood_bank"))

    return {
        "entry": target_entry,
        "hospitals": load_hospitals(overrides=_merged_hospital_overrides(None)),
    }


@app.post("/api/v1/er/reset")
def api_er_reset() -> Dict[str, Any]:
    ER_DISPATCH_QUEUE.clear()
    LIVE_HOSPITAL_OVERRIDES.clear()
    return {"status": "reset", "hospitals": load_hospitals()}


FRONTEND_DIST = Path(__file__).resolve().parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_sub = FRONTEND_DIST / "assets"
    if assets_sub.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_sub)), name="frontend_assets")

    @app.get("/{full_path:path}")
    def serve_frontend(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
