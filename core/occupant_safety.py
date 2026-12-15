"""
Biomechanical Occupant Safety & Trauma Severity Estimator.
Combines Delta-V kinetic energy transfer with Indian vehicle class safety weighting
(2-wheeler vs budget 2-star car vs 5-star NCAP SUV) to estimate AIS & ISS scores.
"""

from __future__ import annotations

import math
from typing import Any, Dict


VEHICLE_PROFILES: Dict[str, Dict[str, Any]] = {
    "two_wheeler": {
        "label": "Two-Wheeler (Motorcycle / Scooter)",
        "structural_protection": 0.18,
        "ejection_risk_base": 0.85,
        "head_vulnerability": 1.55,
    },
    "auto_rickshaw": {
        "label": "Three-Wheeler Auto-Rickshaw",
        "structural_protection": 0.30,
        "ejection_risk_base": 0.65,
        "head_vulnerability": 1.30,
    },
    "budget_car_2star": {
        "label": "Budget Hatchback / Sedan (0-2 Star NCAP)",
        "structural_protection": 0.52,
        "ejection_risk_base": 0.28,
        "head_vulnerability": 1.15,
    },
    "ncap_5star_suv": {
        "label": "5-Star BNCAP / GNCAP Vehicle (6+ Airbags, ESC)",
        "structural_protection": 0.84,
        "ejection_risk_base": 0.06,
        "head_vulnerability": 0.72,
    },
    "commercial_truck": {
        "label": "Commercial LCV / Truck",
        "structural_protection": 0.68,
        "ejection_risk_base": 0.18,
        "head_vulnerability": 0.95,
    },
}


def assess_occupant_safety(
    delta_v_kmh: float,
    peak_g: float,
    roll_deg: float,
    vehicle_class: str = "budget_car_2star",
    occupant_count: int = 1,
    seatbelt_worn: bool = False,
    helmet_worn: bool = False,
    airbags_deployed: bool = False,
    occupant_age_avg: int = 32,
    crash_confirmed: bool = True,
) -> Dict[str, Any]:
    """
    Estimate Abbreviated Injury Scale (AIS) by body region and Injury Severity Score (ISS).
    """
    profile = VEHICLE_PROFILES.get(vehicle_class, VEHICLE_PROFILES["budget_car_2star"])

    if not crash_confirmed and delta_v_kmh < 12.0:
        return {
            "vehicle_class": vehicle_class,
            "vehicle_label": profile["label"],
            "delta_v_kmh": round(delta_v_kmh, 1),
            "specific_energy_kj_per_kg": 0.0,
            "effective_occupant_g": round(peak_g * 0.4, 2),
            "ais_head_neuro": 0,
            "ais_thorax": 0,
            "ais_extremities": 0,
            "iss_score": 0,
            "trauma_category": "NONE_UNINJURED",
            "golden_hour_priority": "P0_NONE",
            "requires_neurosurgeon": False,
            "requires_ct_scan": False,
            "requires_blood_bank": False,
            "occupant_count": occupant_count,
            "survival_risk_notes": ["No high-energy collision confirmed; occupant trauma minimal."],
        }

    dv_ms = max(0.0, float(delta_v_kmh)) / 3.6
    # Specific kinetic energy in kJ/kg = 0.5 * v^2 / 1000
    specific_energy_kj_kg = 0.5 * (dv_ms ** 2) / 1000.0

    # Restraint & airbag protection factor
    restraint_factor = 1.0
    if vehicle_class == "two_wheeler":
        restraint_factor *= 0.62 if helmet_worn else 1.48
    else:
        restraint_factor *= 0.65 if seatbelt_worn else 1.32
        if airbags_deployed:
            restraint_factor *= 0.78

    rollover_penalty = 1.35 if roll_deg >= 45.0 else (1.12 if roll_deg >= 20.0 else 1.0)
    age_factor = 1.18 if occupant_age_avg >= 60 or occupant_age_avg <= 8 else 1.0

    structural_attenuation = 1.0 - (0.58 * profile["structural_protection"])
    effective_g = peak_g * structural_attenuation * restraint_factor * rollover_penalty

    # Severity index normalized roughly to 0..10
    severity_idx = (
        (dv_ms / 4.2) * structural_attenuation * restraint_factor * rollover_penalty * age_factor
        + 0.14 * max(0.0, effective_g - 3.0)
    )

    head_idx = severity_idx * profile["head_vulnerability"] * (0.55 if (vehicle_class == "two_wheeler" and helmet_worn) else 1.0)
    thorax_idx = severity_idx * (0.78 if seatbelt_worn else 1.15)
    extremity_idx = severity_idx * (1.28 if vehicle_class == "two_wheeler" else 0.90)

    def _to_ais(val: float) -> int:
        if val < 0.7:
            return 0
        if val < 1.5:
            return 1
        if val < 2.6:
            return 2
        if val < 4.0:
            return 3
        if val < 5.6:
            return 4
        return 5

    ais_head = _to_ais(head_idx)
    ais_thorax = _to_ais(thorax_idx)
    ais_ext = _to_ais(extremity_idx)

    # Standard ISS = sum of squares of the 3 highest AIS body regions (capped at 75)
    iss_score = min(75, ais_head ** 2 + ais_thorax ** 2 + ais_ext ** 2)

    if iss_score >= 25 or ais_head >= 4:
        trauma_cat = "CRITICAL_POLYTRAUMA"
        priority = "P1_IMMEDIATE"
    elif iss_score >= 16 or ais_head >= 3:
        trauma_cat = "SEVERE_TRAUMA"
        priority = "P1_IMMEDIATE"
    elif iss_score >= 9:
        trauma_cat = "MODERATE_TRAUMA"
        priority = "P2_URGENT"
    else:
        trauma_cat = "MINOR_TRAUMA"
        priority = "P3_DELAYED"

    requires_neuro = ais_head >= 3 or (vehicle_class == "two_wheeler" and not helmet_worn and delta_v_kmh >= 25.0)
    requires_ct = ais_head >= 2 or iss_score >= 9
    requires_blood = iss_score >= 16 or ais_thorax >= 3 or ais_ext >= 3

    notes = []
    if vehicle_class == "two_wheeler" and not helmet_worn:
        notes.append("Unhelmeted two-wheeler impact: elevated TBI / intracranial bleed risk.")
    if vehicle_class != "two_wheeler" and not seatbelt_worn:
        notes.append("Unbelted occupant: secondary cabin / windshield impact penalty applied.")
    if roll_deg >= 45.0:
        notes.append(f"High rollover angle ({roll_deg:.0f} deg): suspect cervical spine & ejection trauma.")
    if not notes:
        notes.append("Restraints/safety cage mitigated peak deceleration energy transfer.")

    return {
        "vehicle_class": vehicle_class,
        "vehicle_label": profile["label"],
        "delta_v_kmh": round(delta_v_kmh, 1),
        "specific_energy_kj_per_kg": round(specific_energy_kj_kg, 3),
        "effective_occupant_g": round(effective_g, 2),
        "ais_head_neuro": ais_head,
        "ais_thorax": ais_thorax,
        "ais_extremities": ais_ext,
        "iss_score": iss_score,
        "trauma_category": trauma_cat,
        "golden_hour_priority": priority,
        "requires_neurosurgeon": requires_neuro,
        "requires_ct_scan": requires_ct,
        "requires_blood_bank": requires_blood,
        "occupant_count": occupant_count,
        "survival_risk_notes": notes,
    }
