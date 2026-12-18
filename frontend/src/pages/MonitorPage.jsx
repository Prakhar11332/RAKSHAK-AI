import React, { useState } from 'react'
import RoadScene from '../components/RoadScene.jsx'
import { api } from '../apiClient.js'

const SCENARIO_HAZARD_MAP = {
  monsoon_highway_rear_end: 'truck',
  night_rural_two_wheeler_rollover: 'two_wheeler',
  speed_breaker_false_alarm: 'car',
  near_miss_fog_truck_cutin: 'truck',
}

export default function MonitorPage({
  scenario,
  stage1a,
  stage1b,
  kernelState,
  overrides,
  onOverrideChange,
  onUploadResult,
  onTriggerPhoneDrop,
}) {
  const [hazardOverride, setHazardOverride] = useState(null)
  const [uploadStatus, setUploadStatus] = useState('')

  const env = scenario.environment
  const veh = scenario.vehicle

  const effectiveHazard =
    hazardOverride || SCENARIO_HAZARD_MAP[scenario.scenario_id] || 'truck'

  const falseAlarmType = stage1b.speed_breaker_filtered
    ? 'speed_breaker'
    : stage1b.phone_drop_filtered
    ? 'phone_drop'
    : null

  async function handleDashcamUpload(e) {
    const file = e.target.files?.[0]
    if (!file) return
    setUploadStatus('Analyzing uploaded dashcam frame...')
    try {
      const fd = new FormData()
      fd.append('file', file)
      fd.append('speed_kmh', String(overrides.speed_kmh))
      fd.append('lead_vehicle_speed_kmh', String(overrides.lead_vehicle_speed_kmh))
      fd.append('distance_to_lead_m', String(overrides.distance_to_lead_m))
      fd.append('weather', overrides.weather)
      fd.append('lighting', env.lighting)
      fd.append('road_surface', overrides.road_surface)
      fd.append('visibility_m', String(env.visibility_m))
      const res = await api.predictRiskUpload(fd)
      onUploadResult('stage1a', res)
      setUploadStatus(`Frame analyzed (${res.vision.detector_backend})`)
    } catch (err) {
      setUploadStatus(`Frame upload failed: ${err.message}`)
    }
  }

  async function handleFusionUpload(e, kind) {
    const file = e.target.files?.[0]
    if (!file) return
    setUploadStatus(`Analyzing uploaded ${kind} file...`)
    try {
      const fd = new FormData()
      fd.append(kind === 'audio' ? 'audio_file' : 'imu_csv', file)
      fd.append('peak_g', String(overrides.peak_g))
      fd.append('delta_v_kmh', String(scenario.imu_telemetry.delta_v_kmh))
      fd.append('roll_deg', String(scenario.imu_telemetry.roll_deg))
      fd.append('post_crash_immobile_s', String(scenario.imu_telemetry.post_crash_immobile_s))
      fd.append('airbag_trigger', String(scenario.imu_telemetry.airbag_trigger))
      fd.append('pre_crash_prob_pct', String(stage1a.calibrated_risk_pct))
      fd.append('camera_degraded', String(stage1a.vision.camera_degraded))
      const res = await api.detectCrashUpload(fd)
      onUploadResult('stage1b', res)
      setUploadStatus(`${kind.toUpperCase()} fused (${res.classification})`)
    } catch (err) {
      setUploadStatus(`Upload failed: ${err.message}`)
    }
  }

  return (
    <div className="space-y-6">
      {/* Scenario Title Header */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-3">
        <div>
          <span className="sign-label text-xs text-centreyellow">KM 1 • REAL-TIME TELEMETRY &amp; VISION</span>
          <h2 className="sign-label text-2xl text-lane mt-1">{scenario.title}</h2>
          <p className="text-sm text-lane/75 mt-0.5">{scenario.subtitle}</p>
        </div>
        <div className="sign-panel px-3.5 py-2 data-mono text-xs text-lane/85">
          {scenario.location_name} ({scenario.lat.toFixed(4)}, {scenario.lon.toFixed(4)})
        </div>
      </div>

      {/* Hero Dynamic SVG RoadScene */}
      <RoadScene
        speedKmh={overrides.speed_kmh}
        ttcSeconds={stage1a.ttc_seconds}
        riskPct={stage1a.calibrated_risk_pct}
        crashConfirmed={kernelState === 'CRASH CONFIRMED' || kernelState === 'DISPATCHED'}
        falseAlarmType={falseAlarmType}
        weather={overrides.weather}
        lighting={env.lighting}
        vehicleClass={overrides.vehicle_class}
        hazardKind={effectiveHazard}
        peakG={stage1b.imu_summary.peak_g}
      />

      {/* Key Highway Gauge Signboards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="sign-panel p-4">
          <div className="sign-label text-[11px] text-lane/70">Physics Baseline (Primary)</div>
          <div className="gauge-num text-4xl font-bold text-centreyellow mt-1">
            {stage1a.physics_baseline_pct}%
          </div>
          <div className="data-mono text-xs text-lane/80 mt-2">
            TTC {stage1a.ttc_seconds}s • Stop {stage1a.stopping_distance_m}m (v²/2μg: {stage1a.pure_braking_distance_m}m)
          </div>
        </div>

        <div className="sign-panel p-4">
          <div className="sign-label text-[11px] text-lane/70">LightGBM Calibrated Risk</div>
          <div className="gauge-num text-4xl font-bold text-lane mt-1">
            {stage1a.calibrated_risk_pct}%
            <span className="data-mono text-sm text-centreyellow ml-2">
              ({stage1a.lgbm_calibration_delta_pct >= 0 ? '+' : ''}
              {stage1a.lgbm_calibration_delta_pct}%)
            </span>
          </div>
          <div className="data-mono text-[11px] text-lane/70 mt-2">
            {stage1a.ml_backend} • Synthetic calibration data
          </div>
        </div>

        <div className="sign-panel p-4">
          <div className="sign-label text-[11px] text-lane/70">Stage 1B Multimodal Fusion</div>
          <div
            className={`gauge-num text-3xl font-bold mt-1 ${
              stage1b.crash_confirmed
                ? 'text-kerbred'
                : falseAlarmType
                ? 'text-nhgreen'
                : 'text-hazardorange'
            }`}
          >
            {stage1b.classification}
          </div>
          <div className="data-mono text-xs text-lane/80 mt-2">
            IMU {stage1b.imu_crash_prob_pct}% • Audio {stage1b.audio_crash_prob_pct}% • {stage1b.fusion_mode.includes('FALLBACK') ? 'SENSOR FALLBACK' : 'MULTIMODAL'}
          </div>
        </div>

        <div className="sign-board-green p-4">
          <div className="sign-label text-[11px] text-lane/85">Road Surface &amp; Margin</div>
          <div className="gauge-num text-4xl font-bold text-lane mt-1">
            μ {stage1a.road_friction_mu}
          </div>
          <div className="data-mono text-xs text-lane/90 mt-2">
            Margin {stage1a.braking_margin_m}m • Vision {stage1a.vision.detector_backend}
          </div>
        </div>
      </div>

      {/* Interactive Telemetry & Uploads Panel */}
      <div className="sign-panel p-5 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="sign-label text-sm text-centreyellow">
            Telemetry Calibration &amp; Real Sensor Uploads
          </h3>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={onTriggerPhoneDrop}
              className="sign-board-green px-3 py-1.5 sign-label text-[11px] hover:opacity-90"
            >
              Simulate Phone Drop (False Positive Guard)
            </button>
            {uploadStatus && <span className="data-mono text-xs text-centreyellow">{uploadStatus}</span>}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 xl:grid-cols-6 gap-4">
          <label className="text-xs space-y-1">
            <span className="sign-label text-[11px] text-lane/75 block">
              Ego Speed ({overrides.speed_kmh} km/h)
            </span>
            <input
              type="range"
              min="0"
              max="130"
              value={overrides.speed_kmh}
              onChange={(e) => onOverrideChange('speed_kmh', Number(e.target.value))}
              className="w-full accent-centreyellow"
            />
          </label>

          <label className="text-xs space-y-1">
            <span className="sign-label text-[11px] text-lane/75 block">
              Lead Speed ({overrides.lead_vehicle_speed_kmh} km/h)
            </span>
            <input
              type="range"
              min="0"
              max="100"
              value={overrides.lead_vehicle_speed_kmh}
              onChange={(e) => onOverrideChange('lead_vehicle_speed_kmh', Number(e.target.value))}
              className="w-full accent-centreyellow"
            />
          </label>

          <label className="text-xs space-y-1">
            <span className="sign-label text-[11px] text-lane/75 block">
              Gap Distance ({overrides.distance_to_lead_m} m)
            </span>
            <input
              type="range"
              min="3"
              max="70"
              value={overrides.distance_to_lead_m}
              onChange={(e) => onOverrideChange('distance_to_lead_m', Number(e.target.value))}
              className="w-full accent-centreyellow"
            />
          </label>

          <label className="text-xs space-y-1">
            <span className="sign-label text-[11px] text-lane/75 block">
              Peak G-Force ({overrides.peak_g} g)
            </span>
            <input
              type="range"
              min="0.5"
              max="18"
              step="0.5"
              value={overrides.peak_g}
              onChange={(e) => onOverrideChange('peak_g', Number(e.target.value))}
              className="w-full accent-centreyellow"
            />
          </label>

          <label className="text-xs space-y-1">
            <span className="sign-label text-[11px] text-lane/75 block">Weather</span>
            <select
              value={overrides.weather}
              onChange={(e) => onOverrideChange('weather', e.target.value)}
              className="w-full bg-asphalt border border-asphalt-border rounded-sign px-2 py-1.5 text-xs text-lane"
            >
              <option value="clear">Clear</option>
              <option value="light_rain">Light Rain</option>
              <option value="heavy_rain">Heavy Rain</option>
              <option value="fog">Fog</option>
            </select>
          </label>

          <label className="text-xs space-y-1">
            <span className="sign-label text-[11px] text-lane/75 block">Hazard Ahead</span>
            <select
              value={effectiveHazard}
              onChange={(e) => setHazardOverride(e.target.value)}
              className="w-full bg-asphalt border border-asphalt-border rounded-sign px-2 py-1.5 text-xs text-lane"
            >
              <option value="truck">Goods Truck</option>
              <option value="two_wheeler">Two-Wheeler</option>
              <option value="car">Passenger Car</option>
              <option value="pedestrian">Pedestrian</option>
              <option value="animal">Stray Cattle / Animal</option>
            </select>
          </label>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-3 border-t border-asphalt-border">
          <label className="text-xs space-y-1.5">
            <span className="sign-label text-[11px] text-lane/80 block">Upload Dashcam Frame (PNG/JPG)</span>
            <input type="file" accept="image/*" onChange={handleDashcamUpload} className="block w-full text-xs text-lane/80" />
          </label>
          <label className="text-xs space-y-1.5">
            <span className="sign-label text-[11px] text-lane/80 block">Upload Cabin Audio (WAV)</span>
            <input type="file" accept=".wav,audio/wav" onChange={(e) => handleFusionUpload(e, 'audio')} className="block w-full text-xs text-lane/80" />
          </label>
          <label className="text-xs space-y-1.5">
            <span className="sign-label text-[11px] text-lane/80 block">Upload 100Hz IMU Log (CSV)</span>
            <input type="file" accept=".csv,text/csv" onChange={(e) => handleFusionUpload(e, 'imu')} className="block w-full text-xs text-lane/80" />
            <span className="data-mono text-[10px] text-lane/60 block">
              Supports RAKSHAK CSV or smartphone sensor loggers (Time (s), gFx/gFy/gFz, ax/ay/az)
            </span>
          </label>
        </div>
      </div>
    </div>
  )
}
