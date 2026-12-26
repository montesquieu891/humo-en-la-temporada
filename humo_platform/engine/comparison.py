"""Comparison of the hardened Fire Detection Engine (v1.1.0) vs legacy DBSCAN clustering."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def compare_with_legacy(
    new_events: list[object],
    legacy_events_csv: Path = Path("data/processed/firms_eventos.csv"),
    legacy_alerces_csv: Path = Path("data/processed/firms_alerces/eventos50.csv"),
    out_json: Path | None = None,
) -> dict:
    """Compare persisted engine events (ORM or domain) against legacy DBSCAN outputs (read-only)."""
    non_merged = [e for e in new_events if e.lifecycle_status != "merged"]
    merged_count = sum(1 for e in new_events if e.lifecycle_status == "merged")

    tier_counts: dict[str, int] = {}
    for e in non_merged:
        tier_counts[e.evidence_tier] = tier_counts.get(e.evidence_tier, 0) + 1

    # Small/medium thermal clusters (<50 detections) preserved by eliminating arbitrary >=50 threshold
    # Note: In v1.1.0 these are classified as probable_wildfire / suspected_wildfire (unverified externally)
    recovered_wildfires_lt50 = [
        {
            "event_id": e.event_id,
            "first_seen": e.first_seen_utc.strftime("%Y-%m-%d"),
            "last_seen": e.last_seen_utc.strftime("%Y-%m-%d"),
            "detections": e.active_detection_count,
            "frp_total_mw": e.frp_total_mw,
            "frp_max_mw": e.frp_max_mw,
            "evidence_tier": e.evidence_tier,
            "external_confirmation_status": getattr(e, "external_confirmation_status", "unverified"),
            "nearest_locality": e.nearest_locality_name,
            "nearest_locality_km": e.nearest_locality_km,
        }
        for e in non_merged
        if e.evidence_tier in {"externally_confirmed_wildfire", "probable_wildfire", "suspected_wildfire"}
        and e.active_detection_count < 50
    ]
    recovered_wildfires_lt50.sort(key=lambda x: x["frp_total_mw"], reverse=True)

    static_isolated = [
        {
            "event_id": e.event_id,
            "detections": e.active_detection_count,
            "centroid_lat": e.centroid_lat,
            "centroid_lon": e.centroid_lon,
            "frp_total_mw": e.frp_total_mw,
        }
        for e in non_merged
        if e.evidence_tier == "volcanic_or_persistent_source"
    ]

    legacy_f1 = pd.read_csv(legacy_events_csv) if legacy_events_csv.exists() else pd.DataFrame()
    legacy_al = pd.read_csv(legacy_alerces_csv) if legacy_alerces_csv.exists() else pd.DataFrame()

    report = {
        "new_engine_summary": {
            "total_event_records": len(new_events),
            "canonical_non_merged_events": len(non_merged),
            "merged_child_events_preserved_in_lineage": merged_count,
            "reading_note": "probable/suspected are thermal codes, not fires found: see humo_platform/engine/product_text.py",
            "events_by_evidence_tier": tier_counts,
            "recovered_probable_or_suspected_wildfires_lt50_detections": len(recovered_wildfires_lt50),
            "volcanic_or_persistent_source_events": len(static_isolated),
            "top_10_recovered_lt50_clusters": recovered_wildfires_lt50[:10],
            "volcanic_or_persistent_source_events_list": static_isolated,
        },
        "legacy_firms_eventos_csv": {
            "exists": not legacy_f1.empty,
            "total_clusters": int(len(legacy_f1)) if not legacy_f1.empty else 0,
            "clusters_ge_50": int((legacy_f1["detecciones"] >= 50).sum()) if not legacy_f1.empty else 0,
            "clusters_lt_50_dropped_by_rule": int((legacy_f1["detecciones"] < 50).sum()) if not legacy_f1.empty else 0,
        },
        "legacy_alerces_eventos50_csv": {
            "exists": not legacy_al.empty,
            "events_ge_50": int(len(legacy_al)) if not legacy_al.empty else 0,
        },
    }
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report
