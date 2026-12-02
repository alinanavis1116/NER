import { fmtDuration, pct } from '../lib/format';
import { Chip } from './ui';

const KIND_STYLE = {
  recommended: 'border-river-500 bg-river-400/10',
  alternative: 'border-bark-200 bg-white',
  baseline: 'border-dashed border-bark-300 bg-sand-100',
  current: 'border-bark-400 bg-bark-50',
  emergency: 'border-river-600 bg-river-400/10',
};

export function RouteCard({ route, active, onSelect, action }) {
  const hubs = route.hubs.map((h) => h.code).join(' > ');
  const choose = () => onSelect && onSelect(route.id);
  return (
    <div className={`rounded-xl border p-3 transition ${KIND_STYLE[route.kind] || KIND_STYLE.alternative} ${active ? 'ring-2 ring-river-400/60' : ''}`}>
      <div
        role="button"
        tabIndex={0}
        aria-pressed={!!active}
        onClick={choose}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            choose();
          }
        }}
        className="cursor-pointer"
      >
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-sm font-semibold text-bark-800">{route.label}</span>
          {(route.tags || []).map((tag) => (
            <Chip key={tag} className="bg-moss-100 text-moss-800">{tag}</Chip>
          ))}
          {route.has_blocked ? <Chip className="bg-clay-500/15 text-clay-700">Uses blocked road</Chip> : null}
        </div>
        <div className="mt-1 text-xs text-bark-500">{hubs}</div>
        <dl className="mt-2 grid grid-cols-4 gap-2 text-center">
          <div>
            <dt className="text-[10px] uppercase tracking-wide text-bark-400">ETA</dt>
            <dd className="text-sm font-semibold tabular-nums text-bark-800">{fmtDuration(route.eta_min)}</dd>
          </div>
          <div>
            <dt className="text-[10px] uppercase tracking-wide text-bark-400">Distance</dt>
            <dd className="text-sm font-semibold tabular-nums text-bark-800">{Math.round(route.distance_km)} km</dd>
          </div>
          <div>
            <dt className="text-[10px] uppercase tracking-wide text-bark-400">Delay</dt>
            <dd className="text-sm font-semibold tabular-nums text-bark-800">{route.expected_delay_min > 0 ? `+${fmtDuration(route.expected_delay_min)}` : '0'}</dd>
          </div>
          <div>
            <dt className="text-[10px] uppercase tracking-wide text-bark-400">Reliable</dt>
            <dd className="text-sm font-semibold tabular-nums text-bark-800">{pct(route.reliability)}</dd>
          </div>
        </dl>
      </div>
      {action ? <div className="mt-2">{action}</div> : null}
    </div>
  );
}

export function InsightBanner({ insight }) {
  if (!insight) return null;
  let text;
  let tone = 'bg-moss-100 text-moss-800';
  if (insight.baseline_blocked) {
    text = `The conventional shortest route passes through a blocked road. The recommended route avoids it${insight.extra_minutes > 0 ? ` for +${fmtDuration(insight.extra_minutes)}` : ''}.`;
    tone = 'bg-clay-500/10 text-clay-700';
  } else if (insight.differs) {
    text = `The recommended route cuts disruption risk by ${Math.max(0, insight.risk_reduction_pct)}% for ${insight.extra_minutes >= 0 ? '+' : '-'}${fmtDuration(Math.abs(insight.extra_minutes))} of travel time.`;
  } else {
    text = 'The shortest route is also the safest right now.';
  }
  return <p className={`rounded-xl p-3 text-sm ${tone}`}>{text}</p>;
}
