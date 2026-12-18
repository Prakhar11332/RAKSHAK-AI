let audioCtx = null

function getAudioContext() {
  if (typeof window === 'undefined') return null
  const Ctx = window.AudioContext || window.webkitAudioContext
  if (!Ctx) return null
  if (!audioCtx) audioCtx = new Ctx()
  if (audioCtx.state === 'suspended') {
    audioCtx.resume().catch(() => {})
  }
  return audioCtx
}

function playTone(freq, durationMs, type = 'square', gainLevel = 0.08, delayMs = 0) {
  const ctx = getAudioContext()
  if (!ctx) return
  try {
    const start = ctx.currentTime + delayMs / 1000
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.type = type
    osc.frequency.setValueAtTime(freq, start)
    gain.gain.setValueAtTime(gainLevel, start)
    gain.gain.exponentialRampToValueAtTime(0.0001, start + durationMs / 1000)
    osc.connect(gain)
    gain.connect(ctx.destination)
    osc.start(start)
    osc.stop(start + durationMs / 1000)
  } catch {
    // Ignore autoplay blocks gracefully
  }
}

export function playPreCrashAlarm(enabled = true) {
  if (!enabled) return
  playTone(880, 140, 'square', 0.06, 0)
  playTone(880, 140, 'square', 0.06, 200)
}

export function playCrashImpactChime(enabled = true) {
  if (!enabled) return
  playTone(620, 180, 'sawtooth', 0.07, 0)
  playTone(440, 260, 'sawtooth', 0.07, 210)
}

export function playErPagerTone(enabled = true) {
  if (!enabled) return
  playTone(1046, 120, 'triangle', 0.07, 0)
  playTone(1318, 180, 'triangle', 0.07, 150)
}

export function speakText(text, lang = 'en') {
  if (typeof window === 'undefined' || !('speechSynthesis' in window) || !text) return false
  try {
    window.speechSynthesis.cancel()
    const utter = new SpeechSynthesisUtterance(text)
    utter.lang = lang === 'hi' ? 'hi-IN' : lang === 'or' ? 'or-IN' : 'en-IN'
    utter.rate = 0.95
    window.speechSynthesis.speak(utter)
    return true
  } catch {
    return false
  }
}

export function stopSpeaking() {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return
  try {
    window.speechSynthesis.cancel()
  } catch {
    // Ignore
  }
}
