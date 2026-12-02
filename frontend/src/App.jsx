import { useCallback, useEffect, useState } from 'react';
import NavBar from './components/NavBar';
import { Spinner } from './components/ui';
import { api } from './lib/api';
import { useLanguage } from './lib/i18n';
import { useLiveData } from './lib/live';
import { syncQueue, usePendingReports } from './lib/offline';
import DashboardPage from './pages/DashboardPage.jsx';
import MapPage from './pages/MapPage.jsx';
import ReportPage from './pages/ReportPage.jsx';

const PAGES = ['map', 'dashboard', 'report'];

function readPage() {
  const name = window.location.hash.replace(/^#\/?/, '');
  return PAGES.includes(name) ? name : 'map';
}

export default function App() {
  const live = useLiveData();
  const [lang, setLang] = useLanguage();
  const [page, setPageState] = useState(readPage);
  const [overlay, setOverlay] = useState(null);
  const [activeRouteId, setActiveRouteId] = useState(null);
  const pending = usePendingReports();

  const setPage = useCallback((next) => {
    window.location.hash = `#/${next}`;
    setPageState(next);
  }, []);

  useEffect(() => {
    const onHash = () => setPageState(readPage());
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  // Push queued field reports whenever the device is online (on load, on reconnect, and every minute).
  const { online, reload } = live;
  useEffect(() => {
    if (!online) return undefined;
    let cancelled = false;
    const run = () => {
      syncQueue(api.postIncident)
        .then((sent) => {
          if (sent && !cancelled) reload();
        })
        .catch(() => {});
    };
    run();
    const timer = setInterval(run, 60000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [online, reload]);

  const pendingCount = pending.filter((p) => !p.error).length;
  const noData = live.hubs.length === 0;

  return (
    <div className="flex h-full flex-col">
      <NavBar page={page} setPage={setPage} lang={lang} setLang={setLang} live={live} pendingCount={pendingCount} />
      {live.error && noData ? (
        <div className="bg-clay-500/10 px-4 py-2 text-sm text-clay-700" role="alert">
          Cannot reach the server. {live.error}{' '}
          <button type="button" className="font-semibold underline" onClick={live.reload}>Retry</button>
        </div>
      ) : null}
      <main className="min-h-0 flex-1 overflow-auto">
        {page === 'map' ? (
          noData && !live.error ? (
            <div className="p-6"><Spinner label="Loading the road network..." /></div>
          ) : (
            <MapPage live={live} lang={lang} overlay={overlay} setOverlay={setOverlay} activeRouteId={activeRouteId} setActiveRouteId={setActiveRouteId} />
          )
        ) : null}
        {page === 'dashboard' ? <DashboardPage live={live} /> : null}
        {page === 'report' ? <ReportPage live={live} lang={lang} /> : null}
      </main>
    </div>
  );
}
