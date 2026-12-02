"""Helpers that turn coordinates into PostGIS geometry values."""
from typing import Sequence

from geoalchemy2.elements import WKTElement

SRID = 4326


def point(lng: float, lat: float) -> WKTElement:
    return WKTElement(f"POINT({lng:.6f} {lat:.6f})", srid=SRID)


def linestring(coords: Sequence[tuple[float, float]]) -> WKTElement:
    body = ", ".join(f"{x:.6f} {y:.6f}" for x, y in coords)
    return WKTElement(f"LINESTRING({body})", srid=SRID)
