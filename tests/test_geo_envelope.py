"""Geometry of the thermal envelope: areas against the geodesic area, dateline, poles, invalid input, footprint model."""
from __future__ import annotations

import math

import numpy as np
import pytest
import shapely
from hypothesis import given, settings
from hypothesis import strategies as st
from pyproj import Geod
from shapely import wkt

from humo_platform.engine.geo import (
    PATAGONIA_REFERENCE_LOCALITIES,
    REFERENCE_LOCALITIES_VERSION,
    Footprint,
    compute_footprint_envelope,
    compute_thermal_envelope,
    haversine_km,
    scan_azimuth_deg,
)

GEOD = Geod(ellps="WGS84")


def geodesic_km2(g):
    return abs(GEOD.geometry_area_perimeter(shapely.geometry.polygon.orient(g) if g.geom_type == "Polygon" else
               shapely.MultiPolygon([shapely.geometry.polygon.orient(p) for p in g.geoms]))[0]) / 1e6


km = st.floats(-12, 12)
radius = st.floats(0.18, 1.8)
clusters = st.lists(st.tuples(km, km, radius), min_size=1, max_size=12)
lat0 = st.floats(-60, 60)
lon0 = st.floats(-180, 180)


def _points(la, lo, cluster):
    out = []
    for dx, dy, r in cluster:
        lon = lo + dx / (111.32 * math.cos(math.radians(la)))
        out.append((la + dy / 111.2, (lon + 180) % 360 - 180, r))
    return out


@settings(max_examples=150, deadline=None)
@given(lat0, lon0, clusters)
def test_reported_area_is_the_geodesic_area_of_the_stored_geometry(la, lo, cluster):
    """Anywhere on Earth, dateline included: the stored WKT is valid and measures what the area field says."""
    pts = _points(la, lo, cluster)
    w, area, _ = compute_thermal_envelope(pts)
    g = wkt.loads(w)
    assert g.is_valid and g.geom_type == "MultiPolygon"
    assert geodesic_km2(g) == pytest.approx(area, rel=2.5e-3)
    assert max(math.pi * r * r for *_, r in pts) * 0.997 <= area <= sum(math.pi * r * r for *_, r in pts) * 1.0001


@settings(max_examples=100, deadline=None)
@given(lat0, lon0, clusters)
def test_envelope_contains_every_detection_and_grows_with_more(la, lo, cluster):
    pts = _points(la, lo, cluster)
    w, area, _ = compute_thermal_envelope(pts)
    g = wkt.loads(w)
    # Side of a 64-gon and dateline cut: a detection centre may sit exactly on the cut line.
    assert all(g.distance(shapely.Point(p[1], p[0])) < 1e-9 for p in pts)
    if len(pts) > 1:
        assert compute_thermal_envelope(pts[:-1])[1] <= area * 1.002
    assert compute_thermal_envelope(pts[::-1])[1] == pytest.approx(area, rel=1e-3)


def test_utm_zone_boundary_jump_is_below_a_tenth_of_a_percent():
    c = [(0.4 * i, 0.3 * i, 0.21) for i in range(8)]
    east, west = (compute_thermal_envelope(_points(-42.5, lon, c)) for lon in (-71.98, -72.02))
    assert (east[2], west[2]) == (32719, 32718)
    a, b = (geodesic_km2(wkt.loads(x[0])) for x in (east, west))
    assert abs(a / b - 1) < 1e-3


@pytest.mark.parametrize("lons", [[179.999], [-179.9999], [179.99, -179.99]])
def test_dateline_geometry_is_split_not_wrapped_around_the_world(lons):
    w, area, _ = compute_thermal_envelope([(10.0, lo, 0.5) for lo in lons])
    g = wkt.loads(w)
    assert g.is_valid and geodesic_km2(g) == pytest.approx(area, rel=2.5e-3)
    assert min(abs(x) for x in shapely.get_coordinates(g)[:, 0]) > 179.9


@pytest.mark.parametrize("bad", [(95, 10, .5), (float("nan"), 10, .5), (-42, 200, .5), (-42, -71, float("nan")),
                                 (-42, -71, 0.0), (-42, -71, -1.0), (-42, float("inf"), .5), (-89.999, 10, .5)])
