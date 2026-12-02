/* OpenStreetMap raster tiles, softened toward the app's earthy palette. */
export const MAP_STYLE = {
  version: 8,
  sources: {
    osm: {
      type: 'raster',
      tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
      tileSize: 256,
      maxzoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    },
  },
  layers: [
    { id: 'bg', type: 'background', paint: { 'background-color': '#efe6d2' } },
    {
      id: 'osm',
      type: 'raster',
      source: 'osm',
      paint: { 'raster-saturation': -0.3, 'raster-hue-rotate': 12, 'raster-opacity': 0.92 },
    },
  ],
};

export const NER_CENTER = [92.6, 26.3];
export const NER_ZOOM = 6.1;
