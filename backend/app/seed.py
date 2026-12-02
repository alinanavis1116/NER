"""First-start demo data. Skipped when the tables already contain data."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models as m
from .seed_data import CORRIDORS, HUBS, INCIDENTS, VEHICLES
from .services import vehicle_logic as vl
from .services.geo import make_curve, point_at_fraction
from .services.routing import Graph, shortest
from .spatial import linestring, point


def seed_network(db: Session) -> bool:
    if db.scalar(select(func.count(m.Hub.id))):
        return False
    hubs: dict[str, m.Hub] = {}
    for code, name, district, state, lng, lat, depot in HUBS:
        hub = m.Hub(code=code, name=name, district=district, state=state, is_depot=depot, lng=lng, lat=lat, geom=point(lng, lat))
        db.add(hub)
        hubs[code] = hub
    db.flush()
    for i, (code, name, a, b, length, speed, slope, landslide, flood, road, bridge, traffic) in enumerate(CORRIDORS):
        ha, hb = hubs[a], hubs[b]
        coords = make_curve((ha.lng, ha.lat), (hb.lng, hb.lat), i)
        db.add(
            m.Corridor(
                code=code,
                name=name,
                from_hub_id=ha.id,
                to_hub_id=hb.id,
                length_km=float(length),
                base_speed_kmph=float(speed),
                slope_deg=float(slope),
                landslide_susceptibility=float(landslide),
                flood_prone=bool(flood),
                road_condition=float(road),
                bridge_condition=float(bridge),
                traffic_index=float(traffic),
                geom=linestring(coords),
            )
        )
    db.commit()
    return True


def seed_operations(db: Session, graph: Graph) -> bool:
    """Sample field incidents and in-transit shipments.

    Shipments are planned on the still-clean network (as if dispatched before the disruption)
    so the first risk refresh shows realistic delays and held vehicles.
    """
    if db.scalar(select(func.count(m.Vehicle.id))) or db.scalar(select(func.count(m.Incident.id))):
        return False
    now = datetime.now(timezone.utc)
    by_code = {e.code: e for e in graph.edges.values()}

    for code, frac, kind, severity, description, reporter, hours_ago in INCIDENTS:
        edge = by_code[code]
        lng, lat, _ = point_at_fraction(edge.coords, frac)
        db.add(
            m.Incident(
                corridor_id=edge.corridor_id,
                type=kind,
                severity=severity,
                description=description,
                reporter=reporter,
                lng=lng,
                lat=lat,
                geom=point(lng, lat),
                reported_at=now - timedelta(hours=hours_ago),
            )
        )

    for plate, driver, cargo, priority, origin, dest, progress in VEHICLES:
        o, d = graph.by_code[origin], graph.by_code[dest]
        steps = shortest(graph, o.id, d.id, lambda e: e.eta_min)
        if not steps:
            continue
        legs = vl.legs_from_steps(steps)
        planned = sum(e.eta_min for e, _ in steps)
        state = vl.VState(legs=legs, planned_total_min=planned, elapsed_min=progress * planned)
        vl.place_at_km(graph, state, progress * vl.total_km(legs))
        lng, lat, bearing = vl.position(graph, state)
        db.add(
            m.Vehicle(
                plate=plate,
                driver=driver,
                cargo_type=cargo,
                priority=priority,
                origin_hub_id=o.id,
                dest_hub_id=d.id,
                route=legs,
                leg_index=state.leg_index,
                leg_km=state.leg_km,
                planned_total_min=planned,
                elapsed_min=state.elapsed_min,
                lng=lng,
                lat=lat,
                bearing=bearing,
                geom=point(lng, lat),
            )
        )
    db.commit()
    return True
