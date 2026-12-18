# RAKSHAK-AI
**Real-time Accident Kinesthetics, Survival & Hospital Allocation Kernel**  
*Road Safety Innovation Challenge and Hackathon 2027 — Theme 3: Emergency Care that Saves Crash Victims*

---

## 1. Overview & Indian Highway Context
**RAKSHAK-AI** is an end-to-end, offline-reproducible emergency intelligence PoC engineered for Indian highways and rural corridors—modeled specifically on **NH-16 near Bhubaneswar, Odisha** (Patrapada / Khandagiri / Baramunda / Jaydev Vihar / Vani Vihar / Rasulgarh / Pahala).

It connects six stages across the Golden Hour:
1. **Stage 1A (`core/pre_crash_risk.py`)**: Dashcam vehicle/obstacle detection (Ultralytics YOLOv8n/v11n when local weights exist, with deterministic OpenCV/Pillow offline vision fallback), wet-asphalt/monsoon road friction ($\mu$), physics-informed Time-to-Collision (TTC) & stopping distance margin, and a LightGBM collision probability classifier (`0–100%`).
2. **Stage 1B (`core/crash_fusion.py`)**: Multimodal post-crash confirmation fusing Mel-spectrogram acoustic impact classification (`librosa` / FFT Mel fallback) with 100 Hz IMU G-force, $\Delta v$, rollover angle, and post-crash immobility—suppressing unmarked speed-breaker false alarms and activating sensor-only fallback at night or under camera occlusion.
3. **Biomechanical Occupant Safety (`core/occupant_safety.py`)**: Maps impact $\Delta v$ kinetic energy and Indian vehicle class safety weighting (unhelmeted two-wheeler vs. 2-star budget hatchback vs. 5-star BNCAP/GNCAP SUV) to **AIS** body-region scores and **Injury Severity Score (ISS)** plus CT/Neurosurgeon/Blood Bank flags.
4. **NH-16 Multi-Objective Trauma Router (`core/trauma_router.py`)**: OSMnx + NetworkX A* router along NH-16 Bhubaneswar balancing weather-adjusted ambulance ETA against real-time **Hospital Trauma Readiness** (Level 1/2 trauma status, ICU beds, 24x7 CT scan, blood bank, and neurosurgeon on-call) across 6 Bhubaneswar hospitals.
5. **108 Alert Dispatcher & 2G Dead-Zone Packet (`core/alert_dispatcher.py`)**: Generates a 108 Voice TTS dispatch script, full CAD/WhatsApp JSON payload (real Twilio SMS if `.env` credentials are set; realistic simulation log by default), and a strict **$\le 160$-character GSM-7 SMS fallback packet** for rural 2G dead zones.
6. **Multilingual ABCDE Bystander Triage Co-Pilot (`core/responder_triage.py`)**: Offline **English, Hindi (`हिन्दी`), and Odia (`ଓଡ଼ିଆ`)** ABCDE bystander instructions paired with an OpenCV/HSV visual bleeding coverage and respiratory distress estimator.

---

## 2. System Architecture

```mermaid
flowchart LR
    A[Dashcam + Weather + Speed] --> B[Stage 1A: Pre-Crash Risk]
    C[Cabin Audio WAV + 100Hz IMU CSV] --> D[Stage 1B: Multimodal Crash Fusion]
    B --> D
    D -->|Speed-Breaker / Near-Miss| E[False Alarm Suppressed]
    D -->|Confirmed Crash| F[Biomechanical Delta-V & ISS Model]
    F --> G[NH-16 Multi-Objective A* Trauma Router]
    F --> H[108 Alert Dispatcher + 160-char 2G SMS]
    G --> H
    I[Bystander EN/HI/OR + Scene Photo] --> J[ABCDE Triage & CV Bleeding Estimator]
```

---

## 3. Repository Structure

```text
rakshak-ai/
├── README.md
├── requirements.txt
├── .env.example
├── app.py                          # Streamlit Fallback Multi-Tab Command Center UI
├── api.py                          # FastAPI REST backend & static SPA server
├── run_local.sh                    # One-command venv + npm build + server launcher
├── frontend/                       # Indian Highway Signage React + Tailwind + @fontsource UI
│   ├── package.json
│   └── src/
│       ├── components/             # HighwaySidebar (KM stones), TopStateStepper, RoadScene
│       └── pages/                  # /monitor, /dispatch, /triage, /benchmarks, /er-console
├── core/
│   ├── __init__.py
│   ├── pre_crash_risk.py           # Stage 1A: Physics Baseline (TTC + v^2/2ug) + LightGBM Calibrator + YOLO
│   ├── crash_fusion.py             # Stage 1B: Mel-spectrogram Audio + IMU G-force/Rollover + False-Alarm Guard
│   ├── occupant_safety.py          # Biomechanical Delta-V + Vehicle Class -> AIS & ISS
│   ├── alert_dispatcher.py         # Sandbox Voice TTS + TEST_PHONE_NUMBER Guard + <=160-char 2G Packet
│   ├── trauma_router.py            # OSMnx + NetworkX Multi-Objective A* NH-16 Router
│   └── responder_triage.py         # Offline EN/HI/OR ABCDE Co-Pilot + CV Bleeding Estimator
├── data/
│   ├── hospitals_nh16.json         # 6 NH-16 Bhubaneswar hospitals (AIIMS, Apollo, SUM, KIMS, CARE, Capital)
│   ├── sample_scenarios.py         # 4 Indian road presets (Monsoon, Night 2W, Speed-Breaker, Fog Near-Miss)
│   └── generate_sample_assets.py   # Auto-generates synthetic WAVs, dashcam/triage PNGs, and IMU CSVs
├── evaluation/
│   └── benchmark_failure_modes.py  # 240-episode Clear/Night/Heavy-Rain/Sensor-Only synthetic benchmark
└── tests/
    └── test_rakshak_pipeline.py    # Pytest suite (phone drop, speed breaker, real crash, routing, sandbox)
```

