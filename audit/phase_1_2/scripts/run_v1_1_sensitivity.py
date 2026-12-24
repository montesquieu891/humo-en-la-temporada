"""Phase 1.2 Independent Parameter Sensitivity Analysis on HUMO v1.1.0."""
from __future__ import annotations

import glob
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import pandas as pd

from humo_platform.engine.associator import associate_detections
from humo_platform.engine.geo import haversine_km
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.models.domain import DetectionRecord

OUT_DIR = Path("audit/phase_1_2/outputs")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def load_v11_records() -> tuple[gpd.GeoDataFrame, pd.DataFrame, list[DetectionRecord]]:
    ev = gpd.read_parquet("data/platform/derived/v1.1.0/fire_events.parquet")
    det = gpd.read_parquet("data/platform/derived/v1.1.0/detections.parquet")
    lnk = pd.read_parquet("data/platform/derived/v1.1.0/event_detection_links.parquet")
    records = []
    for row in det.drop(columns=["geometry"]).to_dict(orient="records"):
        records.append(DetectionRecord(
            detection_uid=row["detection_uid"],
            run_id=row["run_id"],
            source_product=row["source_product"],
            sensor_family=row["sensor_family"],
            satellite=row["satellite"],
            instrument=row["instrument"],
            processing_tier=row["processing_tier"],
            version=str(row["version"]),
            latitude=float(row["latitude"]),
            longitude=float(row["longitude"]),
            acq_date=str(row["acq_date"]),
            acq_time_hhmm=str(row["acq_time_hhmm"]),
            acq_datetime_utc=pd.Timestamp(row["acq_datetime_utc"]).to_pydatetime(),
            acq_datetime_local=str(row["acq_datetime_local"]),
            brightness_primary_k=None if pd.isna(row["brightness_primary_k"]) else float(row["brightness_primary_k"]),
            brightness_secondary_k=None if pd.isna(row["brightness_secondary_k"]) else float(row["brightness_secondary_k"]),
            frp_mw=float(row["frp_mw"]),
            scan_km=None if pd.isna(row["scan_km"]) else float(row["scan_km"]),
            track_km=None if pd.isna(row["track_km"]) else float(row["track_km"]),
            footprint_radius_km=float(row["footprint_radius_km"]),
            daynight=str(row["daynight"]),
            confidence_raw=str(row["confidence_raw"]),
            confidence_tier=row["confidence_tier"],
            firms_type=None if pd.isna(row["firms_type"]) else int(row["firms_type"]),
            source_class=row["source_class"],
            superseded_by=None if pd.isna(row["superseded_by"]) else str(row["superseded_by"]),
            raw_file_or_url=str(row["raw_file_or_url"]),
            raw_metadata_json=str(row["raw_metadata_json"]),
            ingested_at_utc=pd.Timestamp(row["ingested_at_utc"]).to_pydatetime(),
        ))
    return ev, lnk, records


def run_historical_sweep() -> list[dict]:
    base_ev, base_lnk, records = load_v11_records()
    base_canon_ids = set(base_ev[base_ev["lifecycle_status"] != "merged"]["event_id"])
    base_det_tier = base_lnk.merge(
        base_ev[["event_id", "evidence_tier"]], left_on="current_event_id", right_on="event_id", how="left"
    ).set_index("detection_uid")["evidence_tier"].to_dict()

    configs = [
        (2.0, 120.0, 30.0),
        (3.5, 120.0, 30.0),  # baseline v1.1.0
        (5.0, 120.0, 30.0),
        (3.5, 72.0, 30.0),
        (3.5, 120.0, 10.0),
    ]
    rows = []
    for rad, gap, op_gap in configs:
        t0 = time.time()
        res = associate_detections(records, base_assoc_km=rad, max_gap_hours=gap, overpass_gap_minutes=op_gap)
        elapsed = round(time.time() - t0, 2)
        canon = [e for e in res.events if e.lifecycle_status != "merged"]
        canon_ids = {e.event_id for e in canon}
        tiers = {}
        for e in canon:
            tiers[e.evidence_tier] = tiers.get(e.evidence_tier, 0) + 1
        vil_events = [
            e for e in canon
            if haversine_km(e.centroid_lat, e.centroid_lon, -39.420, -71.939) <= 10.0
        ]
        ev_tier_map = {e.event_id: e.evidence_tier for e in res.events}
        det_changed = sum(
            1 for l in res.links
            if ev_tier_map.get(l.current_event_id) != base_det_tier.get(l.detection_uid)
        )
        rows.append({
            "base_assoc_km": rad,
            "max_gap_hours": gap,
            "overpass_gap_minutes": op_gap,
            "elapsed_sec": elapsed,
            "events_total": len(res.events),
            "events_canonical": len(canon),
            "merges_total": len(res.merges),
            "tiers_canonical": tiers,
            "villarrica_events_within_10km": len(vil_events),
            "villarrica_non_volcanic_count": sum(1 for e in vil_events if e.evidence_tier != "volcanic_or_persistent_source"),
            "baseline_canon_id_retention_pct": round(len(base_canon_ids & canon_ids) / len(base_canon_ids) * 100.0, 2),
            "detections_changing_evidence_tier": det_changed,
        })
    return rows


def run_multisensor_overpass_sweep() -> list[dict]:
    recs = []
    for p in sorted(glob.glob("data/platform/raw/multisensor_pilot_2025/*.csv")):
        df = pd.read_csv(p)
        src = Path(p).name.split("_2025")[0]
        recs.extend(normalize_firms_dataframe(df, "p12", p, src))

    out = []
    for op_gap in [10.0, 30.0, 60.0]:
        res = associate_detections(recs, overpass_gap_minutes=op_gap)
        canon = [e for e in res.events if e.lifecycle_status != "merged"]
        out.append({
            "overpass_gap_minutes": op_gap,
            "events_canonical": len(canon),
            "overpass_counts": [e.overpass_count for e in canon],
            "tiers": [e.evidence_tier for e in canon],
        })
    return out


if __name__ == "__main__":
    result = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "historical_sweep": run_historical_sweep(),
        "multisensor_pilot_overpass_sweep": run_multisensor_overpass_sweep(),
    }
    (OUT_DIR / "sensitivity_v1_1.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("Saved sensitivity_v1_1.json")
