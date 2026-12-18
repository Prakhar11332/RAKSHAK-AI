import React, { useEffect, useState } from 'react'
import { api } from '../apiClient.js'
import { playErPagerTone } from '../utils/audioAlerts.js'

export default function ErConsolePage({ audioEnabled, onBedStateChanged }) {
  const [queueData, setQueueData] = useState({ queue: [], hospitals: [], live_bed_locks: {} })
  const [busyId, setBusyId] = useState('')

  function refreshQueue() {
    api
      .getErQueue()
      .then((res) => setQueueData(res))
      .catch(() => {})
  }

  useEffect(() => {
    refreshQueue()
    const id = setInterval(refreshQueue, 3000)
    return () => clearInterval(id)
  }, [])

  async function handleLockBed(entry) {
    setBusyId(entry.dispatch_id)
    try {
      await api.lockErBed({
        dispatch_id: entry.dispatch_id,
        hospital_id: entry.hospital_id,
      })
      playErPagerTone(audioEnabled)
      refreshQueue()
      if (onBedStateChanged) onBedStateChanged()
    } finally {
      setBusyId('')
    }
  }

  async function handleResetEr() {
    await api.resetEr()
    refreshQueue()
    if (onBedStateChanged) onBedStateChanged()
  }

  const queue = queueData.queue || []
  const hospitals = queueData.hospitals || []

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-3">
        <div>
          <span className="sign-label text-xs text-centreyellow">KM 5 • CLOSED-LOOP HOSPITAL HANDSHAKE</span>
          <h2 className="sign-label text-2xl text-lane mt-1">
            ER TRAUMA BAY PRE-ARRIVAL CONSOLE
          </h2>
          <p className="text-sm text-lane/75 mt-0.5">
            Simulated hospital trauma desk receives incoming 108 dispatches and locks ICU beds in real time so subsequent crashes re-route automatically.
          </p>
        </div>
        <button
          type="button"
          onClick={handleResetEr}
          className="sign-panel px-4 py-2 sign-label text-xs text-lane hover:border-centreyellow"
        >
          RESET ER LOCKS &amp; QUEUE
        </button>
      </div>

      {/* Incoming Ambulance Pager Queue */}
      <div className="space-y-4">
        <div className="sign-label text-xs text-centreyellow">
          INCOMING TRAUMA DISPATCHES ({queue.length})
        </div>

        {queue.length === 0 ? (
          <div className="sign-panel p-6 text-center space-y-2">
            <div className="sign-label text-sm text-lane">NO ACTIVE INCOMING DISPATCHES</div>
            <p className="text-xs text-lane/70">
              Confirm a crash on KM 1 MONITOR and let the 10-second countdown complete (or click DISPATCH NOW) to trigger a pre-arrival ER pager alert here.
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {queue.map((item) => (
              <div
                key={item.dispatch_id}
                className={item.bed_locked ? 'sign-board-green p-5 space-y-3' : 'sign-board-red p-5 space-y-3'}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="sign-board-yellow px-2.5 py-0.5 sign-label text-xs">
                    {item.hospital_name}
                  </span>
                  <span className="data-mono text-xs font-bold">
                    {item.bed_locked ? 'ICU BED LOCKED' : item.priority} • ETA {item.eta_minutes} MIN
                  </span>
                </div>

                <div className="grid grid-cols-3 gap-3 border-y border-lane/25 py-2.5">
                  <div>
                    <div className="sign-label text-[10px] text-lane/80">ISS SCORE</div>
                    <div className="gauge-num text-3xl font-bold text-lane">{item.iss_score}</div>
                  </div>
                  <div>
                    <div className="sign-label text-[10px] text-lane/80">OCCUPANTS</div>
                    <div className="gauge-num text-3xl font-bold text-lane">{item.occupant_count}</div>
                  </div>
                  <div>
                    <div className="sign-label text-[10px] text-lane/80">NOTIFIED</div>
                    <div className="data-mono text-xs font-bold text-centreyellow mt-2">{item.notified_at_utc}</div>
                  </div>
                </div>

                <div className="data-mono text-xs text-lane/90">
                  {item.location_name} • {item.vehicle_label}
                </div>

                <div className="flex flex-wrap gap-2 data-mono text-[11px]">
                  <span className="bg-asphalt/60 border border-lane/30 px-2 py-0.5 rounded-sign">
                    CT BAY: {item.ct_bay_prepped ? 'PREPPING' : item.requires_ct_scan ? 'NEEDED' : 'STANDBY'}
                  </span>
                  <span className="bg-asphalt/60 border border-lane/30 px-2 py-0.5 rounded-sign">
                    NEURO: {item.neuro_paged ? 'PAGED' : item.requires_neurosurgeon ? 'NEEDED' : 'STANDBY'}
                  </span>
                  <span className="bg-asphalt/60 border border-lane/30 px-2 py-0.5 rounded-sign">
                    BLOOD: {item.blood_reserved ? 'RESERVED' : item.requires_blood_bank ? 'NEEDED' : 'STANDBY'}
                  </span>
                </div>

                {!item.bed_locked && (
                  <button
                    type="button"
                    disabled={busyId === item.dispatch_id}
                    onClick={() => handleLockBed(item)}
                    className="sign-board-yellow w-full py-2 sign-label text-xs font-extrabold hover:opacity-90 disabled:opacity-50"
                  >
                    {busyId === item.dispatch_id ? 'LOCKING BAY...' : 'ACCEPT PATIENT & LOCK 1 ICU BED'}
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Live 6-Hospital ICU Capacity Board */}
      <div className="sign-panel p-5 space-y-3">
        <div className="sign-label text-xs text-centreyellow">
          LIVE NH-16 BHUBANESWAR HOSPITAL ICU CAPACITY
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
          {hospitals.map((h) => {
            const lockedDelta = queueData.live_bed_locks?.[h.hospital_id] ? true : false
            return (
              <div key={h.hospital_id} className="bg-asphalt border border-asphalt-border rounded-sign p-3.5 space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="sign-label text-xs text-lane">{h.short_name}</span>
                  <span className={`data-mono text-[10px] px-1.5 py-0.5 rounded-sm ${h.trauma_level === 'Level 1' ? 'bg-nhgreen text-lane' : 'bg-hazardorange text-asphalt font-bold'}`}>
                    {h.trauma_level}
                  </span>
                </div>
                <div className="flex items-baseline justify-between">
                  <span className="gauge-num text-3xl font-bold text-centreyellow">
                    {h.icu_beds_available}
                    <span className="text-sm text-lane/70 ml-1">/ {h.icu_beds_total} ICU</span>
                  </span>
                  {lockedDelta && <span className="data-mono text-[10px] text-nhgreen font-bold">ER LOCK ACTIVE</span>}
                </div>
                <div className="data-mono text-[11px] text-lane/75">
                  CT: {h.ct_scan_available ? 'READY' : 'NO'} • NEURO: {h.neurosurgeon_on_call ? 'ON CALL' : 'NO'} • BLOOD: {h.blood_bank_available ? 'YES' : 'NO'}
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