def test_unusable_input_raises_instead_of_returning_an_empty_envelope(bad):
    with pytest.raises(ValueError):
        compute_thermal_envelope([(-42.0, -71.5, 0.3), bad])


def test_scan_direction_follows_the_orbit():
    """Seen from Patagonia the scan line points a bit north of east by day (ascending) and south of east by night."""
    up, down = scan_azimuth_deg(-42, True), scan_azimuth_deg(-42, False)
    assert 73 < up < 80 and 100 < down < 107 and up + down == pytest.approx(180)
    assert scan_azimuth_deg(0, True) == pytest.approx(180 - scan_azimuth_deg(0, False))
    with pytest.raises(ValueError):
        scan_azimuth_deg(85, True)


@settings(max_examples=100, deadline=None)
@given(lat0, lon0, st.floats(0.32, 4.8), st.floats(0.36, 2.0), st.booleans())
def test_one_footprint_measures_scan_by_track_and_points_along_the_scan(la, lo, scan, track, up):
    az = scan_azimuth_deg(la, up)
    r = compute_footprint_envelope([Footprint(la, lo, scan, track, az)])
    g = wkt.loads(r.wkt)
    assert g.is_valid and r.area_km2 == pytest.approx(scan * track, rel=1e-3)
    assert geodesic_km2(g) == pytest.approx(scan * track, rel=1e-3)
    for d, inside in ((0.49, True), (0.51, False)):
        x, y, _ = GEOD.fwd(lo, la, az, d * scan * 1000)
        assert (g.distance(shapely.Point(x, y)) < 1e-9) is inside


def test_adjacent_footprints_tile_where_circles_leave_holes_and_bulge():
    az = 90.0
    cells = [(i, j) for i in range(6) for j in range(6)]
    pts = []
    for i, j in cells:
        x, y, _ = GEOD.fwd(-71.5, -42.0, 90, i * 375)
        x, y, _ = GEOD.fwd(x, y, 0, j * 375)
        pts.append((y, x))
    r = compute_footprint_envelope([Footprint(y, x, 0.3752, 0.3752, az) for y, x in pts])
    assert r.area_km2 == pytest.approx((6 * 0.375) ** 2, rel=2e-3) and r.parts == 1
    assert not any(p.interiors for p in wkt.loads(r.wkt).geoms)
    circles, area, _ = compute_thermal_envelope([(y, x, 0.375 / math.sqrt(math.pi)) for y, x in pts])
    assert sum(len(p.interiors) for p in wkt.loads(circles).geoms) == 25


def test_representative_point_is_inside_even_when_the_mean_is_not():
    ring = [Footprint(-42 + 0.05 * math.cos(a), -71.5 + 0.067 * math.sin(a), 0.4, 0.4, 76.0)
            for a in np.linspace(0, 2 * math.pi, 60, endpoint=False)]
    r = compute_footprint_envelope(ring)
    g = wkt.loads(r.wkt)
    assert g.contains(shapely.Point(r.representative_lon, r.representative_lat))
    assert not g.contains(shapely.Point(-71.5, -42.0))


def test_footprint_envelope_rejects_bad_dimensions():
    with pytest.raises(ValueError):
        compute_footprint_envelope([Footprint(-42, -71.5, 0.0, 0.4, 76.0)])
    with pytest.raises(ValueError):
        compute_footprint_envelope([])


@settings(max_examples=200, deadline=None)
@given(lat0, lon0, st.floats(0, 360), st.floats(0.01, 50))
def test_haversine_error_against_the_ellipsoid_is_bounded(la, lo, az, d):
    """Spherical distance: up to 0.6 % off the WGS84 geodesic, about 20 m at the association radius."""
    x, y, _ = GEOD.fwd(lo, la, az, d * 1000)
    assert haversine_km(la, lo, y, x) == pytest.approx(d, rel=6e-3)


def test_locality_list_is_versioned():
    """Changing the list changes nearest_locality_* in every record: it must come with a new version."""
    import hashlib
    import json
    digest = hashlib.sha256(json.dumps(sorted(PATAGONIA_REFERENCE_LOCALITIES.items())).encode()).hexdigest()[:8]
    assert REFERENCE_LOCALITIES_VERSION == f"patagonia-manual-12@{digest}"
