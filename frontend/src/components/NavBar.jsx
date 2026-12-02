import { LANGS, makeT } from '../lib/i18n';
import { Icon } from './ui';

function ConnectionBadge({ live }) {
  let tone = 'bg-moss-100 text-moss-800';
  let dot = 'bg-moss-500';
  let text = 'Live';
  if (!live.online) {
    tone = 'bg-clay-500/15 text-clay-700';
    dot = 'bg-clay-500';
    text = 'Offline - saved data';
  } else if (!live.connected) {
    tone = 'bg-sun-400/25 text-sun-600';
    dot = 'bg-sun-500';
    text = 'Reconnecting';
  }
  return (
    <span className={`chip ${tone}`} role="status">
      <span className={`h-2 w-2 rounded-full ${dot} ${live.connected && live.online ? 'animate-pulse' : ''}`} />
      {text}
    </span>
  );
}

export default function NavBar({ page, setPage, lang, setLang, live, pendingCount }) {
  const { t } = makeT(lang);
  const tabs = [
    { id: 'map', label: t('navMap') },
    { id: 'dashboard', label: t('navDashboard') },
    { id: 'report', label: t('navReport') },
  ];
  return (
    <header className="z-10 border-b border-moss-800 bg-moss-700 text-white shadow-leaf">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 px-3 py-2 lg:px-5">
        <div className="flex items-center gap-2">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-moss-500/60"><Icon name="leaf" className="h-5 w-5" /></span>
          <div className="leading-tight">
            <div className="font-display text-lg font-semibold">Trailsense NER</div>
            <div className="text-[11px] text-moss-200">Predict before you reroute</div>
          </div>
        </div>
        <nav className="order-3 flex w-full gap-1 sm:order-none sm:ml-4 sm:w-auto" aria-label="Main">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setPage(tab.id)}
              aria-current={page === tab.id ? 'page' : undefined}
              className={`relative flex-1 rounded-xl px-3 py-1.5 text-sm font-semibold transition sm:flex-none ${page === tab.id ? 'bg-white text-moss-800' : 'text-moss-100 hover:bg-moss-600'}`}
            >
              {tab.label}
              {tab.id === 'report' && pendingCount > 0 ? (
                <span className="ml-1.5 rounded-full bg-sun-500 px-1.5 text-[10px] font-bold text-bark-900">{pendingCount}</span>
              ) : null}
            </button>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <ConnectionBadge live={live} />
          <label className="sr-only" htmlFor="lang">Language</label>
          <select id="lang" value={lang} onChange={(e) => setLang(e.target.value)} className="rounded-lg border border-moss-500 bg-moss-800 px-2 py-1 text-sm text-white">
            {Object.entries(LANGS).map(([code, name]) => (
              <option key={code} value={code}>{name}</option>
            ))}
          </select>
        </div>
      </div>
    </header>
  );
}
