import { useMemo, useState } from 'react';
import AlertsPanel from '../components/AlertsPanel';
import { CorridorDetail, HubDetail, IncidentDetail, VehicleDetail } from '../components/DetailPanel';
import MapView from '../components/MapView';
import PlannerPanel from '../components/PlannerPanel';
import ShipmentsPanel from '../components/ShipmentsPanel';
import { Icon } from '../components/ui';

const TABS = [
  { id: 'alerts', label: 'Alerts', icon: 'bell' },
  { id: 'shipments', label: 'Shipments', icon: 'truck' },
  { id: 'planner', label: 'Planner', icon: 'route' },
];

function midpoint(geometry) {
  const p = geometry[Math.floor(geometry.length / 2)];
  return { lng: p[0], lat: p[1] };
}

export default function MapPage({ live, lang, overlay, setOverlay, activeRouteId, setActiveRouteId }) {
  const { hubs, corridors, vehicles, alerts, incidents, dashboard } = live;
  const [tab, setTab] = useState('alerts');
  const [selection, setSelection] = useState(null);
  const [focus, setFocus] = useState(null);

  const connectivity = dashboard ? dashboard.connectivity : [];

  const select = (sel) => {
    setSelection(sel);
    if (!sel) return;
    let target = null;
    if (sel.type === 'corridor') {
      const c = corridors.find((x) => x.id === sel.id);
      if (c && c.geometry) target = midpoint(c.geometry);
    } else if (sel.type === 'vehicle') {
      const v = vehicles.find((x) => x.id === sel.id);
      if (v) target = { lng: v.lng, lat: v.lat };
      setTab('shipments');
    } else if (sel.type === 'hub') {
      const h = hubs.find((x) => x.id === sel.id);
      if (h) target = { lng: h.lng, lat: h.lat };
    } else if (sel.type === 'incident') {
      const i = incidents.find((x) => x.id === sel.id);
      if (i) target = { lng: i.lng, lat: i.lat };
    }
    if (target) setFocus({ ...target, zoom: 7.5, key: Date.now() });
  };

  const onAlert = (alert) => {
    if (alert.corridor_id) select({ type: 'corridor', id: alert.corridor_id });
    else if (alert.vehicle_id) select({ type: 'vehicle', id: alert.vehicle_id });
  };

  const detail = useMemo(() => {
    if (!selection) return null;
    const close = () => setSelection(null);
    if (selection.type === 'corridor') {
      const corridor = corridors.find((c) => c.id === selection.id);
      return corridor ? <CorridorDetail corridor={corridor} incidents={incidents} onClose={close} onSelect={select} /> : null;
    }
    if (selection.type === 'vehicle') {
      const vehicle = vehicles.find((v) => v.id === selection.id);
      return vehicle ? <VehicleDetail vehicle={vehicle} onClose={close} setOverlay={setOverlay} setActiveRouteId={setActiveRouteId} /> : null;
    }
    if (selection.type === 'hub') {
      const hub = hubs.find((h) => h.id === selection.id);
      const row = connectivity.find((r) => r.hub_id === selection.id);
      return hub ? <HubDetail hub={hub} row={row} onClose={close} setOverlay={setOverlay} setActiveRouteId={setActiveRouteId} /> : null;
    }
    if (selection.type === 'incident') {
      const incident = incidents.find((i) => i.id === selection.id);
      return incident ? <IncidentDetail incident={incident} onClose={close} onResolved={() => { close(); live.reload(); }} /> : null;
    }
    return null;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selection, corridors, vehicles, hubs, incidents, connectivity]);

  const counts = { alerts: alerts.length, shipments: vehicles.filter((v) => v.status !== 'delivered').length };

  return (
    <div className="grid h-full min-h-0 grid-cols-1 gap-4 p-3 lg:grid-cols-[410px_minmax(0,1fr)] lg:p-4">
      <aside className="order-2 flex min-h-0 flex-col gap-3 lg:order-1 lg:overflow-y-auto lg:pr-1">
        <div className="card flex gap-1 p-1">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`flex flex-1 items-center justify-center gap-1.5 rounded-xl px-2 py-2 text-sm font-semibold transition ${tab === t.id ? 'bg-moss-600 text-white' : 'text-bark-600 hover:bg-sand-100'}`}
            >
              <Icon name={t.icon} />
              {t.label}
              {counts[t.id] ? <span className={`rounded-full px-1.5 text-[10px] ${tab === t.id ? 'bg-white/25' : 'bg-bark-100'}`}>{counts[t.id]}</span> : null}
            </button>
          ))}
        </div>
        {detail}
        {tab === 'alerts' ? <AlertsPanel alerts={alerts} lang={lang} onSelect={onAlert} /> : null}
        {tab === 'shipments' ? <ShipmentsPanel vehicles={vehicles} hubs={hubs} selection={selection} onSelect={select} /> : null}
        {tab === 'planner' ? (
          <PlannerPanel hubs={hubs} overlay={overlay} setOverlay={setOverlay} activeRouteId={activeRouteId} setActiveRouteId={setActiveRouteId} />
        ) : null}
      </aside>
      <div className="relative order-1 h-[52vh] min-h-[320px] lg:order-2 lg:h-auto">
        <MapView
          corridors={corridors}
          hubs={hubs}
          vehicles={vehicles}
          incidents={incidents}
          connectivity={connectivity}
          overlay={overlay}
          activeRouteId={activeRouteId}
          selection={selection}
          focus={focus}
          onSelect={select}
        />
        {overlay ? (
          <div className="absolute left-3 top-3 flex items-center gap-2 rounded-xl border border-bark-100 bg-white/95 px-3 py-2 text-sm shadow-leaf">
            <Icon name="route" className="h-4 w-4 text-river-500" />
            <span className="font-semibold">{overlay.title}</span>
            <button type="button" className="rounded-md p-0.5 text-bark-400 hover:bg-bark-100" onClick={() => { setOverlay(null); setActiveRouteId(null); }} aria-label="Clear route from map">
              <Icon name="close" className="h-3.5 w-3.5" />
            </button>
          </div>
        ) : null}
      </div>
    </div>
  );
}
