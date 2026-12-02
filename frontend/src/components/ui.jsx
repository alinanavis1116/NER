import {
  CAUSE_LABELS,
  STATUS_CHIP,
  STATUS_LABELS,
  VEHICLE_CHIP,
  VEHICLE_LABELS,
  riskColor,
} from '../lib/format';

export function Chip({ className = '', children }) {
  return <span className={`chip ${className}`}>{children}</span>;
}

export function StatusChip({ status }) {
  return <Chip className={STATUS_CHIP[status] || 'bg-bark-100 text-bark-600'}>{STATUS_LABELS[status] || status}</Chip>;
}

export function VehicleChip({ status }) {
  return <Chip className={VEHICLE_CHIP[status] || 'bg-bark-100 text-bark-600'}>{VEHICLE_LABELS[status] || status}</Chip>;
}

export function RiskMeter({ risk, className = '' }) {
  const value = Math.max(0, Math.min(1, risk || 0));
  return (
    <div className={`flex items-center gap-2 ${className}`}>
      <div className="h-2 flex-1 overflow-hidden rounded-full bg-bark-100">
        <div className="h-full rounded-full transition-all" style={{ width: `${value * 100}%`, background: riskColor(value) }} />
      </div>
      <span className="w-9 text-right text-xs font-semibold tabular-nums text-bark-700">{Math.round(value * 100)}%</span>
    </div>
  );
}

export function ProgressBar({ value, color = '#4f7f47' }) {
  const width = Math.max(0, Math.min(100, value || 0));
  return (
    <div className="h-1.5 overflow-hidden rounded-full bg-bark-100">
      <div className="h-full rounded-full transition-all" style={{ width: `${width}%`, background: color }} />
    </div>
  );
}

/* Why the model rates a corridor as risky: top SHAP contributions (positive raises the risk). */
export function FactorBars({ factors }) {
  if (!factors || factors.length === 0) {
    return <p className="text-xs text-bark-400">No significant risk drivers right now.</p>;
  }
  const max = Math.max(...factors.map((f) => Math.abs(f.impact)), 0.0001);
  return (
    <ul className="space-y-2">
      {factors.map((f) => {
        const up = f.impact > 0;
        return (
          <li key={f.feature}>
            <div className="flex justify-between text-xs">
              <span className="font-medium text-bark-700">{f.label}</span>
              <span className={up ? 'text-clay-600' : 'text-moss-700'}>
                {up ? '+' : '-'}
                {Math.abs(f.impact).toFixed(2)}
              </span>
            </div>
            <div className="mt-0.5 h-1.5 overflow-hidden rounded-full bg-bark-100">
              <div
                className="h-full rounded-full"
                style={{ width: `${(Math.abs(f.impact) / max) * 100}%`, background: up ? '#b5533c' : '#6f9b64' }}
              />
            </div>
          </li>
        );
      })}
    </ul>
  );
}

export function causeText(cause) {
  return cause ? CAUSE_LABELS[cause] || cause : 'None';
}

export function Stat({ label, value, sub, tone = 'text-moss-800' }) {
  return (
    <div className="card p-4">
      <div className="text-xs font-semibold uppercase tracking-wide text-bark-500">{label}</div>
      <div className={`mt-1 font-display text-3xl font-semibold tabular-nums ${tone}`}>{value}</div>
      {sub ? <div className="mt-0.5 text-xs text-bark-500">{sub}</div> : null}
    </div>
  );
}

export function Empty({ children }) {
  return <p className="rounded-xl border border-dashed border-bark-200 p-4 text-center text-sm text-bark-400">{children}</p>;
}

export function Spinner({ label }) {
  return (
    <div className="flex items-center gap-2 text-sm text-bark-500">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-moss-200 border-t-moss-600" />
      {label}
    </div>
  );
}

export function Icon({ name, className = 'h-4 w-4' }) {
  const common = {
    className,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    strokeWidth: 2,
    strokeLinecap: 'round',
    strokeLinejoin: 'round',
    'aria-hidden': true,
  };
  switch (name) {
    case 'alert':
      return (
        <svg {...common}>
          <path d="M12 3l10 18H2L12 3z" />
          <path d="M12 10v5M12 18h.01" />
        </svg>
      );
    case 'truck':
      return (
        <svg {...common}>
          <path d="M3 6h11v10H3zM14 9h4l3 3v4h-7z" />
          <circle cx="7" cy="18" r="2" />
          <circle cx="17" cy="18" r="2" />
        </svg>
      );
    case 'route':
      return (
        <svg {...common}>
          <circle cx="6" cy="19" r="2" />
          <circle cx="18" cy="5" r="2" />
          <path d="M8 19h7a3 3 0 000-6H9a3 3 0 010-6h7" />
        </svg>
      );
    case 'close':
      return (
        <svg {...common}>
          <path d="M6 6l12 12M18 6L6 18" />
        </svg>
      );
    case 'plus':
      return (
        <svg {...common}>
          <path d="M12 5v14M5 12h14" />
        </svg>
      );
    case 'camera':
      return (
        <svg {...common}>
          <path d="M4 8h3l2-3h6l2 3h3v11H4z" />
          <circle cx="12" cy="13" r="3.5" />
        </svg>
      );
    case 'target':
      return (
        <svg {...common}>
          <circle cx="12" cy="12" r="7" />
          <path d="M12 2v4M12 18v4M2 12h4M18 12h4" />
        </svg>
      );
    case 'check':
      return (
        <svg {...common}>
          <path d="M5 12l5 5 9-10" />
        </svg>
      );
    case 'bell':
      return (
        <svg {...common}>
          <path d="M6 16V11a6 6 0 1112 0v5l2 2H4z" />
          <path d="M10 21h4" />
        </svg>
      );
    case 'leaf':
      return (
        <svg {...common}>
          <path d="M5 19C5 10 10 5 20 4c0 10-5 15-13 15" />
          <path d="M5 19c3-5 6-8 10-10" />
        </svg>
      );
    default:
      return null;
  }
}
