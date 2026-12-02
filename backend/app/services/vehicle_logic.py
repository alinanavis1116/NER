"""Vehicle movement along a planned multi-corridor route (pure logic, no database).

A route is a list of "legs"; each leg is one corridor traversed in one direction:
    {"corridor_id": 3, "from_hub": 1, "to_hub": 4, "reverse": False, "length_km": 175.0}
`leg_km` is the distance already covered on the current leg, measured from the leg's origin.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .geo import point_at_fraction, project_on_polyline
from .routing import Edge, Graph, Step, EMERGENCY_RISK_LIMIT

BLOCKED_ETA_PENALTY_MIN = 24 * 60.0  # unknown clearance time for a blocked road
DELAY_THRESHOLD_MIN = 90.0

STATUS_EN_ROUTE = "en_route"
STATUS_DELAYED = "delayed"
STATUS_HELD = "held"
STATUS_DELIVERED = "delivered"


@dataclass
class VState:
    legs: list = field(default_factory=list)
    leg_index: int = 0
    leg_km: float = 0.0
    elapsed_min: float = 0.0
    planned_total_min: float = 0.0
    status: str = STATUS_EN_ROUTE


def legs_from_steps(steps: list[Step]) -> list[dict]:
    legs = []
    for edge, rev in steps:
        a, b = (edge.v, edge.u) if rev else (edge.u, edge.v)
        legs.append(
            {
                "corridor_id": edge.corridor_id,
                "from_hub": a,
                "to_hub": b,
                "reverse": rev,
                "length_km": float(edge.length_km),
            }
        )
    return legs


def total_km(legs: list[dict]) -> float:
    return sum(leg["length_km"] for leg in legs)


def progress_pct(state: VState) -> float:
    total = total_km(state.legs)
    if total <= 0:
        return 100.0
    if state.leg_index >= len(state.legs):
        return 100.0
    done = sum(leg["length_km"] for leg in state.legs[: state.leg_index]) + state.leg_km
    return round(min(100.0, 100.0 * done / total), 1)


def _leg_coords(edge: Edge, leg: dict) -> list:
    return list(reversed(edge.coords)) if leg["reverse"] else list(edge.coords)


def position(graph: Graph, state: VState) -> tuple[float, float, float]:
    """(lng, lat, bearing) of the vehicle."""
    if not state.legs:
        raise ValueError("vehicle has no route")
    if state.leg_index >= len(state.legs):
        leg = state.legs[-1]
        return point_at_fraction(_leg_coords(graph.edges[leg["corridor_id"]], leg), 1.0)
    leg = state.legs[state.leg_index]
    frac = state.leg_km / leg["length_km"] if leg["length_km"] > 0 else 0.0
    return point_at_fraction(_leg_coords(graph.edges[leg["corridor_id"]], leg), frac)


def current_edge(graph: Graph, state: VState) -> Edge | None:
    if state.leg_index >= len(state.legs):
        return None
    return graph.edges.get(state.legs[state.leg_index]["corridor_id"])


def leg_blocked(edge: Edge, leg: dict) -> bool:
    """A turn-back leg re-uses the already-travelled part of a blocked road, which is passable."""
    return edge.blocked and not leg.get("turn_back", False)


def leg_speed_kmph(edge: Edge, leg: dict) -> float:
    if leg.get("turn_back", False):
        return edge.base_speed * 0.6
    return 0.0 if edge.blocked else edge.base_speed / max(edge.delay_factor, 1.0)


def evaluate(graph: Graph, state: VState) -> dict:
    """Remaining ETA, delay versus plan, and whether the shipment is affected by route conditions."""
    edge = current_edge(graph, state)
    if edge is None:
        return {"eta_remaining_min": 0.0, "delay_min": 0.0, "affected": False, "held": False}
    eta = 0.0
    affected = False
    for i in range(state.leg_index, len(state.legs)):
        leg = state.legs[i]
        e = graph.edges[leg["corridor_id"]]
        km_left = leg["length_km"] - (state.leg_km if i == state.leg_index else 0.0)
        if leg_blocked(e, leg):
            eta += BLOCKED_ETA_PENALTY_MIN
            affected = True
        else:
            eta += km_left / leg_speed_kmph(e, leg) * 60.0
            if e.risk >= EMERGENCY_RISK_LIMIT and not leg.get("turn_back", False):
                affected = True
    delay = max(0.0, state.elapsed_min + eta - state.planned_total_min)
    held = leg_blocked(edge, state.legs[state.leg_index])
    return {"eta_remaining_min": round(eta, 1), "delay_min": round(delay, 1), "affected": affected, "held": held}


def status_of(state: VState, ev: dict) -> str:
    if state.leg_index >= len(state.legs):
        return STATUS_DELIVERED
    if ev["held"]:
        return STATUS_HELD
    if ev["delay_min"] >= DELAY_THRESHOLD_MIN:
        return STATUS_DELAYED
    return STATUS_EN_ROUTE


def advance(graph: Graph, state: VState, dt_min: float) -> float:
    """Advance the vehicle by `dt_min` simulated minutes. Returns the current speed (km/h)."""
    if state.leg_index >= len(state.legs):
        return 0.0
    remaining = dt_min
    speed = 0.0
    while remaining > 1e-9 and state.leg_index < len(state.legs):
        leg = state.legs[state.leg_index]
        edge = graph.edges[leg["corridor_id"]]
        speed = leg_speed_kmph(edge, leg)
        if speed <= 0:  # blocked: hold position
            break
        km_left = leg["length_km"] - state.leg_km
        need_min = km_left / speed * 60.0
        if need_min <= remaining:
            state.leg_index += 1
            state.leg_km = 0.0
            remaining -= need_min
        else:
            state.leg_km += speed * remaining / 60.0
            remaining = 0.0
    state.elapsed_min += dt_min
    return speed


def place_at_km(graph: Graph, state: VState, km: float) -> None:
    """Teleport the vehicle `km` along its route (used when seeding demo shipments)."""
    state.leg_index, state.leg_km = 0, 0.0
    left = km
    while state.leg_index < len(state.legs) and left > 0:
        length = state.legs[state.leg_index]["length_km"]
        if left >= length:
            left -= length
            state.leg_index += 1
        else:
            state.leg_km = left
            left = 0.0


def snap_gps(graph: Graph, state: VState, lng: float, lat: float) -> float:
    """Snap a raw GPS fix to the planned route; updates leg_index/leg_km, returns off-route km."""
    best = None
    for i in range(state.leg_index, len(state.legs)):
        leg = state.legs[i]
        edge = graph.edges[leg["corridor_id"]]
        frac, off = project_on_polyline(_leg_coords(edge, leg), (lng, lat))
        if best is None or off < best[0]:
            best = (off, i, frac * leg["length_km"])
    if best is None:
        return 0.0
    off, idx, km = best
    state.leg_index, state.leg_km = idx, km
    return off


def reroute_origin_hub(graph: Graph, state: VState) -> tuple[int, bool] | None:
    """(hub to route from, turn_back). The vehicle continues to the next hub ahead, unless its
    current leg is blocked, in which case it must turn back to the hub it came from."""
    edge = current_edge(graph, state)
    if edge is None:
        return None
    leg = state.legs[state.leg_index]
    if leg_blocked(edge, leg):
        return leg["from_hub"], True
    return leg["to_hub"], False


def apply_new_route(graph: Graph, state: VState, new_steps: list[Step], turn_back: bool) -> None:
    """Replace the remaining route. If `turn_back`, the vehicle first drives back along the
    current leg to the hub it came from."""
    cur = state.legs[state.leg_index]
    if turn_back:
        back = {
            "corridor_id": cur["corridor_id"],
            "from_hub": cur["to_hub"],
            "to_hub": cur["from_hub"],
            "reverse": not cur["reverse"],
            "length_km": cur["length_km"],
            "turn_back": True,
        }
        head = [back]
        state.leg_km = cur["length_km"] - state.leg_km
    else:
        head = [cur]
    state.legs = head + legs_from_steps(new_steps)
    state.leg_index = 0


def steps_from_route(graph: Graph, route: dict) -> list[Step]:
    """Rebuild (edge, reversed) steps from a route dict produced by routing.plan_route."""
    hub_ids = [h["id"] for h in route["hubs"]]
    steps: list[Step] = []
    for i, c in enumerate(route["corridors"]):
        edge = graph.edges[c["id"]]
        steps.append((edge, edge.u != hub_ids[i]))
    return steps
