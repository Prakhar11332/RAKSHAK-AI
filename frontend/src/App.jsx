import React, { useEffect, useState } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { api } from './apiClient.js'
import HighwaySidebar from './components/HighwaySidebar.jsx'
import TopStateStepper from './components/TopStateStepper.jsx'
import MonitorPage from './pages/MonitorPage.jsx'
import DispatchPage from './pages/DispatchPage.jsx'
import TriagePage from './pages/TriagePage.jsx'
import BenchmarksPage from './pages/BenchmarksPage.jsx'
import ErConsolePage from './pages/ErConsolePage.jsx'
import { playCrashImpactChime, playPreCrashAlarm } from './utils/audioAlerts.js'

export default function App() {
  const [scenarios, setScenarios] = useState([])
  const [selectedScenarioId, setSelectedScenarioId] = useState('monsoon_highway_rear_end')
  const [language, setLanguage] = useState('en')
  const [trafficMode, setTrafficMode] = useState('free_flow')
  const [audioEnabled, setAudioEnabled] = useState(true)
  const [erQueueCount, setErQueueCount] = useState(0)
  const [hospitalFlags, setHospitalFlags] = useState({
    aiims_icu_full: false,
    care_ct_down: false,
    apollo_no_neuro: false,
  })

  const [pipeline, setPipeline] = useState(null)
  const [overrides, setOverrides] = useState(null)
  const [error, setError] = useState('')

  // State Machine: MONITORING -> PRE-CRASH WARNING -> CRASH CONFIRMED -> DISPATCHED
  const [kernelState, setKernelState] = useState('MONITORING')
  const [remainingSeconds, setRemainingSeconds] = useState(10)

  function buildHospitalOverrides(flags) {
    const out = {}
    if (flags.aiims_icu_full) out.HOSP_AIIMS_BBSR = { icu_beds_available: 0 }
    if (flags.care_ct_down) out.HOSP_CARE_BBSR = { ct_scan_available: false }
    if (flags.apollo_no_neuro) out.HOSP_APOLLO_BBSR = { neurosurgeon_on_call: false }
    return Object.keys(out).length ? out : null
  }

  function refreshErCount() {
    api
      .getErQueue()
      .then((res) => setErQueueCount((res.queue || []).filter((i) => !i.bed_locked).length))
      .catch(() => {})
  }

  useEffect(() => {
    api.getScenarios().then(setScenarios).catch((err) => setError(err.message))
    refreshErCount()
  }, [])

  function loadScenarioPipeline(preserveState = false) {
    api
      .runPipeline({
        scenario_id: selectedScenarioId,
        language,
        traffic_mode: trafficMode,
        hospital_overrides: buildHospitalOverrides(hospitalFlags),
      })
      .then((res) => {
        setPipeline(res)
        setOverrides({
          speed_kmh: res.scenario.vehicle.speed_kmh,
          lead_vehicle_speed_kmh: res.scenario.vehicle.lead_vehicle_speed_kmh,
          distance_to_lead_m: res.scenario.vehicle.distance_to_lead_m,
          peak_g: res.scenario.imu_telemetry.peak_g,
          weather: res.scenario.environment.weather,
          road_surface: res.scenario.environment.road_surface,
          vehicle_class: res.scenario.vehicle.vehicle_class,
        })
        if (!preserveState) {
          if (res.stage1b_crash_fusion.crash_confirmed) {
            setKernelState('CRASH CONFIRMED')
            setRemainingSeconds(10)
          } else if (['HIGH', 'CRITICAL'].includes(res.stage1a_pre_crash.risk_level)) {
            setKernelState('PRE-CRASH WARNING')
            setRemainingSeconds(10)
          } else {
            setKernelState('MONITORING')
            setRemainingSeconds(10)
          }
        }
      })
      .catch((err) => setError(err.message))
  }

  useEffect(() => {
    loadScenarioPipeline(false)
  }, [selectedScenarioId])

  useEffect(() => {
    if (pipeline) loadScenarioPipeline(true)
  }, [hospitalFlags, trafficMode])

  // Audio cue on state transitions
  useEffect(() => {
    if (kernelState === 'PRE-CRASH WARNING') {
      playPreCrashAlarm(audioEnabled)
    } else if (kernelState === 'CRASH CONFIRMED') {
      playCrashImpactChime(audioEnabled)
    }
  }, [kernelState, audioEnabled])

  // 10-second cancel countdown timer
  useEffect(() => {
    if (kernelState !== 'CRASH CONFIRMED') return undefined
    const timer = setInterval(() => {
      setRemainingSeconds((prev) => {
        if (prev <= 1) {
          setKernelState('DISPATCHED')
          return 0
        }
        return prev - 1
      })
    }, 1000)
    return () => clearInterval(timer)
  }, [kernelState])

  async function recomputeWithOverrides(nextOverrides, customImu = null) {
    if (!pipeline) return
    const sc = pipeline.scenario
    const env = sc.environment
    const veh = sc.vehicle

    const s1a = await api.predictRisk({
      speed_kmh: nextOverrides.speed_kmh,
      lead_vehicle_speed_kmh: nextOverrides.lead_vehicle_speed_kmh,
      distance_to_lead_m: nextOverrides.distance_to_lead_m,
      weather: nextOverrides.weather,
      lighting: env.lighting,
      road_surface: nextOverrides.road_surface,
      visibility_m: env.visibility_m,
      camera_occluded: env.camera_occluded,
      sample_frame_name: `${sc.frame_profile}.png`,
      lat: sc.lat,
      lon: sc.lon,
    })

    const imuPayload = customImu || {
      peak_g: nextOverrides.peak_g,
      delta_v_kmh:
        Math.abs(nextOverrides.peak_g - sc.imu_telemetry.peak_g) < 0.2
          ? sc.imu_telemetry.delta_v_kmh
          : Math.max(0, nextOverrides.peak_g * 3.8),
      roll_deg: sc.imu_telemetry.roll_deg,
      pitch_deg: sc.imu_telemetry.pitch_deg,
      post_crash_immobile_s: nextOverrides.peak_g >= 6.0 ? sc.imu_telemetry.post_crash_immobile_s : 0.0,
      impact_duration_ms: sc.imu_telemetry.impact_duration_ms ?? 95.0,
      airbag_trigger: nextOverrides.peak_g >= 8.5 && sc.imu_telemetry.airbag_trigger,
      pre_crash_prob_pct: s1a.calibrated_risk_pct,
      camera_degraded: s1a.vision.camera_degraded,
      sample_audio_name: `${sc.audio_profile}.wav`,
    }

    const s1b = await api.detectCrash(imuPayload)

    const saf = await api.assessSafety({
      delta_v_kmh: s1b.imu_summary.delta_v_kmh,
      peak_g: s1b.imu_summary.peak_g,
      roll_deg: s1b.imu_summary.roll_deg,
      vehicle_class: nextOverrides.vehicle_class,
      occupant_count: veh.occupant_count,
      seatbelt_worn: veh.seatbelt_worn,
      helmet_worn: veh.helmet_worn,
      airbags_deployed: veh.airbags_deployed,
      occupant_age_avg: veh.occupant_age_avg,
      crash_confirmed: s1b.crash_confirmed,
    })

    const rt = await api.routeAmbulance({
      crash_lat: sc.lat,
      crash_lon: sc.lon,
      iss_score: saf.iss_score,
      requires_neurosurgeon: saf.requires_neurosurgeon,
      requires_ct_scan: saf.requires_ct_scan,
      requires_blood_bank: saf.requires_blood_bank,
      weather: nextOverrides.weather,
      traffic_mode: trafficMode,
      hospital_overrides: buildHospitalOverrides(hospitalFlags),
    })

    const rec = rt.recommended_hospital
    const al = await api.dispatchAlert({
      crash_confirmed: s1b.crash_confirmed && kernelState === 'DISPATCHED',
      location_name: sc.location_name,
      lat: sc.lat,
      lon: sc.lon,
      vehicle_class: nextOverrides.vehicle_class,
      vehicle_label: saf.vehicle_label,
      occupant_count: veh.occupant_count,
      trauma_summary: saf,
      hospital_name: rec.hospital_name,
      hospital_short: rec.short_name,
      eta_minutes: rec.eta_minutes,
      network_status: env.network_status,
      bleeding_detected: sc.triage_observation.visible_bleeding,
    })

    setPipeline((prev) => ({
      ...prev,
      stage1a_pre_crash: s1a,
      stage1b_crash_fusion: s1b,
      occupant_safety: saf,
      trauma_routing: rt,
      alert_dispatch: al,
    }))
  }

  function handleOverrideChange(key, value) {
    const next = { ...overrides, [key]: value }
    setOverrides(next)
    recomputeWithOverrides(next).catch((err) => setError(err.message))
  }

  function handleTriggerPhoneDrop() {
    if (!overrides) return
    const next = { ...overrides, peak_g: 8.4 }
    setOverrides(next)
    setKernelState('MONITORING')
    recomputeWithOverrides(next, {
      peak_g: 8.4,
      delta_v_kmh: 1.8,
      roll_deg: 24.0,
      pitch_deg: 12.0,
      post_crash_immobile_s: 0.0,
      impact_duration_ms: 22.0,
      airbag_trigger: false,
      pre_crash_prob_pct: 18.0,
      camera_degraded: false,
      sample_audio_name: 'speed_breaker_thud.wav',
    }).catch((err) => setError(err.message))
  }

  function handleUploadResult(stageKey, result) {
    setPipeline((prev) => {
      if (!prev) return prev
      if (stageKey === 'stage1a') return { ...prev, stage1a_pre_crash: result }
      if (stageKey === 'stage1b') return { ...prev, stage1b_crash_fusion: result }
      return prev
    })
  }

  // Sync alert dispatch & push incoming pre-arrival alert to ER Console when DISPATCHED
  useEffect(() => {
    if (!pipeline) return
    const sc = pipeline.scenario
    const saf = pipeline.occupant_safety
    const rec = pipeline.trauma_routing.recommended_hospital
    const shouldDispatch = pipeline.stage1b_crash_fusion.crash_confirmed && kernelState === 'DISPATCHED'

    api
      .dispatchAlert({
        crash_confirmed: shouldDispatch,
        location_name: sc.location_name,
        lat: sc.lat,
        lon: sc.lon,
        vehicle_class: overrides?.vehicle_class || sc.vehicle.vehicle_class,
        vehicle_label: saf.vehicle_label,
        occupant_count: sc.vehicle.occupant_count,
        trauma_summary: saf,
        hospital_name: rec.hospital_name,
        hospital_short: rec.short_name,
        eta_minutes: rec.eta_minutes,
        network_status: sc.environment.network_status,
        bleeding_detected: sc.triage_observation.visible_bleeding,
      })
      .then((al) => {
        setPipeline((prev) => (prev ? { ...prev, alert_dispatch: al } : prev))
      })
      .catch(() => {})

    if (shouldDispatch) {
      const dispatchId = `${sc.scenario_id}_${rec.hospital_id}`
      api
        .notifyEr({
          dispatch_id: dispatchId,
          hospital_id: rec.hospital_id,
          hospital_name: rec.short_name,
          location_name: sc.location_name,
          eta_minutes: rec.eta_minutes,
          iss_score: saf.iss_score,
          priority: saf.golden_hour_priority,
          requires_ct_scan: saf.requires_ct_scan,
          requires_neurosurgeon: saf.requires_neurosurgeon,
          requires_blood_bank: saf.requires_blood_bank,
          occupant_count: sc.vehicle.occupant_count,
          vehicle_label: saf.vehicle_label,
        })
        .then(() => refreshErCount())
        .catch(() => {})
    }
  }, [kernelState])

  if (error) {
    return (
      <div className="asphalt-surface p-8">
        <div className="sign-board-red p-5 max-w-xl mx-auto">
          <h1 className="sign-label text-lg">API CONNECTION ERROR</h1>
          <p className="data-mono text-xs mt-2">{error}</p>
          <p className="text-xs mt-2">Ensure FastAPI backend is running: uvicorn api:app --port 8000</p>
        </div>
      </div>
    )
  }

  if (!pipeline || !overrides) {
    return (
      <div className="asphalt-surface flex items-center justify-center min-h-screen">
        <div className="sign-board-green px-6 py-4 sign-label text-sm">
          LOADING NH-16 TELEMETRY KERNEL...
        </div>
      </div>
    )
  }

  return (
    <div className="asphalt-surface flex flex-col lg:flex-row">
      <HighwaySidebar
        scenarios={scenarios}
        selectedScenarioId={selectedScenarioId}
        onSelectScenario={setSelectedScenarioId}
        language={language}
        onChangeLanguage={setLanguage}
        trafficMode={trafficMode}
        onChangeTrafficMode={setTrafficMode}
        audioEnabled={audioEnabled}
        onToggleAudio={() => setAudioEnabled((v) => !v)}
        erQueueCount={erQueueCount}
        hospitalOverrides={hospitalFlags}
        onToggleOverride={(key) =>
          setHospitalFlags((prev) => ({ ...prev, [key]: !prev[key] }))
        }
      />

      <div className="flex-1 min-w-0 flex flex-col">
        <TopStateStepper
          kernelState={kernelState}
          remainingSeconds={remainingSeconds}
          isSandbox={pipeline.alert_dispatch.is_sandbox}
          onCancelCountdown={() => {
            setKernelState('MONITORING')
            setRemainingSeconds(10)
          }}
          onDispatchNow={() => {
            setKernelState('DISPATCHED')
            setRemainingSeconds(0)
          }}
          onTriggerCountdown={() => {
            setKernelState('CRASH CONFIRMED')
            setRemainingSeconds(10)
          }}
          onResetMonitoring={() => {
            setKernelState('MONITORING')
            setRemainingSeconds(10)
          }}
        />

        <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Routes>
            <Route path="/" element={<Navigate to="/monitor" replace />} />
            <Route
              path="/monitor"
              element={
                <MonitorPage
                  scenario={pipeline.scenario}
                  stage1a={pipeline.stage1a_pre_crash}
                  stage1b={pipeline.stage1b_crash_fusion}
                  kernelState={kernelState}
                  overrides={overrides}
                  onOverrideChange={handleOverrideChange}
                  onUploadResult={handleUploadResult}
                  onTriggerPhoneDrop={handleTriggerPhoneDrop}
                />
              }
            />
            <Route
              path="/dispatch"
              element={
                <DispatchPage
                  routing={pipeline.trauma_routing}
                  safety={pipeline.occupant_safety}
                  alert={pipeline.alert_dispatch}
                  scenario={pipeline.scenario}
                />
              }
            />
            <Route
              path="/triage"
              element={
                <TriagePage scenario={pipeline.scenario} language={language} />
              }
            />
            <Route path="/benchmarks" element={<BenchmarksPage />} />
            <Route
              path="/er-console"
              element={
                <ErConsolePage
                  audioEnabled={audioEnabled}
                  onBedStateChanged={() => {
                    refreshErCount()
                    loadScenarioPipeline(true)
                  }}
                />
              }
            />
            <Route path="*" element={<Navigate to="/monitor" replace />} />
          </Routes>
        </main>
      </div>
    </div>
  )
}
