"""Geospatial Analytics: GeoJSON Polygon validation, geodesic area (ha), centroid, Haversine distance."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

from backend.app.core.exceptions import AgriCloudError

EARTH_RADIUS_M = 6378137.0


def validate_polygon_geojson(geojson: Dict[str, Any]) -> List[Tuple[float, float]]:
    """Validate GeoJSON Polygon or Feature(Polygon) and return outer ring [(lon, lat), ...]."""
    geom = geojson.get("geometry", geojson) if geojson.get("type") == "Feature" else geojson
    if geom.get("type") != "Polygon":
        raise AgriCloudError("boundary_geojson must be a GeoJSON Polygon", status_code=422, code="invalid_geojson")
    coords = geom.get("coordinates")
    if not isinstance(coords, list) or not coords or not isinstance(coords[0], list):
        raise AgriCloudError("GeoJSON Polygon missing outer coordinate ring", status_code=422, code="invalid_geojson")

    ring = coords[0]
    if len(ring) < 4:
        raise AgriCloudError("GeoJSON Polygon ring must have at least 4 coordinates", status_code=422, code="invalid_geojson")

    pts: List[Tuple[float, float]] = []
    for pt in ring:
        if not isinstance(pt, (list, tuple)) or len(pt) < 2:
            raise AgriCloudError("Invalid coordinate pair in Polygon", status_code=422, code="invalid_geojson")
        lon, lat = float(pt[0]), float(pt[1])
        if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
            raise AgriCloudError("Coordinates out of WGS84 bounds", status_code=422, code="invalid_geojson")
        pts.append((lon, lat))
    return pts


def compute_polygon_area_hectares(ring: List[Tuple[float, float]]) -> float:
    """Compute approximate geodesic polygon area in hectares using spherical excess formula."""
    if len(ring) < 3:
        return 0.0
    pts = ring if ring[0] == ring[-1] else ring + [ring[0]]
    total = 0.0
    for i in range(len(pts) - 1):
        lon1, lat1 = math.radians(pts[i][0]), math.radians(pts[i][1])
        lon2, lat2 = math.radians(pts[i + 1][0]), math.radians(pts[i + 1][1])
        total += (lon2 - lon1) * (2.0 + math.sin(lat1) + math.sin(lat2))
    area_m2 = abs(total * (EARTH_RADIUS_M ** 2) / 2.0)
    return round(max(0.01, area_m2 / 10000.0), 4)


def compute_centroid(ring: List[Tuple[float, float]]) -> Tuple[float, float]:
    """Return (centroid_lat, centroid_lon) of a polygon outer ring."""
    pts = ring[:-1] if len(ring) > 1 and ring[0] == ring[-1] else ring
    lon = sum(p[0] for p in pts) / len(pts)
    lat = sum(p[1] for p in pts) / len(pts)
    return round(lat, 6), round(lon, 6)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometers between two WGS84 points."""
    rlat1, rlon1, rlat2, rlon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlat = rlat2 - rlat1
    dlon = rlon2 - rlon1
    a = math.sin(dlat / 2) ** 2 + math.cos(rlat1) * math.cos(rlat2) * math.sin(dlon / 2) ** 2
    return round(2 * 6371.0 * math.asin(math.sqrt(a)), 3)
