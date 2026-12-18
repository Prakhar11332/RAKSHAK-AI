"""
Offline-Capable Multilingual (English, Hindi, Odia) ABCDE Bystander Triage Co-Pilot
+ OpenCV/Pillow Visual Bleeding & Respiratory Severity Estimator.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from PIL import Image

try:
    import cv2  # type: ignore
    HAS_CV2 = True
except Exception:
    HAS_CV2 = False


TRIAGE_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "en": {
        "language_name": "English",
        "airway_blocked": "A (Airway): Gently tilt chin slightly forward without twisting neck; clear visible mouth obstruction. Do NOT pull off a motorcycle helmet unless the victim is not breathing.",
        "airway_clear": "A (Airway): Airway appears clear. Keep victim flat and avoid unnecessary neck movement.",
        "breathing_abnormal": "B (Breathing): Rapid/distressed breathing detected ({bpm} bpm). Loosen tight collar/belt and monitor chest rise every 30 seconds.",
        "breathing_normal": "B (Breathing): Breathing rate ({bpm} bpm) is within acceptable emergency range; keep monitoring.",
        "bleeding_severe": "C (Circulation/Bleeding): Apply firm, continuous direct pressure on bleeding site with clean cloth for 10+ minutes. Do NOT remove soaked cloth—add layers on top.",
        "bleeding_none": "C (Circulation): No heavy external bleeding reported. Check pulse/skin warmth and keep victim warm.",
        "disability_unconscious": "D (Disability/Neuro): Victim is unresponsive (AVPU: P/U). Place in careful log-roll recovery position ONLY if vomiting/airway risk; otherwise stabilize head & neck inline.",
        "disability_conscious": "D (Disability/Neuro): Victim is responsive (AVPU: A/V). Reassure victim that 108 ambulance is on the way; ask if they have neck pain or numbness.",
        "exposure_protect": "E (Exposure/Scene): Turn on hazard lights, place reflective warning 30m behind crash on NH-16, and prevent crowd from lifting victim improperly.",
        "good_samaritan_shield": "Good Samaritan Law (Sec. 134A, Motor Vehicles Amendment Act): Helpers have zero civil/criminal liability and cannot be forced by police or hospitals to pay bills or stay as witnesses.",
    },
    "hi": {
        "language_name": "हिन्दी (Hindi)",
        "airway_blocked": "A (वायुमार्ग): गर्दन को मोड़े बिना ठोड़ी को हल्का ऊपर उठाएं और मुंह में कोई रुकावट हो तो साफ करें। जब तक सांस न रुके, हेलमेट न उतारें।",
        "airway_clear": "A (वायुमार्ग): सांस का रास्ता साफ है। घायल व्यक्ति को सीधा रखें और गर्दन न हिलाएं।",
        "breathing_abnormal": "B (सांस): तेज/असामान्य सांस ({bpm} प्रति मिनट) दिख रही है। कॉलर या बेल्ट ढीला करें और हर 30 सेकंड में छाती की हलचल देखें।",
        "breathing_normal": "B (सांस): सांस की गति ({bpm} प्रति मिनट) सामान्य सीमा में है; निगरानी जारी रखें।",
        "bleeding_severe": "C (रक्तस्राव): साफ कपड़े से घाव पर लगातार सीधा दबाव डालें (कम से कम 10 मिनट)। भीगा कपड़ा न हटाएं, ऊपर से दूसरा कपड़ा रखें।",
        "bleeding_none": "C (रक्तस्राव): भारी बाहरी खून नहीं दिख रहा है। शरीर को गर्म रखें और नब्ज जांचें।",
        "disability_unconscious": "D (चेतना): घायल व्यक्ति बेहोश है। उल्टी होने पर ही सावधानी से करवट दिलाएं, अन्यथा सिर और गर्दन को बिल्कुल स्थिर रखें।",
        "disability_conscious": "D (चेतना): घायल व्यक्ति होश में है। उन्हें शांत रखें कि 108 एम्बुलेंस आ रही है और गर्दन या कमर में दर्द के बारे में पूछें।",
        "exposure_protect": "E (सुरक्षा): सड़क पर दूसरी गाड़ियों को रोकने के लिए हैजर्ड लाइट जलाएं और भीड़ को घायल को गलत तरीके से उठाने से रोकें।",
        "good_samaritan_shield": "गुड समैरिटन कानून (मोटर वाहन संशोधन अधिनियम धारा 134A): मदद करने वाले नागरिक पर कोई कानूनी या अस्पताल बिल की जिम्मेदारी नहीं होती; पुलिस आपको जबरदस्ती नहीं रोक सकती।",
    },
    "or": {
        "language_name": "ଓଡ଼ିଆ (Odia)",
        "airway_blocked": "A (ଶ୍ୱାସନଳୀ): ବେକ ନ ମୋଡ଼ି ଧୀରେ ଥୋଡ଼ି ଟିକିଏ ଉପରକୁ କରନ୍ତୁ ଓ ପାଟିରେ କିଛି ଅଟକିଥିଲେ ସଫା କରନ୍ତୁ। ନିଶ୍ୱାସ ବନ୍ଦ ନ ହୋଇଥିଲେ ହେଲମେଟ୍ ଖୋଲନ୍ତୁ ନାହିଁ।",
        "airway_clear": "A (ଶ୍ୱାସନଳୀ): ଶ୍ୱାସନଳୀ ସଫା ଅଛି। ଆହତ ବ୍ୟକ୍ତିଙ୍କୁ ସିଧା ରଖନ୍ତୁ ଏବଂ ବେକ ହଲାନ୍ତୁ ନାହିଁ।",
        "breathing_abnormal": "B (ନିଶ୍ୱାସ): ଦ୍ରୁତ ନିଶ୍ୱାସ ({bpm}/ମିନିଟ୍) ଦେଖାଯାଉଛି। କଲାର ବା ବେଲ୍ଟ ଢିଲା କରନ୍ତୁ ଏବଂ ପ୍ରତି ୩୦ ସେକେଣ୍ଡରେ ଛାତିର ଗତି ଦେଖନ୍ତୁ।",
        "breathing_normal": "B (ନିଶ୍ୱାସ): ନିଶ୍ୱାସ ଗତି ({bpm}/ମିନିଟ୍) ସ୍ଥିର ଅଛି; ନଜର ରଖନ୍ତୁ।",
        "bleeding_severe": "C (ରକ୍ତସ୍ରାବ): ସଫା କପଡ଼ା ନେଇ ରକ୍ତ ବାହାରୁଥିବା ସ୍ଥାନରେ ୧୦ ମିନିଟ୍ ଯାଏଁ ସିଧା ଚାପି ଧରନ୍ତୁ। ଭିଜା କପଡ଼ା ନ କାଢ଼ି ତା’ ଉପରେ ଆଉ ଏକ କପଡ଼ା ରଖନ୍ତୁ।",
        "bleeding_none": "C (ରକ୍ତସ୍ରାବ): ପ୍ରଚୁର ବାହ୍ୟ ରକ୍ତସ୍ରାବ ନାହିଁ। ଆହତଙ୍କୁ ଉଷୁମ ରଖନ୍ତୁ।",
        "disability_unconscious": "D (ଚେତନା): ଆହତ ଅଚେତ ଅଛନ୍ତି। ବାନ୍ତି ହେଲେ ହିଁ ସାବଧାନତାର ସହ କଡ଼େଇ ଦିଅନ୍ତୁ, ନଚେତ୍ ମୁଣ୍ଡ ଓ ବେକକୁ ସ୍ଥିର ରଖନ୍ତୁ।",
        "disability_conscious": "D (ଚେତନା): ଆହତ ସଚେତନ ଅଛନ୍ତି। ୧୦୮ ଆମ୍ବୁଲାନ୍ସ ଆସୁଛି ବୋଲି ଆଶ୍ୱାସନା ଦିଅନ୍ତୁ ଏବଂ ବେକ ବା ଅଣ୍ଟାରେ ଯନ୍ତ୍ରଣା ଅଛି କି ପଚାରନ୍ତୁ।",
        "exposure_protect": "E (ସୁରକ୍ଷା): ହାଇୱେରେ ହାଜାର୍ଡ ଲାଇଟ୍ ଜଳାନ୍ତୁ ଏବଂ ଭିଡ଼କୁ ଆହତଙ୍କୁ ଭୁଲ୍ ଭାବରେ ଟେକିବାକୁ ଦିଅନ୍ତୁ ନାହିଁ।",
        "good_samaritan_shield": "ଗୁଡ୍ ସାମାରିଟାନ୍ ଆଇନ (ଧାରା 134A): ଦୁର୍ଘଟଣାଗ୍ରସ୍ତଙ୍କୁ ସାହାଯ୍ୟ କରୁଥିବା ବ୍ୟକ୍ତିଙ୍କ ଉପରେ କୌଣସି ପୋଲିସ୍ ମାମଲା ବା ହସ୍ପିଟାଲ୍ ଖର୍ଚ୍ଚର ଦାୟିତ୍ୱ ନାହିଁ।",
    },
}


def estimate_visual_bleeding_and_respiration(
    image_path: Optional[str] = None,
    reported_breathing_bpm: int = 22,
    visible_bleeding_flag: Optional[bool] = None,
) -> Dict[str, Any]:
    """
    Analyze a patient/scene image (using OpenCV HSV segmentation when installed, or RGB Pillow fallback)
    to estimate active arterial bleeding coverage and classify respiratory distress.
    """
    bleeding_ratio = 0.0
    wound_clusters = 0
    cv_backend = "telemetry_only"

    if image_path and Path(image_path).exists():
        if HAS_CV2:
            bgr = cv2.imread(str(image_path))
            if bgr is not None:
                hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
                mask1 = cv2.inRange(hsv, np.array([0, 95, 65]), np.array([12, 255, 255]))
                mask2 = cv2.inRange(hsv, np.array([165, 95, 65]), np.array([180, 255, 255]))
                red_mask = cv2.bitwise_or(mask1, mask2)
                bleeding_ratio = float(np.mean(red_mask > 0))
                contours, _ = cv2.findContours(red_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                wound_clusters = sum(1 for c in contours if cv2.contourArea(c) > 60)
                cv_backend = "opencv_hsv_bleeding_estimator"
        else:
            arr = np.asarray(Image.open(image_path).convert("RGB"), dtype=np.float32)
            red_mask = (arr[:, :, 0] > 140) & (arr[:, :, 1] < 70) & (arr[:, :, 2] < 70)
            bleeding_ratio = float(np.mean(red_mask))
            wound_clusters = 2 if bleeding_ratio > 0.015 else (1 if bleeding_ratio > 0.003 else 0)
            cv_backend = "pillow_rgb_bleeding_fallback"

    if visible_bleeding_flag and bleeding_ratio < 0.005:
        bleeding_ratio = max(bleeding_ratio, 0.018)
        wound_clusters = max(wound_clusters, 1)

    if bleeding_ratio >= 0.025:
        hemorrhage_grade = "SEVERE_HEMORRHAGE"
    elif bleeding_ratio >= 0.008:
        hemorrhage_grade = "MODERATE_BLEEDING"
    elif bleeding_ratio >= 0.002:
        hemorrhage_grade = "MINOR_ABRASION"
    else:
        hemorrhage_grade = "NONE_DETECTED"

    bpm = int(reported_breathing_bpm)
    if bpm < 10:
        resp_status = "BRADYPNEA_CRITICAL"
    elif bpm > 24:
        resp_status = "TACHYPNEA_DISTRESS"
    else:
        resp_status = "NORMAL_RANGE"

    return {
        "cv_backend": cv_backend,
        "bleeding_area_pct": round(bleeding_ratio * 100.0, 2),
        "wound_clusters": wound_clusters,
        "hemorrhage_grade": hemorrhage_grade,
        "respiratory_rate_bpm": bpm,
        "respiratory_status": resp_status,
        "disclaimer": "Demonstration only, not medical advice.",
    }


def _infer_symptoms_from_text(bystander_text: str) -> Dict[str, Any]:
    """Offline multilingual keyword parser (English, Hindi, Odia + transliterated terms)."""
    txt = bystander_text.lower()
    bleeding_kw = [
        "bleed", "blood", "hemorrhage", "खून", "रक्त", "khoon",
        "ରକ୍ତ", "rakta", "cutting", "wound",
    ]
    unconscious_kw = [
        "unconscious", "not responding", "unresponsive", "fainted", "coma",
        "बेहोश", "जवाब नहीं", "behosh", "ଅଚେତ", "ଉତ୍ତର ଦେଉନାହାନ୍ତି", "acheta",
    ]
    airway_kw = [
        "chok", "airway", "vomit", "gurgling", "सांस अटक", "उल्टी", "ଶ୍ୱାସ ଅଟକି", "ବାନ୍ତି",
    ]
    return {
        "text_bleeding": any(k in txt for k in bleeding_kw),
        "text_unconscious": any(k in txt for k in unconscious_kw),
        "text_airway_risk": any(k in txt for k in airway_kw),
    }


def run_bystander_triage(
    bystander_text: str,
    language: str = "en",
    conscious: Optional[bool] = None,
    visible_bleeding: Optional[bool] = None,
    airway_obstructed: Optional[bool] = None,
    breathing_rate_bpm: int = 20,
    patient_image_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Produce offline multilingual (en/hi/or) ABCDE bystander guidance and visual clinical triage summary.
    """
    lang = language if language in TRIAGE_TEMPLATES else "en"
    tpl = TRIAGE_TEMPLATES[lang]
    inferred = _infer_symptoms_from_text(bystander_text or "")

    is_unconscious = (not conscious) if conscious is not None else inferred["text_unconscious"]
    has_airway_risk = bool(airway_obstructed) or inferred["text_airway_risk"]

    visual = estimate_visual_bleeding_and_respiration(
        image_path=patient_image_path,
        reported_breathing_bpm=breathing_rate_bpm,
        visible_bleeding_flag=visible_bleeding or inferred["text_bleeding"],
    )
    has_bleeding = (
        bool(visible_bleeding)
        or inferred["text_bleeding"]
        or visual["hemorrhage_grade"] in {"MODERATE_BLEEDING", "SEVERE_HEMORRHAGE"}
    )

    steps: List[str] = [
        tpl["airway_blocked"] if has_airway_risk else tpl["airway_clear"],
        (
            tpl["breathing_abnormal"].format(bpm=breathing_rate_bpm)
            if visual["respiratory_status"] != "NORMAL_RANGE"
            else tpl["breathing_normal"].format(bpm=breathing_rate_bpm)
        ),
        tpl["bleeding_severe"] if has_bleeding else tpl["bleeding_none"],
        tpl["disability_unconscious"] if is_unconscious else tpl["disability_conscious"],
        tpl["exposure_protect"],
    ]

    if is_unconscious or has_airway_risk or visual["hemorrhage_grade"] == "SEVERE_HEMORRHAGE":
        triage_acuity = "RED_IMMEDIATE"
    elif has_bleeding or visual["respiratory_status"] != "NORMAL_RANGE":
        triage_acuity = "YELLOW_URGENT"
    else:
        triage_acuity = "GREEN_STABLE"

    return {
        "language": lang,
        "language_name": tpl["language_name"],
        "triage_acuity": triage_acuity,
        "avpu_status": "U (Unresponsive)" if is_unconscious else "A (Alert/Verbal)",
        "airway_risk": has_airway_risk,
        "active_bleeding": has_bleeding,
        "visual_assessment": visual,
        "abcde_steps": steps,
        "good_samaritan_shield": tpl["good_samaritan_shield"],
        "medical_disclaimer": "Demonstration only, not medical advice. Always call 108 / qualified medical personnel.",
        "english_dispatcher_summary": (
            f"Acuity={triage_acuity}, AVPU={'U' if is_unconscious else 'A'}, "
            f"Resp={breathing_rate_bpm} bpm ({visual['respiratory_status']}), "
            f"Hemorrhage={visual['hemorrhage_grade']} ({visual['bleeding_area_pct']}% ROI)."
        ),
    }
