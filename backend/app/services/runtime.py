"""Application runtime: ties the database to the ML models, routing engine, vehicle
simulation, alert rules and the WebSocket feed.

All pure logic lives in the sibling modules (risk_engine, routing, vehicle_logic, alerts...),
which are unit-tested without a database. This module only loads / stores state.

Concurrency: FastAPI runs sync endpoints in a thread pool and two background loops run in
worker threads, so every mutating operation holds `self.lock` (re-entrant).
"""
from __future__ import annotations

import json
import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Optional

import numpy as np
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import models as m
from ..config import get_settings
from ..database import SessionLocal, init_db
from ..ml.anomaly import TelemetryAnomalyModel
from ..ml.nlp import INCIDENT_TYPES, ReportClassifier
from ..ml.risk_model import RiskModel
from ..seed import seed_network, seed_operations
from ..spatial import linestring, point
from . import alerts as alert_rules
from . import i18n, modal_client, osrm, risk_engine
from . import vehicle_logic as vl
from .geo import haversine_km
from .incident_logic import nearest_corridor
from .routing import (
    Edge,
    Graph,
    Hub,
    bottlenecks,
    district_connectivity,
    plan_route,
    route_metrics,
    supply_gaps,
)
from .weather import WeatherService

log = logging.getLogger("ner.runtime")

RESTART_AFTER_S = 45.0  # demo mode: a delivered vehicle starts a return trip after this long
STOP_SPEED_KMPH = 3.0
MAX_GPS_GAP_MIN = 30.0


class NotFound(Exception):
    pass


class BadRequest(Exception):
    pass


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def iso(dt: Optional[datetime]) -> Optional[str]:
    return aware(dt).isoformat() if dt else None


def parse_linestring(geojson: Any) -> list[tuple[float, float]]:
    if isinstance(geojson, str):
        geojson = json.loads(geojson)
    return [(float(p[0]), float(p[1])) for p in geojson["coordinates"]]


