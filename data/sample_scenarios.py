"""
Pre-built realistic Indian highway & rural road crash and near-miss scenarios
for RAKSHAK-AI (strictly reproducible offline out of the box).
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, Any, List


SCENARIOS: Dict[str, Dict[str, Any]] = {
    "monsoon_highway_rear_end": {
        "scenario_id": "monsoon_highway_rear_end",
        "title": "Monsoon NH-16 Slippery Rear-End Collision",
        "subtitle": "Heavy rain near Rasulgarh Flyover, Bhubaneswar; budget hatchback hits slowing truck",
        "location_name": "NH-16 Rasulgarh Square, Bhubaneswar, Odisha",
        "lat": 20.2896,
        "lon": 85.8624,
        "environment": {
            "weather": "heavy_rain",
            "lighting": "overcast_day",
            "road_surface": "wet_monsoon_asphalt",
            "visibility_m": 45,
            "network_status": "4G_unstable",
            "camera_occluded": False,
        },
        "vehicle": {
            "vehicle_class": "budget_car_2star",
            "vehicle_label": "Budget Hatchback (2-Star Global NCAP, 2 Airbags)",
            "mass_kg": 960,
            "speed_kmh": 78.0,
            "lead_vehicle_speed_kmh": 18.0,
            "distance_to_lead_m": 16.5,
            "occupant_count": 3,
            "seatbelt_worn": False,
            "helmet_worn": False,
            "airbags_deployed": True,
            "occupant_age_avg": 34,
        },
        "imu_telemetry": {
            "peak_g": 11.4,
            "delta_v_kmh": 46.5,
            "roll_deg": 12.0,
            "pitch_deg": 18.5,
            "impact_duration_ms": 95,
            "post_crash_immobile_s": 18.0,
            "airbag_trigger": True,
        },
        "audio_profile": "severe_crash_wet",
        "frame_profile": "monsoon_rear_end",
        "triage_observation": {
            "bystander_text_en": "Three people inside car, front passenger unconscious, bleeding from forehead, breathing fast.",
            "bystander_text_hi": "कार में तीन लोग हैं, आगे बैठा यात्री बेहोश है, माथे से खून बह रहा है और सांस तेज चल रही है।",
            "bystander_text_or": "ଗାଡ଼ି ଭିତରେ ତିନି ଜଣ ଅଛନ୍ତି, ଆଗ ସିଟ୍ ଯାତ୍ରୀ ଅଚେତ ଅଛନ୍ତି, ମଥାରୁ ରକ୍ତ ବାହାରୁଛି ଓ ନିଶ୍ୱାସ ଜୋରରେ ଚାଲୁଛି।",
            "visible_bleeding": True,
            "conscious": False,
            "breathing_rate_bpm": 28,
            "airway_obstructed": False,
        },
        "expected_outcome": "CONFIRMED_CRASH_HIGH_TRAUMA",
    },
    "night_rural_two_wheeler_rollover": {
        "scenario_id": "night_rural_two_wheeler_rollover",
        "title": "Night Unlit Rural Two-Wheeler Skid & Rollover",
        "subtitle": "Unlit NH-16 service stretch near Pahala; motorcycle skids on gravel/wet patch, 2G dead zone",
        "location_name": "NH-16 Pahala Stretch (Cuttack-Bhubaneswar Corridor)",
        "lat": 20.3418,
        "lon": 85.8812,
        "environment": {
            "weather": "light_rain",
            "lighting": "unlit_night",
            "road_surface": "wet_gravel_shoulder",
            "visibility_m": 22,
            "network_status": "2G_dead_zone",
            "camera_occluded": True,
        },
        "vehicle": {
            "vehicle_class": "two_wheeler",
            "vehicle_label": "150cc Commuter Motorcycle (No ABS)",
            "mass_kg": 215,
            "speed_kmh": 64.0,
            "lead_vehicle_speed_kmh": 0.0,
            "distance_to_lead_m": 11.0,
            "occupant_count": 2,
            "seatbelt_worn": False,
            "helmet_worn": False,
            "airbags_deployed": False,
            "occupant_age_avg": 25,
        },
        "imu_telemetry": {
            "peak_g": 8.9,
            "delta_v_kmh": 39.0,
            "roll_deg": 84.0,
            "pitch_deg": 32.0,
            "impact_duration_ms": 140,
            "post_crash_immobile_s": 25.0,
            "airbag_trigger": False,
        },
        "audio_profile": "two_wheeler_skid_crash",
        "frame_profile": "night_two_wheeler",
        "triage_observation": {
            "bystander_text_en": "Two riders fell off bike on dark highway, one not responding, heavy leg bleeding.",
            "bystander_text_hi": "अंधेरे हाईवे पर बाइक से दो लोग गिर गए, एक जवाब नहीं दे रहा है, पैर से बहुत खून निकल रहा है।",
            "bystander_text_or": "ଅନ୍ଧାର ହାଇୱେରେ ବାଇକ୍‌ରୁ ଦୁଇ ଜଣ ପଡ଼ିଯାଇଛନ୍ତି, ଜଣେ ଉତ୍ତର ଦେଉନାହାନ୍ତି, ଗୋଡ଼ରୁ ପ୍ରଚୁର ରକ୍ତ ବାହାରୁଛି।",
            "visible_bleeding": True,
            "conscious": False,
            "breathing_rate_bpm": 24,
            "airway_obstructed": True,
        },
        "expected_outcome": "CONFIRMED_CRASH_CRITICAL_NEURO",
    },
    "speed_breaker_false_alarm": {
        "scenario_id": "speed_breaker_false_alarm",
        "title": "Unmarked Speed-Breaker Jolt (False Alarm Filter)",
        "subtitle": "Clear afternoon near Khandagiri; 5-star SUV hits unmarked rumble strip/speed breaker at 42 km/h",
        "location_name": "NH-16 Khandagiri Square, Bhubaneswar, Odisha",
        "lat": 20.2569,
        "lon": 85.7792,
        "environment": {
            "weather": "clear",
            "lighting": "clear_day",
            "road_surface": "dry_asphalt",
            "visibility_m": 300,
            "network_status": "4G_good",
            "camera_occluded": False,
        },
        "vehicle": {
            "vehicle_class": "ncap_5star_suv",
            "vehicle_label": "5-Star BNCAP/GNCAP SUV (6 Airbags, ESC)",
            "mass_kg": 1680,
            "speed_kmh": 42.0,
            "lead_vehicle_speed_kmh": 40.0,
            "distance_to_lead_m": 38.0,
            "occupant_count": 2,
            "seatbelt_worn": True,
            "helmet_worn": False,
            "airbags_deployed": False,
            "occupant_age_avg": 38,
        },
        "imu_telemetry": {
            "peak_g": 2.9,
            "delta_v_kmh": 4.2,
            "roll_deg": 4.5,
            "pitch_deg": 9.0,
            "impact_duration_ms": 180,
            "post_crash_immobile_s": 0.0,
            "airbag_trigger": False,
        },
        "audio_profile": "speed_breaker_thud",
        "frame_profile": "clear_day_normal",
        "triage_observation": {
            "bystander_text_en": "False alarm check: vehicle drove over rough speed breaker, occupants safe and moving.",
            "bystander_text_hi": "गलत अलार्म जांच: गाड़ी स्पीड ब्रेकर से गुजरी, सभी यात्री सुरक्षित हैं।",
            "bystander_text_or": "ଭୁଲ୍ ଆଲାର୍ମ ଯାଞ୍ଚ: ଗାଡ଼ି ସ୍ପିଡ୍ ବ୍ରେକର ଉପରେ ଗଲା, ସମସ୍ତ ଯାତ୍ରୀ ସୁରକ୍ଷିତ ଅଛନ୍ତି।",
            "visible_bleeding": False,
            "conscious": True,
            "breathing_rate_bpm": 16,
            "airway_obstructed": False,
        },
        "expected_outcome": "FALSE_ALARM_SUPPRESSED",
    },
    "near_miss_fog_truck_cutin": {
        "scenario_id": "near_miss_fog_truck_cutin",
        "title": "Winter Fog Truck Cut-In Near-Miss (Pre-Crash Alert)",
        "subtitle": "Dense morning mist near Jaydev Vihar; abrupt lane cut-in triggers Stage 1A warning without collision",
        "location_name": "NH-16 Jaydev Vihar Flyover, Bhubaneswar, Odisha",
        "lat": 20.2998,
        "lon": 85.8245,
        "environment": {
            "weather": "fog",
            "lighting": "dawn_mist",
            "road_surface": "damp_asphalt",
            "visibility_m": 55,
            "network_status": "4G_good",
            "camera_occluded": False,
        },
        "vehicle": {
            "vehicle_class": "budget_car_2star",
            "vehicle_label": "Compact Sedan (3-Star NCAP, ABS)",
            "mass_kg": 1120,
            "speed_kmh": 68.0,
            "lead_vehicle_speed_kmh": 34.0,
            "distance_to_lead_m": 15.0,
            "occupant_count": 2,
            "seatbelt_worn": True,
            "helmet_worn": False,
            "airbags_deployed": False,
            "occupant_age_avg": 41,
        },
        "imu_telemetry": {
            "peak_g": 1.6,
            "delta_v_kmh": 9.5,
            "roll_deg": 3.0,
            "pitch_deg": 6.5,
            "impact_duration_ms": 420,
            "post_crash_immobile_s": 0.0,
            "airbag_trigger": False,
        },
        "audio_profile": "horn_and_brake_screech",
        "frame_profile": "fog_truck_cutin",
        "triage_observation": {
            "bystander_text_en": "Hard braking near-miss; driver shaken but no collision or injuries.",
            "bystander_text_hi": "तेज ब्रेक लगने से टक्कर टल गई; चालक घबराया है लेकिन कोई चोट नहीं है।",
            "bystander_text_or": "ଜୋରରେ ବ୍ରେକ୍ ମାରିବାରୁ ଦୁର୍ଘଟଣା ଟଳିଗଲା; ଚାଳକ ଡରିଯାଇଛନ୍ତି କିନ୍ତୁ କୌଣସି ଆଘାତ ନାହିଁ।",
            "visible_bleeding": False,
            "conscious": True,
            "breathing_rate_bpm": 20,
            "airway_obstructed": False,
        },
        "expected_outcome": "PRE_CRASH_WARNING_NO_IMPACT",
    },
}


def list_scenarios() -> List[Dict[str, Any]]:
    """Return scenario summaries for UI dropdowns and API listing."""
    return [
        {
            "scenario_id": s["scenario_id"],
            "title": s["title"],
            "subtitle": s["subtitle"],
            "location_name": s["location_name"],
            "expected_outcome": s["expected_outcome"],
        }
        for s in SCENARIOS.values()
    ]


def get_scenario(scenario_id: str) -> Dict[str, Any]:
    """Return a deep-enough copy of the requested scenario dictionary."""
    if scenario_id not in SCENARIOS:
        raise KeyError(f"Unknown scenario_id: {scenario_id}")
    import copy
    return copy.deepcopy(SCENARIOS[scenario_id])
