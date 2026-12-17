import React, { useEffect, useState } from 'react'

function HazardGraphic({ kind, scale = 1, brakeLit = false }) {
  return (
    <g transform={`scale(${scale})`}>
      {kind === 'truck' && (
        <g>
          {/* Rear of Indian highway goods truck */}
          <rect x="-46" y="-58" width="92" height="58" rx="4" fill="#E8650A" stroke="#1A1C1E" strokeWidth="2.5" />
          <rect x="-40" y="-52" width="80" height="32" rx="2" fill="#F5B800" stroke="#1A1C1E" strokeWidth="1.5" />
          <text x="0" y="-32" textAnchor="middle" fill="#1A1C1E" fontSize="10" fontWeight="800" fontFamily="Overpass, sans-serif">
            GOODS CARRIER
          </text>
          <rect x="-42" y="-12" width="16" height="8" rx="1" fill={brakeLit ? '#C4161C' : '#6B1D1D'} />
          <rect x="26" y="-12" width="16" height="8" rx="1" fill={brakeLit ? '#C4161C' : '#6B1D1D'} />
          <rect x="-38" y="0" width="14" height="10" rx="2" fill="#111" />
          <rect x="24" y="0" width="14" height="10" rx="2" fill="#111" />
        </g>
      )}
      {kind === 'two_wheeler' && (
        <g>
          <ellipse cx="0" cy="4" rx="18" ry="5" fill="#111" opacity="0.55" />
          <rect x="-6" y="-34" width="12" height="34" rx="4" fill="#34383C" stroke="#F1EEE3" strokeWidth="1.5" />
          <circle cx="0" cy="-38" r="7" fill="#F1EEE3" stroke="#1A1C1E" strokeWidth="1.5" />
          <rect x="-5" y="-10" width="10" height="6" rx="1" fill={brakeLit ? '#C4161C' : '#7A1B1E'} />
        </g>
      )}
      {kind === 'car' && (
        <g>
          <rect x="-34" y="-36" width="68" height="36" rx="6" fill="#34383C" stroke="#F1EEE3" strokeWidth="1.5" />
          <rect x="-26" y="-32" width="52" height="14" rx="3" fill="#1A1C1E" />
          <rect x="-30" y="-12" width="14" height="6" rx="1" fill={brakeLit ? '#C4161C' : '#6B1D1D'} />
          <rect x="16" y="-12" width="14" height="6" rx="1" fill={brakeLit ? '#C4161C' : '#6B1D1D'} />
          <rect x="-28" y="0" width="11" height="7" rx="1.5" fill="#111" />
          <rect x="17" y="0" width="11" height="7" rx="1.5" fill="#111" />
        </g>
      )}
      {kind === 'pedestrian' && (
        <g>
          <circle cx="0" cy="-38" r="6" fill="#F1EEE3" />
          <rect x="-6" y="-31" width="12" height="18" rx="3" fill="#F5B800" />
          <line x1="-3" y1="-13" x2="-5" y2="2" stroke="#F1EEE3" strokeWidth="3.5" />
          <line x1="3" y1="-13" x2="5" y2="2" stroke="#F1EEE3" strokeWidth="3.5" />
        </g>
      )}
      {kind === 'animal' && (
        <g>
          <rect x="-24" y="-24" width="44" height="18" rx="5" fill="#F1EEE3" stroke="#1A1C1E" strokeWidth="1.5" />
          <rect x="16" y="-30" width="12" height="10" rx="3" fill="#F1EEE3" stroke="#1A1C1E" strokeWidth="1.5" />
          <line x1="-18" y1="-6" x2="-18" y2="5" stroke="#F1EEE3" strokeWidth="3" />
          <line x1="-8" y1="-6" x2="-8" y2="5" stroke="#F1EEE3" strokeWidth="3" />
          <line x1="8" y1="-6" x2="8" y2="5" stroke="#F1EEE3" strokeWidth="3" />
          <line x1="16" y1="-6" x2="16" y2="5" stroke="#F1EEE3" strokeWidth="3" />
        </g>
      )}
    </g>
  )
}

