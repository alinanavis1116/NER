from datetime import datetime, timedelta, timezone

import numpy as np

from app.ml.risk_model import RiskModel
from app.seed_data import CORRIDORS, HUBS, INCIDENTS, VEHICLES
from app.services import alerts as al
from app.services import risk_engine as re
from app.services import vehicle_logic as vl
from app.services.incident_logic import nearest_corridor, sniff_image
from app.services.routing import plan_route, shortest
from app.services.weather import Weather
from tests.helpers import demo_graph

_MODEL = None


def model():
    global _MODEL
    if _MODEL is None:
        _MODEL = RiskModel().train()
    return _MODEL


def statics(g):
    by_code = {c[0]: c for c in CORRIDORS}
    out = []
    for e in g.edges.values():
        _c, _n, _a, _b, _l, _s, slope, ls, flood, road, bridge, traffic = by_code[e.code]
        out.append(re.CorridorStatic(e.corridor_id, e.code, e.name, e.u, e.v, slope, ls, bool(flood), road, bridge, traffic))
    return out


def weather(g, rain24, rain48):
    return {h: Weather(rain24, rain48, "test") for h in g.hubs}


NOW = datetime(2026, 8, 10, 12, 0, tzinfo=timezone.utc)


def test_dry_weather_is_mostly_open_and_wet_raises_risk():
    g = demo_graph()
    s = statics(g)
    dry = re.evaluate_corridors(model().predict_and_explain, s, weather(g, 0, 0), [], NOW)
    wet = re.evaluate_corridors(model().predict_and_explain, s, weather(g, 140, 160), [], NOW)
    assert sum(1 for x in dry.values() if x.status == "open") >= 12
    assert sum(x.risk for x in wet.values()) > sum(x.risk for x in dry.values()) + 2.0
    steep = next(e.corridor_id for e in g.edges.values() if e.code == "BMD-TWG")
    assert wet[steep].cause in ("landslide", "heavy_rain")
    assert wet[steep].factors


def test_severe_incident_blocks_and_moderate_sets_floor():
    g = demo_graph()
    s = statics(g)
    ids = {e.code: e.corridor_id for e in g.edges.values()}
    incs = [
        re.IncidentInfo(ids["KOH-IMF"], "landslide", 5, False, NOW - timedelta(hours=6)),
        re.IncidentInfo(ids["SHL-SLC"], "bridge_issue", 3, False, NOW - timedelta(hours=30)),
        re.IncidentInfo(ids["GHY-DMP"], "flood", 2, False, NOW - timedelta(hours=10)),
        re.IncidentInfo(ids["GHY-TZP"], "landslide", 5, True, NOW - timedelta(hours=5)),  # resolved
    ]
    out = re.evaluate_corridors(model().predict_and_explain, s, weather(g, 0, 0), incs, NOW)
    assert out[ids["KOH-IMF"]].status == "blocked" and out[ids["KOH-IMF"]].cause == "landslide"
    assert out[ids["SHL-SLC"]].status == "high_risk" and out[ids["SHL-SLC"]].cause == "bridge_issue"
    assert out[ids["GHY-DMP"]].risk >= 0.35 and out[ids["GHY-DMP"]].status in ("at_risk", "high_risk")
    assert out[ids["GHY-TZP"]].status != "blocked"


def test_delay_and_status_helpers():
    assert re.status_for(0.1) == "open" and re.status_for(0.4) == "at_risk" and re.status_for(0.8) == "high_risk"
    assert re.delay_for(0.0, False, 0) == 1.0
    assert re.delay_for(0.5, False, 0) < re.delay_for(0.9, False, 0) <= re.MAX_DELAY_FACTOR
    assert re.delay_for(0.97, True, 5) == re.MAX_DELAY_FACTOR


def test_routing_uses_engine_output():
    g = demo_graph()
    s = statics(g)
    ids = {e.code: e.corridor_id for e in g.edges.values()}
    incs = [re.IncidentInfo(ids["KOH-IMF"], "landslide", 5, False, NOW - timedelta(hours=6))]
    states = re.evaluate_corridors(model().predict_and_explain, s, weather(g, 5, 5), incs, NOW)
    for e in g.edges.values():
        st = states[e.corridor_id]
        e.risk, e.status, e.delay_factor, e.cause, e.factors = st.risk, st.status, st.delay_factor, st.cause, st.factors
    plan = plan_route(g, g.by_code["GHY"].id, g.by_code["IMF"].id, "critical")
    assert plan["reachable"] and not plan["routes"][0]["has_blocked"]
    assert plan["baseline"]["has_blocked"]


