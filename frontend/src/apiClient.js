const jsonHeaders = { 'Content-Type': 'application/json' }

async function requestJson(url, options = {}) {
  const res = await fetch(url, options)
  if (!res.ok) {
    const text = await res.text()
    throw new Error(`${res.status} ${res.statusText}: ${text}`)
  }
  return res.json()
}

export const api = {
  getScenarios: () => requestJson('/scenarios'),
  getScenario: (id) => requestJson(`/scenarios/${encodeURIComponent(id)}`),
  getHospitals: () => requestJson('/hospitals'),
  runPipeline: (payload) =>
    requestJson('/api/v1/run-pipeline', {
      method: 'POST',
      headers: jsonHeaders,
      body: JSON.stringify(payload),
    }),
  predictRisk: (payload) =>
    requestJson('/predict-risk', {
      method: 'POST',
      headers: jsonHeaders,
      body: JSON.stringify(payload),
    }),
  predictRiskUpload: (formData) =>
    requestJson('/api/v1/pre-crash-risk/upload', {
      method: 'POST',
      body: formData,
    }),
  detectCrash: (payload) =>
    requestJson('/detect-crash', {
      method: 'POST',
      headers: jsonHeaders,
      body: JSON.stringify(payload),
    }),
  detectCrashUpload: (formData) =>
    requestJson('/api/v1/crash-fusion/upload', {
      method: 'POST',
      body: formData,
    }),
  assessSafety: (payload) =>
    requestJson('/api/v1/occupant-safety', {
      method: 'POST',
      headers: jsonHeaders,
      body: JSON.stringify(payload),
    }),
  routeAmbulance: (payload) =>
    requestJson('/route', {
      method: 'POST',
      headers: jsonHeaders,
      body: JSON.stringify(payload),
    }),
  dispatchAlert: (payload) =>
    requestJson('/dispatch', {
      method: 'POST',
      headers: jsonHeaders,
      body: JSON.stringify(payload),
    }),
  runTriage: (payload) =>
    requestJson('/api/v1/responder-triage', {
      method: 'POST',
      headers: jsonHeaders,
      body: JSON.stringify(payload),
    }),
  getBenchmarks: (refresh = false) =>
    requestJson(`/api/v1/evaluation/failure-modes?refresh=${refresh ? 'true' : 'false'}`),
  getErQueue: () => requestJson('/api/v1/er/queue'),
  notifyEr: (payload) =>
    requestJson('/api/v1/er/notify', {
      method: 'POST',
      headers: jsonHeaders,
      body: JSON.stringify(payload),
    }),
  lockErBed: (payload) =>
    requestJson('/api/v1/er/lock-bed', {
      method: 'POST',
      headers: jsonHeaders,
      body: JSON.stringify(payload),
    }),
  resetEr: () =>
    requestJson('/api/v1/er/reset', {
      method: 'POST',
      headers: jsonHeaders,
    }),
}
