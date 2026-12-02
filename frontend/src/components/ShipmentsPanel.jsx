import { useState } from 'react';
import { api } from '../lib/api';
import { CARGO_LABELS, PRIORITY_CHIP, VEHICLE_COLORS, fmtDuration } from '../lib/format';
import { Chip, Empty, Icon, ProgressBar, VehicleChip } from './ui';

const ORDER = { held: 0, delayed: 1, en_route: 2, delivered: 3 };

function DispatchForm({ hubs, onDone }) {
  const [form, setForm] = useState({ plate: '', driver: '', cargo_type: 'medicines', priority: 'high', origin: '', destination: '' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const vehicle = await api.dispatch(form);
      onDone(vehicle);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const options = hubs.map((h) => (
    <option key={h.id} value={h.code}>
      {h.name}
    </option>
  ));

  return (
    <form onSubmit={submit} className="card space-y-3 p-4">
      <h3 className="text-base font-semibold">Dispatch a shipment</h3>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="label" htmlFor="d-plate">Vehicle no.</label>
          <input id="d-plate" className="field" required minLength={4} value={form.plate} onChange={set('plate')} placeholder="AS01 AB 1234" />
        </div>
        <div>
          <label className="label" htmlFor="d-driver">Driver</label>
          <input id="d-driver" className="field" value={form.driver} onChange={set('driver')} />
        </div>
        <div>
          <label className="label" htmlFor="d-cargo">Cargo</label>
          <select id="d-cargo" className="field" value={form.cargo_type} onChange={set('cargo_type')}>
            {Object.entries(CARGO_LABELS).map(([key, label]) => (
              <option key={key} value={key}>{label}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="d-priority">Priority</label>
          <select id="d-priority" className="field" value={form.priority} onChange={set('priority')}>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="normal">Normal</option>
            <option value="low">Low</option>
          </select>
        </div>
        <div>
          <label className="label" htmlFor="d-from">From</label>
          <select id="d-from" className="field" required value={form.origin} onChange={set('origin')}>
            <option value="">Select</option>
            {options}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="d-to">To</label>
          <select id="d-to" className="field" required value={form.destination} onChange={set('destination')}>
            <option value="">Select</option>
            {options}
          </select>
        </div>
      </div>
      {error ? <p className="rounded-lg bg-clay-500/10 p-2 text-sm text-clay-700">{error}</p> : null}
      <button className="btn-primary w-full" disabled={busy}>{busy ? 'Planning route...' : 'Plan route and dispatch'}</button>
    </form>
  );
}

export default function ShipmentsPanel({ vehicles, hubs, selection, onSelect }) {
  const [adding, setAdding] = useState(false);
  const sorted = [...vehicles].sort((a, b) => (ORDER[a.status] ?? 4) - (ORDER[b.status] ?? 4) || a.plate.localeCompare(b.plate));
  const selectedId = selection && selection.type === 'vehicle' ? selection.id : null;

  return (
    <div className="space-y-3">
      <button type="button" className="btn-ghost w-full" onClick={() => setAdding((v) => !v)}>
        <Icon name={adding ? 'close' : 'plus'} /> {adding ? 'Cancel' : 'New shipment'}
      </button>
      {adding ? (
        <DispatchForm
          hubs={hubs}
          onDone={(vehicle) => {
            setAdding(false);
            onSelect({ type: 'vehicle', id: vehicle.id });
          }}
        />
      ) : null}
      {sorted.length === 0 ? <Empty>No shipments are being tracked.</Empty> : null}
      <ul className="space-y-2">
        {sorted.map((v) => (
          <li key={v.id}>
            <button
              type="button"
              onClick={() => onSelect({ type: 'vehicle', id: v.id })}
              className={`w-full rounded-xl border bg-white p-3 text-left transition hover:shadow-leaf ${v.id === selectedId ? 'border-river-500 ring-2 ring-river-400/40' : 'border-bark-100'}`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-semibold text-bark-800">{v.plate}</span>
                <VehicleChip status={v.status} />
              </div>
              <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-bark-500">
                <span>{CARGO_LABELS[v.cargo_type] || v.cargo_type}</span>
                <Chip className={PRIORITY_CHIP[v.priority]}>{v.priority}</Chip>
                {v.anomaly ? <Chip className="bg-violet-100 text-violet-700">Anomaly</Chip> : null}
              </div>
              <div className="mt-2 flex items-center justify-between text-xs text-bark-600">
                <span>{v.origin.name} to {v.destination.name}</span>
                <span className="tabular-nums">{Math.round(v.progress_pct)}%</span>
              </div>
              <div className="mt-1"><ProgressBar value={v.progress_pct} color={VEHICLE_COLORS[v.status]} /></div>
              {v.status !== 'delivered' ? (
                <div className="mt-1.5 flex justify-between text-[11px] text-bark-500">
                  <span>ETA {v.status === 'held' ? 'unknown' : fmtDuration(v.eta_remaining_min)}</span>
                  {v.delay_min >= 30 ? <span className="font-semibold text-clay-600">+{fmtDuration(v.delay_min)} late</span> : <span>On plan</span>}
                </div>
              ) : null}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
