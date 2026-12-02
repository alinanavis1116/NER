"""OSRM client (OpenStreetMap routing engine).

When OSRM_URL is set, corridor geometry is refreshed from a self-hosted OSRM instance so
the map follows the real OpenStreetMap road instead of the synthetic curve. Only geometry is
replaced; corridor length / speed stay as recorded in the asset register.
"""
from __future__ import annotations

MAX_POINTS = 400


def decimate(coords: list[tuple[float, float]], max_points: int = MAX_POINTS) -> list[tuple[float, float]]:
    """Thin out a long polyline while keeping both end points."""
    if len(coords) <= max_points:
        return coords
    step = (len(coords) - 1) / (max_points - 1)
    picked = [coords[round(i * step)] for i in range(max_points - 1)]
    picked.append(coords[-1])
    return picked


def parse_route(data: dict) -> tuple[list[tuple[float, float]], float]:
    """(coordinates [(lng, lat)], distance_km) from an OSRM /route response."""
    if data.get("code") != "Ok" or not data.get("routes"):
        raise ValueError(f"OSRM returned no route: {data.get('code')}")
    route = data["routes"][0]
    coords = [(float(x), float(y)) for x, y in route["geometry"]["coordinates"]]
    if len(coords) < 2:
        raise ValueError("OSRM geometry too short")
    return decimate(coords), float(route["distance"]) / 1000.0


def route_geometry(base_url: str, a: tuple[float, float], b: tuple[float, float], timeout: float = 15.0):
    import httpx

    url = f"{base_url.rstrip('/')}/route/v1/driving/{a[0]:.6f},{a[1]:.6f};{b[0]:.6f},{b[1]:.6f}"
    resp = httpx.get(url, params={"overview": "full", "geometries": "geojson"}, timeout=timeout)
    resp.raise_for_status()
    return parse_route(resp.json())
