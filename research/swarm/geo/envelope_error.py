"""How wrong is the thermal envelope? Error budget on S-NPP detections of 2012-2022 (lab data) and on synthetic pixels.

Hypothesis: the circular footprint, not the projection, dominates the area error. No parameter is fitted.
Run: HUMO_LAB_DATA=... HUMO_TERRITORY_DATA=... PYTHONPATH=. python research/swarm/geo/envelope_error.py
"""
import json
import math
import os
import sys
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "autonomous_engine_recovery"))
from lab.data import AOI, DATA, firms
from pyproj import Geod
from scipy.spatial import cKDTree

from humo_platform.engine.geo import (PATAGONIA_REFERENCE_LOCALITIES as LOC, Footprint, compute_footprint_envelope,
                                      compute_thermal_envelope, haversine_km, scan_azimuth_deg)

HERE, GEOD = Path(__file__).parent, Geod(ellps="WGS84")
rng = np.random.default_rng(20261225)


def geodesic_km2(g):
    return sum(abs(GEOD.geometry_area_perimeter(shapely.geometry.polygon.orient(p))[0]) for p in shapely.get_parts(g)) / 1e6


def ci(values, site, stat=np.median, n=1000):
    """Percentile interval resampling sites (0.05 degree cells), not events."""
    groups = [g.to_numpy() for _, g in pd.Series(np.asarray(values)).groupby(np.asarray(site))]
    b = [stat(np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])) for _ in range(n)]
    return [round(float(stat(np.asarray(values))), 4), *np.round(np.percentile(b, [2.5, 97.5]), 4).tolist()]


def projection_budget():
    """One 0.44 km circle at the longitudes and latitudes of the AOI: published area and WKT against pi r^2."""
    r, rows = 0.25, []
    for la in (-43.4, -41.0, -39.4):
        for lo in np.linspace(-72.3, -70.5, 10):
            w, a, _ = compute_thermal_envelope([(la, lo, r)])
            rows.append((a / (math.pi * r * r) - 1, geodesic_km2(shapely.from_wkt(w)) / (math.pi * r * r) - 1))
    a = 100 * np.array(rows)
    return {"published_vs_circle_pct": np.round([a[:, 0].min(), a[:, 0].max()], 3).tolist(),
            "stored_wkt_geodesic_vs_circle_pct": np.round([a[:, 1].min(), a[:, 1].max()], 3).tolist(),
            "polygon_of_64_sides_pct": round(100 * (64 / (2 * math.pi) * math.sin(2 * math.pi / 64) - 1), 3)}


def scan_direction(d):
    """Direction between neighbouring pixels of the same overpass: does it peak at the computed scan azimuth?"""
    out = {}
    for dn, asc in (("D", True), ("N", False)):
        a = []
        for _, g in d[d.daynight == dn].groupby("t"):
            if len(g) > 2:
                xy, la, lo, s = (g[c].to_numpy() for c in (["x", "y"], "latitude", "longitude", "scan"))
                for i, j in cKDTree(xy).query_pairs(1100):
                    az, _, dist = GEOD.inv(lo[i], la[i], lo[j], la[j])
                    if dist < 1350 * s[i]:
                        a.append(az % 180)
        a, want = np.array(a), scan_azimuth_deg(-41.7, asc)
        near = a[np.abs(a - want) < 20]
        h = np.histogram(a, np.arange(0, 181, 5))[0]
        out[dn] = {"pairs": len(a), "computed_deg": round(want, 1), "median_within_20_deg": round(float(np.median(near)), 1),
                   "share_within_10_deg": round(float((np.abs(a - want) < 10).mean()), 3), "uniform_would_be": round(20 / 180, 3),
                   "histogram_5_deg": h.tolist()}
    return out


