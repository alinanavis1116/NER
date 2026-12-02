export const STATUS_COLORS = {
  open: '#4f7f47',
  at_risk: '#d9a441',
  high_risk: '#d2733a',
  blocked: '#a3372b',
};

export const STATUS_LABELS = {
  open: 'Open',
  at_risk: 'At risk',
  high_risk: 'High risk',
  blocked: 'Blocked',
};

export const STATUS_CHIP = {
  open: 'bg-moss-100 text-moss-800',
  at_risk: 'bg-sun-400/25 text-sun-600',
  high_risk: 'bg-orange-100 text-orange-800',
  blocked: 'bg-clay-500/15 text-clay-700',
};

export const VEHICLE_COLORS = {
  en_route: '#4f7f47',
  delayed: '#d9a441',
  held: '#a3372b',
  delivered: '#8b8b7f',
};

export const VEHICLE_LABELS = {
  en_route: 'En route',
  delayed: 'Delayed',
  held: 'Held at blockage',
  delivered: 'Delivered',
};

export const VEHICLE_CHIP = {
  en_route: 'bg-moss-100 text-moss-800',
  delayed: 'bg-sun-400/25 text-sun-600',
  held: 'bg-clay-500/15 text-clay-700',
  delivered: 'bg-bark-100 text-bark-600',
};

export const CONNECTIVITY_COLORS = {
  good: '#4f7f47',
  degraded: '#d9a441',
  critical: '#b5533c',
  inaccessible: '#3f2d20',
};

export const CONNECTIVITY_CHIP = {
  good: 'bg-moss-100 text-moss-800',
  degraded: 'bg-sun-400/25 text-sun-600',
  critical: 'bg-clay-500/15 text-clay-700',
  inaccessible: 'bg-bark-800 text-white',
};

export const PRIORITY_CHIP = {
  critical: 'bg-clay-500/15 text-clay-700',
  high: 'bg-sun-400/25 text-sun-600',
  normal: 'bg-bark-100 text-bark-600',
  low: 'bg-bark-50 text-bark-400',
};

export const CARGO_LABELS = {
  medicines: 'Medicines',
  food: 'Food supplies',
  agricultural: 'Agricultural produce',
  construction: 'Construction material',
};

export const CAUSE_LABELS = {
  landslide: 'Landslide',
  flood: 'Flooding',
  heavy_rain: 'Heavy rainfall',
  road_damage: 'Road damage',
  bridge_issue: 'Bridge problem',
  traffic: 'Congestion',
  weather_terrain: 'Weather and terrain',
};

export const KIND_LABELS = {
  blocked: 'Road blocked',
  high_risk: 'High risk',
  delay: 'Delay',
  anomaly: 'Anomaly',
};

export function fmtDuration(minutes) {
  if (minutes === null || minutes === undefined || Number.isNaN(minutes)) return '-';
  const m = Math.round(minutes);
  if (m < 60) return `${m} min`;
  const h = Math.floor(m / 60);
  const rest = m % 60;
  if (h >= 48) return `${(m / 1440).toFixed(1)} days`;
  return rest ? `${h} h ${rest} min` : `${h} h`;
}

export function pct(x) {
  return `${Math.round((x || 0) * 100)}%`;
}

export function timeAgo(iso) {
  if (!iso) return '';
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (Number.isNaN(diff)) return '';
  if (diff < 60) return 'just now';
  if (diff < 3600) return `${Math.floor(diff / 60)} min ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)} h ago`;
  return `${Math.floor(diff / 86400)} d ago`;
}

export function riskColor(risk) {
  if (risk >= 0.6) return STATUS_COLORS.high_risk;
  if (risk >= 0.3) return STATUS_COLORS.at_risk;
  return STATUS_COLORS.open;
}
