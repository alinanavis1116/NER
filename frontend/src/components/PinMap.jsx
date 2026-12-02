import { useEffect, useRef } from 'react';
import maplibregl from 'maplibre-gl';
import { MAP_STYLE, NER_CENTER } from '../lib/mapStyle';

/* Small map used by the field report form: tap to drop the incident pin. */
export default function PinMap({ value, onChange }) {
  const container = useRef(null);
  const mapRef = useRef(null);
  const markerRef = useRef(null);
  const changeRef = useRef(onChange);
  changeRef.current = onChange;

  useEffect(() => {
    let map;
    try {
      map = new maplibregl.Map({ container: container.current, style: MAP_STYLE, center: NER_CENTER, zoom: 6, attributionControl: false });
    } catch (e) {
      return undefined;
    }
    mapRef.current = map;
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
    map.addControl(new maplibregl.AttributionControl({ compact: true }), 'bottom-right');
    map.on('click', (e) => changeRef.current({ lng: e.lngLat.lng, lat: e.lngLat.lat }));
    map.on('error', () => {});
    return () => {
      map.remove();
      mapRef.current = null;
      markerRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !value) return;
    if (!markerRef.current) {
      const el = document.createElement('div');
      el.className = 'pick-marker';
      markerRef.current = new maplibregl.Marker({ element: el }).setLngLat([value.lng, value.lat]).addTo(map);
    } else {
      markerRef.current.setLngLat([value.lng, value.lat]);
    }
    map.easeTo({ center: [value.lng, value.lat], zoom: Math.max(map.getZoom(), 9), duration: 500 });
  }, [value]);

  return <div ref={container} className="h-56 w-full overflow-hidden rounded-xl border border-bark-200" />;
}