---

## 4. Setup & Run Instructions

### Prerequisites
- Python **3.12** and Node.js **18+** (`npm`).
- Zero paid API keys required: all scenarios, sample WAV/PNG/CSV assets, routing graph, and evaluation run 100% locally in **SANDBOX** mode (real emergency numbers like `108`/`112`/`911` are never dialed).

### Installation & Build (Primary Highway Signage UI)
```bash
cd rakshak-ai
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python data/generate_sample_assets.py

# Build the offline-font Highway Signage React frontend
cd frontend
npm install
npm run build
cd ..
```

Optional `.env` configuration (only if you want live Twilio test SMS to `TEST_PHONE_NUMBER` or live OpenWeatherMap):
```bash
cp .env.example .env
# Edit .env with TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE, TEST_PHONE_NUMBER, OPENWEATHER_API_KEY
```

### Launch Highway Signage UI + FastAPI Backend (Recommended)
```bash
uvicorn api:app --host 127.0.0.1 --port 8000
# Open Highway Signage UI: http://127.0.0.1:8000/monitor
# Interactive Swagger docs: http://127.0.0.1:8000/docs
```

Or run the full stack (Backend `:8000`, Vite Dev `:5173`, Streamlit fallback `:8501`) with one script:
```bash
./run_local.sh
```

### Run Tests & Failure-Mode Evaluation CLI
```bash
pytest -v
python evaluation/benchmark_failure_modes.py
```

### Optional: Streamlit Fallback UI
```bash
streamlit run app.py
```

---

## 5. Honest Failure-Mode Evaluation Table
Measured across **240 synthetic simulation episodes** (`60` per operating regime, with overlapping low-energy crash vs. pothole/phone-drop/speed-breaker distributions and label noise) generated by `evaluation/benchmark_failure_modes.py` *(results are from a synthetic simulation, not real-world crash data)*:

| Operating Regime | Network Mode | Vision-Only Recall | Multimodal Precision | Multimodal Recall | Multimodal F1 | False Positive Rate | Mean Latency (ms) | 2G ≤160-char Compliance |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Clear Day (Full Multimodal)** | `4G_good` | 0.857 | 0.871 | 0.964 | 0.915 | 0.125 | 95.71 | 100.0% |
| **Night Unlit Rural Highway** | `3G_weak` | 0.357 | 0.821 | 0.821 | 0.821 | 0.156 | 69.31 | 100.0% |
| **Heavy Monsoon Rain (Wet Asphalt)** | `4G_unstable` | 0.677 | 0.931 | 0.871 | 0.900 | 0.069 | 68.57 | 100.0% |
| **Sensor-Only Fallback (Occluded Cam + 2G)** | `2G_dead_zone` | 0.000 | 0.920 | 0.697 | 0.793 | 0.074 | 4.22 | 100.0% |

**Key Engineering Takeaways:**
- **Unlit Rural Night:** Dashcam vision-only recall drops sharply (`35.7%`), while adaptive IMU + Audio Mel-spectrogram sensor fusion recovers **`82.1%` recall** (`F1 = 0.821`).
- **Heavy Monsoon Rain:** Broadband rain noise and severe pothole jolts yield `0.900` F1 (`FPR = 0.069`), while wet friction ($\mu = 0.36$) doubles required stopping distance.
- **2G Dead Zone + Camera Occlusion:** Vision contributes `0%`, yet IMU+Audio consensus sustains `0.920` precision (`F1 = 0.793`) and compresses the entire crash + GPS + ISS + hospital packet into **$\le 160$ GSM-7 characters**.

---

## 6. Dataset & Reference Credits
- **NH-16 Bhubaneswar Hospital & Corridor Coordinates:** OpenStreetMap / public tertiary hospital coordinates along NH-16 Bhubaneswar (AIIMS Sijua, Apollo Gajapati Nagar, IMS & SUM Ghatikia, KIMS Patia, CARE Chandrasekharpur, Capital Hospital Unit-6).
- **Trauma & Biomechanics Standards:** Abbreviated Injury Scale (AIS), Injury Severity Score (ISS), and Global NCAP / Bharat NCAP crashworthiness weighting principles.
- **Pre-hospital Triage:** Standard ABCDE primary survey & AVPU neurological scale adapted for multilingual bystander guidance (English, Hindi, Odia).
