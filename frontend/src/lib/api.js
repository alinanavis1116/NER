const BASE = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '');

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

function detailText(detail) {
  if (!detail) return null;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map((d) => d.msg || JSON.stringify(d)).join('; ');
  return JSON.stringify(detail);
}

async function request(path, options = {}) {
  const init = { ...options };
  if (init.json !== undefined) {
    init.body = JSON.stringify(init.json);
    init.headers = { 'Content-Type': 'application/json', ...(init.headers || {}) };
    delete init.json;
  }
  const res = await fetch(BASE + path, init);
  if (!res.ok) {
    let detail = null;
    try {
      detail = detailText((await res.json()).detail);
    } catch (e) {
      /* body was not JSON */
    }
    throw new ApiError(detail || `Request failed (${res.status})`, res.status);
  }
  return res.json();
}

export function wsUrl() {
  if (BASE) return BASE.replace(/^http/, 'ws') + '/ws';
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${proto}//${window.location.host}/ws`;
}

export function assetUrl(path) {
  return path ? BASE + path : null;
}

export const api = {
  health: () => request('/api/health'),
  network: () => request('/api/network'),
  vehicles: () => request('/api/vehicles'),
  alerts: () => request('/api/alerts'),
  incidents: () => request('/api/incidents?resolved=false'),
  dashboard: () => request('/api/dashboard'),
  plan: (body) => request('/api/routes/plan', { method: 'POST', json: body }),
  emergency: (destination) => request(`/api/routes/emergency?destination=${encodeURIComponent(destination)}`),
  vehicleRoute: (id) => request(`/api/vehicles/${id}/route`),
  alternatives: (id) => request(`/api/vehicles/${id}/alternatives`),
  reroute: (id, choice) => request(`/api/vehicles/${id}/reroute`, { method: 'POST', json: { choice } }),
  dispatch: (body) => request('/api/vehicles', { method: 'POST', json: body }),
  classify: (text) => request('/api/nlp/classify', { method: 'POST', json: { text } }),
  resolveIncident: (id) => request(`/api/incidents/${id}/resolve`, { method: 'POST' }),
  postIncident: (form) => request('/api/incidents', { method: 'POST', body: form }),
};
