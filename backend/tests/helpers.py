"""Build an in-memory graph from the demo seed data (no database needed)."""
from app.seed_data import CORRIDORS, HUBS
from app.services.geo import make_curve
from app.services.routing import Edge, Graph, Hub


def demo_graph() -> Graph:
    hubs = [Hub(i + 1, c, n, d, s, lng, lat, dep) for i, (c, n, d, s, lng, lat, dep) in enumerate(HUBS)]
    by_code = {h.code: h for h in hubs}
    edges = []
    for i, (code, name, a, b, length, speed, *_rest) in enumerate(CORRIDORS):
        ha, hb = by_code[a], by_code[b]
        coords = make_curve((ha.lng, ha.lat), (hb.lng, hb.lat), i)
        edges.append(Edge(i + 1, code, name, ha.id, hb.id, float(length), float(speed), coords=coords))
    return Graph(hubs, edges)


def set_state(graph: Graph, code: str, risk: float, status: str, delay: float = 1.0):
    for e in graph.edges.values():
        if e.code == code:
            e.risk, e.status, e.delay_factor = risk, status, delay
            return e
    raise KeyError(code)
