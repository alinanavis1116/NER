# Trailsense NER - Smart Logistics & Accessibility Intelligence

**Predict before you reroute.**
Smart India Hackathon, problem statement 26002: an AI platform that forecasts road / bridge disruption
across North East India, re-plans cargo routes before vehicles get stuck, and shows every district's
accessibility on one live map.

## Repairing an existing database password (Windows)

If the backend reports `password authentication failed for user "ner"`, run
`Set-ExecutionPolicy -Scope Process Bypass` and then `.\FIX_AND_START.ps1`
from the folder containing `docker-compose.yml`. The script synchronizes the
PostgreSQL role password with `.env` without deleting the persistent database
volume. See [FIX_AND_RUN.md](FIX_AND_RUN.md).

## Real NER data and GPS setup

See [DATA_SOURCES.md](DATA_SOURCES.md) for the regional Geofabrik OSM download, OSRM build instructions, supported NeSDR/IMD/Bhuvan sources, data provenance, and authenticated real GPS setup. The API exposes `GET /api/data-sources` to report the configured live/simulation modes.

## What it does

| Requirement | Where it lives |
|---|---|
| Real-time road / bridge monitoring | `risk_engine.py` scores every corridor from rainfall, terrain, asset condition, traffic and field reports; live map colours (open / at risk / high risk / blocked) |
| AI disruption prediction | `ml/risk_model.py` - XGBoost (RandomForest fallback), 24 h disruption probability, **SHAP** reasons shown in the corridor panel |
| AI alternate routes + ETA | `routing.py` - Dijkstra on a risk-weighted cost, reliability-scored alternatives, "why this route" insight; OSRM refines geometry from OpenStreetMap |
| GPS tracking of cargo | `POST /api/gps`, live vehicle markers, medicines / food / agriculture / construction cargo types and priorities |
| Anomaly detection | `ml/anomaly.py` - Isolation Forest on telemetry (off-route, unexplained long stops) |
| Automated alerts | `alerts.py` - opened and closed automatically from live state |
| Multilingual notifications | English, Hindi, Assamese, Bengali (`i18n.py` + UI language switch) |
| Field officer reports with photos | Report page: GPS or map pin, photo, NLP auto-classification of the text (`ml/nlp.py`, four languages) |
| Offline sync | Service worker + IndexedDB queue: reports made without network upload automatically when it returns (idempotent via `client_id`) |
| Dashboards | Network intelligence page: district accessibility, critical bottlenecks, supply gaps, emergency access, rainfall, model card |
| Emergency mode | Disaster-time routes from every supply depot to every district, degrading gracefully when nothing safe exists |

## Tech stack (exactly the one in the proposal)

| Layer | Technology |
|---|---|
| Frontend | React, Tailwind CSS, MapLibre GL JS |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy |
| Database | PostgreSQL + PostGIS |
| Routing | OpenStreetMap, OSRM, ETA model |
| AI / ML | XGBoost / Random Forest, Isolation Forest, SHAP, NLP |
| Cloud AI | Modal |
| Real-time | WebSockets |
| Deploy | Docker, GitHub Actions |

## Run it

```bash
# Windows PowerShell (recommended: repairs an old PostgreSQL volume password safely)
.\FIX_AND_START.ps1

# Or manual startup for a fresh database volume:
Copy-Item .env.example .env   # review/change POSTGRES_PASSWORD
docker compose up --build    # http://localhost:8080 (API docs: http://localhost:8000/docs)
python backend/scripts/smoke_test.py http://localhost:8080 --write   # optional end-to-end check
```

First start seeds 18 district hubs, 20 corridors, 4 field incidents and 9 vehicles, and trains the models
(the first start takes longer than later ones). Demo vehicles then drive on their own (`SIMULATE_GPS=true`).

**Development without Docker**

```bash
# database: any PostGIS 16 instance, e.g.  docker run -p 5432:5432 -e POSTGRES_USER=ner -e POSTGRES_PASSWORD=ner -e POSTGRES_DB=ner postgis/postgis:16-3.4
cd backend && pip install -r requirements.txt && uvicorn app.main:app --reload
cd frontend && npm install && npm run dev        # http://localhost:5173 (proxies /api, /ws to :8000)
cd backend && python run_tests.py                # unit tests, no database needed
```

Run `npm install` once and commit the generated `frontend/package-lock.json`; the Dockerfile and CI then use `npm ci`.

## Connecting real data

* **GPS devices:** `curl -X POST $HOST/api/gps -H "X-API-Key: $GPS_API_KEY" -H "Content-Type: application/json" -d '{"plate":"AS01 GC 4821","lat":26.14,"lng":91.73,"speed_kmph":42}'`
  then set `SIMULATE_GPS=false`. Each ping is snapped to the vehicle's route, updates ETA / delay, and feeds anomaly detection.
