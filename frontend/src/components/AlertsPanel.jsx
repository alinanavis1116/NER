import { KIND_LABELS, timeAgo } from '../lib/format';
import { Empty, Icon } from './ui';

const SEVERITY_ORDER = { critical: 0, warning: 1, info: 2 };
const SEVERITY_STYLE = {
  critical: 'border-clay-500/40 bg-clay-500/10 text-clay-700',
  warning: 'border-sun-500/40 bg-sun-400/15 text-sun-600',
  info: 'border-river-400/40 bg-river-400/10 text-river-600',
};

export default function AlertsPanel({ alerts, lang, onSelect }) {
  const sorted = [...alerts].sort(
    (a, b) =>
      (SEVERITY_ORDER[a.severity] ?? 3) - (SEVERITY_ORDER[b.severity] ?? 3) ||
      new Date(b.created_at) - new Date(a.created_at),
  );
  if (sorted.length === 0) return <Empty>No active alerts. Roads and shipments look healthy.</Empty>;
  return (
    <ul className="space-y-2">
      {sorted.map((alert) => {
        const text = (alert.translations && (alert.translations[lang] || alert.translations.en)) || { title: alert.kind, message: '' };
        return (
          <li key={alert.id}>
            <button
              type="button"
              onClick={() => onSelect(alert)}
              className={`w-full rounded-xl border p-3 text-left transition hover:shadow-leaf ${SEVERITY_STYLE[alert.severity] || SEVERITY_STYLE.info}`}
            >
              <div className="flex items-center gap-2 text-sm font-semibold">
                <Icon name={alert.kind === 'delay' || alert.kind === 'anomaly' ? 'truck' : 'alert'} />
                <span className="flex-1">{text.title}</span>
                <span className="text-[10px] font-medium uppercase tracking-wide opacity-70">{KIND_LABELS[alert.kind] || alert.kind}</span>
              </div>
              <p className="mt-1 text-[13px] leading-snug text-bark-700">{text.message}</p>
              <div className="mt-1 text-[11px] text-bark-400">{timeAgo(alert.created_at)}</div>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
