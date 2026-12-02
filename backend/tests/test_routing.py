from app.services import routing
from app.services.routing import plan_route, district_connectivity, bottlenecks, supply_gaps
from tests.helpers import demo_graph, set_state


def hid(g, code):
    return g.by_code[code].id


def test_graph_is_connected():
    g = demo_graph()
    rows = district_connectivity(g)
    assert all(r["status"] != "inaccessible" for r in rows)
    assert len(rows) == 18


def test_plan_prefers_open_route_and_avoids_blocked():
    g = demo_graph()
    plan = plan_route(g, hid(g, "GHY"), hid(g, "IMF"), "critical")
    assert plan["reachable"]
    best = plan["routes"][0]
    assert [h["code"] for h in best["hubs"]] == ["GHY", "DMP", "KOH", "IMF"]

    set_state(g, "KOH-IMF", 0.97, "blocked", 8.0)
    plan = plan_route(g, hid(g, "GHY"), hid(g, "IMF"), "critical")
    assert plan["reachable"]
    codes = [h["code"] for h in plan["routes"][0]["hubs"]]
    assert codes == ["GHY", "SHL", "SLC", "IMF"]  # must now arrive via Silchar
    assert not plan["routes"][0]["has_blocked"]
    # the conventional shortest route still goes through the blocked road
    assert plan["baseline"]["has_blocked"]


def test_predicted_risk_changes_recommendation():
    g = demo_graph()
    shortest = plan_route(g, hid(g, "GHY"), hid(g, "SLC"), "normal")["routes"][0]
    assert [h["code"] for h in shortest["hubs"]] == ["GHY", "SHL", "SLC"]
    set_state(g, "SHL-SLC", 0.85, "high_risk", 2.9)
    critical = plan_route(g, hid(g, "GHY"), hid(g, "SLC"), "critical")["routes"][0]
    assert [h["code"] for h in critical["hubs"]] != ["GHY", "SHL", "SLC"]


def test_unreachable_when_all_access_blocked():
    g = demo_graph()
    set_state(g, "SLG-GTK", 0.99, "blocked", 8.0)
    plan = plan_route(g, hid(g, "GHY"), hid(g, "GTK"), "normal")
    assert not plan["reachable"] and plan["routes"] == []
    rows = {r["code"]: r for r in district_connectivity(g)}
    assert rows["GTK"]["status"] == "inaccessible"
    gaps = supply_gaps(g, district_connectivity(g))
    assert any(x["code"] == "GTK" and x["reason"] == "inaccessible" for x in gaps)


def test_emergency_mode_degrades_gracefully():
    g = demo_graph()
    for code in ("SLG-GTK",):
        set_state(g, code, 0.9, "high_risk", 4.0)
    plan = plan_route(g, hid(g, "SLG"), hid(g, "GTK"), "critical", emergency=True)
    assert plan["reachable"] and plan["degraded"]


def test_alternatives_are_distinct_and_valid():
    g = demo_graph()
    plan = plan_route(g, hid(g, "GHY"), hid(g, "AZL"), "high")
    ids = [tuple(c["id"] for c in r["corridors"]) for r in plan["routes"]]
    assert len(ids) == len(set(ids))
    for r in plan["routes"]:
        assert r["hubs"][0]["code"] == "GHY" and r["hubs"][-1]["code"] == "AZL"
        assert len(r["geometry"]) > 2


def test_bottlenecks_report_dependent_districts():
    g = demo_graph()
    set_state(g, "SLG-GTK", 0.8, "high_risk", 3.0)
    top = bottlenecks(g, {})
    assert top[0]["code"] == "SLG-GTK"
    assert top[0]["dependent_districts"] == ["Gangtok"]
