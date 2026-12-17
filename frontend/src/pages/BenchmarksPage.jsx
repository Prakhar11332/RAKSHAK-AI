import React, { useEffect, useState } from 'react'
import { api } from '../apiClient.js'

function WeatherSignIcon({ regimeId }) {
  if (regimeId === 'clear_day') {
    return (
      <svg width="36" height="36" viewBox="0 0 36 36" fill="none" aria-hidden="true">
        <circle cx="18" cy="18" r="7" fill="#F5B800" />
        {[0, 45, 90, 135, 180, 225, 270, 315].map((deg) => (
          <line
            key={deg}
            x1="18"
            y1="3"
            x2="18"
            y2="7"
            stroke="#F5B800"
            strokeWidth="2.5"
            transform={`rotate(${deg} 18 18)`}
          />
        ))}
      </svg>
    )
  }
  if (regimeId === 'night_unlit') {
    return (
      <svg width="36" height="36" viewBox="0 0 36 36" fill="none" aria-hidden="true">
        <path
          d="M23 7C16.5 8 12 13.5 13 20C14 26 19.5 30 26 29C20.5 28 17.5 23.5 18 18C18.5 12.5 21 9 23 7Z"
          fill="#F5B800"
          stroke="#F1EEE3"
          strokeWidth="1.5"
        />
      </svg>
    )
  }
  if (regimeId === 'heavy_rain') {
    return (
      <svg width="36" height="36" viewBox="0 0 36 36" fill="none" aria-hidden="true">
        <path
          d="M9 21H27C29.5 21 31 19 31 16.8C31 14.5 29.2 12.8 27 12.8C26.2 9.4 23.2 7 19.5 7C15.5 7 12.4 9.8 11.8 13.5C9.5 13.8 7.5 15.6 7.5 18C7.5 19.8 8.2 21 9 21Z"
          fill="#F1EEE3"
        />
        <line x1="12" y1="24" x2="10" y2="30" stroke="#F5B800" strokeWidth="2.3" />
        <line x1="19" y1="24" x2="17" y2="30" stroke="#F5B800" strokeWidth="2.3" />
        <line x1="26" y1="24" x2="24" y2="30" stroke="#F5B800" strokeWidth="2.3" />
      </svg>
    )
  }
  return (
    <svg width="36" height="36" viewBox="0 0 36 36" fill="none" aria-hidden="true">
      <rect x="6" y="22" width="4" height="7" fill="#34383C" />
      <rect x="13" y="17" width="4" height="12" fill="#34383C" />
      <rect x="20" y="12" width="4" height="17" fill="#34383C" />
      <line x1="7" y1="8" x2="29" y2="29" stroke="#C4161C" strokeWidth="3.2" />
    </svg>
  )
}

