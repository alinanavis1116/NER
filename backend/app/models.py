"""ORM models. Point/line geometry lives in PostGIS columns; lng/lat floats are kept alongside
points for cheap serialisation."""
from datetime import datetime, timezone
from typing import Any, Optional

from geoalchemy2 import Geometry
from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Hub(Base):
    __tablename__ = "hubs"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(8), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(80))
    district: Mapped[str] = mapped_column(String(80))
    state: Mapped[str] = mapped_column(String(60))
    is_depot: Mapped[bool] = mapped_column(Boolean, default=False)
    lng: Mapped[float] = mapped_column(Float)
    lat: Mapped[float] = mapped_column(Float)
    geom: Mapped[Any] = mapped_column(Geometry("POINT", srid=4326))


class Corridor(Base):
    __tablename__ = "corridors"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    from_hub_id: Mapped[int] = mapped_column(ForeignKey("hubs.id"))
    to_hub_id: Mapped[int] = mapped_column(ForeignKey("hubs.id"))
    length_km: Mapped[float] = mapped_column(Float)
    base_speed_kmph: Mapped[float] = mapped_column(Float)
    slope_deg: Mapped[float] = mapped_column(Float)
    landslide_susceptibility: Mapped[float] = mapped_column(Float)
    flood_prone: Mapped[bool] = mapped_column(Boolean, default=False)
    road_condition: Mapped[float] = mapped_column(Float)
    bridge_condition: Mapped[float] = mapped_column(Float)
    traffic_index: Mapped[float] = mapped_column(Float)
    geom: Mapped[Any] = mapped_column(Geometry("LINESTRING", srid=4326))

    # live state, refreshed by the risk engine
    risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(12), default="open")
    delay_factor: Mapped[float] = mapped_column(Float, default=1.0)
    main_cause: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    factors: Mapped[Any] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True)
    corridor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("corridors.id"), nullable=True)
    type: Mapped[str] = mapped_column(String(24))
    severity: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(Text, default="")
    reporter: Mapped[str] = mapped_column(String(80), default="")
    photo_path: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    nlp_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lng: Mapped[float] = mapped_column(Float)
    lat: Mapped[float] = mapped_column(Float)
    geom: Mapped[Any] = mapped_column(Geometry("POINT", srid=4326))
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(primary_key=True)
    plate: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    driver: Mapped[str] = mapped_column(String(80), default="")
    cargo_type: Mapped[str] = mapped_column(String(24))
    priority: Mapped[str] = mapped_column(String(12), default="normal")
    origin_hub_id: Mapped[int] = mapped_column(ForeignKey("hubs.id"))
    dest_hub_id: Mapped[int] = mapped_column(ForeignKey("hubs.id"))
    route: Mapped[Any] = mapped_column(JSON, default=list)
    leg_index: Mapped[int] = mapped_column(Integer, default=0)
    leg_km: Mapped[float] = mapped_column(Float, default=0.0)
    planned_total_min: Mapped[float] = mapped_column(Float, default=0.0)
    elapsed_min: Mapped[float] = mapped_column(Float, default=0.0)
    eta_remaining_min: Mapped[float] = mapped_column(Float, default=0.0)
    delay_min: Mapped[float] = mapped_column(Float, default=0.0)
    speed_kmph: Mapped[float] = mapped_column(Float, default=0.0)
    stationary_min: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(12), default="en_route")
    affected: Mapped[bool] = mapped_column(Boolean, default=False)
    anomaly: Mapped[bool] = mapped_column(Boolean, default=False)
    lng: Mapped[float] = mapped_column(Float, default=0.0)
    lat: Mapped[float] = mapped_column(Float, default=0.0)
    bearing: Mapped[float] = mapped_column(Float, default=0.0)
    geom: Mapped[Any] = mapped_column(Geometry("POINT", srid=4326))
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))  # blocked | high_risk | delay | anomaly
    severity: Mapped[str] = mapped_column(String(10))  # critical | warning | info
    corridor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("corridors.id"), nullable=True)
    vehicle_id: Mapped[Optional[int]] = mapped_column(ForeignKey("vehicles.id"), nullable=True)
    params: Mapped[Any] = mapped_column(JSON, default=dict)
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
