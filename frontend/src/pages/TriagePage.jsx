import React, { useEffect, useState } from 'react'
import { api } from '../apiClient.js'
import { speakText, stopSpeaking } from '../utils/audioAlerts.js'

const MARKER_LABELS = [
  { letter: 'A', title: 'AIRWAY', hi: 'वायुमार्ग', or: 'ଶ୍ୱାସନଳୀ' },
  { letter: 'B', title: 'BREATHING', hi: 'सांस', or: 'ନିଶ୍ୱାସ' },
  { letter: 'C', title: 'CIRCULATION', hi: 'रक्तस्राव', or: 'ରକ୍ତସ୍ରାବ' },
  { letter: 'D', title: 'DISABILITY', hi: 'चेतना', or: 'ଚେତନା' },
  { letter: 'E', title: 'EXPOSURE', hi: 'सड़क सुरक्षा', or: 'ସୁରକ୍ଷା' },
]

export default function TriagePage({ scenario, language }) {
  const tri = scenario.triage_observation
  const [activeStepIdx, setActiveStepIdx] = useState(0)
  const [bystanderText, setBystanderText] = useState('')
  const [conscious, setConscious] = useState(tri.conscious)
  const [bleeding, setBleeding] = useState(tri.visible_bleeding)
  const [airwayBlocked, setAirwayBlocked] = useState(tri.airway_obstructed)
  const [bpm, setBpm] = useState(tri.breathing_rate_bpm)
  const [triageRes, setTriageRes] = useState(null)

  useEffect(() => {
    const key = `bystander_text_${language === 'hi' || language === 'or' ? language : 'en'}`
    setBystanderText(tri[key] || tri.bystander_text_en)
    setConscious(tri.conscious)
    setBleeding(tri.visible_bleeding)
    setAirwayBlocked(tri.airway_obstructed)
    setBpm(tri.breathing_rate_bpm)
  }, [scenario.scenario_id, language])

  useEffect(() => {
    let cancelled = false
    api
      .runTriage({
        bystander_text: bystanderText || tri.bystander_text_en,
        language,
        conscious,
        visible_bleeding: bleeding,
        airway_obstructed: airwayBlocked,
        breathing_rate_bpm: bpm,
        sample_patient_image: 'triage_patient_sample.png',
      })
      .then((res) => {
        if (!cancelled) setTriageRes(res)
      })
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [bystanderText, language, conscious, bleeding, airwayBlocked, bpm])

  const steps = triageRes?.abcde_steps || []
  const currentText = steps[activeStepIdx] || 'Loading ABCDE protocol step...'
  const currentMarker = MARKER_LABELS[activeStepIdx]
  const vis = triageRes?.visual_assessment

  return (
    <div className="space-y-6">
      <div>
        <span className="sign-label text-xs text-centreyellow">KM 3 • BYSTANDER CO-PILOT</span>
        <h2 className="sign-label text-2xl text-lane mt-1">
          MULTILINGUAL ABCDE TRIAGE &amp; VISUAL BLEEDING ESTIMATOR
        </h2>
      </div>

      {/* Mandatory Medical Disclaimer Signboard */}
      <div className="sign-board-yellow px-4 py-3 flex flex-wrap items-center justify-between gap-2">
        <span className="sign-label text-xs font-extrabold">
          DEMONSTRATION ONLY — NOT MEDICAL ADVICE (ABCDE GUIDE &amp; BLEEDING DETECTOR)
        </span>
        <span className="data-mono text-xs font-bold">
          SYNTHETIC SIMULATION • CALL QUALIFIED RESPONDERS
        </span>
      </div>

      {/* Roadside Marker Boards (A, B, C, D, E) Stepper */}
      <div className="sign-panel p-5 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="sign-label text-xs text-centreyellow">
            ABCDE GUIDE — ROADSIDE MARKER BOARDS (DEMONSTRATION ONLY, NOT MEDICAL ADVICE)
          </span>
          {triageRes && (
            <span className="sign-board-red px-2.5 py-1 data-mono text-xs">
              {triageRes.triage_acuity} • AVPU: {triageRes.avpu_status}
            </span>
          )}
        </div>

        {/* Horizontal 5 Roadside Marker Posts */}
        <div className="grid grid-cols-5 gap-3">
          {MARKER_LABELS.map((m, idx) => {
            const isCurrent = idx === activeStepIdx
            const isDone = idx < activeStepIdx
            const sub = language === 'hi' ? m.hi : language === 'or' ? m.or : m.title
            return (
              <button
                key={m.letter}
                type="button"
                onClick={() => setActiveStepIdx(idx)}
                className={`p-3 text-left transition-colors rounded-sign border-2 ${
                  isCurrent
                    ? 'sign-board-green border-centreyellow'
                    : isDone
                    ? 'bg-asphalt border-nhgreen text-lane'
                    : 'bg-asphalt border-asphalt-border text-lane/70 hover:border-lane/60'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="gauge-num text-3xl font-bold leading-none">{m.letter}</span>
                  <span className="data-mono text-[10px]">
                    {isCurrent ? 'ACTIVE' : isDone ? 'DONE' : `0${idx + 1}`}
                  </span>
                </div>
                <div className="sign-label text-[11px] mt-1.5 truncate">{sub}</div>
              </button>
            )
          })}
        </div>

        {/* Single Active Roadside Marker Board View */}
        <div className="sign-board-green p-6">
          <div className="flex items-center justify-between mb-3">
            <span className="sign-board-yellow px-2.5 py-0.5 sign-label text-xs">
              MARKER {currentMarker.letter} • {currentMarker.title}
            </span>
            <span className="data-mono text-xs text-lane/85">
              STEP {activeStepIdx + 1} OF 5 ({triageRes?.language_name || language.toUpperCase()})
            </span>
          </div>
          <p className="text-lg md:text-xl leading-relaxed text-lane font-medium">
            {currentText}
          </p>
          <div className="flex flex-wrap items-center justify-between gap-3 mt-6 pt-4 border-t border-lane/25">
            <button
              type="button"
              disabled={activeStepIdx === 0}
              onClick={() => setActiveStepIdx((i) => Math.max(0, i - 1))}
              className="sign-panel px-4 py-2 sign-label text-xs text-lane disabled:opacity-40"
            >
              PREV BOARD
            </button>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => speakText(currentText, language)}
                className="sign-panel px-3.5 py-2 sign-label text-xs text-centreyellow hover:border-centreyellow"
              >
                SPEAK STEP ALOUD
              </button>
              <button
                type="button"
                onClick={stopSpeaking}
                className="sign-panel px-3 py-2 sign-label text-xs text-lane/75 hover:border-lane/60"
              >
                STOP
              </button>
            </div>
            <button
              type="button"
              disabled={activeStepIdx === 4}
              onClick={() => setActiveStepIdx((i) => Math.min(4, i + 1))}
              className="sign-board-yellow px-5 py-2 sign-label text-xs disabled:opacity-40"
            >
              NEXT BOARD
            </button>
          </div>
        </div>

        {/* Good Samaritan Legal Shield (Sec. 134A) */}
        {triageRes?.good_samaritan_shield && (
          <div className="sign-panel border-l-4 border-l-nhgreen p-4">
            <div className="sign-label text-[11px] text-centreyellow mb-1">
              GOOD SAMARITAN LEGAL PROTECTION (INDIA)
            </div>
            <p className="text-sm text-lane leading-relaxed">{triageRes.good_samaritan_shield}</p>
          </div>
        )}
      </div>

      {/* Bystander Input + Bleeding Detector Signboard */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="sign-panel p-5 space-y-4">
          <div className="sign-label text-xs text-centreyellow">BYSTANDER REPORT (EN / हिन्दी / ଓଡ଼ିଆ)</div>
          <textarea
            rows={3}
            value={bystanderText}
            onChange={(e) => setBystanderText(e.target.value)}
            className="w-full bg-asphalt border border-asphalt-border rounded-sign p-3 text-sm text-lane focus:outline-none focus:border-centreyellow"
          />
          <div className="grid grid-cols-3 gap-3 text-xs">
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={conscious} onChange={(e) => setConscious(e.target.checked)} className="accent-centreyellow" />
              <span>Conscious</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={bleeding} onChange={(e) => setBleeding(e.target.checked)} className="accent-centreyellow" />
              <span>Bleeding</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={airwayBlocked} onChange={(e) => setAirwayBlocked(e.target.checked)} className="accent-centreyellow" />
              <span>Airway Risk</span>
            </label>
          </div>
          <label className="block text-xs">
            <span className="sign-label text-[11px] text-lane/75 block mb-1">
              Breathing Rate ({bpm} breaths/min)
            </span>
            <input
              type="range"
              min="4"
              max="42"
              value={bpm}
              onChange={(e) => setBpm(Number(e.target.value))}
              className="w-full accent-centreyellow"
            />
          </label>
        </div>

        <div className="sign-panel p-5 space-y-3">
          <div className="flex items-center justify-between">
            <span className="sign-label text-xs text-centreyellow">BLEEDING DETECTOR (SYNTHETIC FRAME)</span>
            <span className="sign-board-yellow px-2 py-0.5 data-mono text-[10px]">
              DEMONSTRATION ONLY — NOT MEDICAL ADVICE
            </span>
          </div>
          {vis && (
            <div className="grid grid-cols-3 gap-3 pt-1">
              <div>
                <div className="sign-label text-[10px] text-lane/70">HEMORRHAGE</div>
                <div className="gauge-num text-2xl font-bold text-kerbred">{vis.hemorrhage_grade}</div>
              </div>
              <div>
                <div className="sign-label text-[10px] text-lane/70">BLEEDING ROI</div>
                <div className="gauge-num text-2xl font-bold text-centreyellow">{vis.bleeding_area_pct}%</div>
              </div>
              <div>
                <div className="sign-label text-[10px] text-lane/70">RESPIRATION</div>
                <div className="gauge-num text-2xl font-bold text-lane">{vis.respiratory_rate_bpm} BPM</div>
              </div>
            </div>
          )}
          <div className="data-mono text-xs text-lane/75 pt-2 border-t border-asphalt-border">
            {triageRes?.english_dispatcher_summary}
          </div>
        </div>
      </div>
    </div>
  )
}
