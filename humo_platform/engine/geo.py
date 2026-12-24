"""Exact geodesic calculations, dynamic local UTM/AEQD projection, and MultiPolygon thermal envelope geometry."""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Iterable

import numpy as np
import shapely
from pyproj import CRS, Transformer
from shapely import transform as shapely_transform
from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import unary_union

EARTH_RADIUS_KM = 6371.0

PATAGONIA_REFERENCE_LOCALITIES: dict[str, tuple[float, float]] = {
    "Villa La Angostura": (-40.762, -71.646),
    "Dina Huapi": (-41.070, -71.160),
    "Bariloche": (-41.133, -71.310),
    "El Bolsón": (-41.964, -71.534),
    "Lago Puelo": (-42.066, -71.600),
    "El Hoyo": (-42.067, -71.517),
    "Epuyén": (-42.231, -71.367),
    "Cholila": (-42.513, -71.447),
    "Villa Futalaufquen": (-42.895, -71.600),
    "Esquel": (-42.911, -71.319),
    "Trevelin": (-43.087, -71.464),
    "Corcovado": (-43.538, -71.465),
}


def circular_mean_lon(lons: Iterable[float]) -> float:
    """Compute circular mean longitude in [-180, 180], safe across the antimeridian."""
    arr = np.asarray(list(lons), dtype=float)
    if len(arr) == 0:
        return 0.0
    rad = np.radians(arr)
    mean_ang = math.atan2(float(np.mean(np.sin(rad))), float(np.mean(np.cos(rad))))
    deg = math.degrees(mean_ang)
    if deg > 180.0:
        deg -= 360.0
    elif deg <= -180.0:
        deg += 360.0
    return float(deg)


def choose_local_utm_epsg(lat: float, lon: float) -> int:
    """Select standard UTM EPSG code (326xx North, 327xx South) for any (lat, lon)."""
    zone = int(math.floor((lon + 180.0) / 6.0)) + 1
    zone = max(1, min(60, zone))
    return (32600 if lat >= 0.0 else 32700) + zone


@lru_cache(maxsize=64)
def _utm_transformers(epsg: int) -> tuple[Transformer, Transformer]:
    crs_str = f"EPSG:{epsg}"
    return (
        Transformer.from_crs("EPSG:4326", crs_str, always_xy=True),
        Transformer.from_crs(crs_str, "EPSG:4326", always_xy=True),
    )


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (lat1, lon1, lat2, lon2))
    a = math.sin((la2 - la1) / 2.0) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2.0) ** 2
    a = min(1.0, max(0.0, a))
    return 2.0 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def haversine_vec_km(lat: float, lon: float, lats: np.ndarray, lons: np.ndarray) -> np.ndarray:
    if len(lats) == 0:
        return np.empty(0, dtype=float)
    la1, lo1 = math.radians(lat), math.radians(lon)
    la2, lo2 = np.radians(lats), np.radians(lons)
    a = np.sin((la2 - la1) / 2.0) ** 2 + math.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2.0) ** 2
    a = np.clip(a, 0.0, 1.0)
    return 2.0 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def haversine_min_vec(lat: float, lon: float, lats: np.ndarray, lons: np.ndarray) -> float:
    if len(lats) == 0:
        return float("inf")
    return float(haversine_vec_km(lat, lon, lats, lons).min())


def nearest_reference_locality(lat: float, lon: float) -> tuple[str, float]:
    best_name = ""
    best_dist = float("inf")
    for name, (la, lo) in PATAGONIA_REFERENCE_LOCALITIES.items():
        d = haversine_km(lat, lon, la, lo)
        if d < best_dist:
            best_dist = d
            best_name = name
    return best_name, round(best_dist, 3)


def compute_thermal_envelope(points_with_radius: Iterable[tuple[float, float, float]]) -> tuple[str, float, int]:
    """
    Build a MultiPolygon WKT (EPSG:4326) representing the exact spatial union of sensor
    thermal footprints around active detections, projected in the local UTM zone (or
    local Azimuthal Equidistant across the antimeridian).

    - Preserves spatial discontinuities as MultiPolygon (NEVER inflates via ConvexHull).
    - Uses exact equal-area footprint radius without an artificial 0.375 km floor.
    - Returns (multipolygon_wkt, area_km2, projection_epsg).
    NOTE: This is a thermal detection envelope, NOT burned area.
    """
    pts = list(points_with_radius)
    if not pts:
        raise ValueError("Cannot compute thermal envelope for empty detection set.")

    lats = [p[0] for p in pts]
    lons = [p[1] for p in pts]
    c_lat = float(np.mean(lats))
    c_lon = circular_mean_lon(lons)

    crosses_antimeridian = (max(lons) - min(lons)) > 180.0
    if crosses_antimeridian:
        aeqd_crs = CRS.from_proj4(
            f"+proj=aeqd +lat_0={c_lat:.6f} +lon_0={c_lon:.6f} +datum=WGS84 +units=m +no_defs"
        )
        to_proj = Transformer.from_crs("EPSG:4326", aeqd_crs, always_xy=True)
        to_wgs = Transformer.from_crs(aeqd_crs, "EPSG:4326", always_xy=True)
        epsg_used = 0
    else:
        epsg_used = choose_local_utm_epsg(c_lat, c_lon)
        to_proj, to_wgs = _utm_transformers(epsg_used)

    xs, ys = to_proj.transform(np.asarray(lons, dtype=float), np.asarray(lats, dtype=float))
    radii_m = np.maximum(np.asarray([p[2] for p in pts], dtype=float), 0.05) * 1000.0
    pts_geom = shapely.points(xs, ys)
    proj_buffers = shapely.buffer(pts_geom, radii_m, quad_segs=16)

    def _unproj(coords: np.ndarray) -> np.ndarray:
        x, y = to_wgs.transform(coords[:, 0], coords[:, 1])
        return np.column_stack([x, y])

    merged_proj = unary_union(proj_buffers)
    area_km2 = merged_proj.area / 1_000_000.0
    geom_wgs84 = shapely_transform(merged_proj, _unproj)

    if isinstance(geom_wgs84, Polygon):
        mp_wgs84 = MultiPolygon([geom_wgs84])
    elif isinstance(geom_wgs84, MultiPolygon):
        mp_wgs84 = geom_wgs84
    else:
        polys = [g for g in getattr(geom_wgs84, "geoms", []) if isinstance(g, Polygon)]
        mp_wgs84 = MultiPolygon(polys) if polys else MultiPolygon([])

    return mp_wgs84.wkt, round(float(area_km2), 4), epsg_used
