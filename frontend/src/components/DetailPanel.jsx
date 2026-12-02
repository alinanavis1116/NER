import { useEffect, useState } from 'react';
import { api, assetUrl } from '../lib/api';
import {
  CARGO_LABELS,
  CONNECTIVITY_CHIP,
  PRIORITY_CHIP,
  fmtDuration,
  pct,
  timeAgo,
} from '../lib/format';
import { RouteCard } from './RouteCards';
import { Chip, FactorBars, Icon, RiskMeter, Spinner, StatusChip, VehicleChip, causeText } from './ui';

function Shell({ title, subtitle, onClose, children }) {
  return (
    <section className="card p-4">
      <div className="mb-3 flex items-start justify-between gap-3">
        <div>
          <h3 className="text-lg font-semibold leading-tight">{title}</h3>
          {subtitle ? <p className="text-xs text-bark-500">{subtitle}</p> : null}
        </div>
        <button type="button" onClick={onClose} className="rounded-lg p-1 text-bark-400 hover:bg-bark-100" aria-label="Close details">
          <Icon name="close" />
        </button>
      </div>
      {children}
    </section>
  );
}

function Row({ label, children }) {
  return (
    <div className="flex items-start justify-between gap-3 py-1 text-sm">
      <span className="text-bark-500">{label}</span>
      <span className="text-right font-medium text-bark-800">{children}</span>
    </div>
  );
}

