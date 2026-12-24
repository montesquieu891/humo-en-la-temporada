"""Characterize VER-006 spatial chains (>= 8 km) and ambiguous periurban events in historical data without arbitrary tuning."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import pandas as pd

from humo_platform.engine.geo import haversine_km

OUT_PATH = Path("audit/phase_1_1_1/outputs/ver006_spatial_analysis.json")
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)


def analyze() -> dict:
    ev = gpd.read_parquet("data/platform/derived/v1.1.0/fire_events.parquet")
    lnk = pd.read_parquet("data/platform/derived/v1.1.0/event_detection_links.parquet")
    det = gpd.read_parquet("data/platform/derived/v1.1.0/detections.parquet")

    canon = ev[ev["lifecycle_status"] != "merged"].copy()
    det_m = lnk.merge(det[["detection_uid", "latitude", "longitude", "frp_mw", "acq_datetime_utc"]], on="detection_uid")

    large_extent = []
    for eid, g in det_m.groupby("current_event_id"):
        lats = g["latitude"].to_numpy()
        lons = g["longitude"].to_numpy()
        if len(lats) < 2:
            continue
        diag_km = haversine_km(float(lats.min()), float(lons.min()), float(lats.max()), float(lons.max()))
        if diag_km >= 8.0:
            er = canon[canon["event_id"] == eid].iloc[0]
            # Heuristic audit classification into the 5 requested categories
            if diag_km >= 24.0 and int(er["detection_count"]) >= 500:
                audit_category = "extensive_multi_week_wildfire_requires_s2_perimeter_check"
            elif diag_km >= 10.0:
                audit_category = "dubious_single_linkage_chain_requires_territorial_and_s2_check"
            else:
                audit_category = "moderate_spread_requires_s2_perimeter_check"

            large_extent.append(
                {
                    "event_id": eid,
                    "detection_count": int(len(g)),
                    "bbox_diag_km": round(diag_km, 2),
                    "duration_hours": round(float(er["duration_hours"]), 1),
                    "thermal_envelope_km2": round(float(er["thermal_envelope_km2"]), 2),
                    "evidence_tier": str(er["evidence_tier"]),
                    "nearest_locality_name": str(er["nearest_locality_name"]),
                    "nearest_locality_km": round(float(er["nearest_locality_km"]), 2),
                    "audit_category": audit_category,
                }
            )
    large_extent.sort(key=lambda x: -x["bbox_diag_km"])

    periurban = canon[canon["nearest_locality_km"] <= 6.0].copy()
    peri_summary = []
    for _, row in periurban.iterrows():
        frp_max = float(row["frp_max_mw"])
        n_det = int(row["detection_count"])
        loc = str(row["nearest_locality_name"])
        if loc == "Bariloche" and abs(float(row["centroid_lat"]) - (-41.172)) <= 0.015 and abs(float(row["centroid_lon"]) - (-71.353)) <= 0.015:
            audit_cat = "potential_persistent_periurban_source_requires_territorial_layer"
        elif frp_max < 2.0 and n_det <= 2:
            audit_cat = "potential_false_positive_or_small_anthropogenic_burn"
        else:
            audit_cat = "requires_territorial_and_land_cover_information"

        peri_summary.append(
            {
                "event_id": str(row["event_id"]),
                "nearest_locality_name": loc,
                "nearest_locality_km": round(float(row["nearest_locality_km"]), 2),
                "centroid_lat": round(float(row["centroid_lat"]), 5),
                "centroid_lon": round(float(row["centroid_lon"]), 5),
                "detection_count": n_det,
                "frp_max_mw": round(frp_max, 2),
                "evidence_tier": str(row["evidence_tier"]),
                "audit_category": audit_cat,
            }
        )

    bariloche_cluster = [p for p in peri_summary if p["audit_category"] == "potential_persistent_periurban_source_requires_territorial_layer"]

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "large_extent_events_count": len(large_extent),
        "large_extent_events": large_extent,
        "periurban_within_6km_count": len(peri_summary),
        "bariloche_south_cluster_count": len(bariloche_cluster),
        "periurban_events_sample": peri_summary[:25],
        "policy_decision": "Preserve base_assoc_km=3.5 without improvised geographic rules; defer periurban/landfill/land-cover disambiguation to Phase 1.3 (SNMF/S2) and Phase 4 (Territorial Intelligence).",
    }
    OUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {OUT_PATH}: large={len(large_extent)}, periurban={len(peri_summary)}, bariloche_cluster={len(bariloche_cluster)}")
    return payload


if __name__ == "__main__":
    analyze()
