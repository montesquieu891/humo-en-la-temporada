"""Audit Script 4: Geospatial Audit (CRS, UTM Zones, Convex Hull Discrepancy, Buffer Floor, PostGIS Parity)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from pyproj import Geod, Transformer
from shapely import transform as shapely_transform
from shapely.geometry import Point
from shapely.ops import unary_union
from sqlalchemy import create_engine, text

from humo_platform.engine.geo import compute_thermal_envelope, haversine_km

OUT_DIR = Path("audit/phase_1/outputs")
OUT_DIR.mkdir(parents=True, exist_ok=True)

GEOD = Geod(ellps="WGS84")
TO_UTM19S = Transformer.from_crs("EPSG:4326", "EPSG:32719", always_xy=True)
TO_UTM18S = Transformer.from_crs("EPSG:4326", "EPSG:32718", always_xy=True)


def _proj19(c: np.ndarray) -> np.ndarray:
    x, y = TO_UTM19S.transform(c[:, 0], c[:, 1])
    return np.column_stack([x, y])


def _proj18(c: np.ndarray) -> np.ndarray:
    x, y = TO_UTM18S.transform(c[:, 0], c[:, 1])
    return np.column_stack([x, y])


def audit_envelope_discrepancies() -> dict:
    ev = gpd.read_parquet("data/platform/derived/v1.0.0/fire_events.parquet")
    det = gpd.read_parquet("data/platform/derived/v1.0.0/detections.parquet")
    lnk = pd.read_parquet("data/platform/derived/v1.0.0/event_detection_links.parquet")
    det_lnk = det.merge(lnk[["detection_uid", "current_event_id"]], on="detection_uid", how="left")

    rows = []
    for _, r in ev.iterrows():
        eid = r["event_id"]
        geom = r.geometry
        reported_km2 = float(r["thermal_envelope_km2"])
        stored_utm19s_km2 = shapely_transform(geom, _proj19).area / 1_000_000.0
        geod_area_m2, _ = GEOD.geometry_area_perimeter(geom)
        stored_geod_km2 = abs(geod_area_m2) / 1_000_000.0

        # Check if unary_union of active detections is MultiPolygon
        grp = det_lnk[det_lnk["current_event_id"] == eid]
        is_multipoly = False
        if not grp.empty:
            bufs = [
                shapely_transform(Point(float(d["longitude"]), float(d["latitude"])), _proj19).buffer(
                    max(float(d["footprint_radius_km"]), 0.375) * 1000.0, quad_segs=8
                )
                for _, d in grp.iterrows()
            ]
            is_multipoly = unary_union(bufs).geom_type == "MultiPolygon"

        ratio = stored_utm19s_km2 / reported_km2 if reported_km2 > 0 else 1.0
        rows.append({
            "event_id": eid,
            "lifecycle_status": r["lifecycle_status"],
            "evidence_tier": r["evidence_tier"],
            "active_detection_count": int(r["active_detection_count"]),
            "reported_km2": round(reported_km2, 4),
            "stored_geom_utm19s_km2": round(stored_utm19s_km2, 4),
            "stored_geom_geod_km2": round(stored_geod_km2, 4),
            "is_multipolygon_convex_hull_fallback": is_multipoly,
            "inflation_ratio": round(ratio, 3),
            "is_valid": bool(geom.is_valid),
            "is_empty": bool(geom.is_empty),
            "geom_type": str(geom.geom_type),
        })

    df = pd.DataFrame(rows).sort_values("inflation_ratio", ascending=False)
    df.to_csv(OUT_DIR / "geospatial_envelope_discrepancies.csv", index=False)

    mp_rows = df[df["is_multipolygon_convex_hull_fallback"]]
    return {
        "total_events_checked": int(len(df)),
        "all_valid": bool(df["is_valid"].all()),
        "any_empty": bool(df["is_empty"].any()),
        "multipolygon_fallback_count": int(len(mp_rows)),
        "multipolygon_fallback_pct": round(len(mp_rows) / len(df) * 100.0, 2),
        "inflation_ratio_gt_1_05_count": int((df["inflation_ratio"] > 1.05).sum()),
        "inflation_ratio_median_among_fallbacks": round(float(mp_rows["inflation_ratio"].median()), 3) if len(mp_rows) else None,
        "inflation_ratio_max": round(float(df["inflation_ratio"].max()), 3),
        "top_10_worst_discrepancies": df.head(10).to_dict(orient="records"),
    }


def audit_buffer_floor_and_crs() -> dict:
    det = gpd.read_parquet("data/platform/derived/v1.0.0/detections.parquet")
    below_floor = int((det["footprint_radius_km"] < 0.375).sum())

    # VIIRS nadir pixel: scan=0.375, track=0.375 -> radius = 0.1875 km
    true_pixel_area_km2 = 0.375 * 0.375
    unfloored_circle_km2 = np.pi * (0.1875 ** 2)
    _, floored_km2 = compute_thermal_envelope([(-42.5, -71.5, 0.1875)])

    # Haversine vs WGS84 Geod
    pairs = [
        ("0.5km_NS", -42.5, -71.5, -42.5 + 0.5 / 111.195, -71.5),
        ("3.5km_NS", -42.5, -71.5, -42.5 + 3.5 / 111.195, -71.5),
        ("3.5km_EW", -42.5, -71.5, -42.5, -71.5 + 3.5 / (111.195 * np.cos(np.radians(-42.5)))),
        ("100km_NS", -42.0, -71.5, -42.9, -71.5),
    ]
    dist_cmp = []
    for label, la1, lo1, la2, lo2 in pairs:
        hav = haversine_km(la1, lo1, la2, lo2)
        _, _, geod_m = GEOD.inv(lo1, la1, lo2, la2)
        geod_km = geod_m / 1000.0
        dist_cmp.append({
            "pair": label,
            "haversine_km": round(hav, 5),
            "wgs84_geod_km": round(geod_km, 5),
            "rel_diff_pct": round((hav - geod_km) / geod_km * 100.0, 4),
        })

    # UTM 18S vs 19S for detections west of -72.0
    ev = gpd.read_parquet("data/platform/derived/v1.0.0/fire_events.parquet")
    west_ev = ev[ev["centroid_lon"] < -72.0]
    utm_zone_diffs = []
    for _, r in west_ev.iterrows():
        a19 = shapely_transform(r.geometry, _proj19).area / 1e6
        a18 = shapely_transform(r.geometry, _proj18).area / 1e6
        utm_zone_diffs.append({
            "event_id": r["event_id"],
            "centroid_lon": float(r["centroid_lon"]),
            "utm19s_km2": round(a19, 4),
            "utm18s_km2": round(a18, 4),
            "rel_diff_pct": round((a19 - a18) / a18 * 100.0, 4),
        })

    # Global portability check (Northern Hemisphere / Eastern Hemisphere)
    _, cali_km2 = compute_thermal_envelope([(40.0, -120.0, 0.5)])
    _, aus_km2 = compute_thermal_envelope([(-35.0, 148.0, 0.5)])

    return {
        "detections_with_footprint_radius_lt_0375": below_floor,
        "detections_total": int(len(det)),
        "pct_affected_by_radius_floor": round(below_floor / len(det) * 100.0, 2),
        "viirs_nadir_true_pixel_km2": round(true_pixel_area_km2, 4),
        "viirs_nadir_unfloored_circle_km2": round(unfloored_circle_km2, 4),
        "viirs_nadir_floored_envelope_km2": floored_km2,
        "floor_inflation_vs_true_pixel": round(floored_km2 / true_pixel_area_km2, 2),
        "floor_inflation_vs_unfloored_circle": round(floored_km2 / unfloored_circle_km2, 2),
        "haversine_vs_wgs84": dist_cmp,
        "west_of_72W_events_count": int(len(west_ev)),
        "west_of_72W_utm19_vs_utm18": utm_zone_diffs,
        "global_portability_utm19s_california_km2_expected_0_7854": cali_km2,
        "global_portability_utm19s_australia_km2_expected_0_7854": aus_km2,
    }


def audit_geoparquet_and_postgis_parity() -> dict:
    meta_info = {}
    for fname in ["detections.parquet", "fire_events.parquet"]:
        pf = pq.read_metadata(f"data/platform/derived/v1.0.0/{fname}")
        geo = json.loads(pf.metadata[b"geo"].decode()) if b"geo" in pf.metadata else {}
        meta_info[fname] = {
            "geoparquet_version": geo.get("version"),
            "primary_column": geo.get("primary_column"),
            "has_covering_bbox": bool(geo.get("columns", {}).get("geometry", {}).get("covering")),
        }

    ev = gpd.read_parquet("data/platform/derived/v1.0.0/fire_events.parquet")
    parity = {"reachable": False}
    try:
        eng = create_engine("postgresql+psycopg://humo:humo_dev_password@localhost:5433/humo", future=True)
        with eng.connect() as conn:
            pg_df = pd.read_sql(
                text("SELECT event_id, thermal_envelope_km2, ST_IsValid(thermal_envelope_geom) AS valid, ST_Area(thermal_envelope_geom::geography)/1e6 AS geog_km2 FROM fire_events ORDER BY first_seen_utc, event_id"),
                conn,
            )
            merged = ev[["event_id", "thermal_envelope_km2"]].merge(pg_df, on="event_id", suffixes=("_pq", "_pg"))
            parity = {
                "reachable": True,
                "matched_events": int(len(merged)),
                "max_km2_diff_pq_vs_pg": float((merged["thermal_envelope_km2_pq"] - merged["thermal_envelope_km2_pg"]).abs().max()),
                "pg_all_valid": bool(merged["valid"].all()),
            }
    except Exception as exc:
        parity = {"reachable": False, "error": str(exc)}

    return {"geoparquet_metadata": meta_info, "postgis_parity": parity}


if __name__ == "__main__":
    res = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "envelope_discrepancies": audit_envelope_discrepancies(),
        "buffer_floor_and_crs": audit_buffer_floor_and_crs(),
        "geoparquet_and_postgis": audit_geoparquet_and_postgis_parity(),
    }
    (OUT_DIR / "geospatial_audit.json").write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    print("Saved geospatial_audit.json and geospatial_envelope_discrepancies.csv")
