from app.services import vehicle_logic as vl
from app.services.routing import plan_route, shortest, route_metrics
from tests.helpers import demo_graph, set_state


def _state(g, a, b, priority="normal"):
    plan = plan_route(g, g.by_code[a].id, g.by_code[b].id, priority)
    steps = shortest(g, g.by_code[a].id, g.by_code[b].id, lambda e: e.eta_min)
    st = vl.VState(legs=vl.legs_from_steps(steps))
    st.planned_total_min = plan["routes"][0]["free_flow_min"] * 1.15
    return st


def test_vehicle_reaches_destination():
    g = demo_graph()
    st = _state(g, "GHY", "SHL")
    for _ in range(200):
        vl.advance(g, st, 10)
        if vl.status_of(st, vl.evaluate(g, st)) == vl.STATUS_DELIVERED:
            break
    assert st.leg_index == len(st.legs)
    lng, lat, _ = vl.position(g, st)
    assert abs(lng - g.by_code["SHL"].lng) < 0.01 and abs(lat - g.by_code["SHL"].lat) < 0.01


def test_blocked_leg_holds_vehicle_and_flags_delay():
    g = demo_graph()
    st = _state(g, "GHY", "DMP")
    vl.place_at_km(g, st, 100)
    set_state(g, "GHY-DMP", 0.97, "blocked", 8.0)
    before = (st.leg_index, st.leg_km)
    speed = vl.advance(g, st, 30)
    assert speed == 0.0 and (st.leg_index, st.leg_km) == before
    ev = vl.evaluate(g, st)
    assert ev["held"] and ev["affected"] and ev["delay_min"] > 600
    assert vl.status_of(st, ev) == vl.STATUS_HELD


def test_turn_back_reroute():
    g = demo_graph()
    st = _state(g, "GHY", "DMP")
    vl.place_at_km(g, st, 100)
    set_state(g, "GHY-DMP", 0.97, "blocked", 8.0)
    origin, turn_back = vl.reroute_origin_hub(g, st)
    assert turn_back and origin == g.by_code["GHY"].id
    plan = plan_route(g, origin, g.by_code["DMP"].id, "normal")
    assert plan["reachable"]
    steps = shortest(g, origin, g.by_code["DMP"].id, lambda e: None if e.blocked else e.eta_min)
    vl.apply_new_route(g, st, steps, turn_back)
    assert st.legs[0]["reverse"] is True and abs(st.leg_km - 280.0) < 1e-6
    lng, lat, _ = vl.position(g, st)
    assert 91.7 < lng < 93.8
    vl.advance(g, st, 5000)
    assert st.leg_index == len(st.legs)


def test_gps_snap_updates_progress():
    g = demo_graph()
    st = _state(g, "GHY", "DMP")
    vl.place_at_km(g, st, 190)
    lng, lat, _ = vl.position(g, st)
    st2 = _state(g, "GHY", "DMP")
    off = vl.snap_gps(g, st2, lng, lat)
    assert off < 0.5 and abs(st2.leg_km - 190) < 3
    off2 = vl.snap_gps(g, st2, lng + 0.5, lat + 0.5)
    assert off2 > 30
