import { useEffect, useMemo, useRef, useState } from 'react';
import maplibregl from 'maplibre-gl';
import { MAP_STYLE, NER_CENTER, NER_ZOOM } from '../lib/mapStyle';
import { CONNECTIVITY_COLORS, STATUS_COLORS, STATUS_LABELS, VEHICLE_COLORS } from '../lib/format';

const EMPTY = { type: 'FeatureCollection', features: [] };
const ROUTE_COLORS = ['match', ['get', 'kind'], 'recommended', '#3f7f8c', 'alternative', '#7fb0bb', 'current', '#6b4d33', 'emergency', '#31656f', '#8b8b7f'];

function corridorCollection(corridors) {
  return {
    type: 'FeatureCollection',
    features: corridors
      .filter((c) => Array.isArray(c.geometry) && c.geometry.length > 1)
      .map((c) => ({
        type: 'Feature',
        properties: { id: c.id, code: c.code, name: c.name, status: c.status, risk: c.risk },
        geometry: { type: 'LineString', coordinates: c.geometry },
      })),
  };
}

function overlayCollection(overlay, activeId) {
  if (!overlay) return EMPTY;
  return {
    type: 'FeatureCollection',
    features: overlay.routes
      .filter((r) => Array.isArray(r.geometry) && r.geometry.length > 1)
      .map((r) => ({
        type: 'Feature',
        properties: { kind: r.kind, rid: r.id, active: r.id === activeId ? 1 : 0 },
        geometry: { type: 'LineString', coordinates: r.geometry },
      })),
  };
}

function hubElement(hub) {
  const el = document.createElement('div');
  el.className = 'hub-marker';
  const dot = document.createElement('div');
  dot.className = `hub-dot${hub.is_depot ? ' depot' : ''}`;
  const label = document.createElement('div');
  label.className = 'hub-label';
  label.textContent = hub.name;
  el.append(dot, label);
  return el;
}

function vehicleElement() {
  const el = document.createElement('div');
  el.className = 'veh-marker';
  el.innerHTML = '<svg class="veh-arrow" viewBox="0 0 24 24"><path d="M12 2l7 19-7-4-7 4z" fill="#fff"/></svg>';
  return el;
}

function incidentElement(incident) {
  const el = document.createElement('div');
  el.className = 'inc-marker';
  const fill = incident.severity >= 4 ? '#a3372b' : incident.severity === 3 ? '#d2733a' : '#d9a441';
  el.innerHTML = `<svg viewBox="0 0 24 24" width="26" height="26"><path d="M12 2l10 19H2z" fill="${fill}" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/><path d="M12 9v6M12 17.5h.01" stroke="#fff" stroke-width="2" stroke-linecap="round"/></svg>`;
  el.title = `${incident.type.replace('_', ' ')} (severity ${incident.severity})`;
  return el;
}

function syncMarkers(map, store, items, create, update, options) {
  const seen = new Set();
  for (const item of items) {
    seen.add(item.id);
    let entry = store.get(item.id);
    if (!entry) {
      const el = create(item);
      const marker = new maplibregl.Marker({ element: el, ...options }).setLngLat([item.lng, item.lat]).addTo(map);
      entry = { marker, el };
      store.set(item.id, entry);
    } else {
      entry.marker.setLngLat([item.lng, item.lat]);
    }
    update(entry.el, item);
  }
  for (const [id, entry] of Array.from(store.entries())) {
    if (!seen.has(id)) {
      entry.marker.remove();
      store.delete(id);
    }
  }
}