def test_alert_rules_and_diff():
    corridors = [
        {"id": 1, "name": "A", "status": "blocked", "risk": 0.97, "cause": "landslide"},
        {"id": 2, "name": "B", "status": "high_risk", "risk": 0.66, "cause": "flood"},
        {"id": 3, "name": "C", "status": "open", "risk": 0.1, "cause": None},
    ]
    vehicles = [
        {"id": 7, "plate": "X", "cargo_type": "food", "status": "held", "delay_min": 300.0, "anomaly": False},
        {"id": 8, "plate": "Y", "cargo_type": "food", "status": "en_route", "delay_min": 0.0, "anomaly": True},
        {"id": 9, "plate": "Z", "cargo_type": "food", "status": "delivered", "delay_min": 0.0, "anomaly": True},
    ]
    want = al.desired_alerts(corridors, vehicles)
    assert set(want) == {("blocked", 1), ("high_risk", 2), ("delay", 7), ("anomaly", 8)}
    assert want[("high_risk", 2)]["params"]["risk"] == 66
    assert want[("delay", 7)]["severity"] == "critical" and want[("delay", 7)]["params"]["delay"] == 5.0
    create, close = al.diff_alerts(want, {("blocked", 1): 10, ("delay", 99): 11})
    assert len(create) == 3 and close == [11]
    assert al.alert_key("blocked", 4, None) == ("blocked", 4) and al.alert_key("delay", None, 5) == ("delay", 5)


def test_steps_from_route_roundtrip():
    g = demo_graph()
    plan = plan_route(g, g.by_code["IMF"].id, g.by_code["GHY"].id, "normal")
    route = plan["routes"][0]
    steps = vl.steps_from_route(g, route)
    assert [e.corridor_id for e, _ in steps] == [c["id"] for c in route["corridors"]]
    legs = vl.legs_from_steps(steps)
    assert legs[0]["from_hub"] == g.by_code["IMF"].id and legs[-1]["to_hub"] == g.by_code["GHY"].id


def test_seeded_scenario_is_interesting():
    """Vehicles are planned on the clean network, then the blockage appears."""
    g = demo_graph()
    by_code = g.by_code
    states = {}
    for plate, _d, _c, _p, o, d, prog in VEHICLES:
        steps = shortest(g, by_code[o].id, by_code[d].id, lambda e: e.eta_min)
        legs = vl.legs_from_steps(steps)
        total = sum(e.eta_min for e, _ in steps)
        st = vl.VState(legs=legs, planned_total_min=total, elapsed_min=prog * total)
        vl.place_at_km(g, st, prog * vl.total_km(legs))
        states[plate] = st
    kohima = next(e for e in g.edges.values() if e.code == "KOH-IMF")
    kohima.status, kohima.risk, kohima.delay_factor = "blocked", 0.97, 4.0
    ev_a = vl.evaluate(g, states["AS01 GC 4821"])
    assert ev_a["affected"] and vl.status_of(states["AS01 GC 4821"], ev_a) == "delayed"
    ev_b = vl.evaluate(g, states["MN01 AG 5502"])
    assert ev_b["held"] and vl.status_of(states["MN01 AG 5502"], ev_b) == "held"
    ev_c = vl.evaluate(g, states["AS03 JR 3186"])
    assert not ev_c["affected"]
    assert INCIDENTS[0][0] == "KOH-IMF"


def test_incident_helpers():
    g = demo_graph()
    e = next(x for x in g.edges.values() if x.code == "GHY-SHL")
    mid = e.coords[len(e.coords) // 2]
    cid, off = nearest_corridor(g, mid[0], mid[1])
    assert cid == e.corridor_id and off < 1.0
    far_id, far_off = nearest_corridor(g, 80.0, 10.0)
    assert far_id is None and far_off > 100
    assert sniff_image(b"\xff\xd8\xff\xe0abc") == ".jpg"
    assert sniff_image(b"\x89PNG\r\n\x1a\nxxxx") == ".png"
    assert sniff_image(b"RIFF1234WEBPVP8 ") == ".webp"
    assert sniff_image(b"GIF89a") is None


def test_osrm_parsing():
    from app.services.osrm import decimate, parse_route

    coords = [(i * 0.01, i * 0.005) for i in range(1000)]
    thin = decimate(coords)
    assert len(thin) == 400 and thin[0] == coords[0] and thin[-1] == coords[-1]
    line, km = parse_route({"code": "Ok", "routes": [{"distance": 12345, "geometry": {"coordinates": [[91.0, 26.0], [91.1, 26.1]]}}]})
    assert km == 12.345 and len(line) == 2
    try:
        parse_route({"code": "NoRoute"})
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")
