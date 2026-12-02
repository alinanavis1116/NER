# TrailSense NER — regional data and real tracking setup

This add-on keeps the existing React/Tailwind theme and page structure unchanged. It documents the real-data path and provides a downloader for the official regional OpenStreetMap extract.

## Sources used / supported

| Data | Source | Integration | Caveat |
|---|---|---|---|
| Road network, road classes, geometry | [Geofabrik North-Eastern Zone](https://download.geofabrik.de/asia/india/north-eastern-zone.html), derived from OpenStreetMap | Regional `.osm.pbf` -> OSRM graph; OSM attribution required | Road coverage and edits vary; inspect the current extract's boundary before claiming full state coverage |
| Regional spatial layers | [North Eastern Spatial Data Repository](https://www.nesdr.gov.in/) | Download approved layers manually; preserve source, date, license and CRS in `data/real_ner/metadata.json` | Not every layer is openly downloadable or machine-readable |
| Current weather / precipitation forecast | [Open-Meteo API](https://open-meteo.com/en/docs) | Existing backend `WeatherService` requests actual coordinates for seeded hubs; cache and fallback are already implemented | Fallback weather is simulated and must be labelled as such; Open-Meteo terms/attribution apply |
| Official weather warnings | [India Meteorological Department](https://mausam.imd.gov.in/) | Use official published warnings/API only where access and terms permit | Do not scrape private endpoints or imply an official warning if only forecast rainfall is available |
| Terrain / disaster context | [ISRO Bhuvan](https://bhuvan.nrsc.gov.in/) | Use publicly downloadable/service layers after checking their use terms | Layer availability and licenses differ |
| GPS location | A real phone, vehicle tracker or approved GPS gateway | `POST /api/gps` + `X-API-Key` + `SIMULATE_GPS=false`; WebSocket distributes current vehicle updates | A public map/weather dataset does **not** provide live vehicle positions; a GPS source is required |

## Download the regional OSM data

From the repository root (requires internet):

```bash
python backend/scripts/download_ner_osm.py
```

The file is written to `osrm-data/region.osm.pbf` and is excluded from Git because it is large and periodically updated. The downloader attempts to verify the Geofabrik MD5 checksum.

## Build a self-hosted OSRM routing service

Use a current OSRM backend image and its documented commands. Example (run from the project root; requires Docker and a downloaded PBF):

```bash
mkdir -p osrm-data
# OSRM image contains the standard car profile and preprocessing tools.
docker run --rm -t -v "$PWD/osrm-data:/data" ghcr.io/project-osrm/osrm-backend:latest \
  osrm-extract -p /opt/car.lua /data/region.osm.pbf
docker run --rm -t -v "$PWD/osrm-data:/data" ghcr.io/project-osrm/osrm-backend:latest \
  osrm-partition /data/region.osrm
docker run --rm -t -v "$PWD/osrm-data:/data" ghcr.io/project-osrm/osrm-backend:latest \
  osrm-customize /data/region.osrm
```

Then set `OSRM_URL=http://osrm:5000` in `.env` and run `docker compose --profile osrm up --build`. The existing OSRM service is profile-gated, so the default app continues to run without a large regional graph.

**Data integrity note:** the existing `seed_data.py` contains illustrative hubs, corridor attributes, demo vehicles and demo incidents. The existing risk model training set is synthetic. Live Open-Meteo readings and OSRM road geometry are real when their sources are reachable, but they do not magically convert all seed asset attributes or the model's training labels into field-verified data. Replace those records with a verified BRO/PWD/official asset and incident register before operational deployment. The application remains suitable for a student prototype/demo with this disclosure.

## Use an actual GPS tracker

1. In `.env`, set a strong `GPS_API_KEY` and `SIMULATE_GPS=false`.
2. Configure the tracker to send JSON to `POST /api/gps` with its registered vehicle plate and `lat`, `lng`, and optional `speed_kmph` / `timestamp`.
3. Send the key in the `X-API-Key` header. Do not embed the secret in a public React build or commit it to Git.
4. The backend validates, snaps the reported position to the vehicle route, stores it, and broadcasts vehicle state over `/ws`.
5. Check `/api/health`, `/api/vehicles`, and the map in the unchanged frontend. Demo vehicles stop auto-moving when simulation is disabled.

Example request (use your own registered plate and current GPS fix):

```bash
curl -X POST "$HOST/api/gps" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $GPS_API_KEY" \
  -d '{"plate":"YOUR_REGISTERED_PLATE","lat":26.14,"lng":91.73,"speed_kmph":28}'
```

Do not use the example coordinates as a real vehicle location.