export function CorridorDetail({ corridor, incidents, onClose, onSelect }) {
  const related = incidents.filter((i) => i.corridor_id === corridor.id);
  return (
    <Shell title={corridor.name} subtitle={`${corridor.code} - ${Math.round(corridor.length_km)} km`} onClose={onClose}>
      <div className="space-y-3">
        <div className="flex items-center gap-2">
          <StatusChip status={corridor.status} />
          <span className="text-xs text-bark-500">Main cause: {causeText(corridor.cause)}</span>
        </div>
        <div>
          <div className="label">Chance of disruption in the next 24 h</div>
          <RiskMeter risk={corridor.risk} />
        </div>
        <div className="grid grid-cols-3 gap-2 text-center">
          <div className="rounded-xl bg-sand-100 p-2">
            <div className="text-[10px] uppercase tracking-wide text-bark-400">Rain 24 h</div>
            <div className="text-sm font-semibold tabular-nums">{corridor.rain_24h} mm</div>
          </div>
          <div className="rounded-xl bg-sand-100 p-2">
            <div className="text-[10px] uppercase tracking-wide text-bark-400">Forecast 48 h</div>
            <div className="text-sm font-semibold tabular-nums">{corridor.rain_48h_forecast} mm</div>
          </div>
          <div className="rounded-xl bg-sand-100 p-2">
            <div className="text-[10px] uppercase tracking-wide text-bark-400">Slow-down</div>
            <div className="text-sm font-semibold tabular-nums">
              {corridor.status === 'blocked' ? 'Closed' : `x${corridor.delay_factor.toFixed(2)}`}
            </div>
          </div>
        </div>
        <div>
          <div className="label">Why (SHAP risk drivers)</div>
          <FactorBars factors={corridor.factors} />
        </div>
        {related.length > 0 ? (
          <div>
            <div className="label">Open field reports</div>
            <ul className="space-y-1">
              {related.map((inc) => (
                <li key={inc.id}>
                  <button type="button" className="w-full rounded-lg bg-sand-100 p-2 text-left text-xs hover:bg-sand-200" onClick={() => onSelect({ type: 'incident', id: inc.id })}>
                    <span className="font-semibold capitalize">{inc.type.replace('_', ' ')}</span> - severity {inc.severity} - {timeAgo(inc.reported_at)}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </div>
    </Shell>
  );
}

export function VehicleDetail({ vehicle, onClose, setOverlay, setActiveRouteId }) {
  const [alt, setAlt] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  useEffect(() => {
    setAlt(null);
    setError(null);
    setNotice(null);
  }, [vehicle.id]);

  const showCurrent = async () => {
    setError(null);
    try {
      const route = await api.vehicleRoute(vehicle.id);
      setOverlay({ title: `${vehicle.plate} route`, routes: [route] });
      setActiveRouteId('current');
    } catch (e) {
      setError(e.message);
    }
  };

  const suggest = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await api.alternatives(vehicle.id);
      setAlt(result);
      const routes = [];
      if (result.current) routes.push(result.current);
      routes.push(...result.routes);
      setOverlay({ title: `${vehicle.plate} alternatives`, routes });
      setActiveRouteId(result.routes.length ? result.routes[0].id : 'current');
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const apply = async (index) => {
    setBusy(true);
    setError(null);
    try {
      await api.reroute(vehicle.id, index);
      setAlt(null);
      setOverlay(null);
      setNotice('New route applied. The driver has been re-routed.');
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const delivered = vehicle.status === 'delivered';
  return (
    <Shell title={vehicle.plate} subtitle={`${vehicle.origin.name} to ${vehicle.destination.name}`} onClose={onClose}>
      <div className="space-y-3">
        <div className="flex flex-wrap items-center gap-1.5">
          <VehicleChip status={vehicle.status} />
          <Chip className={PRIORITY_CHIP[vehicle.priority]}>{vehicle.priority} priority</Chip>
          {vehicle.affected ? <Chip className="bg-clay-500/15 text-clay-700">Route affected</Chip> : null}
          {vehicle.anomaly ? <Chip className="bg-violet-100 text-violet-700">Unusual movement</Chip> : null}
        </div>
        <div className="divide-y divide-bark-100">
          <Row label="Cargo">{CARGO_LABELS[vehicle.cargo_type] || vehicle.cargo_type}</Row>
          <Row label="Driver">{vehicle.driver || '-'}</Row>
          <Row label="On corridor">{vehicle.corridor_name || '-'}</Row>
          <Row label="Progress">{Math.round(vehicle.progress_pct)}%</Row>
          <Row label="Speed">{Math.round(vehicle.speed_kmph)} km/h</Row>
          <Row label="ETA remaining">{delivered ? 'Delivered' : vehicle.status === 'held' ? 'Unknown - held' : fmtDuration(vehicle.eta_remaining_min)}</Row>
          <Row label="Delay vs plan">{vehicle.delay_min >= 1 ? fmtDuration(vehicle.delay_min) : 'None'}</Row>
          <Row label="Last update">{timeAgo(vehicle.last_seen)}</Row>
        </div>
        {!delivered ? (
          <div className="flex gap-2">
            <button type="button" className="btn-ghost flex-1" onClick={showCurrent}>Show route</button>
            <button type="button" className="btn-primary flex-1" onClick={suggest} disabled={busy}>
              <Icon name="route" /> Alternate route
            </button>
          </div>
        ) : null}
        {busy ? <Spinner label="Working..." /> : null}
        {error ? <p className="rounded-lg bg-clay-500/10 p-2 text-sm text-clay-700">{error}</p> : null}
        {notice ? <p className="rounded-lg bg-moss-100 p-2 text-sm text-moss-800">{notice}</p> : null}
        {alt ? (
          <div className="space-y-2">
            {alt.turn_back ? (
              <p className="rounded-lg bg-sun-400/20 p-2 text-xs text-sun-600">
                The road ahead is blocked. The vehicle must first turn back to {alt.from_hub.name}.
              </p>
            ) : (
              <p className="text-xs text-bark-500">Alternatives are planned from {alt.from_hub.name}, the next hub ahead.</p>
            )}
            {alt.message ? <p className="rounded-lg bg-sand-100 p-2 text-xs text-bark-600">{alt.message}</p> : null}
            {alt.routes.map((route, index) => (
              <RouteCard
                key={route.id}
                route={route}
                active={false}
                onSelect={setActiveRouteId}
                action={
                  <button type="button" className="btn-primary w-full" disabled={busy} onClick={() => apply(index)}>
                    <Icon name="check" /> Apply this route
                  </button>
                }
              />
            ))}
            {alt.routes.length === 0 && alt.reachable === false ? (
              <p className="rounded-lg bg-clay-500/10 p-2 text-sm text-clay-700">No open alternative exists right now.</p>
            ) : null}
          </div>
        ) : null}
      </div>
    </Shell>
  );
}

export function HubDetail({ hub, row, onClose, setOverlay, setActiveRouteId }) {
  const [emergency, setEmergency] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    setEmergency(null);
    setError(null);
  }, [hub.id]);

  const load = async () => {
    setBusy(true);
    setError(null);
    try {
      const result = await api.emergency(hub.code);
      setEmergency(result);
      if (result.route) {
        setOverlay({ title: `Emergency route to ${hub.name}`, routes: [{ ...result.route, kind: 'emergency', id: 'emergency' }] });
        setActiveRouteId('emergency');
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Shell title={hub.name} subtitle={`${hub.district}, ${hub.state}`} onClose={onClose}>
      <div className="space-y-3">
        <div className="flex items-center gap-2">
          {hub.is_depot ? <Chip className="bg-river-400/20 text-river-600">Supply depot</Chip> : null}
          {row ? <Chip className={CONNECTIVITY_CHIP[row.status]}>{row.status}</Chip> : null}
        </div>
        {row && !hub.is_depot ? (
          <div className="divide-y divide-bark-100">
            <Row label="Connectivity">{row.connectivity}%</Row>
            <Row label="Nearest supply route">{row.eta_hours === null ? 'Cut off' : `${row.eta_hours} h via ${row.via}`}</Row>
          </div>
        ) : null}
        {!hub.is_depot ? (
          <button type="button" className="btn-primary w-full" onClick={load} disabled={busy}>
            <Icon name="alert" /> Show emergency route
          </button>
        ) : null}
        {busy ? <Spinner label="Planning..." /> : null}
        {error ? <p className="rounded-lg bg-clay-500/10 p-2 text-sm text-clay-700">{error}</p> : null}
        {emergency ? (
          emergency.reachable ? (
            <div className="space-y-2">
              {emergency.message ? <p className="rounded-lg bg-sun-400/20 p-2 text-xs text-sun-600">{emergency.message}</p> : null}
              <p className="text-xs text-bark-500">From depot {emergency.depot.name}</p>
              <RouteCard route={{ ...emergency.route, kind: 'emergency', label: 'Emergency route' }} active onSelect={() => {}} />
            </div>
          ) : (
            <p className="rounded-lg bg-clay-500/10 p-2 text-sm text-clay-700">{emergency.message}</p>
          )
        ) : null}
      </div>
    </Shell>
  );
}

export function IncidentDetail({ incident, onClose, onResolved }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const resolve = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.resolveIncident(incident.id);
      onResolved();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Shell title={incident.type.replace('_', ' ')} subtitle={`Severity ${incident.severity} of 5 - ${timeAgo(incident.reported_at)}`} onClose={onClose}>
      <div className="space-y-3">
        <p className="text-sm text-bark-700">{incident.description || 'No description provided.'}</p>
        {incident.photo_url ? (
          <img src={assetUrl(incident.photo_url)} alt="Field report" className="max-h-48 w-full rounded-xl object-cover" />
        ) : null}
        <div className="divide-y divide-bark-100">
          <Row label="Reported by">{incident.reporter || 'Unknown'}</Row>
          <Row label="Corridor">{incident.corridor_name || 'Not linked to a corridor'}</Row>
          {incident.nlp_confidence ? <Row label="Auto-classified">{pct(incident.nlp_confidence)} confidence</Row> : null}
        </div>
        {error ? <p className="rounded-lg bg-clay-500/10 p-2 text-sm text-clay-700">{error}</p> : null}
        <button type="button" className="btn-primary w-full" onClick={resolve} disabled={busy}>
          <Icon name="check" /> Mark as cleared
        </button>
      </div>
    </Shell>
  );
}