export default function RoadScene({
  speedKmh = 60,
  ttcSeconds = 3.5,
  riskPct = 20,
  crashConfirmed = false,
  falseAlarmType = null, // 'speed_breaker' | 'phone_drop' | null
  weather = 'clear',
  lighting = 'clear_day',
  vehicleClass = 'budget_car_2star',
  hazardKind = 'truck',
  peakG = 1.5,
}) {
  const [impactFlashKey, setImpactFlashKey] = useState(0)

  useEffect(() => {
    if (crashConfirmed) {
      setImpactFlashKey((k) => k + 1)
    }
  }, [crashConfirmed])

  const isNight = lighting === 'unlit_night'
  const isFog = weather === 'fog' || lighting === 'dawn_mist'
  const isRain = weather === 'heavy_rain' || weather === 'light_rain'
  const isHighRisk = riskPct > 75 && !falseAlarmType
  const isStopped = crashConfirmed || speedKmh <= 1

  // Centre line scroll duration inversely proportional to speed
  const scrollDurationSec = isStopped ? 999 : Math.max(0.28, Math.min(2.4, 52 / Math.max(10, speedKmh)))

  // Gap shrinks as TTC drops (clamped between horizon y=155 and close y=262)
  const closeness = Math.max(0, Math.min(1, 1 - ttcSeconds / 8.0))
  const hazardY = crashConfirmed ? 255 : 158 + closeness * 96
  const hazardScale = 0.45 + closeness * 0.65

  const skyColor = isNight ? '#111315' : isFog ? '#2C3034' : isRain ? '#1E2226' : '#25282B'
  const roadColor = isNight ? '#141618' : isRain ? '#181A1D' : '#1F2225'

  return (
    <div className="sign-panel overflow-hidden relative">
      {/* Top Scene Strip */}
      <div className="bg-asphalt border-b border-asphalt-border px-4 py-2 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          <span className="sign-board-green px-2 py-0.5 sign-label text-[11px]">LIVE HIGHWAY SCENE</span>
          <span className="data-mono text-xs text-lane/80">
            SPD {speedKmh.toFixed(0)} KM/H | TTC {ttcSeconds.toFixed(1)}S | RISK {riskPct.toFixed(0)}%
          </span>
        </div>
        <div className="data-mono text-[11px] text-centreyellow uppercase">
          {weather.replace('_', ' ')} • {lighting.replace('_', ' ')} • HAZARD: {hazardKind.replace('_', ' ')}
        </div>
      </div>

      {/* Perspective Highway SVG */}
      <div className="relative w-full" style={{ '--road-duration': `${scrollDurationSec}s` }}>
        <svg
          viewBox="0 0 900 360"
          className="w-full h-auto block select-none"
          role="img"
          aria-label={`Dynamic highway scene at ${speedKmh} km/h, risk ${riskPct}%`}
        >
          {/* Sky & Horizon */}
          <rect x="0" y="0" width="900" height="145" fill={skyColor} />
          <rect x="0" y="145" width="900" height="215" fill="#16181A" />

          {/* Distant Horizon Silhouette */}
          <path d="M0 145 L120 128 L240 140 L390 132 L540 142 L720 126 L900 145 Z" fill="#1A1C1E" />

          {/* Perspective Asphalt Road Polygon */}
          <polygon points="365,145 535,145 830,360 70,360" fill={roadColor} />

          {/* Wet Road Reflective Streaks */}
          {isRain && (
            <g opacity="0.22">
              <polygon points="415,175 445,175 330,355 245,355" fill="#F1EEE3" />
              <polygon points="470,190 500,190 660,355 585,355" fill="#F1EEE3" />
            </g>
          )}

          {/* Left & Right Kerb Stripes (flash red/white when risk > 75%) */}
          {Array.from({ length: 10 }).map((_, idx) => {
            const t1 = idx / 10
            const t2 = (idx + 0.85) / 10
            const y1 = 145 + t1 * 215
            const y2 = 145 + t2 * 215
            const lx1 = 365 - t1 * 295
            const lx2 = 365 - t2 * 295
            const rx1 = 535 + t1 * 295
            const rx2 = 535 + t2 * 295
            const w1 = 4 + t1 * 10
            const w2 = 4 + t2 * 10
            const isAlt = idx % 2 === 0
            return (
              <g key={idx}>
                <polygon
                  points={`${lx1},${y1} ${lx1 + w1},${y1} ${lx2 + w2},${y2} ${lx2},${y2}`}
                  className={isHighRisk ? 'kerb-flash' : ''}
                  fill={isHighRisk ? '#C4161C' : isAlt ? '#F1EEE3' : '#25282B'}
                />
                <polygon
                  points={`${rx1 - w1},${y1} ${rx1},${y1} ${rx2},${y2} ${rx2 - w2},${y2}`}
                  className={isHighRisk ? 'kerb-flash' : ''}
                  fill={isHighRisk ? '#C4161C' : isAlt ? '#F1EEE3' : '#25282B'}
                />
              </g>
            )
          })}

          {/* Animated Dashed Yellow Centre Line */}
          <line
            x1="450"
            y1="145"
            x2="450"
            y2="360"
            stroke="#F5B800"
            strokeWidth="6"
            strokeDasharray="24 18"
            className={`road-centre-animate ${isStopped ? 'road-centre-paused' : ''}`}
          />

          {/* Speed Breaker Hump Sweeping Across Road */}
          {falseAlarmType === 'speed_breaker' && (
            <g className="hump-sweep">
              <rect x="275" y="215" width="350" height="14" rx="4" fill="#F5B800" stroke="#1A1C1E" strokeWidth="2" />
              <line x1="305" y1="215" x2="305" y2="229" stroke="#1A1C1E" strokeWidth="8" />
              <line x1="365" y1="215" x2="365" y2="229" stroke="#1A1C1E" strokeWidth="8" />
              <line x1="425" y1="215" x2="425" y2="229" stroke="#1A1C1E" strokeWidth="8" />
              <line x1="485" y1="215" x2="485" y2="229" stroke="#1A1C1E" strokeWidth="8" />
              <line x1="545" y1="215" x2="545" y2="229" stroke="#1A1C1E" strokeWidth="8" />
            </g>
          )}

          {/* Night Headlight Cones */}
          {isNight && (
            <g opacity="0.28">
              <polygon points="415,285 435,285 335,148 250,148" fill="#F1EEE3" />
              <polygon points="465,285 485,285 650,148 565,148" fill="#F1EEE3" />
            </g>
          )}

          {/* Hazard Vehicle / Pedestrian / Animal Ahead */}
          {!falseAlarmType && (
            <g transform={`translate(450, ${hazardY})`}>
              <HazardGraphic kind={hazardKind} scale={hazardScale} brakeLit={isHighRisk || crashConfirmed} />
            </g>
          )}

          {/* Ego Vehicle at Bottom Center */}
          <g transform="translate(450, 326)" className={falseAlarmType === 'speed_breaker' ? 'car-hop' : ''}>
            {vehicleClass === 'two_wheeler' ? (
              <g>
                <ellipse cx="0" cy="14" rx="22" ry="7" fill="#111" opacity="0.6" />
                <rect x="-8" y="-34" width="16" height="44" rx="5" fill="#00633C" stroke="#F1EEE3" strokeWidth="2" />
                <circle cx="0" cy="-40" r="9" fill="#F1EEE3" stroke="#1A1C1E" strokeWidth="2" />
                {/* Brake / Hazard lights */}
                <rect x="-7" y="4" width="14" height="7" rx="1.5" fill={isHighRisk || crashConfirmed ? '#C4161C' : '#5E181A'} />
                {crashConfirmed && (
                  <>
                    <circle cx="-12" cy="6" r="4" fill="#F5B800" className="hazard-blink" />
                    <circle cx="12" cy="6" r="4" fill="#F5B800" className="hazard-blink" />
                  </>
                )}
              </g>
            ) : (
              <g>
                {/* Sedan / SUV rear perspective */}
                <ellipse cx="0" cy="18" rx="64" ry="10" fill="#0D0E10" opacity="0.7" />
                <polygon points="-50,12 50,12 42,-28 -42,-28" fill="#25282B" stroke="#F1EEE3" strokeWidth="2" />
                <polygon points="-36,-28 36,-28 28,-48 -28,-48" fill="#1A1C1E" stroke="#F1EEE3" strokeWidth="1.5" />
                {/* Rear Plate */}
                <rect x="-15" y="-6" width="30" height="10" rx="1.5" fill="#F1EEE3" />
                <text x="0" y="2" textAnchor="middle" fill="#1A1C1E" fontSize="6.5" fontWeight="700" fontFamily="Overpass Mono, monospace">
                  OD 02
                </text>
                {/* Brake Lamps */}
                <rect x="-44" y="-14" width="16" height="9" rx="1.5" fill={isHighRisk || crashConfirmed ? '#C4161C' : '#6B1D1D'} />
                <rect x="28" y="-14" width="16" height="9" rx="1.5" fill={isHighRisk || crashConfirmed ? '#C4161C' : '#6B1D1D'} />
                {/* Blinking Amber Hazard Lights on Crash */}
                {crashConfirmed && (
                  <>
                    <rect x="-46" y="-4" width="11" height="7" rx="1" fill="#F5B800" className="hazard-blink" />
                    <rect x="35" y="-4" width="11" height="7" rx="1" fill="#F5B800" className="hazard-blink" />
                  </>
                )}
              </g>
            )}
          </g>

          {/* Fog Haze Overlay */}
          {isFog && (
            <g opacity="0.32">
              <rect x="0" y="110" width="900" height="55" fill="#F1EEE3" />
              <rect x="0" y="165" width="900" height="45" fill="#F1EEE3" opacity="0.5" />
            </g>
          )}

          {/* Rain Streaks */}
          {isRain && (
            <g className="rain-streaks" stroke="#F1EEE3" strokeWidth="1.3" opacity="0.35">
              {Array.from({ length: 34 }).map((_, i) => {
                const rx = (i * 53) % 880 + 10
                const ry = (i * 37) % 300 + 20
                return <line key={i} x1={rx} y1={ry} x2={rx - 10} y2={ry + 24} />
              })}
            </g>
          )}

          {/* High Risk (>75%) Warning Triangle Highway Sign */}
          {isHighRisk && !crashConfirmed && (
            <g transform="translate(770, 78)">
              <polygon points="0,-42 44,34 -44,34" fill="#F5B800" stroke="#C4161C" strokeWidth="6" strokeLinejoin="round" />
              <rect x="-3.5" y="-16" width="7" height="24" fill="#1A1C1E" />
              <rect x="-3.5" y="14" width="7" height="7" fill="#1A1C1E" />
            </g>
          )}

          {/* False Alarm Rejected Green Highway Signboard (Speed Breaker / Phone Drop) */}
          {falseAlarmType && (
            <g transform="translate(215, 34)">
              <rect x="0" y="0" width="470" height="56" rx="5" fill="#00633C" stroke="#F1EEE3" strokeWidth="2.5" />
              <text x="235" y="25" textAnchor="middle" fill="#F1EEE3" fontSize="15" fontWeight="800" fontFamily="Overpass, sans-serif" letterSpacing="1.4">
                FALSE ALARM REJECTED
              </text>
              <text x="235" y="44" textAnchor="middle" fill="#F5B800" fontSize="12" fontWeight="700" fontFamily="Overpass Mono, monospace">
                {falseAlarmType === 'speed_breaker'
                  ? `SPEED BREAKER HUMP • IMU ${peakG.toFixed(1)}G VERTICAL PULSE`
                  : `PHONE DROP TRANSIENT • IMU ${peakG.toFixed(1)}G (<40MS)`}
              </text>
            </g>
          )}

          {/* Single Impact Flash on Crash Confirmed */}
          {crashConfirmed && (
            <rect
              key={impactFlashKey}
              x="0"
              y="0"
              width="900"
              height="360"
              fill="#F1EEE3"
              className="impact-flash-once"
              pointerEvents="none"
            />
          )}
        </svg>
      </div>
    </div>
  )
}
