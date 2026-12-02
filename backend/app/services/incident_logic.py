"""Pure helpers for field incident reports (no web / database imports)."""
from __future__ import annotations

from typing import Optional

from .geo import project_on_polyline
from .routing import Graph

INCIDENT_SNAP_KM = 20.0  # a report further than this from every corridor is left unlinked


def nearest_corridor(graph: Graph, lng: float, lat: float, limit_km: float = INCIDENT_SNAP_KM) -> tuple[Optional[int], float]:
    """Return (corridor_id or None, distance_km) of the corridor closest to the point."""
    best: Optional[tuple[int, float]] = None
    for edge in graph.edges.values():
        if len(edge.coords) < 2:
            continue
        _, off = project_on_polyline(edge.coords, (lng, lat))
        if best is None or off < best[1]:
            best = (edge.corridor_id, off)
    if best is None:
        return None, float("inf")
    return (best[0] if best[1] <= limit_km else None), best[1]


def sniff_image(data: bytes) -> Optional[str]:
    """Return a file extension for JPEG / PNG / WebP bytes, otherwise None."""
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None
