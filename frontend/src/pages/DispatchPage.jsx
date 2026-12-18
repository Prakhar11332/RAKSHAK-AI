import React, { useEffect, useRef, useState } from 'react'
import L from 'leaflet'
import { speakText, stopSpeaking } from '../utils/audioAlerts.js'

function interpolateRoute(coords, progress) {
  if (!coords || coords.length === 0) return [20.2896, 85.8624]
  if (coords.length === 1) return coords[0]
  const clamped = Math.max(0, Math.min(1, progress))
  const exactIdx = clamped * (coords.length - 1)
  const i0 = Math.floor(exactIdx)
  const i1 = Math.min(coords.length - 1, i0 + 1)
  const frac = exactIdx - i0
  const lat = coords[i0][0] + (coords[i1][0] - coords[i0][0]) * frac
  const lon = coords[i0][1] + (coords[i1][1] - coords[i0][1]) * frac
  return [lat, lon]
}

export default function DispatchPage({ routing, safety, alert, scenario }) {
  const mapElRef = useRef(null)
  const mapInstanceRef = useRef(null)
  const ambulanceMarkerRef = useRef(null)
  const [etaProgress, setEtaProgress] = useState(0.15)
  const [isPlaying, setIsPlaying] = useState(true)

  const rec = routing.recommended_hospital
  const nearestEtaHosp = routing.ranked_hospitals.reduce(
    (best, h) => (h.eta_minutes < best.eta_minutes ? h : best),
    routing.ranked_hospitals[0]
  )
  const bypassedId =
    nearestEtaHosp && nearestEtaHosp.hospital_id !== rec.hospital_id
      ? nearestEtaHosp.hospital_id
      : null

  // Animate ambulance progress in sync with ETA
  useEffect(() => {
    if (!isPlaying) return undefined
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches
    if (reduced) return undefined

    const etaMs = Math.max(6000, rec.eta_minutes * 1200)
    const tickMs = 120
    const step = tickMs / etaMs
    const timer = setInterval(() => {
      setEtaProgress((prev) => (prev + step > 1 ? 0 : prev + step))
    }, tickMs)
    return () => clearInterval(timer)
  }, [isPlaying, rec.eta_minutes])

  // Build Leaflet map with dark road tiles + vector fallback + markers + animated dashed route
  useEffect(() => {
    if (!mapElRef.current) return undefined

    if (mapInstanceRef.current) {
      mapInstanceRef.current.remove()
      mapInstanceRef.current = null
    }

    const map = L.map(mapElRef.current, {
      center: [scenario.lat, scenario.lon],
      zoom: 12,
      zoomControl: true,
    })
    mapInstanceRef.current = map

    // Dark road-style OpenStreetMap tiles (zero API key required; dark-themed via CSS filter)
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(map)

    // Built-in NH-16 Bhubaneswar highway corridor vector backdrop (ensures crisp roads even 100% offline)
    const nh16Backbone = [
      [20.2368, 85.7640],
      [20.2425, 85.7715],
      [20.2569, 85.7792],
      [20.2776, 85.7988],
      [20.2895, 85.8115],
      [20.2998, 85.8245],
      [20.2974, 85.8336],
      [20.2942, 85.8452],
      [20.2896, 85.8624],
      [20.3012, 85.8685],
      [20.3190, 85.8748],
      [20.3418, 85.8812],
    ]
    L.polyline(nh16Backbone, {
      color: '#34383C',
      weight: 5,
      opacity: 0.75,
    }).addTo(map)

    // Crash Site Marker
    const crashIcon = L.divIcon({
      className: '',
      html: `<div style="background:#C4161C;color:#F1EEE3;border:2px solid #F1EEE3;border-radius:4px;padding:2px 6px;font:700 10px Overpass,sans-serif;white-space:nowrap;">CRASH</div>`,
      iconSize: [52, 22],
      iconAnchor: [26, 11],
    })
    L.marker([scenario.lat, scenario.lon], { icon: crashIcon })
      .addTo(map)
      .bindPopup(`<b>CRASH SITE</b><br>${scenario.location_name}`)

    // Hospital Markers: H Sign for destination, Crossed-out X for bypassed clinic, subtle markers for others
    routing.ranked_hospitals.forEach((h) => {
      const isDest = h.hospital_id === rec.hospital_id
      const isBypassed = h.hospital_id === bypassedId

      let html
      let size = [28, 28]
      if (isDest) {
        html = `<div style="background:#00633C;color:#F1EEE3;border:2px solid #F1EEE3;border-radius:4px;width:30px;height:30px;display:flex;align-items:center;justify-content:center;font:800 17px Overpass,sans-serif;box-shadow:0 0 0 2px #F5B800;">H</div>`
        size = [30, 30]
      } else if (isBypassed) {
        html = `<div style="background:#25282B;color:#C4161C;border:2px solid #C4161C;border-radius:4px;width:28px;height:28px;display:flex;align-items:center;justify-content:center;font:800 15px Overpass,sans-serif;text-decoration:line-through;">✕</div>`
      } else {
        html = `<div style="background:#25282B;color:#F1EEE3;border:1px solid #34383C;border-radius:4px;width:24px;height:24px;display:flex;align-items:center;justify-content:center;font:700 12px Overpass,sans-serif;">H</div>`
        size = [24, 24]
      }

      const icon = L.divIcon({
        className: '',
        html,
        iconSize: size,
        iconAnchor: [size[0] / 2, size[1] / 2],
      })

      L.marker([h.lat, h.lon], { icon })
        .addTo(map)
        .bindPopup(
          `<b>${h.short_name}</b><br>ETA: ${h.eta_minutes} min | Dist: ${h.distance_km} km<br>ICU: ${h.icu_beds_available} | CT: ${h.ct_scan_available ? 'Yes' : 'No'} | Neuro: ${h.neurosurgeon_on_call ? 'Yes' : 'No'}<br>${isBypassed ? '<b>BYPASSED</b>' : ''}`
        )
    })

    // Base dark road corridor + Animated dashed route line
    if (rec.route_coords?.length > 1) {
      L.polyline(rec.route_coords, {
        color: '#34383C',
        weight: 8,
        opacity: 0.9,
      }).addTo(map)

      const animLine = L.polyline(rec.route_coords, {
        color: '#F5B800',
        weight: 4,
        dashArray: '10 8',
        className: 'route-dash-animate',
      }).addTo(map)

      map.fitBounds(animLine.getBounds().pad(0.25))
    }

    // Moving Ambulance Marker
    const ambPos = interpolateRoute(rec.route_coords, etaProgress)
    const ambIcon = L.divIcon({
      className: '',
      html: `<div style="background:#F5B800;color:#1A1C1E;border:2px solid #1A1C1E;border-radius:4px;padding:2px 6px;font:800 10px 'Overpass Mono',monospace;white-space:nowrap;">108 AMB</div>`,
      iconSize: [58, 22],
      iconAnchor: [29, 11],
    })
    ambulanceMarkerRef.current = L.marker(ambPos, { icon: ambIcon, zIndexOffset: 900 }).addTo(map)

    return () => {
      map.remove()
      mapInstanceRef.current = null
      ambulanceMarkerRef.current = null
    }
  }, [routing, scenario, rec.hospital_id, bypassedId])

  // Move ambulance marker smoothly along route
  useEffect(() => {
    if (ambulanceMarkerRef.current && rec.route_coords?.length) {
      ambulanceMarkerRef.current.setLatLng(interpolateRoute(rec.route_coords, etaProgress))
    }
  }, [etaProgress, rec.route_coords])

  const remainingEtaMin = Math.max(0, rec.eta_minutes * (1 - etaProgress)).toFixed(1)

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-3">
        <div>
          <span className="sign-label text-xs text-centreyellow">KM 2 • NH-16 TRAUMA ROUTING &amp; DISPATCH</span>
          <h2 className="sign-label text-2xl text-lane mt-1">
            ALLOCATED: {rec.hospital_name}
          </h2>
        </div>
        <div className="sign-board-green px-4 py-2 data-mono text-xs">
          {routing.selection_rationale}
        </div>
      </div>

      {/* Map + Hospital Signboard Table */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-7 sign-panel overflow-hidden flex flex-col">
          <div className="bg-asphalt border-b border-asphalt-border px-4 py-2.5 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <span className="sign-board-green px-2 py-0.5 sign-label text-[11px]">H</span>
              <span className="data-mono text-xs text-lane">
                ROUTE ETA {rec.eta_minutes} MIN • REMAINING {remainingEtaMin} MIN
              </span>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setIsPlaying((p) => !p)}
                className="sign-panel px-2.5 py-1 sign-label text-[10px] text-centreyellow"
              >
                {isPlaying ? 'PAUSE AMB' : 'DRIVE AMB'}
              </button>
              <input
                type="range"
                min="0"
                max="1"
                step="0.01"
                value={etaProgress}
                onChange={(e) => {
                  setIsPlaying(false)
                  setEtaProgress(Number(e.target.value))
                }}
                aria-label="Ambulance route progress"
                className="w-24 accent-centreyellow"
              />
            </div>
          </div>
          <div ref={mapElRef} className="w-full h-[420px]" />
          <div className="bg-asphalt border-t border-asphalt-border px-4 py-2 flex flex-wrap gap-4 data-mono text-[11px] text-lane/80">
            <span>[H GREEN] TARGET HOSPITAL</span>
            <span className="text-kerbred">[✕ RED] BYPASSED CLINIC</span>
            <span className="text-centreyellow">[108 AMB] EN-ROUTE ({Math.round(etaProgress * 100)}%)</span>
            <span>BACKEND: {routing.routing_backend}</span>
          </div>
        </div>

        <div className="xl:col-span-5 space-y-4">
          {/* Biomechanical ISS Signboard */}
          <div className="sign-panel p-4">
            <div className="flex items-center justify-between">
              <span className="sign-label text-xs text-centreyellow">BIOMECHANICAL TRAUMA PROFILE</span>
              <span className="sign-board-red px-2 py-0.5 data-mono text-xs">{safety.golden_hour_priority}</span>
            </div>
            <div className="grid grid-cols-3 gap-3 mt-3">
              <div>
                <div className="sign-label text-[10px] text-lane/70">ISS SCORE</div>
                <div className="gauge-num text-3xl font-bold text-centreyellow">{safety.iss_score}</div>
              </div>
              <div>
                <div className="sign-label text-[10px] text-lane/70">DELTA-V</div>
                <div className="gauge-num text-3xl font-bold text-lane">{safety.delta_v_kmh} <span className="text-sm">KM/H</span></div>
              </div>
              <div>
                <div className="sign-label text-[10px] text-lane/70">OCCUPANT G</div>
                <div className="gauge-num text-3xl font-bold text-lane">{safety.effective_occupant_g}g</div>
              </div>
            </div>
            <div className="data-mono text-xs text-lane/80 mt-2">
              AIS Head: {safety.ais_head_neuro} | Thorax: {safety.ais_thorax} | Extremities: {safety.ais_extremities} •
              CT: {safety.requires_ct_scan ? 'REQ' : 'NO'} | Neuro: {safety.requires_neurosurgeon ? 'REQ' : 'NO'}
            </div>
          </div>

          {/* Ranked Hospitals Table */}
          <div className="sign-panel p-4 overflow-x-auto">
            <div className="sign-label text-xs text-centreyellow mb-2">NH-16 HOSPITAL READINESS RANKING</div>
            <table className="w-full text-left border-collapse data-mono text-xs">
              <thead>
                <tr className="border-b border-asphalt-border text-lane/70">
                  <th className="py-1.5 pr-2">HOSPITAL</th>
                  <th className="py-1.5 pr-2">ETA</th>
                  <th className="py-1.5 pr-2">ICU</th>
                  <th className="py-1.5 pr-2">CT/NEURO</th>
                  <th className="py-1.5">SCORE</th>
                </tr>
              </thead>
              <tbody>
                {routing.ranked_hospitals.map((h) => {
                  const isRec = h.hospital_id === rec.hospital_id
                  const isByp = h.hospital_id === bypassedId
                  return (
                    <tr
                      key={h.hospital_id}
                      className={`border-b border-asphalt-border/60 ${
                        isRec ? 'bg-nhgreen/30 text-lane font-semibold' : isByp ? 'text-kerbred' : 'text-lane/85'
                      }`}
                    >
                      <td className="py-1.5 pr-2">
                        {h.short_name} {isByp ? '(BYPASSED)' : ''}
                      </td>
                      <td className="py-1.5 pr-2">{h.eta_minutes}m</td>
                      <td className="py-1.5 pr-2">{h.icu_beds_available}</td>
                      <td className="py-1.5 pr-2">
                        {h.ct_scan_available ? 'Y' : 'N'}/{h.neurosurgeon_on_call ? 'Y' : 'N'}
                      </td>
                      <td className="py-1.5">{h.readiness_score}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Sandbox Alert Dispatch & 160-Char 2G Packet */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="sign-panel p-4 space-y-3">
          <div className="flex items-center justify-between">
            <span className="sign-label text-xs text-centreyellow">2G RURAL DEAD-ZONE SMS PACKET</span>
            <span className="sign-board-yellow px-2 py-0.5 data-mono text-[11px]">
              {alert.sandbox_badge} • {alert.packet_2g_length}/160 CHARS
            </span>
          </div>
          <pre className="bg-asphalt border border-asphalt-border rounded-sign p-3 data-mono text-xs text-lane whitespace-pre-wrap">
            {alert.packet_2g_160char || 'NO PACKET DISPATCHED (NOT IN DISPATCHED STATE)'}
          </pre>
          <div className="data-mono text-[11px] text-lane/75">
            Safety Guard: Real emergency numbers (108/112/911) are never dialed. Twilio fires only for matching TEST_PHONE_NUMBER.
          </div>
        </div>

        <div className="sign-panel p-4 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <span className="sign-label text-xs text-centreyellow">SIMULATED VOICE TTS DISPATCH SCRIPT</span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => speakText(alert.voice_tts_script, 'en')}
                className="sign-board-green px-2.5 py-1 sign-label text-[10px]"
              >
                PLAY 108 TTS
              </button>
              <button
                type="button"
                onClick={stopSpeaking}
                className="sign-panel px-2 py-1 sign-label text-[10px] text-lane/80"
              >
                STOP
              </button>
            </div>
          </div>
          <p className="bg-asphalt border border-asphalt-border rounded-sign p-3 text-xs text-lane/90 leading-relaxed">
            {alert.voice_tts_script}
          </p>
          <div className="space-y-1">
            {alert.delivery_log?.map((entry, idx) => (
              <div key={idx} className="data-mono text-[11px] text-lane/80">
                [{entry.channel}] {entry.status} — {entry.detail}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