export default function MapView({
  corridors,
  hubs,
  vehicles,
  incidents,
  connectivity,
  overlay,
  activeRouteId,
  selection,
  focus,
  onSelect,
}) {
  const container = useRef(null);
  const mapRef = useRef(null);
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);
  const hubMarkers = useRef(new Map());
  const vehicleMarkers = useRef(new Map());
  const incidentMarkers = useRef(new Map());
  const selectRef = useRef(onSelect);
  selectRef.current = onSelect;

  const corridorData = useMemo(() => corridorCollection(corridors), [corridors]);
  const overlayData = useMemo(() => overlayCollection(overlay, activeRouteId), [overlay, activeRouteId]);
  const connectivityById = useMemo(() => new Map((connectivity || []).map((r) => [r.hub_id, r])), [connectivity]);

  useEffect(() => {
    let map;
    try {
      map = new maplibregl.Map({
        container: container.current,
        style: MAP_STYLE,
        center: NER_CENTER,
        zoom: NER_ZOOM,
        minZoom: 4.5,
        maxZoom: 13,
        attributionControl: false,
      });
    } catch (e) {
      setFailed(true);
      return undefined;
    }
    mapRef.current = map;
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
    map.addControl(new maplibregl.AttributionControl({ compact: true }), 'bottom-right');

    map.on('load', () => {
      map.addSource('corridors', { type: 'geojson', data: EMPTY });
      map.addSource('routes', { type: 'geojson', data: EMPTY });
      const statusColor = ['match', ['get', 'status'], 'open', STATUS_COLORS.open, 'at_risk', STATUS_COLORS.at_risk, 'high_risk', STATUS_COLORS.high_risk, 'blocked', STATUS_COLORS.blocked, '#888888'];
      const width = ['interpolate', ['linear'], ['zoom'], 5, 2.5, 9, 5, 12, 8];
      map.addLayer({ id: 'corridors-casing', type: 'line', source: 'corridors', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#ffffff', 'line-width': ['interpolate', ['linear'], ['zoom'], 5, 5, 9, 9, 12, 13], 'line-opacity': 0.85 } });
      map.addLayer({ id: 'corridors-line', type: 'line', source: 'corridors', filter: ['!=', ['get', 'status'], 'blocked'], layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': statusColor, 'line-width': width } });
      map.addLayer({ id: 'corridors-blocked', type: 'line', source: 'corridors', filter: ['==', ['get', 'status'], 'blocked'], layout: { 'line-join': 'round' }, paint: { 'line-color': STATUS_COLORS.blocked, 'line-width': width, 'line-dasharray': [1.2, 1.2] } });
      map.addLayer({ id: 'corridors-selected', type: 'line', source: 'corridors', filter: ['==', ['get', 'id'], -1], layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#1f2f20', 'line-width': ['interpolate', ['linear'], ['zoom'], 5, 1.2, 9, 2, 12, 3], 'line-opacity': 0.9 } });
      map.addLayer({ id: 'route-casing', type: 'line', source: 'routes', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#ffffff', 'line-width': ['case', ['==', ['get', 'active'], 1], 11, 8], 'line-opacity': 0.95 } });
      map.addLayer({ id: 'route-line', type: 'line', source: 'routes', filter: ['!=', ['get', 'kind'], 'baseline'], layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': ROUTE_COLORS, 'line-width': ['case', ['==', ['get', 'active'], 1], 6, 4], 'line-opacity': ['case', ['==', ['get', 'active'], 1], 1, 0.75] } });
      map.addLayer({ id: 'route-baseline', type: 'line', source: 'routes', filter: ['==', ['get', 'kind'], 'baseline'], layout: { 'line-join': 'round' }, paint: { 'line-color': '#6b6b60', 'line-width': 3, 'line-dasharray': [2, 2] } });
      map.addLayer({ id: 'corridors-hit', type: 'line', source: 'corridors', layout: { 'line-cap': 'round' }, paint: { 'line-color': '#000000', 'line-width': 18, 'line-opacity': 0.01 } });

      map.on('click', 'corridors-hit', (e) => {
        const feature = e.features && e.features[0];
        if (feature) selectRef.current({ type: 'corridor', id: feature.properties.id });
      });
      map.on('mouseenter', 'corridors-hit', () => {
        map.getCanvas().style.cursor = 'pointer';
      });
      map.on('mouseleave', 'corridors-hit', () => {
        map.getCanvas().style.cursor = '';
      });
      setReady(true);
    });

    map.on('error', () => {
      /* tile / network errors are expected while offline */
    });

    const stores = [hubMarkers.current, vehicleMarkers.current, incidentMarkers.current];
    return () => {
      stores.forEach((store) => store.clear());
      map.remove();
      mapRef.current = null;
      setReady(false);
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    map.getSource('corridors').setData(corridorData);
  }, [ready, corridorData]);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    map.getSource('routes').setData(overlayData);
  }, [ready, overlayData]);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    const id = selection && selection.type === 'corridor' ? selection.id : -1;
    map.setFilter('corridors-selected', ['==', ['get', 'id'], id]);
  }, [ready, selection]);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map || !overlay || overlay.routes.length === 0) return;
    const bounds = new maplibregl.LngLatBounds();
    let count = 0;
    overlay.routes.forEach((r) => (r.geometry || []).forEach((p) => {
      bounds.extend(p);
      count += 1;
    }));
    if (count > 0) map.fitBounds(bounds, { padding: 70, maxZoom: 9, duration: 900 });
  }, [ready, overlay]);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map || !focus) return;
    map.easeTo({ center: [focus.lng, focus.lat], zoom: Math.max(map.getZoom(), focus.zoom || 7.5), duration: 700 });
  }, [ready, focus]);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    syncMarkers(
      map,
      hubMarkers.current,
      hubs,
      (hub) => {
        const el = hubElement(hub);
        el.addEventListener('click', (ev) => {
          ev.stopPropagation();
          selectRef.current({ type: 'hub', id: hub.id });
        });
        return el;
      },
      (el, hub) => {
        const row = connectivityById.get(hub.id);
        const status = row ? row.status : 'good';
        el.querySelector('.hub-dot').style.background = CONNECTIVITY_COLORS[status] || CONNECTIVITY_COLORS.good;
        el.title = row ? `${hub.name}: connectivity ${row.connectivity}% (${status})` : hub.name;
      },
      { anchor: 'top', offset: [0, -7] },
    );
  }, [ready, hubs, connectivityById]);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    const selectedId = selection && selection.type === 'vehicle' ? selection.id : null;
    syncMarkers(
      map,
      vehicleMarkers.current,
      vehicles.filter((v) => v.status !== 'delivered'),
      (v) => {
        const el = vehicleElement();
        el.addEventListener('click', (ev) => {
          ev.stopPropagation();
          selectRef.current({ type: 'vehicle', id: v.id });
        });
        return el;
      },
      (el, v) => {
        el.style.background = VEHICLE_COLORS[v.status] || VEHICLE_COLORS.en_route;
        el.querySelector('.veh-arrow').style.transform = `rotate(${v.bearing || 0}deg)`;
        el.classList.toggle('selected', v.id === selectedId);
        el.classList.toggle('anomaly', !!v.anomaly);
        el.title = `${v.plate} - ${v.origin.name} to ${v.destination.name}`;
      },
      { anchor: 'center' },
    );
  }, [ready, vehicles, selection]);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    syncMarkers(
      map,
      incidentMarkers.current,
      incidents,
      (inc) => {
        const el = incidentElement(inc);
        el.addEventListener('click', (ev) => {
          ev.stopPropagation();
          selectRef.current({ type: 'incident', id: inc.id });
        });
        return el;
      },
      () => {},
      { anchor: 'bottom' },
    );
  }, [ready, incidents]);

  return (
    <div className="relative h-full w-full overflow-hidden rounded-2xl border border-bark-100 shadow-leaf">
      <div ref={container} className="absolute inset-0" />
      {failed ? (
        <div className="absolute inset-0 flex items-center justify-center bg-sand-100 p-6 text-center text-sm text-bark-600">
          The map could not start (WebGL is unavailable in this browser). All other views still work.
        </div>
      ) : null}
      <div className="pointer-events-none absolute bottom-3 left-3 rounded-xl border border-bark-100 bg-white/90 px-3 py-2 text-[11px] shadow-leaf">
        <div className="mb-1 font-semibold uppercase tracking-wide text-bark-500">Corridor status</div>
        <div className="flex flex-wrap gap-x-3 gap-y-1">
          {Object.keys(STATUS_COLORS).map((key) => (
            <span key={key} className="flex items-center gap-1">
              <span className="inline-block h-1.5 w-4 rounded-full" style={{ background: STATUS_COLORS[key] }} />
              {STATUS_LABELS[key]}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
