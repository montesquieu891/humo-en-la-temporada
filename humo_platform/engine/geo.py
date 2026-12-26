"""Spherical distances, local projections and MultiPolygon thermal envelopes.

Distances are haversine on a 6371 km sphere: up to 0.6 % off the WGS84 geodesic. Measured errors of the envelope are in
research/swarm/geo/ENVELOPE_ERROR.md.
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Iterable, NamedTuple

import numpy as np
import shapely
from pyproj import CRS, Transformer
from shapely import transform as shapely_transform
from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import unary_union

EARTH_RADIUS_KM = 6371.0
MIN_RADIUS_KM = 0.05  # floor of the circular model; no sensor in use has a footprint this small

# Hand-made list: 12 places between 40.7 and 43.6 S, one point each. It covers neither the north of the AOI (San Martín
# de los Andes, Junín) nor Chile, so "nearest" means nearest of these 12. A change here needs a new version.
REFERENCE_LOCALITIES_VERSION = "patagonia-manual-12@3181b83f"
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


def _check(lats: np.ndarray, lons: np.ndarray, sizes_km: np.ndarray) -> None:
    """Reject what would otherwise come out as an empty or wrapped geometry with a plausible look."""
    if not (np.isfinite(lats).all() and np.isfinite(lons).all() and np.isfinite(sizes_km).all()):
        raise ValueError("Non-finite coordinate or footprint size.")
    if (np.abs(lats) > 90).any() or (np.abs(lons) > 180).any():
        raise ValueError("Coordinates out of range: expected latitude in [-90, 90] and longitude in [-180, 180].")
    if (sizes_km <= 0).any():
        raise ValueError("Footprint sizes must be positive.")
    if (np.abs(lats) + sizes_km.max() / 111.0 >= 90).any():
        raise ValueError("A footprint around a pole has no polygon in longitude/latitude.")


def _to_wgs84(geom, to_wgs: Transformer, center_lon: float) -> MultiPolygon:
    """Unproject to EPSG:4326. A geometry over the 180 degree meridian is cut there, as GeoJSON and PostGIS expect."""
    def unproject(coords: np.ndarray) -> np.ndarray:
        return np.column_stack(to_wgs.transform(coords[:, 0], coords[:, 1]))

    out = shapely_transform(geom, unproject)
    if out.bounds[2] - out.bounds[0] > 180.0:
        def unwrap(coords: np.ndarray) -> np.ndarray:
            lon = coords[:, 0] - 360.0 * np.round((coords[:, 0] - center_lon) / 360.0)
            return np.column_stack([lon, coords[:, 1]])

        whole = shapely_transform(geom, lambda c: unwrap(unproject(c)))
        parts = []
        for shift in (-360.0, 0.0, 360.0):
            cut = shapely.intersection(whole, shapely.box(shift - 180.0, -90.0, shift + 180.0, 90.0))
            parts += [shapely_transform(p, lambda c, s=shift: np.clip(c - [s, 0.0], [-180.0, -90.0], [180.0, 90.0]))
                      for p in shapely.get_parts(cut) if isinstance(p, Polygon) and not p.is_empty]
        return MultiPolygon(parts)
    return out if isinstance(out, MultiPolygon) else MultiPolygon([out])


def compute_thermal_envelope(points_with_radius: Iterable[tuple[float, float, float]]) -> tuple[str, float, int]:
    """
    Build a MultiPolygon WKT (EPSG:4326) representing the exact spatial union of sensor
    thermal footprints around active detections, projected in the local UTM zone (or
    local Azimuthal Equidistant across the antimeridian).

    - Preserves spatial discontinuities as MultiPolygon (NEVER inflates via ConvexHull).
    - Each pixel is a circle with the area of its footprint (scan x track), whatever its real shape and orientation.
      The union is therefore not a tiling: see compute_footprint_envelope for the alternative.
    - Returns (multipolygon_wkt, area_km2, projection_epsg).
    NOTE: This is a thermal detection envelope, NOT burned area.
    """
    pts = list(points_with_radius)
    if not pts:
        raise ValueError("Cannot compute thermal envelope for empty detection set.")

    _check(*(np.asarray([p[k] for p in pts], dtype=float) for k in range(3)))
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
    radii_m = np.maximum(np.asarray([p[2] for p in pts], dtype=float), MIN_RADIUS_KM) * 1000.0
    pts_geom = shapely.points(xs, ys)
    proj_buffers = shapely.buffer(pts_geom, radii_m, quad_segs=16)

    merged_proj = unary_union(proj_buffers)
    area_km2 = merged_proj.area / 1_000_000.0
    return _to_wgs84(merged_proj, to_wgs, c_lon).wkt, round(float(area_km2), 4), epsg_used


FOOTPRINT_MODEL = "scan_track_rectangle_v1"


class Footprint(NamedTuple):
    """One detection: centre, ground size of the pixel and azimuth of the scan line."""

    lat: float
    lon: float
    scan_km: float
    track_km: float
    scan_azimuth_deg: float


class FootprintEnvelope(NamedTuple):
    wkt: str
    area_km2: float  # equal-area projection, so it is the geodesic area of the geometry
    parts: int
    representative_lat: float  # always inside the envelope; the mean of the detections may not be
    representative_lon: float
    model: str


def scan_azimuth_deg(lat: float, ascending: bool, inclination_deg: float = 98.7, period_min: float = 101.4) -> float:
    """Azimuth (0-180) of the cross-track direction for a sun-synchronous orbit. Defaults: S-NPP and NOAA-20/21.

    By day S-NPP, NOAA-20/21 and Aqua ascend and Terra descends; by night, the opposite. The heading is relative to the
    rotating ground. It ignores the along-swath variation, which is a few degrees outside the polar regions.
    """
    s = math.cos(math.radians(inclination_deg)) / math.cos(math.radians(lat))
    if abs(s) >= 1.0:
        raise ValueError("The satellite never flies over that latitude.")
    speed = 2 * math.pi / (period_min * 60)
    east = speed * s - 2 * math.pi / 86164.0 * math.cos(math.radians(lat))
    heading = math.degrees(math.atan2(east, speed * math.sqrt(1 - s * s)))
    return 90.0 + heading if ascending else 90.0 - heading


@lru_cache(maxsize=256)
def _laea_transformers(lat: float, lon: float) -> tuple[Transformer, Transformer]:
    crs = CRS.from_proj4(f"+proj=laea +lat_0={lat} +lon_0={lon} +datum=WGS84 +units=m +no_defs")
    return Transformer.from_crs("EPSG:4326", crs, always_xy=True), Transformer.from_crs(crs, "EPSG:4326", always_xy=True)


def compute_footprint_envelope(footprints: Iterable[Footprint]) -> FootprintEnvelope:
    """
    Opt-in alternative to compute_thermal_envelope: union of scan x track rectangles aligned with the scan line.

    Neighbouring pixels tile instead of overlapping and leaving holes, and a pixel off nadir is long where it is long.
    Not used by the engine: it changes thermal_envelope_km2. Still a detection extent, NOT burned area.
    """
    f = np.asarray([tuple(p) for p in footprints], dtype=float).reshape(-1, 5)
    if not len(f):
        raise ValueError("Cannot compute thermal envelope for empty detection set.")
    lats, lons, scan, track, az = f.T
    _check(lats, lons, np.concatenate([scan, track]))
    if not np.isfinite(az).all():
        raise ValueError("Non-finite scan azimuth.")
    c_lon = circular_mean_lon(lons)
    # LAEA keeps areas exact wherever it is centred: a half-degree grid of centres only serves the cache.
    to_proj, to_wgs = _laea_transformers(round(float(lats.mean()) * 2) / 2, round(c_lon * 2) / 2)
    x, y = to_proj.transform(lons, lats)
    # Grid north departs from true north away from the centre (up to 0.25 degrees of longitude times sin(lat)).
    nx, ny = to_proj.transform(lons, lats + np.where(lats < 0, 1e-4, -1e-4))
    north = np.where((lats < 0)[:, None], 1.0, -1.0) * np.column_stack([nx - x, ny - y])
    north /= np.linalg.norm(north, axis=1, keepdims=True)
    east = np.column_stack([north[:, 1], -north[:, 0]])
    a = np.radians(az)[:, None]
    along = (np.sin(a) * east + np.cos(a) * north) * scan[:, None] * 500.0
    across = (np.cos(a) * east - np.sin(a) * north) * track[:, None] * 500.0
    c = np.column_stack([x, y])
    ring = np.stack([c - along - across, c + along - across, c + along + across, c - along + across], axis=1)
    merged = shapely.union_all(shapely.polygons(ring))
    inner = merged.representative_point()
    r_lon, r_lat = to_wgs.transform(inner.x, inner.y)
    geom = _to_wgs84(merged, to_wgs, c_lon)
    return FootprintEnvelope(geom.wkt, round(merged.area / 1e6, 4), len(shapely.get_parts(merged)), r_lat, r_lon,
                             FOOTPRINT_MODEL)
