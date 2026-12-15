"""
Automated Emergency Alert & 108 Ambulance Dispatch Module.
Generates Voice TTS scripts, rich SMS/WhatsApp payloads (live Twilio if configured,
interactive simulation log by default), and strict <=160-character 2G dead-zone packets.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

try:
    from twilio.rest import Client as TwilioClient  # type: ignore
    HAS_TWILIO = True
except Exception:
    HAS_TWILIO = False


def build_compact_2g_packet(
    lat: float,
    lon: float,
    location_tag: str,
    vehicle_class: str,
    occupant_count: int,
    iss_score: int,
    requires_neuro: bool,
    bleeding: bool,
    hospital_short: str,
) -> str:
    """
    Construct a deterministic <=160-character ASCII GSM-7 SMS packet for 2G rural dead zones.
    """
    veh_map = {
        "two_wheeler": "2W",
        "auto_rickshaw": "3W",
        "budget_car_2star": "CAR2*",
        "ncap_5star_suv": "SUV5*",
        "commercial_truck": "TRK",
    }
    v_code = veh_map.get(vehicle_class, "VEH")
    loc_clean = "".join(ch for ch in location_tag.replace(" ", "-") if ch.isalnum() or ch in "-/")[:16]
    hosp_clean = "".join(ch for ch in hospital_short.replace(" ", "") if ch.isalnum() or ch == "-")[:14]

    packet = (
        f"RAKSHAK!108 {lat:.4f},{lon:.4f} {loc_clean} "
        f"{v_code} OCC:{occupant_count} ISS:{iss_score} "
        f"NEURO:{'Y' if requires_neuro else 'N'} BLD:{'Y' if bleeding else 'N'} "
        f"HOSP:{hosp_clean}"
    )
    if len(packet) > 160:
        packet = packet[:160]
    return packet


def generate_voice_tts_script(
    location_name: str,
    lat: float,
    lon: float,
    vehicle_label: str,
    occupant_count: int,
    trauma_summary: Dict[str, Any],
    hospital_name: str,
    eta_minutes: float,
) -> str:
    """Generate a structured 108 / Emergency Room Voice TTS dispatch script."""
    iss = trauma_summary.get("iss_score", 0)
    priority = trauma_summary.get("golden_hour_priority", "P1_IMMEDIATE")
    neuro_str = "Suspected traumatic brain or neuro injury; neurosurgeon alert requested." if trauma_summary.get("requires_neurosurgeon") else "No immediate neurosurgical red flag reported."

    return (
        f"Priority {priority} automated crash alert from RAKSHAK-AI. "
        f"Confirmed road crash at {location_name}, GPS {lat:.4f} North, {lon:.4f} East. "
        f"Vehicle involved: {vehicle_label} with {occupant_count} occupant(s). "
        f"Estimated Injury Severity Score {iss}, category {trauma_summary.get('trauma_category', 'SEVERE')}. "
        f"{neuro_str} "
        f"Dispatching 108 ALS ambulance and pre-notifying {hospital_name} emergency bay, "
        f"estimated ambulance transfer time {eta_minutes:.1f} minutes."
    )


def dispatch_emergency_alert(
    crash_confirmed: bool,
    location_name: str,
    lat: float,
    lon: float,
    vehicle_class: str,
    vehicle_label: str,
    occupant_count: int,
    trauma_summary: Dict[str, Any],
    hospital_name: str,
    hospital_short: str,
    eta_minutes: float,
    network_status: str = "4G_good",
    bleeding_detected: bool = False,
) -> Dict[str, Any]:
    """
    Execute multi-channel dispatch (108 ER alert, family SMS/WhatsApp, Voice TTS script,
    and 160-char 2G fallback packet). Uses real Twilio only if env credentials are configured.
    """
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    if not crash_confirmed:
        return {
            "dispatched": False,
            "dispatch_mode": "SUPPRESSED_NO_CONFIRMED_CRASH",
            "timestamp_utc": ts,
            "network_status": network_status,
            "packet_2g_160char": "",
            "packet_2g_length": 0,
            "voice_tts_script": "No crash confirmed. Emergency 108 dispatch suppressed to prevent false alarm fatigue.",
            "whatsapp_sms_payload": {},
            "delivery_log": [
                {
                    "channel": "FUSION_GATE",
                    "status": "SUPPRESSED",
                    "detail": "Event classified as false alarm or pre-crash warning only.",
                    "timestamp_utc": ts,
                }
            ],
        }

    iss_score = int(trauma_summary.get("iss_score", 0))
    requires_neuro = bool(trauma_summary.get("requires_neurosurgeon", False))

    compact_2g = build_compact_2g_packet(
        lat=lat,
        lon=lon,
        location_tag=location_name.split(",")[0],
        vehicle_class=vehicle_class,
        occupant_count=occupant_count,
        iss_score=iss_score,
        requires_neuro=requires_neuro,
        bleeding=bleeding_detected,
        hospital_short=hospital_short,
    )

    tts_script = generate_voice_tts_script(
        location_name=location_name,
        lat=lat,
        lon=lon,
        vehicle_label=vehicle_label,
        occupant_count=occupant_count,
        trauma_summary=trauma_summary,
        hospital_name=hospital_name,
        eta_minutes=eta_minutes,
    )

    rich_payload = {
        "alert_type": "RAKSHAK_108_CRASH_DISPATCH",
        "timestamp_utc": ts,
        "priority": trauma_summary.get("golden_hour_priority", "P1_IMMEDIATE"),
        "coordinates": {"lat": lat, "lon": lon},
        "location_name": location_name,
        "maps_link": f"https://maps.google.com/?q={lat:.5f},{lon:.5f}",
        "vehicle": vehicle_label,
        "occupants": occupant_count,
        "iss_score": iss_score,
        "ais": {
            "head": trauma_summary.get("ais_head_neuro", 0),
            "thorax": trauma_summary.get("ais_thorax", 0),
            "extremities": trauma_summary.get("ais_extremities", 0),
        },
        "hospital_allocated": hospital_name,
        "eta_minutes": round(eta_minutes, 1),
        "needs_ct_scan": trauma_summary.get("requires_ct_scan", False),
        "needs_neurosurgeon": requires_neuro,
        "needs_blood_bank": trauma_summary.get("requires_blood_bank", False),
    }

    sid = os.getenv("TWILIO_ACCOUNT_SID", "").strip()
    token = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
    from_phone = os.getenv("TWILIO_PHONE", "").strip()
    to_phone = os.getenv("EMERGENCY_CONTACT_PHONE", "").strip()

    delivery_log: List[Dict[str, str]] = []
    is_2g_dead_zone = "2G" in network_status or "dead" in network_status.lower()

    if sid and token and from_phone and to_phone and HAS_TWILIO:
        try:
            client = TwilioClient(sid, token)
            body_text = compact_2g if is_2g_dead_zone else (
                f"RAKSHAK-AI 108 ALERT [{rich_payload['priority']}]: {location_name} ({lat:.4f},{lon:.4f}). "
                f"ISS={iss_score}, Occupants={occupant_count}. Target: {hospital_name} (ETA {eta_minutes:.1f}m)."
            )
            msg = client.messages.create(body=body_text, from_=from_phone, to=to_phone)
            dispatch_mode = "TWILIO_LIVE_2G_COMPACT" if is_2g_dead_zone else "TWILIO_LIVE_SMS"
            delivery_log.append(
                {
                    "channel": "TWILIO_SMS",
                    "status": f"SENT (SID: {msg.sid})",
                    "detail": f"Delivered {len(body_text)} chars to {to_phone}",
                    "timestamp_utc": ts,
                }
            )
        except Exception as exc:
            dispatch_mode = "SIMULATED_FALLBACK_AFTER_TWILIO_ERROR"
            delivery_log.append(
                {
                    "channel": "TWILIO_SMS",
                    "status": "FALLBACK_SIMULATED",
                    "detail": f"Twilio call failed ({exc}); fell back to local simulation log.",
                    "timestamp_utc": ts,
                }
            )
    else:
        if is_2g_dead_zone:
            dispatch_mode = "2G_SMS_COMPACT_FALLBACK_SIMULATED"
            delivery_log.append(
                {
                    "channel": "2G_GSM_SMS_GATEWAY",
                    "status": "QUEUED_AND_SENT_SIMULATED",
                    "detail": f"4G/IP packet dropped; transmitted {len(compact_2g)}-char GSM-7 packet in 1 SMS segment.",
                    "timestamp_utc": ts,
                }
            )
        else:
            dispatch_mode = "4G_MULTIMODAL_DISPATCH_SIMULATED"
            delivery_log.append(
                {
                    "channel": "108_ODISHA_CAD_WEBHOOK",
                    "status": "ACKNOWLEDGED_SIMULATED",
                    "detail": f"JSON + Voice TTS script pushed to 108 Control Room & {hospital_short} ER.",
                    "timestamp_utc": ts,
                }
            )
            delivery_log.append(
                {
                    "channel": "WHATSAPP_FAMILY_SOS",
                    "status": "DELIVERED_SIMULATED",
                    "detail": f"Live map pin + hospital destination sent (configure .env Twilio for real SMS).",
                    "timestamp_utc": ts,
                }
            )

    return {
        "dispatched": True,
        "dispatch_mode": dispatch_mode,
        "timestamp_utc": ts,
        "network_status": network_status,
        "packet_2g_160char": compact_2g,
        "packet_2g_length": len(compact_2g),
        "voice_tts_script": tts_script,
        "whatsapp_sms_payload": rich_payload,
        "delivery_log": delivery_log,
    }