* **Weather:** live Open-Meteo forecast by default; if it is unreachable the app falls back to simulated monsoon data and says so on the dashboard.
* **OpenStreetMap roads (OSRM):** prepare a regional extract, then start the profile.
  ```bash
  mkdir osrm-data && cd osrm-data
  wget -O region.osm.pbf https://download.geofabrik.de/asia/india/north-eastern-zone-latest.osm.pbf   # check the exact extract name on Geofabrik
  for step in "osrm-extract -p /opt/car.lua /data/region.osm.pbf" "osrm-partition /data/region.osrm" "osrm-customize /data/region.osrm"; do
    docker run --rm -v "$PWD:/data" ghcr.io/project-osrm/osrm-backend $step; done
  cd .. && echo "OSRM_URL=http://osrm:5000" >> .env && docker compose --profile osrm up -d
  ```
  Corridor *geometry* follows the real road; lengths and speeds stay as recorded in the asset register (so ETAs and vehicle progress stay consistent).
* **Cloud inference on Modal:** `pip install modal && modal setup && modal deploy modal_app/risk_inference.py`, then put the printed URL in `MODAL_INFERENCE_URL`. The backend falls back to its local model if the call fails.

## Deploying with GitHub Actions

`.github/workflows/ci-cd.yml` does the following.

1. **backend** - unit tests, and imports the real FastAPI app.
2. **integration** - starts a real PostGIS container and the API, then runs `smoke_test.py --write` against it (routes, alerts, dashboard, incidents + de-duplication, GPS auth, WebSocket).
3. **frontend** - Vite + Tailwind production build.
4. **docker** - on `main` / `v*` tags, builds and pushes `ghcr.io/<owner>/<repo>/backend` and `/frontend`.
5. **deploy-modal** *(optional)* - repository variable `ENABLE_MODAL_DEPLOY=true`, secrets `MODAL_TOKEN_ID`, `MODAL_TOKEN_SECRET`.
6. **deploy-server** *(optional)* - repository variable `ENABLE_SSH_DEPLOY=true`, secrets `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_PATH`, `DEPLOY_SSH_KEY`.
   On the server: install Docker, put a `.env` (from `.env.example`) in `DEPLOY_PATH`, and `docker login ghcr.io` with a token that can read packages (or make the packages public).

## Honest status - read before demoing

**Data.** The disruption model is trained on a *synthetic* dataset that encodes plausible terrain / rainfall relationships (validation AUC ~0.76 in the default random-forest mode). The dashboard says so. For real use, retrain `ml/risk_model.py` on BRO / PWD / NDMA incident history. The 18 hubs, 20 corridors and their slope / landslide / condition attributes are illustrative seed data in `seed_data.py`; replace them with the real asset register. Vehicles and field incidents seeded at first start are demo data.

**What was verified while building this** (sandbox with no internet, no Postgres, no Docker):

* Backend logic: 27 unit tests (risk model, routing, emergency mode, alerts, vehicle simulation and turn-back re-routing, GPS snapping, NLP, i18n, OSRM parsing) - all pass. The runtime layer (dispatch, GPS ingest, incident lifecycle, re-routing, alert open/close, dashboard, return trips) was exercised end to end against in-memory stand-ins for SQLAlchemy / FastAPI.
* Frontend: the whole app was bundled and driven in headless Chromium with a fake map and mocked API built from real backend output - 45 checks covering the live map, WebSocket updates, alerts, shipment re-routing, planner, emergency route, dashboard, four-language UI, online / offline report submission, IndexedDB queue and automatic sync, and running from cache when the API is down. React StrictMode double-mounting is covered. That run found and fixed two real bugs (a stale WebSocket `onclose` marking a live connection as down; nested buttons in the route card).

**Not verified here** (needs a normal machine): real PostgreSQL / PostGIS queries, real FastAPI request validation, real MapLibre rendering of tiles and layers, Tailwind compilation and visual design, Docker image builds, SHAP with XGBoost installed (the sandbox used the RandomForest + occlusion fallback). The CI `integration` job covers the API / PostGIS part on the first push; please still watch the first `docker compose up --build` and look at the UI on a phone-sized screen.

**Known limitations.** A vehicle that is *not* blocked keeps driving to the next hub before re-routing (only blocked roads trigger a turn-back). Weather uses one point per hub, averaged across a corridor's two ends. Emergency mode returns the most reliable depot route, not a multi-vehicle relief plan.

## Repository layout

```
backend/    FastAPI app (app/), ML models (app/ml), routing + simulation + alert logic (app/services),
            tests/, scripts/smoke_test.py, Dockerfile
frontend/   React + Tailwind + MapLibre (src/), offline service worker (public/sw.js), Dockerfile + nginx.conf
modal_app/  Modal deployment of the risk model
.github/workflows/ci-cd.yml
docker-compose.yml   .env.example
```

Map data (c) OpenStreetMap contributors. Weather: Open-Meteo.
