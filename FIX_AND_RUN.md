# TrailSense NER — verified repair and run guide

## Root cause of the startup failure

The backend log shows:

`FATAL: password authentication failed for user "ner"`

The PostgreSQL container can be healthy while the backend still cannot authenticate. The most common cause is a persistent `pgdata` volume initialized with an older password. Updating `POSTGRES_PASSWORD` in `.env` does **not** update the password stored inside an already-initialized PostgreSQL volume.

The supplied `FIX_AND_START.ps1` repairs this safely: it reads the credentials from `.env`, starts PostgreSQL, changes the existing database role password through the container's local PostgreSQL socket, and rebuilds/starts the application. It does **not** delete the database volume.

## One-time setup on Windows

1. Extract this project folder.
2. Open this exact folder in VS Code — the folder containing `docker-compose.yml`.
3. Make sure Docker Desktop is running.
4. Open a PowerShell terminal in this folder.
5. Run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\FIX_AND_START.ps1
```

The script creates `.env` from `.env.example` if needed. Review `.env` before using the system beyond local development. For this Compose setup, keep `POSTGRES_PASSWORD` URL-safe (letters, numbers, dot, underscore, tilde or hyphen); do not use `@`, `:`, `/`, `?`, `#` or `%` unless the database URL construction is also changed.

## Verify the services

```powershell
docker compose ps
docker compose logs --tail=100 backend
```

Expected:
- `db` is `healthy`.
- `backend` is `healthy` and logs `Runtime ready`.
- `frontend` is running.

Open:
- App: http://localhost:8080
- API health: http://localhost:8000/api/health
- API docs: http://localhost:8000/docs

If the backend still exits, capture this output:

```powershell
docker compose logs --tail=150 db backend
```

Do not run `docker compose down -v` as a troubleshooting step. The `-v` flag deletes the persistent PostgreSQL data volume.

## Data and "live" behavior

The frontend uses the backend REST API, WebSocket updates, polling fallback, and cached offline snapshots. Dashboard counts are read from the database-backed API.

There is an important distinction between a live application and live external data:
- PostgreSQL stores the application's operational records.
- Seeded hubs, corridors, initial vehicles/incidents and ML training data are illustrative demo data (see `DATA_SOURCES.md`).
- `SIMULATE_GPS=true` moves demo vehicles automatically. For real tracking, set `SIMULATE_GPS=false` and connect an actual tracker/gateway to authenticated `POST /api/gps` updates.
- Weather uses Open-Meteo when reachable and labels its simulated fallback when the live feed is unavailable.
- Real road geometry requires regional OSM data and the optional OSRM service described in `README.md`.

The app cannot show real vehicle positions unless a real GPS device or feed sends them. It also cannot replace the illustrative seed network with an official asset register unless that source data is imported.

## Manual alternative

If you prefer to run the password repair manually, from the directory containing `docker-compose.yml`:

```powershell
docker compose up -d db
docker compose exec -T -u postgres db psql -U ner -d ner -c "ALTER ROLE ner WITH LOGIN PASSWORD 'ner';"
docker compose up -d --build
```

This manual command assumes `POSTGRES_USER=ner`, `POSTGRES_DB=ner`, and `POSTGRES_PASSWORD=ner`. Use the script when your `.env` values differ.

## Checks performed on this archive

- Backend unit tests: 27/27 passed.
- Python source syntax: parsed successfully in the supplied repair notes.
- Frontend production build and Docker/PostGIS integration could not be executed in this offline execution environment. Run the commands above on the Windows machine with Docker Desktop and internet access to verify the actual containers.
