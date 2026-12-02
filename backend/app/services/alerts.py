"""Alert rules (pure). Desired alerts are recomputed from live state each cycle and diffed
against the active alerts in the database, so alerts open and close automatically."""
from __future__ import annotations

from typing import Optional

AlertKey = tuple[str, int]  # (kind, corridor_id | vehicle_id)

CORRIDOR_KINDS = ("blocked", "high_risk")


def alert_key(kind: str, corridor_id: Optional[int], vehicle_id: Optional[int]) -> AlertKey:
    return (kind, (corridor_id if kind in CORRIDOR_KINDS else vehicle_id) or 0)


def desired_alerts(corridors: list[dict], vehicles: list[dict]) -> dict[AlertKey, dict]:
    """corridors: id,name,status,risk,cause   vehicles: id,plate,cargo_type,status,delay_min,anomaly"""
    out: dict[AlertKey, dict] = {}
    for c in corridors:
        if c["status"] == "blocked":
            out[("blocked", c["id"])] = {
                "kind": "blocked",
                "severity": "critical",
                "corridor_id": c["id"],
                "vehicle_id": None,
                "params": {"road": c["name"], "cause": c.get("cause")},
            }
        elif c["status"] == "high_risk":
            out[("high_risk", c["id"])] = {
                "kind": "high_risk",
                "severity": "warning",
                "corridor_id": c["id"],
                "vehicle_id": None,
                "params": {"road": c["name"], "risk": int(round(c["risk"] * 100)), "cause": c.get("cause")},
            }
    for v in vehicles:
        if v["status"] in ("delayed", "held"):
            out[("delay", v["id"])] = {
                "kind": "delay",
                "severity": "critical" if v["status"] == "held" else "warning",
                "corridor_id": None,
                "vehicle_id": v["id"],
                "params": {
                    "vehicle": v["plate"],
                    "cargo": v["cargo_type"],
                    "delay": round(min(v["delay_min"], 72 * 60.0) / 60.0, 1),
                },
            }
        if v.get("anomaly") and v["status"] != "delivered":
            out[("anomaly", v["id"])] = {
                "kind": "anomaly",
                "severity": "warning",
                "corridor_id": None,
                "vehicle_id": v["id"],
                "params": {"vehicle": v["plate"]},
            }
    return out


def diff_alerts(desired: dict[AlertKey, dict], active: dict[AlertKey, int]) -> tuple[list[dict], list[int]]:
    """Return (specs to create, ids of active alerts to close)."""
    to_create = [spec for key, spec in desired.items() if key not in active]
    to_close = [alert_id for key, alert_id in active.items() if key not in desired]
    return to_create, to_close
