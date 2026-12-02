/* Live data: REST snapshot + WebSocket updates. Falls back to polling when the socket is
   down and to the last cached snapshot when the device is offline. */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api, wsUrl } from './api';

const CACHE_KEY = 'ner_cache_v1';

function loadCache() {
  try {
    return JSON.parse(window.localStorage.getItem(CACHE_KEY)) || {};
  } catch (e) {
    return {};
  }
}

function saveCache(data) {
  try {
    window.localStorage.setItem(CACHE_KEY, JSON.stringify({ ...data, savedAt: Date.now() }));
  } catch (e) {
    /* storage full or unavailable */
  }
}

export function useLiveData() {
  const [cached] = useState(loadCache);
  const [network, setNetwork] = useState(cached.network || null);
  const [liveCorridors, setLiveCorridors] = useState(null);
  const [vehicles, setVehicles] = useState(cached.vehicles || []);
  const [alerts, setAlerts] = useState(cached.alerts || []);
  const [incidents, setIncidents] = useState(cached.incidents || []);
  const [dashboard, setDashboard] = useState(cached.dashboard || null);
  const [connected, setConnected] = useState(false);
  const [online, setOnline] = useState(typeof navigator === 'undefined' ? true : navigator.onLine);
  const [error, setError] = useState(null);
  const [savedAt, setSavedAt] = useState(cached.savedAt || null);
  const snapshot = useRef({});

  const persist = useCallback((patch) => {
    snapshot.current = { ...snapshot.current, ...patch };
    saveCache(snapshot.current);
  }, []);

  const loadDashboard = useCallback(async () => {
    try {
      const data = await api.dashboard();
      setDashboard(data);
      persist({ dashboard: data });
    } catch (e) {
      /* keep the previous dashboard */
    }
  }, [persist]);

  const load = useCallback(async () => {
    try {
      const [net, veh, alr, inc, dash] = await Promise.all([
        api.network(),
        api.vehicles(),
        api.alerts(),
        api.incidents(),
        api.dashboard(),
      ]);
      setNetwork(net);
      setLiveCorridors(null);
      setVehicles(veh);
      setAlerts(alr);
      setIncidents(inc);
      setDashboard(dash);
      setError(null);
      setSavedAt(Date.now());
      persist({ network: net, vehicles: veh, alerts: alr, incidents: inc, dashboard: dash });
    } catch (e) {
      setError(e.message || 'Cannot reach the server');
    }
  }, [persist]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    const up = () => setOnline(true);
    const down = () => setOnline(false);
    window.addEventListener('online', up);
    window.addEventListener('offline', down);
    return () => {
      window.removeEventListener('online', up);
      window.removeEventListener('offline', down);
    };
  }, []);

  useEffect(() => {
    let socket = null;
    let retry = null;
    let debounce = null;
    let stopped = false;

    const onMessage = (event) => {
      let msg;
      try {
        msg = JSON.parse(event.data);
      } catch (e) {
        return;
      }
      switch (msg.type) {
        case 'corridors':
          setLiveCorridors(msg.data);
          break;
        case 'vehicles':
          setVehicles(msg.data);
          persist({ vehicles: msg.data });
          break;
        case 'alerts':
          setAlerts(msg.data);
          persist({ alerts: msg.data });
          break;
        case 'incidents':
          setIncidents(msg.data);
          persist({ incidents: msg.data });
          break;
        case 'network_updated':
          clearTimeout(debounce);
          debounce = setTimeout(loadDashboard, 1500);
          break;
        default:
          break;
      }
    };

    const open = () => {
      if (stopped) return;
      let s;
      try {
        s = new WebSocket(wsUrl());
      } catch (e) {
        retry = setTimeout(open, 4000);
        return;
      }
      socket = s;
      // Events from a socket that has since been replaced or closed on purpose must not
      // touch state, otherwise a stale onclose can mark a healthy connection as down.
      s.onopen = () => {
        if (socket !== s) return;
        setConnected(true);
        load();
      };
      s.onmessage = (event) => {
        if (socket === s) onMessage(event);
      };
      s.onclose = () => {
        if (socket !== s) return;
        socket = null;
        setConnected(false);
        if (!stopped) retry = setTimeout(open, 4000);
      };
      s.onerror = () => {
        try {
          s.close();
        } catch (e) {
          /* already closed */
        }
      };
    };

    open();
    const ping = setInterval(() => {
      if (socket && socket.readyState === 1) socket.send('ping');
    }, 25000);

    return () => {
      stopped = true;
      clearTimeout(retry);
      clearTimeout(debounce);
      clearInterval(ping);
      const current = socket;
      socket = null; // detach first so the resulting onclose is ignored
      if (current) current.close();
    };
  }, [load, loadDashboard, persist]);

  // Dashboard analytics change slowly; refresh regularly, and poll everything if the socket is down.
  useEffect(() => {
    const timer = setInterval(() => {
      if (connected) loadDashboard();
      else load();
    }, connected ? 30000 : 15000);
    return () => clearInterval(timer);
  }, [connected, load, loadDashboard]);

  const corridors = useMemo(() => {
    if (!network) return [];
    const byId = new Map((liveCorridors || []).map((c) => [c.id, c]));
    return network.corridors.map((c) => (byId.has(c.id) ? { ...c, ...byId.get(c.id) } : c));
  }, [network, liveCorridors]);

  return {
    hubs: network ? network.hubs : [],
    corridors,
    vehicles,
    alerts,
    incidents,
    dashboard,
    connected,
    online,
    error,
    savedAt,
    reload: load,
  };
}
