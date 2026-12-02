"""Risk-aware routing on the NER corridor graph (pure Python, no database access).

"Predict before you reroute": instead of the shortest path, the recommended route minimises
travel time inflated by *predicted* disruption risk, weighted by cargo priority. Confirmed
blocked corridors are never used. Alternatives are produced by removing each edge of the best
route in turn, so every alternative is a valid, simple path.

OSRM: when OSRM_URL is configured, corridor geometry / length is refreshed from OSRM (see
services/osrm.py); this module only consumes the resulting graph.
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field
from typing import Callable, Optional

STATUS_OPEN = "open"
STATUS_AT_RISK = "at_risk"
STATUS_HIGH = "high_risk"
STATUS_BLOCKED = "blocked"

PRIORITY_WEIGHT = {"critical": 3.0, "high": 2.0, "normal": 1.0, "low": 0.5}
EMERGENCY_RISK_LIMIT = 0.70


@dataclass
class Hub:
    id: int
    code: str
    name: str
    district: str
    state: str
    lng: float
    lat: float
    is_depot: bool = False


@dataclass
class Edge:
    corridor_id: int
    code: str
    name: str
    u: int
    v: int
    length_km: float
    base_speed: float
    risk: float = 0.0
    status: str = STATUS_OPEN
    delay_factor: float = 1.0
    cause: Optional[str] = None
    coords: list = field(default_factory=list)  # [(lng, lat)] ordered u -> v
    factors: list = field(default_factory=list)

    @property
    def free_min(self) -> float:
        return self.length_km / max(self.base_speed, 1.0) * 60.0

    @property
    def eta_min(self) -> float:
        return self.free_min * max(self.delay_factor, 1.0)

    @property
    def blocked(self) -> bool:
        return self.status == STATUS_BLOCKED


Step = tuple[Edge, bool]  # (edge, traversed_in_reverse)
CostFn = Callable[[Edge], Optional[float]]


class Graph:
    def __init__(self, hubs: list[Hub], edges: list[Edge]):
        self.hubs: dict[int, Hub] = {h.id: h for h in hubs}
        self.edges: dict[int, Edge] = {e.corridor_id: e for e in edges}
        self.adj: dict[int, list[tuple[Edge, int, bool]]] = {h.id: [] for h in hubs}
        for e in edges:
            self.adj[e.u].append((e, e.v, False))
            self.adj[e.v].append((e, e.u, True))
        self.by_code = {h.code: h for h in hubs}

    def depots(self) -> list[int]:
        return [h.id for h in self.hubs.values() if h.is_depot]


# --------------------------------------------------------------------------- search
def _dijkstra(graph: Graph, sources: list[int], cost_fn: CostFn, target: Optional[int] = None):
    dist: dict[int, float] = {s: 0.0 for s in sources}
    prev: dict[int, tuple[Edge, bool, int]] = {}
    heap = [(0.0, i, s) for i, s in enumerate(sources)]
    heapq.heapify(heap)
    counter = len(heap)
    done: set[int] = set()
    while heap:
        d, _, node = heapq.heappop(heap)
        if node in done:
            continue
        done.add(node)
        if target is not None and node == target:
            break
        for edge, nb, rev in graph.adj[node]:
            c = cost_fn(edge)
            if c is None:
                continue
            nd = d + c
            if nd < dist.get(nb, math.inf):
                dist[nb] = nd
                prev[nb] = (edge, rev, node)
                counter += 1
                heapq.heappush(heap, (nd, counter, nb))
    return dist, prev


def _extract(prev: dict, sources: list[int], node: int) -> Optional[list[Step]]:
    steps: list[Step] = []
    while node in prev:
        edge, rev, parent = prev[node]
        steps.append((edge, rev))
        node = parent
    if node not in sources:
        return None
    steps.reverse()
    return steps


def shortest(graph: Graph, src: int, dst: int, cost_fn: CostFn) -> Optional[list[Step]]:
    _, prev = _dijkstra(graph, [src], cost_fn, target=dst)
    return _extract(prev, [src], dst)


# --------------------------------------------------------------------------- metrics
def steps_hubs(steps: list[Step]) -> list[int]:
    hubs: list[int] = []
    for i, (e, rev) in enumerate(steps):
        a, b = (e.v, e.u) if rev else (e.u, e.v)
        if i == 0:
            hubs.append(a)
        hubs.append(b)
    return hubs


def route_metrics(graph: Graph, steps: list[Step]) -> dict:
    distance = free = eta = 0.0
    keep = 1.0
    worst: Optional[Edge] = None
    coords: list = []
    corridors = []
    for i, (e, rev) in enumerate(steps):
        distance += e.length_km
        free += e.free_min
        eta += e.eta_min
        keep *= 1.0 - min(e.risk, 0.99)
        if worst is None or e.risk > worst.risk:
            worst = e
        seg = list(reversed(e.coords)) if rev else list(e.coords)
        coords.extend(seg if i == 0 else seg[1:])
        corridors.append(
            {
                "id": e.corridor_id,
                "code": e.code,
                "name": e.name,
                "status": e.status,
                "risk": round(e.risk, 3),
                "length_km": round(e.length_km, 1),
            }
        )
    hub_ids = steps_hubs(steps)
    return {
        "hubs": [{"id": h, "code": graph.hubs[h].code, "name": graph.hubs[h].name} for h in hub_ids],
        "corridors": corridors,
        "distance_km": round(distance, 1),
        "free_flow_min": round(free),
        "eta_min": round(eta),
        "expected_delay_min": max(0, round(eta - free)),
        "path_risk": round(1.0 - keep, 3),
        "reliability": round(keep, 3),
        "has_blocked": any(e.blocked for e, _ in steps),
        "worst_corridor": (
            {"id": worst.corridor_id, "name": worst.name, "risk": round(worst.risk, 3), "status": worst.status}
            if worst
            else None
        ),
        "geometry": [[round(x, 5), round(y, 5)] for x, y in coords],
    }


# --------------------------------------------------------------------------- planning
def plan_route(
    graph: Graph,
    origin: int,
    destination: int,
    priority: str = "normal",
    emergency: bool = False,
    max_routes: int = 3,
) -> dict:
    weight = PRIORITY_WEIGHT.get(priority, 1.0)
    if emergency:
        weight = max(weight, 3.0)

    def ai_cost(edge: Edge) -> Optional[float]:
        if edge.blocked:
            return None
        return edge.eta_min * (1.0 + weight * 4.0 * edge.risk**2)

    def ai_cost_strict(edge: Edge) -> Optional[float]:
        if edge.risk >= EMERGENCY_RISK_LIMIT:
            return None
        return ai_cost(edge)

    degraded = False
    best = shortest(graph, origin, destination, ai_cost_strict if emergency else ai_cost)
    if best is None and emergency:
        best = shortest(graph, origin, destination, ai_cost)
        degraded = best is not None

    def baseline_route() -> Optional[dict]:
        steps = shortest(graph, origin, destination, lambda e: e.length_km)
        if steps is None:
            return None
        m = route_metrics(graph, steps)
        m.update({"id": "baseline", "label": "Conventional shortest route", "kind": "baseline"})
        return m

    if best is None:
        return {
            "reachable": False,
            "degraded": False,
            "message": "No open route exists between these locations right now.",
            "routes": [],
            "baseline": baseline_route(),
        }

    base_cost = ai_cost if (degraded or not emergency) else ai_cost_strict
    candidates: dict[tuple, list[Step]] = {tuple(e.corridor_id for e, _ in best): best}
    for banned_edge, _ in best:
        banned = banned_edge.corridor_id

        def cost_without(edge: Edge, _b=banned) -> Optional[float]:
            return None if edge.corridor_id == _b else base_cost(edge)

        alt = shortest(graph, origin, destination, cost_without)
        if alt is not None:
            candidates.setdefault(tuple(e.corridor_id for e, _ in alt), alt)

    def total_cost(steps: list[Step]) -> float:
        return sum(base_cost(e) or 0.0 for e, _ in steps)

    ordered = sorted(candidates.values(), key=total_cost)
    ordered = ordered[:max_routes]

    routes = []
    for i, steps in enumerate(ordered):
        m = route_metrics(graph, steps)
        m.update(
            {
                "id": f"r{i + 1}",
                "label": "Recommended" if i == 0 else f"Alternate {i}",
                "kind": "recommended" if i == 0 else "alternative",
            }
        )
        routes.append(m)
    fastest = min(routes, key=lambda r: r["eta_min"])
    safest = max(routes, key=lambda r: r["reliability"])
    for r in routes:
        r["tags"] = []
        if r is fastest and len(routes) > 1:
            r["tags"].append("fastest")
        if r is safest and len(routes) > 1:
            r["tags"].append("safest")

    message = None
    if degraded:
        message = "Emergency mode: no fully safe route exists; the least risky open route is shown."
    return {
        "reachable": True,
        "degraded": degraded,
        "message": message,
        "routes": routes,
        "baseline": baseline_route(),
    }


# --------------------------------------------------------------------------- analytics
def _reliability_cost(edge: Edge) -> Optional[float]:
    if edge.blocked:
        return None
    return -math.log(1.0 - min(edge.risk, 0.99)) + edge.eta_min / 1e5


def district_connectivity(graph: Graph) -> list[dict]:
    """How reliably each district can be reached from the nearest supply depot."""
    depots = graph.depots()
    dist, prev = _dijkstra(graph, depots, _reliability_cost) if depots else ({}, {})
    rows = []
    for hub in graph.hubs.values():
        row = {
            "hub_id": hub.id,
            "code": hub.code,
            "name": hub.name,
            "district": hub.district,
            "state": hub.state,
            "lng": hub.lng,
            "lat": hub.lat,
            "is_depot": hub.is_depot,
        }
        if hub.id in depots:
            row.update({"connectivity": 100, "status": "good", "eta_hours": 0.0, "via": hub.name})
        elif hub.id in dist:
            steps = _extract(prev, depots, hub.id) or []
            reliability = math.exp(-dist[hub.id])
            eta = sum(e.eta_min for e, _ in steps)
            first = steps_hubs(steps)[0] if steps else hub.id
            score = round(100 * reliability)
            status = "good" if score >= 70 else "degraded" if score >= 40 else "critical"
            row.update(
                {
                    "connectivity": score,
                    "status": status,
                    "eta_hours": round(eta / 60.0, 1),
                    "via": graph.hubs[first].name,
                }
            )
        else:
            row.update({"connectivity": 0, "status": "inaccessible", "eta_hours": None, "via": None})
        rows.append(row)
    rows.sort(key=lambda r: r["connectivity"])
    return rows


def _reachable(graph: Graph, sources: list[int], banned: set[int]) -> set[int]:
    seen = set(sources)
    stack = list(sources)
    while stack:
        node = stack.pop()
        for edge, nb, _ in graph.adj[node]:
            if edge.blocked or edge.corridor_id in banned or nb in seen:
                continue
            seen.add(nb)
            stack.append(nb)
    return seen


def bottlenecks(graph: Graph, vehicles_per_corridor: dict[int, int], limit: int = 8) -> list[dict]:
    """Corridors whose failure would hurt most: risk x (districts cut off + shipments on it)."""
    depots = graph.depots()
    base = _reachable(graph, depots, set())
    out = []
    for e in graph.edges.values():
        lost = base - _reachable(graph, depots, {e.corridor_id})
        vehicles = vehicles_per_corridor.get(e.corridor_id, 0)
        score = e.risk * (1.0 + 1.5 * len(lost) + 0.5 * vehicles)
        if score < 0.05:
            continue
        out.append(
            {
                "corridor_id": e.corridor_id,
                "code": e.code,
                "name": e.name,
                "status": e.status,
                "risk": round(e.risk, 3),
                "cause": e.cause,
                "dependent_districts": sorted(graph.hubs[h].name for h in lost),
                "vehicles_on_corridor": vehicles,
                "score": round(score, 2),
                "top_factors": e.factors,
            }
        )
    out.sort(key=lambda r: r["score"], reverse=True)
    return out[:limit]


def supply_gaps(graph: Graph, connectivity: list[dict]) -> list[dict]:
    """Districts that are cut off, weakly connected, or depend on a single risky road."""
    gaps = []
    for row in connectivity:
        if row["is_depot"]:
            continue
        adjacent = graph.adj[row["hub_id"]]
        worst_adjacent = max((e.risk for e, _, _ in adjacent), default=0.0)
        if row["status"] == "inaccessible":
            reason, detail = "inaccessible", "No open road connects this district to any supply depot."
        elif row["status"] == "critical":
            reason, detail = "low_reliability", f"Only {row['connectivity']}% chance the supply route stays open."
        elif len(adjacent) == 1 and worst_adjacent >= 0.35:
            reason, detail = "single_access_at_risk", "Single access road and it is currently at risk."
        else:
            continue
        gaps.append(
            {
                "hub_id": row["hub_id"],
                "code": row["code"],
                "name": row["name"],
                "state": row["state"],
                "connectivity": row["connectivity"],
                "reason": reason,
                "detail": detail,
            }
        )
    return gaps
