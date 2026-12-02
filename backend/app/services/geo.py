"""Small geodesy helpers (pure Python, no external dependencies)."""
from __future__ import annotations

import math
from typing import Sequence

Coord = tuple[float, float]  # (lng, lat)
EARTH_RADIUS_KM = 6371.0088


def haversine_km(a: Coord, b: Coord) -> float:
    lng1, lat1 = a
    lng2, lat2 = b
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dlmb = math.radians(lng2 - lng1)
    h = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(h)))


def bearing_deg(a: Coord, b: Coord) -> float:
    lng1, lat1 = math.radians(a[0]), math.radians(a[1])
    lng2, lat2 = math.radians(b[0]), math.radians(b[1])
    y = math.sin(lng2 - lng1) * math.cos(lat2)
    x = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(lng2 - lng1)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def _segment_lengths(coords: Sequence[Coord]) -> list[float]:
    return [haversine_km(coords[i], coords[i + 1]) for i in range(len(coords) - 1)]


def polyline_length_km(coords: Sequence[Coord]) -> float:
    return sum(_segment_lengths(coords))


def point_at_fraction(coords: Sequence[Coord], fraction: float) -> tuple[float, float, float]:
    """Return (lng, lat, bearing) located at `fraction` (0..1) of the polyline's length."""
    if len(coords) == 1:
        return coords[0][0], coords[0][1], 0.0
    seg = _segment_lengths(coords)
    total = sum(seg)
    if total <= 0:
        return coords[0][0], coords[0][1], 0.0
    target = min(1.0, max(0.0, fraction)) * total
    acc = 0.0
    for i, length in enumerate(seg):
        if acc + length >= target or i == len(seg) - 1:
            t = 0.0 if length == 0 else min(1.0, max(0.0, (target - acc) / length))
            a, b = coords[i], coords[i + 1]
            return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, bearing_deg(a, b)
        acc += length
    last = coords[-1]
    return last[0], last[1], 0.0


def project_on_polyline(coords: Sequence[Coord], point: Coord) -> tuple[float, float]:
    """Snap `point` to the polyline. Returns (fraction_along 0..1, off_route_km)."""
    if len(coords) < 2:
        return 0.0, haversine_km(coords[0], point)
    seg = _segment_lengths(coords)
    total = sum(seg) or 1.0
    lat0 = math.radians(point[1])
    kx = 111.320 * math.cos(lat0)
    ky = 110.574

    best_off = math.inf
    best_frac = 0.0
    acc = 0.0
    for i, length in enumerate(seg):
        ax, ay = (coords[i][0] - point[0]) * kx, (coords[i][1] - point[1]) * ky
        bx, by = (coords[i + 1][0] - point[0]) * kx, (coords[i + 1][1] - point[1]) * ky
        dx, dy = bx - ax, by - ay
        denom = dx * dx + dy * dy
        t = 0.0 if denom == 0 else min(1.0, max(0.0, -(ax * dx + ay * dy) / denom))
        px, py = ax + t * dx, ay + t * dy
        off = math.hypot(px, py)
        if off < best_off:
            best_off = off
            best_frac = (acc + t * length) / total
        acc += length
    return best_frac, best_off


def make_curve(a: Coord, b: Coord, seed: int, points: int = 14, amplitude: float = 0.06) -> list[Coord]:
    """A gently winding polyline between two hubs (used until real road geometry is loaded)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy) or 1e-9
    px, py = -dy / length, dx / length  # unit perpendicular in degree space
    s1 = 1.0 if seed % 2 == 0 else -1.0
    s2 = 1.0 if (seed // 2) % 2 == 0 else -1.0
    out: list[Coord] = []
    for i in range(points + 1):
        t = i / points
        off = amplitude * length * (s1 * math.sin(math.pi * t) + 0.35 * s2 * math.sin(3 * math.pi * t))
        out.append((a[0] + dx * t + px * off, a[1] + dy * t + py * off))
    out[0], out[-1] = a, b
    return out


def to_wkt_linestring(coords: Sequence[Coord]) -> str:
    return "SRID=4326;LINESTRING(" + ", ".join(f"{x:.6f} {y:.6f}" for x, y in coords) + ")"


def to_wkt_point(lng: float, lat: float) -> str:
    return f"SRID=4326;POINT({lng:.6f} {lat:.6f})"
