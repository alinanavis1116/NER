"""End-to-end API smoke test (standard library only).

    python backend/scripts/smoke_test.py http://localhost:8000            # read-only checks
    python backend/scripts/smoke_test.py http://localhost:8080 --write    # also creates an incident + GPS ping

Set SMOKE_API_KEY if the server was started with GPS_API_KEY.
"""
import argparse
import json
import os
import sys
import uuid
import urllib.error
import urllib.request

failures = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global failures
    print(f"{'PASS' if ok else 'FAIL'} {name}{'' if ok else ' - ' + detail}")
    if not ok:
        failures += 1


def call(base: str, method: str, path: str, body=None, headers=None, raw: bytes | None = None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    hdrs = dict(headers or {})
    if body is not None and raw is None:
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(base + path, data=data, method=method, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read() or b"null")
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read() or b"null")
        except Exception:
            return exc.code, None


def multipart(fields: dict) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts = []
    for key, value in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n')
    parts.append(f"--{boundary}--\r\n")
    return "".join(parts).encode(), f"multipart/form-data; boundary={boundary}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://localhost:8000")
    ap.add_argument("--write", action="store_true", help="also create an incident and send a GPS ping")
    args = ap.parse_args()
    base = args.base.rstrip("/")

    status, health = call(base, "GET", "/api/health")
    check("health is ok", status == 200 and health and health.get("status") == "ok", str(health))

    status, net = call(base, "GET", "/api/network")
    check("network has hubs and corridors", status == 200 and len(net["hubs"]) >= 10 and len(net["corridors"]) >= 10)
    check("corridors carry map geometry", all(len(c["geometry"]) >= 2 for c in net["corridors"]))
    check("corridors have live risk state", all(c["status"] in ("open", "at_risk", "high_risk", "blocked") for c in net["corridors"]))

    status, vehicles = call(base, "GET", "/api/vehicles")
    check("vehicles are tracked", status == 200 and len(vehicles) >= 1)

    status, alerts = call(base, "GET", "/api/alerts")
    check("alerts endpoint returns a list", status == 200 and isinstance(alerts, list))
    check("alerts carry four languages", all({"en", "hi", "as", "bn"} <= set(a["translations"]) for a in alerts))

    status, dash = call(base, "GET", "/api/dashboard")
    check("dashboard has analytics sections", status == 200 and all(k in dash for k in ("summary", "connectivity", "bottlenecks", "supply_gaps", "emergency")))

    status, plan = call(base, "POST", "/api/routes/plan", {"origin": "GHY", "destination": "IMF", "priority": "critical"})
    check("route plan is reachable with geometry", status == 200 and plan["reachable"] and len(plan["routes"][0]["geometry"]) >= 2, str(plan)[:200])

    status, _ = call(base, "POST", "/api/routes/plan", {"origin": "XXX", "destination": "IMF"})
    check("unknown location returns 404", status == 404)
    status, _ = call(base, "POST", "/api/routes/plan", {"origin": "GHY", "destination": "GHY"})
    check("same origin and destination returns 400", status == 400)

    status, cls = call(base, "POST", "/api/nlp/classify", {"text": "heavy landslide has blocked the road"})
    check("NLP classifier answers", status == 200 and cls["type"] == "landslide", str(cls))

    if args.write:
        hub = net["hubs"][0]
        cid = f"smoke-{uuid.uuid4().hex[:12]}"
        body, ctype = multipart({"lat": hub["lat"], "lng": hub["lng"], "type": "flood", "severity": 2,
                                 "description": "smoke test report", "reporter": "smoke", "client_id": cid})
        status, inc = call(base, "POST", "/api/incidents", raw=body, headers={"Content-Type": ctype})
        check("field incident accepted", status == 200 and inc.get("duplicate") is False, str(inc)[:200])
        status, again = call(base, "POST", "/api/incidents", raw=body, headers={"Content-Type": ctype})
        check("re-sent incident is deduplicated by client_id", status == 200 and again.get("duplicate") is True and again["id"] == inc["id"])
        if status == 200 and inc.get("id"):
            call(base, "POST", f"/api/incidents/{inc['id']}/resolve")

        key = os.environ.get("SMOKE_API_KEY")
        headers = {"X-API-Key": key} if key else {}
        v = vehicles[0]
        status, ping = call(base, "POST", "/api/gps", {"plate": v["plate"], "lng": v["lng"], "lat": v["lat"], "speed_kmph": 30}, headers=headers)
        check("GPS ping accepted", status == 200 and "off_route_km" in ping, f"{status} {ping}")

    try:
        from websockets.sync.client import connect  # ships with uvicorn[standard]

        ws_url = base.replace("http", "ws", 1) + "/ws"
        with connect(ws_url, open_timeout=10) as ws:
            first = json.loads(ws.recv(timeout=10))
        check("websocket greets clients", first.get("type") == "hello", str(first))
    except ImportError:
        print("SKIP websocket check (websockets package not installed)")
    except Exception as exc:  # noqa: BLE001
        check("websocket greets clients", False, repr(exc))

    print("\nSMOKE TEST PASSED" if failures == 0 else f"\n{failures} SMOKE CHECK(S) FAILED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
