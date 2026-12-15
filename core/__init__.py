"""Core RAKSHAK-AI modules for pre-crash risk, crash fusion, biomechanics, alerting, routing, and triage."""

from .pre_crash_risk import assess_pre_crash_risk
from .crash_fusion import evaluate_crash_fusion
from .occupant_safety import assess_occupant_safety
from .alert_dispatcher import dispatch_emergency_alert
from .trauma_router import route_ambulance_to_hospital, load_hospitals
from .responder_triage import run_bystander_triage, estimate_visual_bleeding_and_respiration

__all__ = [
    "assess_pre_crash_risk",
    "evaluate_crash_fusion",
    "assess_occupant_safety",
    "dispatch_emergency_alert",
    "route_ambulance_to_hospital",
    "load_hospitals",
    "run_bystander_triage",
    "estimate_visual_bleeding_and_respiration",
]