class Runtime:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.graph = Graph([], [])
        self.statics: dict[int, risk_engine.CorridorStatic] = {}
        self.rain: dict[int, tuple[float, float]] = {}
        self.risk_model = RiskModel()
        self.nlp = ReportClassifier()
        self.anomaly = TelemetryAnomalyModel()
        self.weather = WeatherService(self.settings.weather_mode, self.settings.weather_ttl_seconds)
        self.lock = threading.RLock()
        self.ready = False
        self.last_refresh: Optional[datetime] = None
        self.delivered_at: dict[int, float] = {}
        self.publish: Callable[[dict], None] = lambda message: None

    # ------------------------------------------------------------------ start-up
    def start(self) -> None:
        init_db()
        with SessionLocal() as db:
            if self.settings.seed_on_start:
                seed_network(db)
            self.load_graph(db)
            if self.settings.osrm_url:
                self.refine_geometry(db)
                self.load_graph(db)
            if self.settings.seed_on_start:
                seed_operations(db, self.graph)
        self.risk_model.train()
        self.nlp.train()
        self.anomaly.train()
        with SessionLocal() as db:
            self.refresh_risk(db)
        self.ready = True
        log.info("Runtime ready: %d hubs, %d corridors", len(self.graph.hubs), len(self.graph.edges))

    def load_graph(self, db: Session) -> None:
        hubs = db.scalars(select(m.Hub).order_by(m.Hub.id)).all()
        by_id = {h.id: h for h in hubs}
        g_hubs = [Hub(h.id, h.code, h.name, h.district, h.state, h.lng, h.lat, h.is_depot) for h in hubs]
        edges: list[Edge] = []
        statics: dict[int, risk_engine.CorridorStatic] = {}
        rows = db.execute(select(m.Corridor, func.ST_AsGeoJSON(m.Corridor.geom)).order_by(m.Corridor.id)).all()
        for c, geojson in rows:
            try:
                coords = parse_linestring(geojson)
            except Exception:
                a, b = by_id[c.from_hub_id], by_id[c.to_hub_id]
                coords = [(a.lng, a.lat), (b.lng, b.lat)]
            edges.append(
                Edge(
                    corridor_id=c.id,
                    code=c.code,
                    name=c.name,
                    u=c.from_hub_id,
                    v=c.to_hub_id,
                    length_km=c.length_km,
                    base_speed=c.base_speed_kmph,
                    risk=c.risk_score or 0.0,
                    status=c.status or "open",
                    delay_factor=c.delay_factor or 1.0,
                    cause=c.main_cause,
                    coords=coords,
                    factors=list(c.factors or []),
                )
            )
            statics[c.id] = risk_engine.CorridorStatic(
                c.id, c.code, c.name, c.from_hub_id, c.to_hub_id, c.slope_deg, c.landslide_susceptibility,
                bool(c.flood_prone), c.road_condition, c.bridge_condition, c.traffic_index,
            )
        with self.lock:
            self.graph = Graph(g_hubs, edges)
            self.statics = statics

    def refine_geometry(self, db: Session) -> None:
        """Replace synthetic corridor geometry with real OpenStreetMap roads from OSRM."""
        updated = 0
        for c in db.scalars(select(m.Corridor)).all():
            a, b = self.graph.hubs[c.from_hub_id], self.graph.hubs[c.to_hub_id]
            try:
                coords, km = osrm.route_geometry(self.settings.osrm_url, (a.lng, a.lat), (b.lng, b.lat))
            except Exception as exc:
                log.warning("OSRM geometry failed for %s: %s", c.code, exc)
                continue
            c.geom = linestring(coords)
            updated += 1
            log.info("OSRM %s: %.0f km on the road network (register: %.0f km)", c.code, km, c.length_km)
        db.commit()
        log.info("OSRM refreshed geometry for %d corridors", updated)

    # ------------------------------------------------------------------ risk engine
    def _predict(self, X: np.ndarray):
        url = self.settings.modal_inference_url
        if url:
            try:
                return modal_client.predict(url, X)
            except Exception as exc:
                log.warning("Modal inference unavailable (%s); using the local model", exc)
        return self.risk_model.predict_and_explain(X)

    def refresh_risk(self, db: Session) -> None:
        hubs = list(self.graph.hubs.values())
        wx = self.weather.get_all(hubs)  # network I/O happens outside the lock (cached)
        with self.lock:
            now = utcnow()
            cutoff = now - timedelta(hours=risk_engine.RECENT_WINDOW_H)
            incident_rows = db.scalars(
                select(m.Incident).where(or_(m.Incident.resolved.is_(False), m.Incident.reported_at >= cutoff))
            ).all()
            infos = [
                risk_engine.IncidentInfo(r.corridor_id, r.type, r.severity, r.resolved, r.reported_at)
                for r in incident_rows
            ]
            states = risk_engine.evaluate_corridors(self._predict, list(self.statics.values()), wx, infos, now)
            for c in db.scalars(select(m.Corridor)).all():
                st = states.get(c.id)
                edge = self.graph.edges.get(c.id)
                if st is None or edge is None:
                    continue
                c.risk_score, c.status, c.delay_factor = st.risk, st.status, st.delay_factor
                c.main_cause, c.factors, c.updated_at = st.cause, st.factors, now
                edge.risk, edge.status, edge.delay_factor = st.risk, st.status, st.delay_factor
                edge.cause, edge.factors = st.cause, st.factors
                self.rain[c.id] = (st.rain_24h, st.rain_48h_forecast)
            self.last_refresh = now
            db.commit()
            self._recompute_vehicles(db)
            self._sync_alerts(db)
        self.publish_all(db)

    # ------------------------------------------------------------------ vehicles
    @staticmethod
    def _state_of(v: m.Vehicle) -> vl.VState:
        return vl.VState(
            legs=list(v.route or []),
            leg_index=v.leg_index,
            leg_km=v.leg_km,
            elapsed_min=v.elapsed_min,
            planned_total_min=v.planned_total_min,
            status=v.status,
        )

    def _apply_vehicle(
        self,
        v: m.Vehicle,
        st: vl.VState,
        speed: float,
        dt_min: float,
        off_route: float = 0.0,
        raw_pos: Optional[tuple[float, float]] = None,
    ) -> None:
        g = self.graph
        if not st.legs:
            return
        ev = vl.evaluate(g, st)
        status = vl.status_of(st, ev)
        st.status = status
        lng, lat, bearing = vl.position(g, st)
        if raw_pos is not None:
            lng, lat = raw_pos
        delivered = status == vl.STATUS_DELIVERED
        if delivered:
            speed = 0.0
        if speed >= STOP_SPEED_KMPH:
            v.stationary_min = 0.0
        elif not delivered:
            v.stationary_min = (v.stationary_min or 0.0) + dt_min
        edge = vl.current_edge(g, st)
        expected = edge.base_speed if edge else 0.0
        explained = ev["held"] or delivered  # a stop at a blockage is not an anomaly
        anomaly = (
            False
            if explained
            else self.anomaly.is_anomalous(speed, expected, off_route, v.stationary_min or 0.0)
        )
        v.route = st.legs
        v.leg_index, v.leg_km = st.leg_index, st.leg_km
        v.elapsed_min, v.planned_total_min = st.elapsed_min, st.planned_total_min
        v.eta_remaining_min, v.delay_min = ev["eta_remaining_min"], ev["delay_min"]
        v.affected, v.status, v.anomaly = ev["affected"], status, anomaly
        v.speed_kmph = round(speed, 1)
        v.lng, v.lat, v.bearing = lng, lat, bearing
        v.geom = point(lng, lat)
        v.last_seen = utcnow()

    def _recompute_vehicles(self, db: Session) -> None:
        for v in db.scalars(select(m.Vehicle)).all():
            self._apply_vehicle(v, self._state_of(v), v.speed_kmph or 0.0, 0.0)
        db.commit()

    def _start_return_trip(self, v: m.Vehicle) -> bool:
        """Demo mode only: a delivered vehicle drives back so the map stays alive."""
        g = self.graph
        origin, dest = v.dest_hub_id, v.origin_hub_id
        plan = plan_route(g, origin, dest, v.priority, emergency=v.priority == "critical")
        if not plan["reachable"] or not plan["routes"] or not plan["routes"][0]["corridors"]:
            return False
        route = plan["routes"][0]
        legs = vl.legs_from_steps(vl.steps_from_route(g, route))
        st = vl.VState(legs=legs, planned_total_min=float(route["eta_min"]))
        v.origin_hub_id, v.dest_hub_id = origin, dest
        v.stationary_min = 0.0
        self._apply_vehicle(v, st, 0.0, 0.0)
        return True

    def tick_vehicles(self, db: Session, dt_min: float) -> None:
        simulate = self.settings.simulate_gps
        with self.lock:
            for v in db.scalars(select(m.Vehicle).order_by(m.Vehicle.id)).all():
                st = self._state_of(v)
                if st.leg_index >= len(st.legs):  # delivered
                    first_seen = self.delivered_at.setdefault(v.id, time.monotonic())
                    if simulate and time.monotonic() - first_seen > RESTART_AFTER_S:
                        if self._start_return_trip(v):
                            self.delivered_at.pop(v.id, None)
                            continue
                    if v.status != vl.STATUS_DELIVERED:
                        self._apply_vehicle(v, st, 0.0, 0.0)
                    continue
                if simulate:
                    speed = vl.advance(self.graph, st, dt_min)
                    self._apply_vehicle(v, st, speed, dt_min)
                else:
                    self._apply_vehicle(v, st, v.speed_kmph or 0.0, 0.0)
            db.commit()
            changed = self._sync_alerts(db)
        self.publish({"type": "vehicles", "data": self.vehicles(db)})
        if changed:
            self.publish({"type": "alerts", "data": self.alerts(db)})
            self.publish({"type": "network_updated"})

    def ingest_gps(self, db: Session, plate: str, lng: float, lat: float, speed: Optional[float], ts: Optional[datetime]) -> dict:
        v = db.scalar(select(m.Vehicle).where(m.Vehicle.plate == plate))
        if v is None:
            raise NotFound(f"Unknown vehicle {plate}")
        with self.lock:
            now = utcnow()
            stamp = aware(ts) if ts else now
            gap_min = max(0.0, (stamp - aware(v.last_seen)).total_seconds() / 60.0) if v.last_seen else 0.0
            gap_min = min(gap_min, MAX_GPS_GAP_MIN)
            if speed is None:
                moved = haversine_km((v.lng, v.lat), (lng, lat))
                speed = moved / (gap_min / 60.0) if gap_min > 0.05 else (v.speed_kmph or 0.0)
            st = self._state_of(v)
            off = 0.0
            if st.leg_index < len(st.legs):
                off = vl.snap_gps(self.graph, st, lng, lat)
                st.elapsed_min += gap_min
                self._apply_vehicle(v, st, float(speed), gap_min, off_route=off, raw_pos=(lng, lat))
            else:
                v.lng, v.lat, v.geom, v.last_seen = lng, lat, point(lng, lat), now
            db.commit()
            changed = self._sync_alerts(db)
        self.publish({"type": "vehicles", "data": self.vehicles(db)})
        if changed:
            self.publish({"type": "alerts", "data": self.alerts(db)})
            self.publish({"type": "network_updated"})
        out = self.vehicle_public(v)
        out["off_route_km"] = round(off, 2)
        return out

    # ------------------------------------------------------------------ alerts
    def _sync_alerts(self, db: Session) -> bool:
        corridors = [
            {"id": e.corridor_id, "name": e.name, "status": e.status, "risk": e.risk, "cause": e.cause}
            for e in self.graph.edges.values()
        ]
        vehicles = [
            {
                "id": v.id,
                "plate": v.plate,
                "cargo_type": v.cargo_type,
                "status": v.status,
                "delay_min": v.delay_min or 0.0,
                "anomaly": bool(v.anomaly),
            }
            for v in db.scalars(select(m.Vehicle)).all()
        ]
        desired = alert_rules.desired_alerts(corridors, vehicles)
        active_rows = db.scalars(select(m.Alert).where(m.Alert.active.is_(True))).all()
        active = {alert_rules.alert_key(a.kind, a.corridor_id, a.vehicle_id): a.id for a in active_rows}
        to_create, to_close = alert_rules.diff_alerts(desired, active)
        for spec in to_create:
            db.add(m.Alert(**spec))
        closing = set(to_close)
        for a in active_rows:
            if a.id in closing:
                a.active = False
        if to_create or to_close:
            db.commit()
            return True
        return False

    def alerts(self, db: Session, active: bool = True, limit: int = 100) -> list[dict]:
        q = select(m.Alert).order_by(m.Alert.created_at.desc(), m.Alert.id.desc()).limit(limit)
        if active:
            q = q.where(m.Alert.active.is_(True))
        return [self.alert_public(a) for a in db.scalars(q).all()]

    @staticmethod
    def alert_public(a: m.Alert) -> dict:
        params = a.params or {}
        return {
            "id": a.id,
            "kind": a.kind,
            "severity": a.severity,
            "corridor_id": a.corridor_id,
            "vehicle_id": a.vehicle_id,
            "active": a.active,
            "created_at": iso(a.created_at),
            "params": params,
            "translations": i18n.render_all(a.kind, params),
        }

    # ------------------------------------------------------------------ serialisers
    def hub_public(self, h: Hub) -> dict:
        return {
            "id": h.id,
            "code": h.code,
            "name": h.name,
            "district": h.district,
            "state": h.state,
            "lng": h.lng,
            "lat": h.lat,
            "is_depot": h.is_depot,
        }

    def corridor_public(self, e: Edge, geometry: bool = False) -> dict:
        rain = self.rain.get(e.corridor_id, (0.0, 0.0))
        out = {
            "id": e.corridor_id,
            "code": e.code,
            "name": e.name,
            "from_hub": self.graph.hubs[e.u].code,
            "to_hub": self.graph.hubs[e.v].code,
            "length_km": e.length_km,
            "risk": e.risk,
            "status": e.status,
            "delay_factor": e.delay_factor,
            "cause": e.cause,
            "factors": e.factors,
            "rain_24h": rain[0],
            "rain_48h_forecast": rain[1],
        }
        if geometry:
            out["geometry"] = [[round(x, 5), round(y, 5)] for x, y in e.coords]
        return out

    def network(self) -> dict:
        return {
            "hubs": [self.hub_public(h) for h in self.graph.hubs.values()],
            "corridors": [self.corridor_public(e, geometry=True) for e in self.graph.edges.values()],
        }

    def corridors_live(self) -> list[dict]:
        return [self.corridor_public(e) for e in self.graph.edges.values()]

    def vehicle_public(self, v: m.Vehicle) -> dict:
        g = self.graph
        st = self._state_of(v)
        edge = vl.current_edge(g, st)
        origin, dest = g.hubs[v.origin_hub_id], g.hubs[v.dest_hub_id]
        return {
            "id": v.id,
            "plate": v.plate,
            "driver": v.driver,
            "cargo_type": v.cargo_type,
            "priority": v.priority,
            "origin": {"code": origin.code, "name": origin.name},
            "destination": {"code": dest.code, "name": dest.name},
            "lng": v.lng,
            "lat": v.lat,
            "bearing": v.bearing,
            "status": v.status,
            "speed_kmph": v.speed_kmph,
            "progress_pct": vl.progress_pct(st),
            "eta_remaining_min": v.eta_remaining_min,
            "delay_min": v.delay_min,
            "affected": bool(v.affected),
            "anomaly": bool(v.anomaly),
            "corridor": edge.code if edge else None,
            "corridor_name": edge.name if edge else None,
            "last_seen": iso(v.last_seen),
        }

    def vehicles(self, db: Session) -> list[dict]:
        return [self.vehicle_public(v) for v in db.scalars(select(m.Vehicle).order_by(m.Vehicle.id)).all()]

    def _get_vehicle(self, db: Session, vehicle_id: int) -> m.Vehicle:
        v = db.get(m.Vehicle, vehicle_id)
        if v is None:
            raise NotFound(f"Vehicle {vehicle_id} not found")
        return v

    def vehicle_route(self, db: Session, vehicle_id: int) -> dict:
        v = self._get_vehicle(db, vehicle_id)
        st = self._state_of(v)
        steps = [(self.graph.edges[leg["corridor_id"]], leg["reverse"]) for leg in st.legs]
        route = route_metrics(self.graph, steps)
        route.update({"id": "current", "label": "Current route", "kind": "current", "leg_index": st.leg_index})
        return route

    # ------------------------------------------------------------------ routing
    def _hub(self, code: str) -> Hub:
        hub = self.graph.by_code.get(code.strip().upper())
        if hub is None:
            raise NotFound(f"Unknown location {code}")
        return hub

    @staticmethod
    def _insight(plan: dict) -> Optional[dict]:
        if not plan.get("reachable") or not plan.get("routes") or not plan.get("baseline"):
            return None
        rec, base = plan["routes"][0], plan["baseline"]
        return {
            "baseline_blocked": base["has_blocked"],
            "risk_reduction_pct": round((base["path_risk"] - rec["path_risk"]) * 100),
            "extra_minutes": rec["eta_min"] - base["eta_min"],
            "differs": [c["id"] for c in rec["corridors"]] != [c["id"] for c in base["corridors"]],
        }

    def plan(self, origin: str, destination: str, priority: str, emergency: bool) -> dict:
        o, d = self._hub(origin), self._hub(destination)
        if o.id == d.id:
            raise BadRequest("Origin and destination must be different locations")
        plan = plan_route(self.graph, o.id, d.id, priority, emergency=emergency)
        plan["origin"] = self.hub_public(o)
        plan["destination"] = self.hub_public(d)
        plan["insight"] = self._insight(plan)
        return plan

    def emergency_for(self, hub: Hub, with_geometry: bool) -> dict:
        """Best disaster-time route from any supply depot to `hub`."""
        g = self.graph
        best = None
        for depot_id in g.depots():
            if depot_id == hub.id:
                continue
            plan = plan_route(g, depot_id, hub.id, "critical", emergency=True, max_routes=2)
            if not plan["reachable"] or not plan["routes"]:
                continue
            route = plan["routes"][0]
            key = (plan["degraded"], -route["reliability"], route["eta_min"])
            if best is None or key < best[0]:
                best = (key, depot_id, plan, route)
        out: dict = {"destination": self.hub_public(hub), "reachable": best is not None}
        if best is None:
            out.update({"degraded": False, "depot": None, "route": None, "message": "No open road reaches this district."})
            return out
        _, depot_id, plan, route = best
        shown = dict(route)
        if not with_geometry:
            shown.pop("geometry", None)
        out.update(
            {
                "degraded": plan["degraded"],
                "message": plan["message"],
                "depot": self.hub_public(g.hubs[depot_id]),
                "route": shown,
            }
        )
        return out

    def emergency_routes(self, destination: Optional[str]) -> Any:
        if destination:
            return self.emergency_for(self._hub(destination), with_geometry=True)
        rows = [self.emergency_for(h, with_geometry=False) for h in self.graph.hubs.values() if not h.is_depot]
        rows.sort(
            key=lambda r: (
                r["reachable"],
                not r.get("degraded", False),
                r["route"]["reliability"] if r["route"] else 0.0,
            )
        )
        return rows

    def _reroute_plan(self, v: m.Vehicle) -> tuple[dict, vl.VState, bool, Hub]:
        g = self.graph
        st = self._state_of(v)
        if st.leg_index >= len(st.legs):
            raise BadRequest("This shipment has already been delivered")
        found = vl.reroute_origin_hub(g, st)
        if found is None:
            raise BadRequest("Vehicle has no active route")
        hub_id, turn_back = found
        hub = g.hubs[hub_id]
        if hub_id == v.dest_hub_id:
            plan = {"reachable": True, "degraded": False, "message": "The vehicle is on its final leg.", "routes": [], "baseline": None}
        else:
            plan = plan_route(g, hub_id, v.dest_hub_id, v.priority, emergency=v.priority == "critical")
        return plan, st, turn_back, hub

    def vehicle_alternatives(self, db: Session, vehicle_id: int) -> dict:
        v = self._get_vehicle(db, vehicle_id)
        plan, st, turn_back, hub = self._reroute_plan(v)
        edge = vl.current_edge(self.graph, st)
        plan["vehicle"] = {"id": v.id, "plate": v.plate}
        plan["from_hub"] = self.hub_public(hub)
        plan["turn_back"] = turn_back
        plan["current_corridor"] = edge.code if edge else None
        plan["current"] = self.vehicle_route(db, vehicle_id)
        return plan

    def reroute(self, db: Session, vehicle_id: int, choice: int) -> dict:
        with self.lock:
            v = self._get_vehicle(db, vehicle_id)
            plan, st, turn_back, _hub = self._reroute_plan(v)
            if not plan["routes"]:
                raise BadRequest(plan.get("message") or "No alternative route available")
            if choice >= len(plan["routes"]):
                raise BadRequest("Route choice out of range")
            steps = vl.steps_from_route(self.graph, plan["routes"][choice])
            vl.apply_new_route(self.graph, st, steps, turn_back)
            self._apply_vehicle(v, st, v.speed_kmph or 0.0, 0.0)
            db.commit()
            changed = self._sync_alerts(db)
        self.publish({"type": "vehicles", "data": self.vehicles(db)})
        if changed:
            self.publish({"type": "alerts", "data": self.alerts(db)})
            self.publish({"type": "network_updated"})
        return self.vehicle_public(v)

    def dispatch(self, db: Session, plate: str, driver: str, cargo: str, priority: str, origin: str, destination: str) -> dict:
        o, d = self._hub(origin), self._hub(destination)
        if o.id == d.id:
            raise BadRequest("Origin and destination must be different locations")
        with self.lock:
            if db.scalar(select(m.Vehicle.id).where(m.Vehicle.plate == plate)):
                raise BadRequest("A vehicle with this registration is already tracked")
            plan = plan_route(self.graph, o.id, d.id, priority, emergency=priority == "critical")
            if not plan["reachable"] or not plan["routes"]:
                raise BadRequest("No open route exists between these locations right now")
            route = plan["routes"][0]
            legs = vl.legs_from_steps(vl.steps_from_route(self.graph, route))
            st = vl.VState(legs=legs, planned_total_min=float(route["eta_min"]))
            lng, lat, bearing = vl.position(self.graph, st)
            v = m.Vehicle(
                plate=plate,
                driver=driver,
                cargo_type=cargo,
                priority=priority,
                origin_hub_id=o.id,
                dest_hub_id=d.id,
                route=legs,
                planned_total_min=st.planned_total_min,
                lng=lng,
                lat=lat,
                bearing=bearing,
                geom=point(lng, lat),
            )
            db.add(v)
            db.flush()
            self._apply_vehicle(v, st, 0.0, 0.0)
            db.commit()
            self._sync_alerts(db)
        self.publish({"type": "vehicles", "data": self.vehicles(db)})
        return self.vehicle_public(v)

    # ------------------------------------------------------------------ incidents
    def incident_public(self, i: m.Incident) -> dict:
        edge = self.graph.edges.get(i.corridor_id) if i.corridor_id else None
        return {
            "id": i.id,
            "client_id": i.client_id,
            "corridor_id": i.corridor_id,
            "corridor_code": edge.code if edge else None,
            "corridor_name": edge.name if edge else None,
            "type": i.type,
            "severity": i.severity,
            "description": i.description,
            "reporter": i.reporter,
            "photo_url": f"/uploads/{i.photo_path}" if i.photo_path else None,
            "nlp_confidence": i.nlp_confidence,
            "lng": i.lng,
            "lat": i.lat,
            "reported_at": iso(i.reported_at),
            "resolved": i.resolved,
            "resolved_at": iso(i.resolved_at),
        }

    def list_incidents(self, db: Session, resolved: Optional[bool] = None, limit: int = 100) -> list[dict]:
        q = select(m.Incident).order_by(m.Incident.reported_at.desc()).limit(limit)
        if resolved is not None:
            q = q.where(m.Incident.resolved.is_(resolved))
        return [self.incident_public(i) for i in db.scalars(q).all()]

    def classify(self, text: str) -> dict:
        label, confidence = self.nlp.classify(text)
        return {"type": label, "confidence": round(confidence, 3)}

    def create_incident(
        self,
        db: Session,
        *,
        lat: float,
        lng: float,
        description: str,
        incident_type: str,
        severity: int,
        reporter: str,
        client_id: Optional[str],
        reported_at: Optional[datetime],
        photo_path: Optional[str],
    ) -> tuple[dict, bool]:
        with self.lock:
            if client_id:
                dup = db.scalar(select(m.Incident).where(m.Incident.client_id == client_id))
                if dup is not None:
                    return self.incident_public(dup), True
            confidence: Optional[float] = None
            kind = (incident_type or "auto").strip()
            if kind == "auto":
                if not description.strip():
                    raise BadRequest("Add a short description or choose an incident type")
                kind, confidence = self.nlp.classify(description)
            elif kind not in INCIDENT_TYPES:
                raise BadRequest(f"Unknown incident type '{kind}'")
            corridor_id, _off = nearest_corridor(self.graph, lng, lat)
            row = m.Incident(
                client_id=client_id,
                corridor_id=corridor_id,
                type=kind,
                severity=severity,
                description=description.strip(),
                reporter=reporter.strip(),
                photo_path=photo_path,
                nlp_confidence=confidence,
                lng=lng,
                lat=lat,
                geom=point(lng, lat),
                reported_at=aware(reported_at) if reported_at else utcnow(),
            )
            db.add(row)
            db.commit()
            self.refresh_risk(db)
        return self.incident_public(row), False

    def resolve_incident(self, db: Session, incident_id: int) -> dict:
        with self.lock:
            row = db.get(m.Incident, incident_id)
            if row is None:
                raise NotFound(f"Incident {incident_id} not found")
            if not row.resolved:
                row.resolved, row.resolved_at = True, utcnow()
                db.commit()
                self.refresh_risk(db)
        return self.incident_public(row)

    # ------------------------------------------------------------------ dashboard
    def weather_summary(self) -> dict:
        rows = []
        for h in self.graph.hubs.values():
            w = self.weather.for_hub(h.id)
            if w is not None:
                rows.append({"code": h.code, "name": h.name, "state": h.state, "rain_24h": w.rain_24h, "rain_48h_forecast": w.rain_48h_forecast})
        rows.sort(key=lambda r: r["rain_24h"], reverse=True)
        return {"source": self.weather.source, "hubs": rows}

    def dashboard(self, db: Session) -> dict:
        g = self.graph
        vehicles = db.scalars(select(m.Vehicle)).all()
        per_corridor: dict[int, int] = {}
        shipments = {"en_route": 0, "delayed": 0, "held": 0, "delivered": 0}
        for v in vehicles:
            shipments[v.status] = shipments.get(v.status, 0) + 1
            if v.status != vl.STATUS_DELIVERED and v.leg_index < len(v.route or []):
                cid = v.route[v.leg_index]["corridor_id"]
                per_corridor[cid] = per_corridor.get(cid, 0) + 1
        connectivity = district_connectivity(g)
        non_depot = [r["connectivity"] for r in connectivity if not r["is_depot"]]
        corridor_counts = {"open": 0, "at_risk": 0, "high_risk": 0, "blocked": 0}
        for e in g.edges.values():
            corridor_counts[e.status] = corridor_counts.get(e.status, 0) + 1
        return {
            "generated_at": iso(utcnow()),
            "last_refresh": iso(self.last_refresh),
            "summary": {
                "corridors": corridor_counts,
                "shipments": shipments,
                "active_alerts": db.scalar(select(func.count(m.Alert.id)).where(m.Alert.active.is_(True))) or 0,
                "open_incidents": db.scalar(select(func.count(m.Incident.id)).where(m.Incident.resolved.is_(False))) or 0,
                "avg_connectivity": round(sum(non_depot) / len(non_depot)) if non_depot else 0,
            },
            "connectivity": connectivity,
            "bottlenecks": bottlenecks(g, per_corridor),
            "supply_gaps": supply_gaps(g, connectivity),
            "emergency": self.emergency_routes(None),
            "weather": self.weather_summary(),
            "model": self.risk_model.metrics,
            "inference": "modal" if self.settings.modal_inference_url else "local",
        }

    def health(self) -> dict:
        return {
            "status": "ok" if self.ready else "starting",
            "weather_source": self.weather.source,
            "simulated_gps": self.settings.simulate_gps,
            "model": self.risk_model.metrics,
            "last_refresh": iso(self.last_refresh),
        }

    # ------------------------------------------------------------------ realtime
    def publish_all(self, db: Session) -> None:
        self.publish({"type": "corridors", "data": self.corridors_live()})
        self.publish({"type": "vehicles", "data": self.vehicles(db)})
        self.publish({"type": "alerts", "data": self.alerts(db)})
        self.publish({"type": "incidents", "data": self.list_incidents(db, resolved=False)})
        self.publish({"type": "network_updated"})

    def risk_cycle(self) -> None:
        with SessionLocal() as db:
            self.refresh_risk(db)

    def vehicle_cycle(self, dt_min: float) -> None:
        with SessionLocal() as db:
            self.tick_vehicles(db, dt_min)


runtime = Runtime()
