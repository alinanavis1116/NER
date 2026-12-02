"""REST API (prefix /api)."""
import logging
import secrets
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..schemas import ClassifyRequest, DispatchRequest, GpsPing, PlanRequest, RerouteRequest
from ..services import i18n
from ..services.incident_logic import sniff_image
from ..services.runtime import runtime

log = logging.getLogger("ner.api")
router = APIRouter(prefix="/api")


def require_gps_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    expected = get_settings().gps_api_key
    if expected and not (x_api_key and secrets.compare_digest(x_api_key, expected)):
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")


def save_photo(upload: Optional[UploadFile]) -> Optional[str]:
    if upload is None or not upload.filename:
        return None
    settings = get_settings()
    limit = settings.max_upload_mb * 1024 * 1024
    data = upload.file.read(limit + 1)
    if not data:
        return None
    if len(data) > limit:
        raise HTTPException(status_code=413, detail=f"Photo larger than {settings.max_upload_mb} MB")
    ext = sniff_image(data)
    if ext is None:
        raise HTTPException(status_code=415, detail="Only JPEG, PNG or WebP photos are accepted")
    folder = Path(settings.upload_dir)
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}{ext}"
    (folder / name).write_bytes(data)
    return name


# ---------------------------------------------------------------- meta
@router.get("/health")
def health():
    return runtime.health()


@router.get("/languages")
def languages():
    return i18n.LANGUAGES


# ---------------------------------------------------------------- network state
@router.get("/network")
def network():
    return runtime.network()


@router.get("/corridors")
def corridors():
    return runtime.corridors_live()


@router.get("/weather")
def weather():
    return runtime.weather_summary()


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    return runtime.dashboard(db)


# ---------------------------------------------------------------- vehicles / GPS
@router.get("/vehicles")
def vehicles(db: Session = Depends(get_db)):
    return runtime.vehicles(db)


@router.post("/vehicles", status_code=201)
def dispatch(body: DispatchRequest, db: Session = Depends(get_db)):
    return runtime.dispatch(
        db, body.plate.strip().upper(), body.driver.strip(), body.cargo_type, body.priority, body.origin, body.destination
    )


@router.get("/vehicles/{vehicle_id}/route")
def vehicle_route(vehicle_id: int, db: Session = Depends(get_db)):
    return runtime.vehicle_route(db, vehicle_id)


@router.get("/vehicles/{vehicle_id}/alternatives")
def vehicle_alternatives(vehicle_id: int, db: Session = Depends(get_db)):
    return runtime.vehicle_alternatives(db, vehicle_id)


@router.post("/vehicles/{vehicle_id}/reroute")
def vehicle_reroute(vehicle_id: int, body: RerouteRequest, db: Session = Depends(get_db)):
    return runtime.reroute(db, vehicle_id, body.choice)


@router.post("/gps", dependencies=[Depends(require_gps_key)])
def gps(ping: GpsPing, db: Session = Depends(get_db)):
    return runtime.ingest_gps(db, ping.plate.strip().upper(), ping.lng, ping.lat, ping.speed_kmph, ping.timestamp)


# ---------------------------------------------------------------- routing
@router.post("/routes/plan")
def plan(body: PlanRequest):
    return runtime.plan(body.origin, body.destination, body.priority, body.emergency)


@router.get("/routes/emergency")
def emergency(destination: Optional[str] = Query(default=None, max_length=8)):
    return runtime.emergency_routes(destination)


# ---------------------------------------------------------------- incidents / NLP
@router.get("/incidents")
def incidents(resolved: Optional[bool] = None, db: Session = Depends(get_db)):
    return runtime.list_incidents(db, resolved=resolved)


@router.post("/incidents")
def create_incident(
    lat: float = Form(..., ge=-90, le=90),
    lng: float = Form(..., ge=-180, le=180),
    description: str = Form("", max_length=1000),
    incident_type: str = Form("auto", alias="type"),
    severity: int = Form(3, ge=1, le=5),
    reporter: str = Form("", max_length=80),
    client_id: Optional[str] = Form(default=None, max_length=64),
    reported_at: Optional[str] = Form(default=None),
    photo: Optional[UploadFile] = File(default=None),
    db: Session = Depends(get_db),
):
    stamp: Optional[datetime] = None
    if reported_at:
        try:
            stamp = datetime.fromisoformat(reported_at.replace("Z", "+00:00"))
        except ValueError:
            raise HTTPException(status_code=422, detail="reported_at must be an ISO 8601 timestamp")
    photo_name = save_photo(photo)
    incident, duplicate = runtime.create_incident(
        db,
        lat=lat,
        lng=lng,
        description=description,
        incident_type=incident_type,
        severity=severity,
        reporter=reporter,
        client_id=client_id or None,
        reported_at=stamp,
        photo_path=photo_name,
    )
    incident["duplicate"] = duplicate
    return incident


@router.post("/incidents/{incident_id}/resolve")
def resolve_incident(incident_id: int, db: Session = Depends(get_db)):
    return runtime.resolve_incident(db, incident_id)


@router.post("/nlp/classify")
def classify(body: ClassifyRequest):
    return runtime.classify(body.text)


# ---------------------------------------------------------------- alerts
@router.get("/alerts")
def alerts(active: bool = True, db: Session = Depends(get_db)):
    return runtime.alerts(db, active=active)

# ---------------------------------------------------------------- data provenance / deployment readiness
@router.get("/data-sources")
def data_sources():
    """Expose dataset provenance and the currently configured live-data modes."""
    import json
    from pathlib import Path

    metadata_path = Path(__file__).resolve().parents[3] / "data" / "real_ner" / "metadata.json"
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        metadata = {"project": "TrailSense NER", "sources": [], "data_quality": "Metadata file unavailable"}
    settings = get_settings()
    return {
        **metadata,
        "runtime": {
            "weather_mode": settings.weather_mode,
            "weather_provider": "Open-Meteo (live when reachable; simulator fallback otherwise)",
            "osrm_enabled": bool(settings.osrm_url),
            "gps_mode": "simulated demo movement" if settings.simulate_gps else "external GPS feed required",
            "gps_auth_enabled": bool(settings.gps_api_key),
            "modal_inference_enabled": bool(settings.modal_inference_url),
        },
    }
