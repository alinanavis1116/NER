import { CONNECTIVITY_CHIP, fmtDuration, pct, timeAgo } from '../lib/format';
import { Chip, Empty, FactorBars, RiskMeter, Spinner, Stat, StatusChip, causeText } from '../components/ui';

const GAP_LABELS = {
  cut_off: 'Cut off',
  low_reliability: 'Unreliable access',
  long_eta: 'Very long travel time',
};

function Section({ title, hint, children }) {
  return (
    <section className="card p-4">
      <div className="mb-3">
        <h2 className="text-lg font-semibold">{title}</h2>
        {hint ? <p className="text-xs text-bark-500">{hint}</p> : null}
      </div>
      {children}
    </section>
  );
}

function ConnectivityBar({ value, status }) {
  const color = { good: '#4f7f47', degraded: '#d9a441', critical: '#b5533c', inaccessible: '#3f2d20' }[status] || '#4f7f47';
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 w-24 overflow-hidden rounded-full bg-bark-100">
        <div className="h-full rounded-full" style={{ width: `${value}%`, background: color }} />
      </div>
      <span className="w-9 text-right text-xs font-semibold tabular-nums">{value}%</span>
    </div>
  );
}

export default function DashboardPage({ live }) {
  const d = live.dashboard;
  if (!d) {
    return (
      <div className="p-6">
        {live.error ? <Empty>Cannot reach the server yet. {live.error}</Empty> : <Spinner label="Loading network intelligence..." />}
      </div>
    );
  }
  const { summary } = d;
  const c = summary.corridors;
  const totalCorridors = c.open + c.at_risk + c.high_risk + c.blocked;
  const s = summary.shipments;
  const active = s.en_route + s.delayed + s.held;
  const districts = [...d.connectivity].filter((r) => !r.is_depot).sort((a, b) => a.connectivity - b.connectivity);
  const emergency = d.emergency || [];

  return (
    <div className="mx-auto max-w-7xl space-y-4 p-3 lg:p-5">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-2xl font-semibold">Network intelligence</h1>
          <p className="text-sm text-bark-500">Predict before you reroute - risk is forecast 24 hours ahead for every corridor.</p>
        </div>
        <p className="text-xs text-bark-400">Risk model refreshed {timeAgo(d.last_refresh) || 'just now'}</p>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <Stat label="Open roads" value={`${c.open}/${totalCorridors}`} sub="corridors running normally" />
        <Stat label="At risk" value={c.at_risk + c.high_risk} sub={`${c.high_risk} high risk`} tone="text-sun-600" />
        <Stat label="Blocked" value={c.blocked} sub="closed by field reports" tone="text-clay-600" />
        <Stat label="Shipments" value={active} sub={`${s.delayed} delayed, ${s.held} held`} />
        <Stat label="Active alerts" value={summary.active_alerts} sub={`${summary.open_incidents} open incidents`} tone="text-clay-600" />
        <Stat label="Avg. access" value={`${summary.avg_connectivity}%`} sub="district connectivity" tone="text-river-600" />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Section title="District accessibility" hint="Chance that each district can still be reached from a supply depot. Lowest first.">
          <div className="max-h-[420px] overflow-auto">
            <table className="w-full text-left text-sm">
              <thead className="sticky top-0 bg-white text-xs uppercase tracking-wide text-bark-400">
                <tr>
                  <th className="py-1.5 pr-2 font-semibold">District hub</th>
                  <th className="py-1.5 pr-2 font-semibold">Access</th>
                  <th className="py-1.5 pr-2 font-semibold">Best route</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-bark-100">
                {districts.map((r) => (
                  <tr key={r.hub_id}>
                    <td className="py-2 pr-2">
                      <div className="font-medium text-bark-800">{r.name}</div>
                      <div className="text-xs text-bark-400">{r.state}</div>
                    </td>
                    <td className="py-2 pr-2">
                      <div className="flex flex-col gap-1">
                        <ConnectivityBar value={r.connectivity} status={r.status} />
                        <Chip className={CONNECTIVITY_CHIP[r.status]}>{r.status}</Chip>
                      </div>
                    </td>
                    <td className="py-2 pr-2 text-xs text-bark-600">
                      {r.eta_hours === null ? <span className="font-semibold text-clay-600">Cut off</span> : `${r.eta_hours} h via ${r.via}`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>

        <Section title="Critical bottlenecks" hint="Corridors whose failure would isolate the most districts, with the AI's reasons.">
          {d.bottlenecks.length === 0 ? <Empty>No single corridor is currently critical.</Empty> : null}
          <ul className="max-h-[420px] space-y-3 overflow-auto">
            {d.bottlenecks.map((b) => (
              <li key={b.corridor_id} className="rounded-xl border border-bark-100 bg-white p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-bark-800">{b.name}</span>
                  <StatusChip status={b.status} />
                </div>
                <RiskMeter risk={b.risk} className="mt-2" />
                <p className="mt-2 text-xs text-bark-500">
                  Cause: {causeText(b.cause)} - {b.vehicles_on_corridor} vehicle(s) on it
                </p>
                <div className="mt-1 flex flex-wrap gap-1">
                  {b.dependent_districts.map((name) => (
                    <Chip key={name} className="bg-sand-200 text-bark-700">{name}</Chip>
                  ))}
                </div>
                {b.top_factors && b.top_factors.length ? (
                  <details className="mt-2">
                    <summary className="cursor-pointer text-xs font-semibold text-river-600">Why is it risky?</summary>
                    <div className="mt-2"><FactorBars factors={b.top_factors} /></div>
                  </details>
                ) : null}
              </li>
            ))}
          </ul>
        </Section>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Section title="Supply gaps" hint="Districts where relief and essential cargo may not get through.">
          {d.supply_gaps.length === 0 ? <Empty>No supply gaps detected.</Empty> : null}
          <ul className="space-y-2">
            {d.supply_gaps.map((g) => (
              <li key={g.hub_id} className="flex items-start justify-between gap-3 rounded-xl bg-clay-500/10 p-3">
                <div>
                  <div className="text-sm font-semibold text-bark-800">{g.name}, {g.state}</div>
                  <div className="text-xs text-bark-600">{g.detail}</div>
                </div>
                <Chip className="bg-white text-clay-700">{GAP_LABELS[g.reason] || g.reason}</Chip>
              </li>
            ))}
          </ul>
        </Section>

        <Section title="Emergency access" hint="Best disaster-mode route from a supply depot to each district. Blocked and high-risk roads are avoided where possible.">
          <div className="max-h-[360px] overflow-auto">
            <table className="w-full text-left text-sm">
              <thead className="sticky top-0 bg-white text-xs uppercase tracking-wide text-bark-400">
                <tr>
                  <th className="py-1.5 pr-2 font-semibold">To</th>
                  <th className="py-1.5 pr-2 font-semibold">From</th>
                  <th className="py-1.5 pr-2 font-semibold">ETA</th>
                  <th className="py-1.5 font-semibold">Reliability</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-bark-100">
                {emergency.map((e) => (
                  <tr key={e.destination.id}>
                    <td className="py-2 pr-2 font-medium text-bark-800">{e.destination.name}</td>
                    {e.reachable ? (
                      <>
                        <td className="py-2 pr-2 text-xs text-bark-600">{e.depot.name}</td>
                        <td className="py-2 pr-2 text-xs tabular-nums">{fmtDuration(e.route.eta_min)}</td>
                        <td className="py-2 text-xs">
                          <span className="tabular-nums">{pct(e.route.reliability)}</span>
                          {e.degraded ? <Chip className="ml-1 bg-sun-400/25 text-sun-600">risky</Chip> : null}
                        </td>
                      </>
                    ) : (
                      <td className="py-2 text-xs font-semibold text-clay-600" colSpan={3}>No open road</td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Section title="Rainfall driving the forecast" hint={`Source: ${d.weather.source === 'live' ? 'Open-Meteo live forecast' : 'simulated monsoon data (live feed unavailable)'}`}>
          <ul className="grid grid-cols-2 gap-2 text-sm">
            {d.weather.hubs.slice(0, 8).map((w) => (
              <li key={w.code} className="flex justify-between rounded-lg bg-sand-100 px-3 py-1.5">
                <span className="text-bark-700">{w.name}</span>
                <span className="font-semibold tabular-nums text-river-600">{Math.round(w.rain_24h)} mm</span>
              </li>
            ))}
          </ul>
        </Section>

        <Section title="About the AI model">
          <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
            <dt className="text-bark-500">Algorithm</dt>
            <dd className="font-medium">{d.model.backend === 'xgboost' ? 'XGBoost' : 'Random Forest'}</dd>
            <dt className="text-bark-500">Explanations</dt>
            <dd className="font-medium">{d.model.explainer === 'shap' ? 'SHAP' : 'Feature occlusion'}</dd>
            <dt className="text-bark-500">Validation AUC</dt>
            <dd className="font-medium tabular-nums">{d.model.auc}</dd>
            <dt className="text-bark-500">Inference</dt>
            <dd className="font-medium">{d.inference === 'modal' ? 'Modal (cloud)' : 'Local server'}</dd>
          </dl>
          <p className="mt-3 rounded-lg bg-sun-400/15 p-2 text-xs text-bark-700">
            This demo model is trained on a synthetic dataset that encodes plausible terrain and rainfall relationships. Retrain it on
            BRO / PWD / NDMA incident history before operational use.
          </p>
        </Section>
      </div>
    </div>
  );
}
