import React from 'react'
import { NavLink } from 'react-router-dom'

const KM_STONES = [
  { to: '/monitor', km: 'KM 1', label: 'MONITOR', hi: 'निगरानी', or: 'ନଜର' },
  { to: '/dispatch', km: 'KM 2', label: 'DISPATCH', hi: 'डिस्पैच', or: 'ଡିସପ୍ୟାଚ୍' },
  { to: '/triage', km: 'KM 3', label: 'TRIAGE', hi: 'ट्राइएज', or: 'ଟ୍ରାଇଏଜ୍' },
  { to: '/benchmarks', km: 'KM 4', label: 'BENCHMARKS', hi: 'बेंचमार्क', or: 'ବେଞ୍ଚମାର୍କ' },
  { to: '/er-console', km: 'KM 5', label: 'ER CONSOLE', hi: 'अस्पताल ER', or: 'ହସ୍ପିଟାଲ ER' },
]

export default function HighwaySidebar({
  scenarios,
  selectedScenarioId,
  onSelectScenario,
  language,
  onChangeLanguage,
  trafficMode,
  onChangeTrafficMode,
  audioEnabled,
  onToggleAudio,
  erQueueCount = 0,
  hospitalOverrides,
  onToggleOverride,
}) {
  return (
    <aside className="w-full lg:w-72 shrink-0 bg-asphalt-card border-b lg:border-b-0 lg:border-r border-asphalt-border p-5 flex flex-col gap-5">
      {/* NH-16 Route Shield Header */}
      <div className="sign-board-green p-3.5">
        <div className="flex items-center justify-between gap-2">
          <div className="sign-board-yellow px-2 py-0.5 text-xs font-extrabold tracking-widest">
            NH 16
          </div>
          <span className="data-mono text-[11px] tracking-wider opacity-90">BBSR CORRIDOR</span>
        </div>
        <h1 className="sign-label text-lg mt-2 leading-tight">RAKSHAK-AI KERNEL</h1>
        <p className="text-xs text-lane/80 mt-0.5">Real-Time Emergency Care PoC</p>
      </div>

      {/* Kilometre Stone Navigation */}
      <nav aria-label="Highway Kilometre Navigation" className="grid grid-cols-2 lg:grid-cols-1 gap-2.5">
        {KM_STONES.map((stone) => {
          const localizedSub = language === 'hi' ? stone.hi : language === 'or' ? stone.or : null
          const isErBadge = stone.to === '/er-console' && erQueueCount > 0
          return (
            <NavLink
              key={stone.to}
              to={stone.to}
              className={({ isActive }) =>
                `block transition-transform duration-150 ${
                  isActive ? 'translate-x-0.5' : 'opacity-85 hover:opacity-100'
                }`
              }
            >
              {({ isActive }) => (
                <div
                  className={`overflow-hidden border-2 ${
                    isActive
                      ? 'border-nhgreen ring-2 ring-centreyellow'
                      : 'border-asphalt-border hover:border-lane/60'
                  }`}
                  style={{ borderRadius: '18px 18px 5px 5px' }}
                >
                  {/* Milestone Yellow Top */}
                  <div className="bg-centreyellow text-asphalt px-3 py-1 flex items-center justify-between border-b-2 border-asphalt">
                    <span className="gauge-num text-base font-bold tracking-wider">{stone.km}</span>
                    <span className="data-mono text-[10px] font-semibold">
                      {isErBadge ? `ALERT (${erQueueCount})` : isActive ? 'ACTIVE' : 'NH-16'}
                    </span>
                  </div>
                  {/* Milestone Warm-White Body */}
                  <div className="bg-lane text-asphalt px-3 py-1.5 flex items-center justify-between">
                    <div>
                      <div className="sign-label text-sm font-extrabold tracking-wider">
                        {stone.label}
                      </div>
                      {localizedSub && (
                        <div className="text-xs font-semibold text-asphalt/80">{localizedSub}</div>
                      )}
                    </div>
                    <span
                      className={`inline-block w-2.5 h-2.5 ${
                        isErBadge ? 'bg-kerbred' : isActive ? 'bg-nhgreen' : 'bg-asphalt/25'
                      }`}
                      style={{ borderRadius: '2px' }}
                    />
                  </div>
                </div>
              )}
            </NavLink>
          )
        })}
      </nav>

      {/* Scenario, Traffic & Language Controls */}
      <div className="sign-panel p-3.5 flex flex-col gap-3">
        <div>
          <label className="sign-label text-[11px] text-centreyellow block mb-1.5">
            Active Highway Scenario
          </label>
          <select
            value={selectedScenarioId}
            onChange={(e) => onSelectScenario(e.target.value)}
            className="w-full bg-asphalt text-lane border border-asphalt-border rounded-sign px-2.5 py-2 text-xs font-medium focus:outline-none focus:border-centreyellow"
          >
            {scenarios.map((s) => (
              <option key={s.scenario_id} value={s.scenario_id}>
                {s.title}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="sign-label text-[11px] text-centreyellow block mb-1.5">
            NH-16 Corridor Traffic
          </label>
          <select
            value={trafficMode}
            onChange={(e) => onChangeTrafficMode(e.target.value)}
            className="w-full bg-asphalt text-lane border border-asphalt-border rounded-sign px-2.5 py-1.5 text-xs font-medium focus:outline-none focus:border-centreyellow"
          >
            <option value="free_flow">Free Flow Highway</option>
            <option value="peak_monsoon_bottleneck">Peak Monsoon Bottleneck</option>
            <option value="rasulgarh_flyover_jam">Rasulgarh Flyover Jam</option>
          </select>
        </div>

        <div>
          <label className="sign-label text-[11px] text-centreyellow block mb-1.5">
            Language / भाषा / ଭାଷା
          </label>
          <div className="grid grid-cols-3 gap-1.5">
            {[
              { code: 'en', label: 'EN' },
              { code: 'hi', label: 'हिन्दी' },
              { code: 'or', label: 'ଓଡ଼ିଆ' },
            ].map((item) => (
              <button
                key={item.code}
                type="button"
                onClick={() => onChangeLanguage(item.code)}
                className={`py-1.5 px-2 text-xs font-bold rounded-sign border transition-colors ${
                  language === item.code
                    ? 'bg-centreyellow text-asphalt border-centreyellow'
                    : 'bg-asphalt text-lane border-asphalt-border hover:border-lane/60'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
        </div>

        <button
          type="button"
          onClick={onToggleAudio}
          className={`w-full py-1.5 px-3 sign-label text-[11px] rounded-sign border ${
            audioEnabled
              ? 'bg-nhgreen text-lane border-lane/50'
              : 'bg-asphalt text-lane/70 border-asphalt-border'
          }`}
        >
          {audioEnabled ? 'AUDIO ALARMS: ON' : 'AUDIO ALARMS: MUTED'}
        </button>
      </div>

      {/* Hospital Readiness Simulation Overrides */}
      <div className="sign-panel p-3.5 flex flex-col gap-2">
        <div className="sign-label text-[11px] text-lane/80">
          Hospital Overrides (Sim)
        </div>
        {[
          { key: 'aiims_icu_full', label: 'AIIMS ICU Full (0 beds)' },
          { key: 'care_ct_down', label: 'CARE CT Offline' },
          { key: 'apollo_no_neuro', label: 'Apollo Neurosurgeon Busy' },
        ].map((item) => (
          <label key={item.key} className="flex items-center gap-2 text-xs text-lane/90 cursor-pointer">
            <input
              type="checkbox"
              checked={Boolean(hospitalOverrides[item.key])}
              onChange={() => onToggleOverride(item.key)}
              className="accent-centreyellow w-3.5 h-3.5"
            />
            <span>{item.label}</span>
          </label>
        ))}
        <p className="data-mono text-[10px] text-lane/60 pt-1 border-t border-asphalt-border">
          SYNTHETIC TELEMETRY &amp; SIMULATED DISPATCH
        </p>
      </div>
    </aside>
  )
}