def events(d):
    ev = pd.read_parquet(DATA / "cache" / "a0_links.parquet").event_id.to_numpy()
    a0 = pd.read_parquet(DATA / "cache" / "a0_events.parquet").set_index("event_id")
    rows, t_circle, t_rect = [], 0.0, 0.0
    for eid, g in d.groupby(ev):
        r = np.sqrt(g.scan * g.track / math.pi)
        t0 = time.perf_counter()
        w, area, _ = compute_thermal_envelope(list(zip(g.latitude, g.longitude, r)))
        t1 = time.perf_counter()
        az = [scan_azimuth_deg(la, dn == "D") for la, dn in zip(g.latitude, g.daynight)]
        rect = compute_footprint_envelope([Footprint(*x) for x in zip(g.latitude, g.longitude, g.scan, g.track, az)])
        t_circle, t_rect = t_circle + t1 - t0, t_rect + time.perf_counter() - t1
        c, q = shapely.from_wkt(w), shapely.from_wkt(rect.wkt)
        mean = shapely.Point(g.longitude.mean(), g.latitude.mean())
        near = min(haversine_km(mean.y, mean.x, la, lo) for la, lo in zip(g.latitude, g.longitude))
        rows.append((eid, len(g), g.t.iloc[0], f"{g.latitude.mean():.1f}_{g.longitude.mean():.1f}", area, geodesic_km2(c), rect.area_km2,
                     sum(len(p.interiors) for p in c.geoms), sum(len(p.interiors) for p in q.geoms), len(c.geoms), rect.parts,
                     c.symmetric_difference(q).area / c.union(q).area, c.contains(mean), near,
                     w == a0.thermal_envelope_wkt.get(eid)))
    e = pd.DataFrame(rows, columns="id n t0 site circle geodesic rect holes_c holes_r parts_c parts_r symdiff mean_inside near_km same".split())
    e["split"] = np.where(e.t0 < "2016-07-01", "DEV", "TEST_already_inspected")
    out = {"identical_wkt_to_v1_3_x_cache": [int(e.same.sum()), len(e)],
           "ms_per_event": {"circle": round(1000 * t_circle / len(e), 2), "rectangle": round(1000 * t_rect / len(e), 2)}}
    for s, x in e.groupby("split"):
        o = out[s] = {"events": len(x), "geodesic_vs_published_pct": np.round(100 * (x.geodesic / x.circle - 1).quantile([0, .5, 1]), 3).tolist()}
        for name, lo, hi in (("1", 1, 1), ("2-9", 2, 9), ("10-99", 10, 99), ("100+", 100, 10**9)):
            y = x[x.n.between(lo, hi)]
            o[f"detections_{name}"] = {
                "events": len(y), "circle_over_rectangle_median_ci": ci(y.circle / y.rect, y.site),
                "p5_p95": np.round((y.circle / y.rect).quantile([.05, .95]), 3).tolist(),
                "shape_disagreement_median": round(float(y.symdiff.median()), 3),
                "holes_per_event_circle_rect": [round(float(y.holes_c.mean()), 2), round(float(y.holes_r.mean()), 2)],
                "parts_per_event_circle_rect": [round(float(y.parts_c.mean()), 2), round(float(y.parts_r.mean()), 2)],
                "mean_centroid_outside_envelope": ci(~y.mean_inside, y.site, np.mean),
                "centroid_to_nearest_detection_km_p95_max": np.round([y.near_km.quantile(.95), y.near_km.max()], 2).tolist()}
        o["total_area_km2_circle_rect"] = np.round([x.circle.sum(), x.rect.sum()], 1).tolist()
    return out, e


def association_radius(d):
    """Pairs whose side of the 3.5 km + footprint radius changes when the sphere is replaced by the ellipsoid."""
    r = 3.71
    pairs = cKDTree(d[["x", "y"]].to_numpy()).query_pairs((r + 0.05) * 1000, output_type="ndarray")
    pairs = pairs[np.abs(np.subtract(*d.day.to_numpy()[pairs].T)) <= 5]
    la, lo = d.latitude.to_numpy(), d.longitude.to_numpy()
    i, j = pairs.T
    geo = GEOD.inv(lo[i], la[i], lo[j], la[j])[2] / 1000
    p1, p2 = np.radians(la[i]), np.radians(la[j])
    h = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lo[j] - lo[i]) / 2) ** 2
    hav = 2 * 6371 * np.arcsin(np.sqrt(h))
    return {"pairs": len(pairs), "error_pct_min_max": np.round(100 * np.percentile((hav / geo - 1)[geo > 0.1], [0, 100]), 3).tolist(),
            "pairs_that_flip": int(((hav <= r) != (geo <= r)).sum())}


def localities(e, d):
    """The 12 hand-made points against INDEC census localities and BAHRA points."""
    from humo_platform.territory.normalize import latest_version
    root = Path(os.environ["HUMO_TERRITORY_DATA"])
    ind = gpd.read_parquet(latest_version("indec_localidades", root) / "layer.parquet").to_crs(32719)
    out = {}
    for n, (la, lo) in LOC.items():
        p = gpd.GeoSeries.from_xy([lo], [la], crs=4326).to_crs(32719).iloc[0]
        dist = ind.distance(p)
        out[n] = [ind.name[dist.idxmin()], round(float(dist.min()) / 1000, 2)]
    ev = pd.read_parquet(DATA / "cache" / "a0_events.parquet")
    ev = ev[ev.centroid_lat.between(-43.4, -39.4) & ev.centroid_lon.between(-72.3, -70.5)]
    p = gpd.GeoSeries.from_xy(ev.centroid_lon, ev.centroid_lat, crs=4326).to_crs(32719)
    (_, k), dist = ind.sindex.nearest(p.values, return_distance=True, return_all=False)
    gap = ev.nearest_locality_km.to_numpy() - dist / 1000
    return {"hand_point_to_nearest_indec_polygon": out, "lab_events_in_aoi": len(ev),
            "published_distance_minus_indec_km_p50_p95_max": np.round(np.percentile(gap, [50, 95, 100]), 1).tolist(),
            "share_overstated_by_more_than_10_km": round(float((gap > 10).mean()), 3)}


if __name__ == "__main__":
    d = firms("viirs-snpp", AOI)
    ev, table = events(d)
    out = {"projection_and_polygon": projection_budget(), "scan_direction_DEV": scan_direction(d[d.t < "2016-07-01"]), "events": ev,
           "association_radius": association_radius(d), "localities": localities(table, d)}
    (HERE / "envelope_error.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))
