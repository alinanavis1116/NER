import { useState } from 'react';
import { api } from '../lib/api';
import { InsightBanner, RouteCard } from './RouteCards';
import { Spinner } from './ui';

export default function PlannerPanel({ hubs, overlay, setOverlay, activeRouteId, setActiveRouteId }) {
  const [form, setForm] = useState({ origin: '', destination: '', priority: 'normal', emergency: false });
  const [plan, setPlan] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.type === 'checkbox' ? e.target.checked : e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const result = await api.plan(form);
      setPlan(result);
      const routes = [...result.routes];
      if (result.baseline) routes.push(result.baseline);
      setOverlay(routes.length ? { title: 'Route planner', routes } : null);
      setActiveRouteId(result.routes.length ? result.routes[0].id : null);
    } catch (err) {
      setError(err.message);
      setPlan(null);
      setOverlay(null);
    } finally {
      setBusy(false);
    }
  };

  const options = hubs.map((h) => (
    <option key={h.id} value={h.code}>{h.name} ({h.state})</option>
  ));

  return (
    <div className="space-y-3">
      <form onSubmit={submit} className="card space-y-3 p-4">
        <p className="text-sm text-bark-600">
          Routes are ranked by <em>predicted</em> disruption risk, not distance alone. Blocked roads are never used.
        </p>
        <div>
          <label className="label" htmlFor="p-from">From</label>
          <select id="p-from" className="field" required value={form.origin} onChange={set('origin')}>
            <option value="">Select origin</option>
            {options}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="p-to">To</label>
          <select id="p-to" className="field" required value={form.destination} onChange={set('destination')}>
            <option value="">Select destination</option>
            {options}
          </select>
        </div>
        <div className="grid grid-cols-2 items-end gap-3">
          <div>
            <label className="label" htmlFor="p-priority">Cargo priority</label>
            <select id="p-priority" className="field" value={form.priority} onChange={set('priority')}>
              <option value="critical">Critical (medicines)</option>
              <option value="high">High (food)</option>
              <option value="normal">Normal</option>
              <option value="low">Low</option>
            </select>
          </div>
          <label className="flex items-center gap-2 pb-2 text-sm font-medium text-bark-700">
            <input type="checkbox" checked={form.emergency} onChange={set('emergency')} className="h-4 w-4 rounded border-bark-300 text-moss-600" />
            Emergency mode
          </label>
        </div>
        <button className="btn-primary w-full" disabled={busy}>Find best route</button>
      </form>

      {busy ? <Spinner label="Scoring routes..." /> : null}
      {error ? <p className="rounded-xl bg-clay-500/10 p-3 text-sm text-clay-700">{error}</p> : null}

      {plan && !plan.reachable ? (
        <p className="rounded-xl bg-clay-500/10 p-3 text-sm text-clay-700">{plan.message}</p>
      ) : null}
      {plan && plan.reachable ? (
        <div className="space-y-2">
          {plan.message ? <p className="rounded-xl bg-sun-400/20 p-3 text-sm text-sun-600">{plan.message}</p> : null}
          <InsightBanner insight={plan.insight} />
          {plan.routes.map((route) => (
            <RouteCard key={route.id} route={route} active={activeRouteId === route.id} onSelect={setActiveRouteId} />
          ))}
          {plan.baseline && overlay ? (
            <RouteCard route={plan.baseline} active={activeRouteId === 'baseline'} onSelect={setActiveRouteId} />
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