export default function BenchmarksPage() {
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(true)

  function load(refresh = false) {
    setLoading(true)
    api
      .getBenchmarks(refresh)
      .then((res) => setReport(res))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    load(false)
  }, [])

  const regimes = report?.regimes || []

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-3">
        <div>
          <span className="sign-label text-xs text-centreyellow">KM 4 • FAILURE-MODE EVALUATION</span>
          <h2 className="sign-label text-2xl text-lane mt-1">
            DEGRADATION &amp; SENSOR-FUSION BENCHMARKS
          </h2>
        </div>
        <button
          type="button"
          onClick={() => load(true)}
          disabled={loading}
          className="sign-board-yellow px-4 py-2 sign-label text-xs hover:opacity-90 disabled:opacity-50"
        >
          {loading ? 'RUNNING SIMULATION...' : 'RE-RUN SYNTHETIC BENCHMARK'}
        </button>
      </div>

      {/* Explicit Synthetic Simulation Banner */}
      <div className="sign-board-yellow px-4 py-3 flex flex-wrap items-center justify-between gap-2">
        <span className="sign-label text-xs font-extrabold">
          Results are from a synthetic simulation, not real-world crash data.
        </span>
        {report && (
          <span className="data-mono text-xs font-bold">
            {report.total_episodes} SYNTHETIC EPISODES • {report.total_runtime_s}s RUNTIME
          </span>
        )}
      </div>

      {/* 4 Weather-Sign-Style Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        {regimes.map((r) => (
          <div key={r.regime_id} className="sign-panel p-4 flex flex-col justify-between gap-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="sign-label text-[11px] text-centreyellow">{r.network_mode}</div>
                <h3 className="sign-label text-sm text-lane mt-0.5">{r.label}</h3>
              </div>
              <WeatherSignIcon regimeId={r.regime_id} />
            </div>

            <div className="grid grid-cols-3 gap-2 border-y border-asphalt-border py-3">
              <div>
                <div className="sign-label text-[10px] text-lane/70">F1 SCORE</div>
                <div className="gauge-num text-3xl font-bold text-centreyellow">
                  {r.multimodal_f1.toFixed(2)}
                </div>
              </div>
              <div>
                <div className="sign-label text-[10px] text-lane/70">VISION REC</div>
                <div className="gauge-num text-3xl font-bold text-lane">
                  {Math.round(r.vision_only_recall * 100)}%
                </div>
              </div>
              <div>
                <div className="sign-label text-[10px] text-lane/70">FUSION REC</div>
                <div className="gauge-num text-3xl font-bold text-lane">
                  {Math.round(r.multimodal_recall * 100)}%
                </div>
              </div>
            </div>

            <div className="space-y-1">
              <div className="data-mono text-[11px] text-lane/80">
                PREC {r.multimodal_precision.toFixed(3)} • FPR {r.false_positive_rate.toFixed(3)} • {r.mean_latency_ms}ms
              </div>
              <p className="text-xs text-lane/75 leading-snug">{r.known_failure_mode_note}</p>
            </div>
          </div>
        ))}
      </div>

      {/* Green NH-Style Signboard Chart Panel */}
      <div className="sign-board-green p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="sign-label text-base text-lane">
              VISION-ONLY RECALL VS MULTIMODAL FUSION (SYNTHETIC)
            </h3>
            <p className="data-mono text-xs text-lane/85 mt-0.5">
              GREEN NH SIGNBOARD • 2G &le;160-CHAR PACKET COMPLIANCE: 100% ACROSS ALL REGIMES
            </p>
          </div>
          <div className="flex items-center gap-4 data-mono text-xs">
            <span className="flex items-center gap-1.5">
              <span className="inline-block w-3 h-3 bg-kerbred border border-lane" /> VISION RECALL
            </span>
            <span className="flex items-center gap-1.5">
              <span className="inline-block w-3 h-3 bg-centreyellow border border-asphalt" /> FUSION RECALL
            </span>
            <span className="flex items-center gap-1.5">
              <span className="inline-block w-3 h-3 bg-lane" /> FUSION F1
            </span>
          </div>
        </div>

        <div className="space-y-4 pt-2">
          {regimes.map((r) => (
            <div key={r.regime_id} className="space-y-1.5">
              <div className="flex justify-between data-mono text-xs text-lane">
                <span>{r.label}</span>
                <span>
                  V:{Math.round(r.vision_only_recall * 100)}% / M:{Math.round(r.multimodal_recall * 100)}% / F1:{r.multimodal_f1.toFixed(3)}
                </span>
              </div>
              <div className="bg-asphalt/50 border border-lane/35 p-2 rounded-sign space-y-1.5">
                <div className="h-3 bg-asphalt rounded-sm overflow-hidden">
                  <div
                    className="h-full bg-kerbred"
                    style={{ width: `${Math.round(r.vision_only_recall * 100)}%` }}
                  />
                </div>
                <div className="h-3 bg-asphalt rounded-sm overflow-hidden">
                  <div
                    className="h-full bg-centreyellow"
                    style={{ width: `${Math.round(r.multimodal_recall * 100)}%` }}
                  />
                </div>
                <div className="h-3 bg-asphalt rounded-sm overflow-hidden">
                  <div
                    className="h-full bg-lane"
                    style={{ width: `${Math.round(r.multimodal_f1 * 100)}%` }}
                  />
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
