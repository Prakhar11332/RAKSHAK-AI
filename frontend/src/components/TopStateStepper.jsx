import React from 'react'

const STEPS = [
  { id: 'MONITORING', short: 'MONITORING', color: 'bg-nhgreen' },
  { id: 'PRE-CRASH WARNING', short: 'PRE-CRASH WARNING', color: 'bg-hazardorange' },
  { id: 'CRASH CONFIRMED', short: 'CRASH CONFIRMED', color: 'bg-kerbred' },
  { id: 'DISPATCHED', short: 'DISPATCHED', color: 'bg-nhgreen' },
]

export default function TopStateStepper({
  kernelState,
  remainingSeconds,
  isSandbox,
  onCancelCountdown,
  onDispatchNow,
  onTriggerCountdown,
  onResetMonitoring,
}) {
  const activeIdx = Math.max(0, STEPS.findIndex((s) => s.id === kernelState))
  const carLeftPct = (activeIdx / (STEPS.length - 1)) * 100

  return (
    <header className="bg-asphalt-card border-b border-asphalt-border px-5 py-4">
      <div className="max-w-7xl mx-auto flex flex-col xl:flex-row xl:items-center justify-between gap-4">
        {/* Horizontal Road State Stepper */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-3 mb-2">
            {/* Yellow Warning Sign SANDBOX Badge */}
            <div
              className="sign-board-yellow px-2.5 py-1 flex items-center gap-1.5 shrink-0"
              title="Real emergency numbers are never dialed"
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path
                  d="M12 3L22 20H2L12 3Z"
                  stroke="#1A1C1E"
                  strokeWidth="2.4"
                  fill="#F5B800"
                />
                <path d="M12 9.5V14.5" stroke="#1A1C1E" strokeWidth="2.4" strokeLinecap="square" />
                <rect x="10.9" y="16.5" width="2.2" height="2.2" fill="#1A1C1E" />
              </svg>
              <span className="sign-label text-[11px] font-extrabold">
                {isSandbox ? 'SANDBOX' : 'TWILIO TEST'}
              </span>
            </div>

            <span className="data-mono text-xs text-lane/75 truncate">
              NH-16 EMERGENCY KERNEL STATE MACHINE
            </span>
          </div>

          {/* Road Track + Sliding Car Marker */}
          <div className="relative pt-5 pb-1 px-4">
            <div className="relative h-5 bg-asphalt border-y border-asphalt-border rounded-sign flex items-center">
              <div
                className="w-full h-0.5"
                style={{
                  backgroundImage:
                    'repeating-linear-gradient(to right, #F5B800 0 12px, transparent 12px 22px)',
                }}
              />
              {/* Sliding Top-Down Car Marker */}
              <div
                className="absolute top-1/2 -translate-y-1/2 -translate-x-1/2 transition-all duration-500 ease-out z-10"
                style={{ left: `${carLeftPct}%` }}
                aria-label={`Current state: ${kernelState}`}
              >
                <svg width="34" height="18" viewBox="0 0 34 18" fill="none">
                  <rect x="1" y="2" width="32" height="14" rx="3" fill="#F5B800" stroke="#1A1C1E" strokeWidth="1.5" />
                  <rect x="9" y="4" width="12" height="10" rx="1.5" fill="#1A1C1E" />
                  <rect x="27" y="4" width="3" height="3" fill="#F1EEE3" />
                  <rect x="27" y="11" width="3" height="3" fill="#F1EEE3" />
                  <rect x="2" y="4" width="2" height="3" fill="#C4161C" />
                  <rect x="2" y="11" width="2" height="3" fill="#C4161C" />
                </svg>
              </div>
            </div>

            {/* 4 Stop Labels */}
            <div className="grid grid-cols-4 gap-2 mt-2">
              {STEPS.map((step, idx) => {
                const isCurrent = idx === activeIdx
                const isPassed = idx < activeIdx
                return (
                  <div
                    key={step.id}
                    className={`text-[11px] sign-label ${
                      idx === 0
                        ? 'text-left'
                        : idx === STEPS.length - 1
                        ? 'text-right'
                        : 'text-center'
                    } ${
                      isCurrent
                        ? 'text-centreyellow'
                        : isPassed
                        ? 'text-lane/85'
                        : 'text-lane/45'
                    }`}
                  >
                    {step.short}
                  </div>
                )
              })}
            </div>
          </div>
        </div>

        {/* Circular Speed-Limit 10s Countdown Sign OR Manual Controls */}
        <div className="flex items-center gap-3 shrink-0">
          {kernelState === 'CRASH CONFIRMED' ? (
            <div className="flex items-center gap-3 sign-panel px-3 py-2">
              {/* Circular Speed-Limit Style Countdown Sign */}
              <div
                className="w-16 h-16 rounded-full bg-lane border-[6px] border-kerbred flex flex-col items-center justify-center shrink-0"
                role="timer"
                aria-live="polite"
                aria-label={`Auto dispatch in ${remainingSeconds} seconds`}
              >
                <span className="gauge-num text-2xl font-bold text-asphalt leading-none">
                  {remainingSeconds}
                </span>
                <span className="sign-label text-[8px] text-asphalt leading-none mt-0.5">SEC</span>
              </div>

              <div className="flex flex-col gap-1.5">
                <button
                  type="button"
                  onClick={onCancelCountdown}
                  className="sign-board-green px-4 py-1.5 sign-label text-xs font-extrabold hover:opacity-90"
                >
                  CANCEL ALARM
                </button>
                <button
                  type="button"
                  onClick={onDispatchNow}
                  className="sign-board-red px-4 py-1 sign-label text-[11px] hover:opacity-90"
                >
                  DISPATCH NOW
                </button>
              </div>
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onTriggerCountdown}
                className="sign-board-yellow px-3.5 py-2 sign-label text-xs hover:opacity-90"
              >
                TEST 10S COUNTDOWN
              </button>
              <button
                type="button"
                onClick={onResetMonitoring}
                className="sign-panel px-3.5 py-2 sign-label text-xs text-lane hover:border-lane/70"
              >
                RESET
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}
