"""
RAKSHAK-AI Unified Streamlit Multi-Tab Command Center
Real-time Accident Kinesthetics, Survival & Hospital Allocation Kernel
Road Safety Innovation Challenge & Hackathon 2027 (Theme 3)
"""

from __future__ import annotations

import json
import math
import os
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from PIL import Image, ImageDraw

from core.alert_dispatcher import dispatch_emergency_alert
from core.crash_fusion import evaluate_crash_fusion
from core.occupant_safety import VEHICLE_PROFILES, assess_occupant_safety
from core.pre_crash_risk import assess_pre_crash_risk
from core.responder_triage import run_bystander_triage
from core.trauma_router import load_hospitals, route_ambulance_to_hospital
from data.generate_sample_assets import ASSETS_DIR, ensure_sample_assets
from data.sample_scenarios import get_scenario, list_scenarios
from evaluation.benchmark_failure_modes import OUTPUT_JSON as EVAL_JSON_PATH, run_benchmark

try:
    import folium  # type: ignore
    from streamlit_folium import st_folium  # type: ignore
    HAS_FOLIUM = True
except Exception:
    HAS_FOLIUM = False

load_dotenv()
ensure_sample_assets()

st.set_page_config(
    page_title="RAKSHAK-AI | Emergency Care Command Center",
    page_icon="🚑",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Ensure proper Unicode font rendering for Hindi (Devanagari) and Odia scripts + SANDBOX badge styling
st.markdown(
    """
    <style>
    html, body, [class*="css"], .stMarkdown, .stTextArea textarea, .stAlert {
        font-family: "Inter", "Noto Sans Devanagari", "Noto Sans Oriya", "Kohinoor Devanagari", "Kalinga", sans-serif !important;
    }
    .sandbox-badge {
        display: inline-block;
        padding: 0.22rem 0.65rem;
        border-radius: 0.4rem;
        background-color: #b45309;
        color: #fef3c7;
        font-weight: 700;
        font-size: 0.85rem;
        letter-spacing: 0.04em;
        border: 1px solid #f59e0b;
    }
    .state-badge {
        display: inline-block;
        padding: 0.25rem 0.75rem;
        border-radius: 0.4rem;
        font-weight: 700;
        font-size: 0.9rem;
        letter-spacing: 0.03em;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _draw_bboxes_on_image(img_path: str, objects: List[Dict[str, Any]]) -> Image.Image:
    img = Image.open(img_path).convert("RGB")
    draw = ImageDraw.Draw(img)
    for obj in objects:
        bbox = obj.get("bbox", [])
        if len(bbox) == 4:
            x1, y1, x2, y2 = bbox
            draw.rectangle([x1, y1, x2, y2], outline=(255, 75, 75), width=3)
            label = f"{obj.get('label', 'obj')} ({obj.get('confidence', 0):.2f})"
            draw.text((x1 + 4, max(2, y1 - 14)), label, fill=(255, 220, 80))
    return img


def _load_or_run_eval(force_refresh: bool = False) -> Dict[str, Any]:
    if not force_refresh and EVAL_JSON_PATH.exists():
        with open(EVAL_JSON_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return run_benchmark(samples_per_regime=60, save_json=True)


UI_TEXT: Dict[str, Dict[str, str]] = {
    "en": {
        "sidebar_title": "🚑 RAKSHAK-AI Kernel",
        "sidebar_caption": "NH-16 Bhubaneswar Emergency Care PoC",
        "scenario_label": "Select Built-in Indian Road Scenario",
        "lang_label": "Interface & Triage Language",
        "app_title": "RAKSHAK-AI: Real-time Accident Kinesthetics, Survival & Hospital Allocation Kernel",
        "kpi_risk": "Stage 1A Risk (Calibrated / Physics)",
        "kpi_decision": "Stage 1B Decision",
        "kpi_iss": "Estimated ISS Trauma",
        "kpi_hosp": "Allocated Hospital",
        "kpi_dispatch": "Dispatch Mode",
        "tab1": "1. Stage 1A/1B Detection & Fusion",
        "tab2": "2. Biomechanics & 108 Dispatch",
        "tab3": "3. NH-16 Trauma Router Map",
        "tab4": "4. Multilingual ABCDE Triage",
        "tab5": "5. Honest Failure-Mode Eval",
        "stage1a_hdr": "Stage 1A: Dashcam Vision & Wet-Asphalt Braking Physics",
        "stage1b_hdr": "Stage 1B: Audio Mel-Spectrogram & IMU Sensor Fusion",
    },
    "hi": {
        "sidebar_title": "🚑 रक्षक-एआई (RAKSHAK-AI)",
        "sidebar_caption": "एनएच-16 भुवनेश्वर आपातकालीन सेवा प्रोटोटाइप",
        "scenario_label": "भारतीय सड़क परिदृश्य चुनें",
        "lang_label": "इंटरफ़ेस व ट्राइएज भाषा",
        "app_title": "रक्षक-एआई: रीयल-टाइम दुर्घटना पहचान, ट्रॉमा आकलन व अस्पताल आवंटन प्रणाली",
        "kpi_risk": "चरण 1A टक्कर जोखिम (कैलिब्रेटेड / भौतिकी)",
        "kpi_decision": "चरण 1B निर्णय",
        "kpi_iss": "अनुमानित ISS ट्रॉमा स्कोर",
        "kpi_hosp": "आवंटित अस्पताल",
        "kpi_dispatch": "डिस्पैच स्थिति",
        "tab1": "1. चरण 1A/1B पहचान व फ्यूजन",
        "tab2": "2. बायोमेकैनिक्स व 108 अलर्ट",
        "tab3": "3. NH-16 ट्रॉमा राउटर मानचित्र",
        "tab4": "4. बहुभाषी ABCDE ट्राइएज गाइड",
        "tab5": "5. विफलता-मोड मूल्यांकन (सिंथेटिक)",
        "stage1a_hdr": "चरण 1A: डैशकैम विज़न और गीली सड़क ब्रेकिंग भौतिकी",
        "stage1b_hdr": "चरण 1B: ऑडियो मेल-स्पेक्ट्रोग्राम व IMU सेंसर फ्यूजन",
    },
    "or": {
        "sidebar_title": "🚑 ରକ୍ଷକ-ଏଆଇ (RAKSHAK-AI)",
        "sidebar_caption": "NH-16 ଭୁବନେଶ୍ୱର ଜରୁରୀକାଳୀନ ସେବା PoC",
        "scenario_label": "ଭାରତୀୟ ସଡ଼କ ପରିସ୍ଥିତି ବାଛନ୍ତୁ",
        "lang_label": "ଇଣ୍ଟରଫେସ୍ ଓ ଟ୍ରାଇଏଜ୍ ଭାଷା",
        "app_title": "ରକ୍ଷକ-ଏଆଇ: ରିଅଲ୍-ଟାଇମ୍ ଦୁର୍ଘଟଣା ଚିହ୍ନଟ, ଟ୍ରମା ଆକଳନ ଓ ହସ୍ପିଟାଲ ଆବଣ୍ଟନ",
        "kpi_risk": "ସ୍ତର 1A ଧକ୍କା ବିପଦ (କ୍ୟାଲିବ୍ରେଟେଡ୍ / ଭୌତିକ)",
        "kpi_decision": "ସ୍ତର 1B ନିଷ୍ପତ୍ତି",
        "kpi_iss": "ଆନୁମାନିକ ISS ଟ୍ରମା ସ୍କୋର",
        "kpi_hosp": "ଆବଣ୍ଟିତ ହସ୍ପିଟାଲ",
        "kpi_dispatch": "ଡିସପ୍ୟାଚ୍ ସ୍ଥିତି",
        "tab1": "1. ସ୍ତର 1A/1B ଚିହ୍ନଟ ଓ ଫ୍ୟୁଜନ୍",
        "tab2": "2. ବାୟୋମେକାନିକ୍ସ ଓ 108 ଆଲର୍ଟ",
        "tab3": "3. NH-16 ଟ୍ରମା ରାଉଟର୍ ମାନଚିତ୍ର",
        "tab4": "4. ବହୁଭାଷୀ ABCDE ଟ୍ରାଇଏଜ୍ ଗାଇଡ୍",
        "tab5": "5. ବିଫଳତା-ମୋଡ୍ ମୂଲ୍ୟାଙ୍କନ",
        "stage1a_hdr": "ସ୍ତର 1A: ଡ୍ୟାସକ୍ୟାମ୍ ଭିଜନ୍ ଓ ଓଦା ରାସ୍ତା ବ୍ରେକିଂ ଭୌତିକୀ",
        "stage1b_hdr": "ସ୍ତର 1B: ଅଡିଓ ମେଲ୍-ସ୍ପେକ୍ଟ୍ରୋଗ୍ରାମ୍ ଓ IMU ସେନ୍ସର ଫ୍ୟୁଜନ୍",
    },
}


# ------------------------------------------------------------------------------
# Sidebar Controls
# ------------------------------------------------------------------------------
lang_options = {"en": "English", "hi": "हिन्दी (Hindi)", "or": "ଓଡ଼ିଆ (Odia)"}
selected_lang = st.sidebar.selectbox(
    "Interface & Triage Language / भाषा / ଭାଷା",
    options=list(lang_options.keys()),
    format_func=lambda k: lang_options[k],
)
ui = UI_TEXT.get(selected_lang, UI_TEXT["en"])

st.sidebar.title(ui["sidebar_title"])
st.sidebar.caption(ui["sidebar_caption"])

scenarios = list_scenarios()
scenario_map = {s["scenario_id"]: s["title"] for s in scenarios}
selected_sid = st.sidebar.selectbox(
    ui["scenario_label"],
    options=list(scenario_map.keys()),
    format_func=lambda k: scenario_map[k],
)

st.sidebar.markdown("---")
st.sidebar.subheader("Live Hospital Overrides (Simulation)")
sim_aiims_full = st.sidebar.checkbox("Simulate AIIMS ICU Full (0 beds)", value=False)
sim_care_ct_down = st.sidebar.checkbox("Simulate CARE CT Scanner Offline", value=False)
sim_apollo_no_neuro = st.sidebar.checkbox("Simulate Apollo Neurosurgeon Busy", value=False)

hospital_overrides: Dict[str, Dict[str, Any]] = {}
if sim_aiims_full:
    hospital_overrides["HOSP_AIIMS_BBSR"] = {"icu_beds_available": 0}
if sim_care_ct_down:
    hospital_overrides["HOSP_CARE_BBSR"] = {"ct_scan_available": False}
if sim_apollo_no_neuro:
    hospital_overrides["HOSP_APOLLO_BBSR"] = {"neurosurgeon_on_call": False}

st.sidebar.markdown("---")
st.sidebar.subheader("Optional External Keys")
twilio_ready = bool(os.getenv("TWILIO_ACCOUNT_SID") and os.getenv("TWILIO_AUTH_TOKEN") and os.getenv("TEST_PHONE_NUMBER"))
weather_ready = bool(os.getenv("OPENWEATHER_API_KEY"))
st.sidebar.write(f"Twilio Test SMS: {'🟢 Configured (TEST_PHONE_NUMBER)' if twilio_ready else '🟡 SANDBOX Mode'}")
st.sidebar.write(f"OpenWeatherMap: {'🟢 Configured' if weather_ready else '🟡 Offline Telemetry'}")
st.sidebar.caption("All built-in scenarios & training/benchmark datasets are **synthetic** simulations.")

# ------------------------------------------------------------------------------
# Load Scenario & Allow Interactive Parameter Tweaks + Real Uploads
# ------------------------------------------------------------------------------
sc = get_scenario(selected_sid)
env = sc["environment"]
veh = sc["vehicle"]
imu = sc["imu_telemetry"]
tri = sc["triage_observation"]

default_frame_path = str(ASSETS_DIR / f"{sc['frame_profile']}.png")
default_audio_path = str(ASSETS_DIR / f"{sc['audio_profile']}.wav")
default_imu_csv = str(ASSETS_DIR / f"imu_{sc['scenario_id']}.csv")
default_triage_img = str(ASSETS_DIR / "triage_patient_sample.png")

st.title(ui["app_title"])
st.caption(f"Active Scenario: **{sc['title']}** — {sc['subtitle']} (`{sc['location_name']}`)")

# Interactive overrides in expandable bar so judges can test custom physics or uploads
with st.expander("Customize Telemetry / Upload Real Dashcam, Audio, or IMU CSV", expanded=False):
    c1, c2, c3, c4 = st.columns(4)
    speed_kmh = c1.slider("Ego Speed (km/h)", 0, 140, int(veh["speed_kmh"]))
    lead_speed_kmh = c2.slider("Lead Vehicle Speed (km/h)", 0, 100, int(veh["lead_vehicle_speed_kmh"]))
    distance_m = c3.slider("Distance to Lead (m)", 2, 80, int(veh["distance_to_lead_m"]))
    peak_g_val = c4.slider("IMU Peak G-Force", 0.5, 20.0, float(imu["peak_g"]), step=0.1)

    c5, c6, c7, c8 = st.columns(4)
    weather_sel = c5.selectbox("Weather", ["clear", "light_rain", "heavy_rain", "fog"], index=["clear", "light_rain", "heavy_rain", "fog"].index(env["weather"]))
    surface_sel = c6.selectbox(
        "Road Surface",
        ["dry_asphalt", "damp_asphalt", "wet_monsoon_asphalt", "wet_gravel_shoulder"],
        index=["dry_asphalt", "damp_asphalt", "wet_monsoon_asphalt", "wet_gravel_shoulder"].index(env["road_surface"]),
    )
    veh_class_sel = c7.selectbox(
        "Vehicle Class",
        list(VEHICLE_PROFILES.keys()),
        index=list(VEHICLE_PROFILES.keys()).index(veh["vehicle_class"]),
    )
    network_sel = c8.selectbox(
        "Network Connectivity",
        ["4G_good", "4G_unstable", "3G_weak", "2G_dead_zone"],
        index=["4G_good", "4G_unstable", "3G_weak", "2G_dead_zone"].index(env["network_status"])
        if env["network_status"] in ["4G_good", "4G_unstable", "3G_weak", "2G_dead_zone"]
        else 0,
    )

    u1, u2, u3 = st.columns(3)
    uploaded_frame = u1.file_uploader("Upload Dashcam Frame (PNG/JPG)", type=["png", "jpg", "jpeg"])
    uploaded_audio = u2.file_uploader("Upload Cabin Audio (WAV)", type=["wav"])
    uploaded_imu = u3.file_uploader("Upload 100Hz IMU Log (CSV)", type=["csv"])

# Persist uploaded temp files if provided
temp_cleanup: List[Path] = []
active_frame_path = default_frame_path
active_audio_path = default_audio_path
active_imu_csv: Optional[str] = default_imu_csv

if uploaded_frame is not None:
    tf = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
    tf.write(uploaded_frame.read())
    tf.close()
    active_frame_path = tf.name
    temp_cleanup.append(Path(tf.name))

if uploaded_audio is not None:
    tf = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    tf.write(uploaded_audio.read())
    tf.close()
    active_audio_path = tf.name
    temp_cleanup.append(Path(tf.name))

if uploaded_imu is not None:
    tf = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
    tf.write(uploaded_imu.read())
    tf.close()
    active_imu_csv = tf.name
    temp_cleanup.append(Path(tf.name))

# ------------------------------------------------------------------------------
# Execute Full RAKSHAK-AI Pipeline
# ------------------------------------------------------------------------------
stage1a = assess_pre_crash_risk(
    speed_kmh=speed_kmh,
    lead_vehicle_speed_kmh=lead_speed_kmh,
    distance_to_lead_m=distance_m,
    weather=weather_sel,
    lighting=env["lighting"],
    road_surface=surface_sel,
    visibility_m=env["visibility_m"],
    camera_occluded=env["camera_occluded"] and uploaded_frame is None,
    image_path=active_frame_path,
    lat=sc["lat"],
    lon=sc["lon"],
)

imu_input = dict(imu)
imu_input["peak_g"] = peak_g_val
# Only use scenario CSV if user didn't tweak peak_g away from scenario default or if user uploaded one
use_csv = active_imu_csv if (uploaded_imu is not None or abs(peak_g_val - float(imu["peak_g"])) < 0.05) else None

stage1b = evaluate_crash_fusion(
    imu_telemetry=imu_input,
    audio_path=active_audio_path,
    pre_crash_prob_pct=stage1a["collision_probability_pct"],
    camera_degraded=stage1a["vision"]["camera_degraded"],
    imu_csv_path=use_csv,
)

safety = assess_occupant_safety(
    delta_v_kmh=stage1b["imu_summary"]["delta_v_kmh"],
    peak_g=stage1b["imu_summary"]["peak_g"],
    roll_deg=stage1b["imu_summary"]["roll_deg"],
    vehicle_class=veh_class_sel,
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
    weather=weather_sel,
    hospital_overrides=hospital_overrides or None,
)

rec_hosp = routing["recommended_hospital"]

# ------------------------------------------------------------------------------
# State Machine: MONITORING -> PRE-CRASH WARNING -> CRASH CONFIRMED -> DISPATCHED
# ------------------------------------------------------------------------------
if st.session_state.get("last_scenario_id") != selected_sid:
    st.session_state["last_scenario_id"] = selected_sid
    if stage1b["crash_confirmed"]:
        st.session_state["kernel_state"] = "CRASH CONFIRMED"
        st.session_state["confirm_started_at"] = time.time()
        st.session_state["countdown_cancelled"] = False
    elif stage1a["risk_level"] in {"HIGH", "CRITICAL"}:
        st.session_state["kernel_state"] = "PRE-CRASH WARNING"
        st.session_state["confirm_started_at"] = None
        st.session_state["countdown_cancelled"] = False
    else:
        st.session_state["kernel_state"] = "MONITORING"
        st.session_state["confirm_started_at"] = None
        st.session_state["countdown_cancelled"] = False

kernel_state = st.session_state.get("kernel_state", "MONITORING")
remaining_cancel_s = 0
if kernel_state == "CRASH CONFIRMED":
    started_at = st.session_state.get("confirm_started_at") or time.time()
    st.session_state["confirm_started_at"] = started_at
    elapsed = time.time() - started_at
    remaining_cancel_s = max(0, int(math.ceil(10.0 - elapsed)))
    if remaining_cancel_s <= 0:
        st.session_state["kernel_state"] = "DISPATCHED"
        kernel_state = "DISPATCHED"

effective_dispatch_confirmed = stage1b["crash_confirmed"] and (kernel_state == "DISPATCHED")
alert = dispatch_emergency_alert(
    crash_confirmed=effective_dispatch_confirmed,
    location_name=sc["location_name"],
    lat=sc["lat"],
    lon=sc["lon"],
    vehicle_class=veh_class_sel,
    vehicle_label=VEHICLE_PROFILES[veh_class_sel]["label"],
    occupant_count=veh["occupant_count"],
    trauma_summary=safety,
    hospital_name=rec_hosp["hospital_name"],
    hospital_short=rec_hosp["short_name"],
    eta_minutes=rec_hosp["eta_minutes"],
    network_status=network_sel,
    bleeding_detected=tri["visible_bleeding"],
)

# State Machine & Sandbox Status Bar
state_colors = {
    "MONITORING": ("#1f2937", "#93c5fd"),
    "PRE-CRASH WARNING": ("#78350f", "#fde68a"),
    "CRASH CONFIRMED": ("#7f1d1d", "#fecaca"),
    "DISPATCHED": ("#14532d", "#bbf7d0"),
}
bg_c, fg_c = state_colors.get(kernel_state, ("#1f2937", "#ffffff"))
sm_c1, sm_c2, sm_c3, sm_c4 = st.columns([2.2, 1.3, 1.0, 1.0])
sm_c1.markdown(
    f'<span class="state-badge" style="background:{bg_c};color:{fg_c};">'
    f'STATE: {kernel_state}</span> &nbsp; '
    f'<span class="sandbox-badge">{alert["sandbox_badge"]}</span>',
    unsafe_allow_html=True,
)
if kernel_state == "CRASH CONFIRMED":
    sm_c2.warning(f"Auto-dispatch in **{remaining_cancel_s}s**")
    if sm_c3.button("Cancel (False Alarm)", type="primary"):
        st.session_state["kernel_state"] = "MONITORING"
        st.session_state["confirm_started_at"] = None
        st.session_state["countdown_cancelled"] = True
        st.rerun()
    if sm_c4.button("Dispatch Now"):
        st.session_state["kernel_state"] = "DISPATCHED"
        st.rerun()
else:
    if st.session_state.get("countdown_cancelled"):
        sm_c2.info("Cancelled by occupant -> MONITORING")
    else:
        sm_c2.caption("Pipeline: MONITORING → PRE-CRASH WARNING → CRASH CONFIRMED → DISPATCHED")
    if sm_c3.button("Trigger 10s Countdown"):
        st.session_state["kernel_state"] = "CRASH CONFIRMED"
        st.session_state["confirm_started_at"] = time.time()
        st.session_state["countdown_cancelled"] = False
        st.rerun()
    if sm_c4.button("Reset MONITORING"):
        st.session_state["kernel_state"] = "MONITORING"
        st.session_state["confirm_started_at"] = None
        st.session_state["countdown_cancelled"] = False
        st.rerun()

# Top KPI Summary Strip
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric(
    ui["kpi_risk"],
    f"{stage1a['calibrated_risk_pct']}%",
    f"Physics: {stage1a['physics_baseline_pct']}% | TTC {stage1a['ttc_seconds']}s",
)
k2.metric(ui["kpi_decision"], stage1b["classification"], f"Fusion Conf {stage1b['fused_confidence_pct']}%")
k3.metric(ui["kpi_iss"], f"ISS {safety['iss_score']}", safety["golden_hour_priority"])
k4.metric(ui["kpi_hosp"], rec_hosp["short_name"], f"ETA {rec_hosp['eta_minutes']} min | Score {rec_hosp['readiness_score']}")
k5.metric(ui["kpi_dispatch"], f"[{alert['sandbox_badge']}] {'SENT' if alert['dispatched'] else kernel_state}", alert["dispatch_mode"][:24])

tabs = st.tabs([
    ui["tab1"],
    ui["tab2"],
    ui["tab3"],
    ui["tab4"],
    ui["tab5"],
])

# ------------------------------------------------------------------------------
# TAB 1: Pre-Crash & Multimodal Fusion
# ------------------------------------------------------------------------------
with tabs[0]:
    col_l, col_r = st.columns([1.1, 1.0])
    with col_l:
        st.subheader(ui["stage1a_hdr"])
        if Path(active_frame_path).exists():
            annotated = _draw_bboxes_on_image(active_frame_path, stage1a["vision"]["detected_objects"])
            st.image(annotated, caption=f"Backend: {stage1a['vision']['detector_backend']} | Mean Luma: {stage1a['vision']['mean_luma']} | Degraded: {stage1a['vision']['camera_degraded']}", use_container_width=True)

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Physics Baseline", f"{stage1a['physics_baseline_pct']}%", f"μ = {stage1a['road_friction_mu']}")
        m2.metric("LightGBM Calibrated", f"{stage1a['calibrated_risk_pct']}%", f"Δ {stage1a['lgbm_calibration_delta_pct']:+.1f}%")
        m3.metric("Stopping Distance", f"{stage1a['stopping_distance_m']} m", f"Pure v²/2μg: {stage1a['pure_braking_distance_m']} m")
        m4.metric("Braking Margin", f"{stage1a['braking_margin_m']} m", f"BBox TTC: {stage1a['ttc_bbox_seconds']}s")
        st.info(
            f"Calibrator: **{stage1a['ml_backend']}** ({stage1a['training_data_note']}) | "
            f"Weather Telemetry: `{stage1a['weather_source']}`"
        )

    with col_r:
        st.subheader(ui["stage1b_hdr"])
        if Path(active_audio_path).exists():
            st.audio(active_audio_path)

        af = stage1b["audio_features"]
        mel_df = pd.DataFrame({
            "Mel Band": [f"B{i+1}" for i in range(len(af["mel_bands_mean"]))],
            "Energy (dB)": af["mel_bands_mean"],
        }).set_index("Mel Band")
        st.bar_chart(mel_df, height=170)

        a1, a2, a3 = st.columns(3)
        a1.metric("Audio Crash Prob", f"{stage1b['audio_crash_prob_pct']}%")
        a2.metric("IMU Crash Prob", f"{stage1b['imu_crash_prob_pct']}%")
        a3.metric("Fusion Mode", "Sensor Fallback" if "FALLBACK" in stage1b["fusion_mode"] else "Multimodal")

        if active_imu_csv and Path(active_imu_csv).exists():
            imu_df = pd.read_csv(active_imu_csv).set_index("time_s")[["acc_x_g", "acc_y_g", "acc_z_g"]]
            st.line_chart(imu_df, height=175)

        if stage1b["speed_breaker_filtered"]:
            st.success("Speed-Breaker False-Alarm Filter Triggered: Low-freq vertical thud + continuous speed suppressed SOS.")
        if stage1b.get("phone_drop_filtered"):
            st.success("Phone-Drop False-Alarm Filter Triggered: Brief transient G-spike with continuous vehicle speed suppressed SOS.")

# ------------------------------------------------------------------------------
# TAB 2: Occupant Safety & Alert Dispatcher
# ------------------------------------------------------------------------------
with tabs[1]:
    s_col, d_col = st.columns([1.0, 1.15])
    with s_col:
        st.subheader("Biomechanical Delta-V & AIS/ISS Trauma Model")
        st.write(f"**Vehicle:** {safety['vehicle_label']} ({safety['occupant_count']} occupants)")
        b1, b2, b3 = st.columns(3)
        b1.metric("Delta-V", f"{safety['delta_v_kmh']} km/h")
        b2.metric("Effective Occupant G", f"{safety['effective_occupant_g']} g")
        b3.metric("Specific Energy", f"{safety['specific_energy_kj_per_kg']} kJ/kg")

        ais_df = pd.DataFrame([
            {"Body Region": "Head / Neuro (AIS)", "Score (0-6)": safety["ais_head_neuro"]},
            {"Body Region": "Thorax (AIS)", "Score (0-6)": safety["ais_thorax"]},
            {"Body Region": "Extremities (AIS)", "Score (0-6)": safety["ais_extremities"]},
        ])
        st.dataframe(ais_df, use_container_width=True, hide_index=True)
        st.write(
            f"**Hospital Capability Flags:** CT Scan `{safety['requires_ct_scan']}` | "
            f"Neurosurgeon `{safety['requires_neurosurgeon']}` | Blood Bank `{safety['requires_blood_bank']}`"
        )
        for note in safety["survival_risk_notes"]:
            st.warning(note)

    with d_col:
        st.subheader(f"Automated Voice TTS, Payload & 2G Fallback [{alert['sandbox_badge']}]")
        if alert["is_sandbox"]:
            st.warning("SANDBOX DISPATCH MODE: Real emergency numbers (108/112/911) are NEVER dialed. Twilio runs only with TWILIO_ACCOUNT_SID + matching TEST_PHONE_NUMBER.")
        st.text_area("Emergency Voice TTS Dispatch Script (Simulated)", value=alert["voice_tts_script"], height=120)

        if alert["dispatched"]:
            pkt = alert["packet_2g_160char"]
            st.markdown(f"**2G Rural Dead-Zone Compact Packet (`{alert['packet_2g_length']}/160 chars`):**")
            st.code(pkt, language="text")
            st.markdown("**Delivery Log:**")
            st.dataframe(pd.DataFrame(alert["delivery_log"]), use_container_width=True, hide_index=True)
            with st.expander("Full CAD / WhatsApp JSON Payload"):
                st.json(alert["whatsapp_sms_payload"])
        elif kernel_state == "CRASH CONFIRMED":
            st.info(f"Dispatch pending 10-second cancel countdown ({remaining_cancel_s}s remaining).")
        else:
            st.info("Dispatch suppressed cleanly: no confirmed crash or cancelled by user.")

# ------------------------------------------------------------------------------
# TAB 3: NH-16 Bhubaneswar Multi-Objective Trauma Router
# ------------------------------------------------------------------------------
with tabs[2]:
    st.subheader(f"NH-16 Bhubaneswar Multi-Objective A* Router (`{routing['routing_backend']}`)")
    st.success(routing["selection_rationale"])

    map_col, tbl_col = st.columns([1.15, 1.0])
    with map_col:
        if HAS_FOLIUM:
            m = folium.Map(location=[sc["lat"], sc["lon"]], zoom_start=12, tiles="OpenStreetMap")
            folium.Marker(
                [sc["lat"], sc["lon"]],
                popup=f"CRASH SITE: {sc['location_name']}",
                tooltip="Crash Site",
                icon=folium.Icon(color="red", icon="exclamation-sign"),
            ).add_to(m)

            for h in routing["ranked_hospitals"]:
                is_win = h["hospital_id"] == rec_hosp["hospital_id"]
                color = "green" if is_win else ("blue" if h["trauma_level"] == "Level 1" else "orange")
                popup_txt = (
                    f"<b>{h['short_name']}</b><br>"
                    f"ETA: {h['eta_minutes']} min | Dist: {h['distance_km']} km<br>"
                    f"ICU Beds: {h['icu_beds_available']} | CT: {h['ct_scan_available']} | Neuro: {h['neurosurgeon_on_call']}<br>"
                    f"Readiness: {h['readiness_score']}/100"
                )
                folium.Marker(
                    [h["lat"], h["lon"]],
                    popup=popup_txt,
                    tooltip=f"{h['short_name']} (ETA {h['eta_minutes']}m)",
                    icon=folium.Icon(color=color, icon="plus-sign"),
                ).add_to(m)

            folium.PolyLine(
                rec_hosp["route_coords"],
                color="#0066ff",
                weight=5,
                opacity=0.85,
                tooltip=f"Recommended Route to {rec_hosp['short_name']}",
            ).add_to(m)
            st_folium(m, width=None, height=440, returned_objects=[])
        else:
            st.warning("`folium` / `streamlit-folium` not installed in current Python; displaying route checkpoints below.")
            st.write(" **Route Checkpoints:** " + " → ".join(rec_hosp["checkpoints"]))

    with tbl_col:
        hosp_rows = [
            {
                "Hospital": h["short_name"],
                "ETA (m)": h["eta_minutes"],
                "Dist (km)": h["distance_km"],
                "Level": h["trauma_level"],
                "ICU": h["icu_beds_available"],
                "CT": "✅" if h["ct_scan_available"] else "❌",
                "Neuro": "✅" if h["neurosurgeon_on_call"] else "❌",
                "Readiness": h["readiness_score"],
                "Cost J": h["multi_objective_cost"],
            }
            for h in routing["ranked_hospitals"]
        ]
        st.dataframe(pd.DataFrame(hosp_rows), use_container_width=True, hide_index=True)
        st.caption("Route Path: " + " → ".join(rec_hosp["checkpoints"]))

# ------------------------------------------------------------------------------
# TAB 4: Offline Multilingual ABCDE Bystander Triage Co-Pilot
# ------------------------------------------------------------------------------
with tabs[3]:
    st.caption("Synthetic Simulation Notice: Built-in scene frame & scenarios are synthetic simulations, not real-world crash data.")
    t_left, t_right = st.columns([1.0, 1.1])
    with t_left:
        st.subheader("Bystander Observation & Scene Photo")
        default_txt = tri[f"bystander_text_{selected_lang if selected_lang in {'en', 'hi', 'or'} else 'en'}"]
        bystander_input = st.text_area("Bystander Voice/Text Report (EN / HI / OR)", value=default_txt, height=90)
        tc1, tc2, tc3 = st.columns(3)
        conscious_flag = tc1.checkbox("Victim Conscious?", value=tri["conscious"])
        bleed_flag = tc2.checkbox("Visible Bleeding?", value=tri["visible_bleeding"])
        airway_flag = tc3.checkbox("Airway Blocked?", value=tri["airway_obstructed"])
        bpm_val = st.slider("Estimated Breathing Rate (breaths/min)", 4, 42, int(tri["breathing_rate_bpm"]))

        triage_upload = st.file_uploader("Upload Patient Scene Photo (optional)", type=["png", "jpg", "jpeg"], key="triage_img")
        active_triage_path = default_triage_img
        if triage_upload is not None:
            tf = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
            tf.write(triage_upload.read())
            tf.close()
            active_triage_path = tf.name
            temp_cleanup.append(Path(tf.name))

        if Path(active_triage_path).exists():
            st.warning("⚠️ **Bleeding Detector Notice:** Demonstration only, not medical advice.")
            st.image(active_triage_path, caption="Synthetic Responder Camera Frame for Bleeding ROI Estimation (Demo Only)", width=360)

    triage_res = run_bystander_triage(
        bystander_text=bystander_input,
        language=selected_lang,
        conscious=conscious_flag,
        visible_bleeding=bleed_flag,
        airway_obstructed=airway_flag,
        breathing_rate_bpm=bpm_val,
        patient_image_path=active_triage_path,
    )

    with t_right:
        st.subheader(f"ABCDE Protocol ({triage_res['language_name']})")
        st.warning(f"⚠️ **ABCDE Guide Notice:** {triage_res['medical_disclaimer']}")
        st.metric("Triage Acuity", triage_res["triage_acuity"], f"AVPU: {triage_res['avpu_status']}")
        vis = triage_res["visual_assessment"]
        st.write(
            f"**CV Visual Estimator (`{vis['cv_backend']}` — demonstration only, not medical advice):** "
            f"Hemorrhage Grade `{vis['hemorrhage_grade']}` ({vis['bleeding_area_pct']}% ROI, {vis['wound_clusters']} cluster(s)) | "
            f"Respiration `{vis['respiratory_rate_bpm']} bpm` (`{vis['respiratory_status']}`)"
        )
        for step in triage_res["abcde_steps"]:
            st.info(step)
        st.caption(f"108 English Dispatcher Summary: {triage_res['english_dispatcher_summary']}")

# ------------------------------------------------------------------------------
# TAB 5: Honest Failure-Mode Evaluation
# ------------------------------------------------------------------------------
with tabs[4]:
    st.subheader("Honest Failure-Mode Reporting & Sensor-Fusion Fallbacks (Synthetic Benchmark)")
    st.warning("Results are from a synthetic simulation, not real-world crash data.")
    if st.button("Re-Run Synthetic Failure-Mode Benchmark (240 Episodes)"):
        eval_report = _load_or_run_eval(force_refresh=True)
    else:
        eval_report = _load_or_run_eval(force_refresh=False)

    reg_df = pd.DataFrame(eval_report["regimes"])
    st.dataframe(
        reg_df[[
            "label", "vision_only_recall", "multimodal_precision", "multimodal_recall",
            "multimodal_f1", "false_positive_rate", "mean_latency_ms", "compact_2g_packet_compliance_pct"
        ]],
        use_container_width=True,
        hide_index=True,
    )

    chart_df = reg_df[["label", "vision_only_recall", "multimodal_recall", "multimodal_f1"]].set_index("label")
    st.bar_chart(chart_df, height=280)

    for r in eval_report["regimes"]:
        st.write(f"- **{r['label']}** (`{r['network_mode']}`): {r['known_failure_mode_note']}")

for p in temp_cleanup:
    p.unlink(missing_ok=True)

# Advance 10-second cancel countdown when CRASH CONFIRMED is active
if kernel_state == "CRASH CONFIRMED" and remaining_cancel_s > 0:
    time.sleep(1.0)
    st.rerun()
