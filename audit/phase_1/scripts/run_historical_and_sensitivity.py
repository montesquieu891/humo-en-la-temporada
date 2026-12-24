"""Audit Script 3: Historical Quantitative Distributions, 54 Recovered Events, Villarrica, Esquel, and Sensitivity Analysis."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from humo_platform.engine.associator import associate_detections
from humo_platform.engine.geo import haversine_km
from humo_platform.pipeline import _orm_to_domain_detection
from humo_platform.models.domain import DetectionRecord

OUT_DIR = Path("audit/phase_1/outputs")
OUT_DIR.mkdir(parents=True, exist_ok=True)

VILLARRICA_LAT, VILLARRICA_LON = -39.420, -71.939


def load_v1_detections_as_records() -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame, pd.DataFrame, pd.DataFrame, list[DetectionRecord]]:
    ev = gpd.read_parquet("data/platform/derived/v1.0.0/fire_events.parquet")
    det = gpd.read_parquet("data/platform/derived/v1.0.0/detections.parquet")
    lnk = pd.read_parquet("data/platform/derived/v1.0.0/event_detection_links.parquet")
    mrg = pd.read_parquet("data/platform/derived/v1.0.0/event_merges.parquet")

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
    return ev, det, lnk, mrg, records


def count_true_overpasses_30min(times: list[pd.Timestamp]) -> int:
    if not times:
        return 0
    s = sorted(times)
    cnt = 1
    last = s[0]
    for t in s[1:]:
        if (t - last).total_seconds() > 1800.0:
            cnt += 1
        last = t
    return cnt


def analyze_quantitative(ev: gpd.GeoDataFrame, det: gpd.GeoDataFrame, lnk: pd.DataFrame) -> dict:
    canon = ev[ev["lifecycle_status"] != "merged"].copy()

    # Check 10-min bucket split artifacts across canonical events
    det_lnk = det.merge(lnk[["detection_uid", "current_event_id"]], on="detection_uid", how="left")
    bucket_split_events = []
    for eid, grp in det_lnk.groupby("current_event_id"):
        ev_row = canon[canon["event_id"] == eid]
        if ev_row.empty:
            continue
        reported_op = int(ev_row.iloc[0]["overpass_count"])
        true_op = count_true_overpasses_30min(pd.to_datetime(grp["acq_datetime_utc"]).tolist())
        if reported_op > true_op:
            bucket_split_events.append({
                "event_id": eid,
                "reported_overpass_count": reported_op,
                "true_overpass_count_30min": true_op,
                "active_detection_count": int(ev_row.iloc[0]["active_detection_count"]),
                "evidence_tier": str(ev_row.iloc[0]["evidence_tier"]),
            })

    # Pilot stats
    pev = gpd.read_parquet("data/platform/derived/v1.0.0-multisensor-pilot/fire_events.parquet")
    pdet = gpd.read_parquet("data/platform/derived/v1.0.0-multisensor-pilot/detections.parquet")

    ym = pd.to_datetime(det["acq_datetime_utc"]).dt.strftime("%Y-%m").value_counts().sort_index().to_dict()

    return {
        "v1_0_0": {
            "detections_total": int(len(det)),
            "events_total": int(len(ev)),
            "events_canonical": int(len(canon)),
            "events_merged": int((ev["lifecycle_status"] == "merged").sum()),
            "events_by_tier_canonical": canon["evidence_tier"].value_counts().to_dict(),
            "events_by_status_all": ev["lifecycle_status"].value_counts().to_dict(),
            "detections_per_canonical_event_quantiles": {
                q: float(canon["active_detection_count"].quantile(p))
                for q, p in [("min", 0.0), ("p10", 0.1), ("p25", 0.25), ("p50", 0.5), ("p75", 0.75), ("p90", 0.9), ("p95", 0.95), ("max", 1.0)]
            },
            "frp_detection_mw_quantiles": {
                q: round(float(det["frp_mw"].quantile(p)), 3)
                for q, p in [("min", 0.0), ("p25", 0.25), ("p50", 0.5), ("p75", 0.75), ("p90", 0.9), ("p99", 0.99), ("max", 1.0)]
            },
            "frp_event_total_mw_quantiles": {
                q: round(float(canon["frp_total_mw"].quantile(p)), 3)
                for q, p in [("min", 0.0), ("p25", 0.25), ("p50", 0.5), ("p75", 0.75), ("p90", 0.9), ("max", 1.0)]
            },
            "detections_by_year_month": {str(k): int(v) for k, v in ym.items()},
            "detections_by_daynight": det["daynight"].value_counts().to_dict(),
            "detections_by_confidence_tier": det["confidence_tier"].value_counts().to_dict(),
            "detections_by_source_class": det["source_class"].value_counts().to_dict(),
            "ten_min_bucket_split_events_count": len(bucket_split_events),
            "ten_min_bucket_split_events_upgraded_to_confirmed_from_1_true_pass": [
                e for e in bucket_split_events if e["true_overpass_count_30min"] == 1 and e["evidence_tier"] == "confirmed_wildfire"
            ],
        },
        "v1_0_0_multisensor_pilot": {
            "detections_total": int(len(pdet)),
            "detections_by_source": pdet["source_product"].value_counts().to_dict(),
            "detections_by_satellite": pdet["satellite"].value_counts().to_dict(),
            "events_total": int(len(pev)),
            "events_canonical": int((pev["lifecycle_status"] != "merged").sum()),
            "events_by_tier_canonical": pev[pev["lifecycle_status"] != "merged"]["evidence_tier"].value_counts().to_dict(),
        },
    }


def analyze_54_recovered(ev: gpd.GeoDataFrame, det: gpd.GeoDataFrame, lnk: pd.DataFrame) -> dict:
    canon = ev[ev["lifecycle_status"] != "merged"].copy()
    rec54 = canon[
        canon["evidence_tier"].isin(["confirmed_wildfire", "probable_wildfire"])
        & (canon["active_detection_count"] < 50)
    ].copy()
    ge50 = canon[canon["active_detection_count"] >= 50].copy()
    det_lnk = det.merge(lnk[["detection_uid", "current_event_id"]], on="detection_uid", how="left")

    rows = []
    for _, r in rec54.iterrows():
        eid = r["event_id"]
        grp = det_lnk[det_lnk["current_event_id"] == eid]
        true_op = count_true_overpasses_30min(pd.to_datetime(grp["acq_datetime_utc"]).tolist())
        dist_vil = haversine_km(float(r["centroid_lat"]), float(r["centroid_lon"]), VILLARRICA_LAT, VILLARRICA_LON)

        # Nearest ge50 event in space and time
        min_d50 = float("inf")
        min_t50_days = float("inf")
        for _, g in ge50.iterrows():
            d = haversine_km(float(r["centroid_lat"]), float(r["centroid_lon"]), float(g["centroid_lat"]), float(g["centroid_lon"]))
            if d < min_d50:
                min_d50 = d
            # time gap between intervals
            t1_a, t1_b = pd.Timestamp(r["first_seen_utc"]), pd.Timestamp(r["last_seen_utc"])
            t2_a, t2_b = pd.Timestamp(g["first_seen_utc"]), pd.Timestamp(g["last_seen_utc"])
            if t1_b < t2_a:
                gap_d = (t2_a - t1_b).total_seconds() / 86400.0
            elif t2_b < t1_a:
                gap_d = (t1_a - t2_b).total_seconds() / 86400.0
            else:
                gap_d = 0.0
            if d < 15.0 and gap_d < min_t50_days:
                min_t50_days = gap_d

        night_share = float((grp["daynight"] == "N").mean()) if len(grp) else 0.0
        vil_leak = dist_vil <= 10.0
        possible_split = min_d50 <= 12.0 and min_t50_days <= 30.0
        bucket_art = int(r["overpass_count"]) > true_op and true_op == 1
        peri_urban = (r["nearest_locality_km"] is not None and float(r["nearest_locality_km"]) <= 5.0 and float(r["frp_max_mw"]) < 25.0)
        low_obs = int(r["active_detection_count"]) <= 5
        high_frp = float(r["frp_max_mw"]) >= 50.0

        rows.append({
            "event_id": eid,
            "first_seen_utc": str(r["first_seen_utc"]),
            "last_seen_utc": str(r["last_seen_utc"]),
            "duration_hours": float(r["duration_hours"]),
            "active_detection_count": int(r["active_detection_count"]),
            "overpass_count": int(r["overpass_count"]),
            "true_overpass_count_30min": true_op,
            "nominal_high_count": int(r["nominal_high_count"]),
            "low_conf_count": int(r["low_conf_count"]),
            "frp_total_mw": float(r["frp_total_mw"]),
            "frp_max_mw": float(r["frp_max_mw"]),
            "frp_mean_mw": float(r["frp_mean_mw"]),
            "thermal_envelope_km2": float(r["thermal_envelope_km2"]),
            "evidence_tier": str(r["evidence_tier"]),
            "centroid_lat": float(r["centroid_lat"]),
            "centroid_lon": float(r["centroid_lon"]),
            "nearest_locality_name": str(r["nearest_locality_name"]),
            "nearest_locality_km": float(r["nearest_locality_km"]),
            "dist_villarrica_km": round(dist_vil, 2),
            "min_dist_ge50_km": round(min_d50, 2),
            "min_gap_nearby_ge50_days": round(min_t50_days, 2) if min_t50_days < 9999 else None,
            "night_share": round(night_share, 2),
            "flag_villarrica_leakage": vil_leak,
            "flag_possible_reignition_or_split": possible_split,
            "flag_overpass_10min_bucket_artifact": bucket_art,
            "flag_peri_urban_low_frp": peri_urban,
            "flag_low_obs_le5": low_obs,
            "flag_high_frp_ge50mw": high_frp,
        })

    df54 = pd.DataFrame(rows).sort_values("frp_total_mw", ascending=False)
    df54.to_csv(OUT_DIR / "recovered_54_events.csv", index=False)

    return {
        "total_recovered_lt50": int(len(df54)),
        "confirmed_count": int((df54["evidence_tier"] == "confirmed_wildfire").sum()),
        "probable_count": int((df54["evidence_tier"] == "probable_wildfire").sum()),
        "villarrica_leakage_count": int(df54["flag_villarrica_leakage"].sum()),
        "possible_reignition_or_split_count": int(df54["flag_possible_reignition_or_split"].sum()),
        "overpass_10min_bucket_artifact_count": int(df54["flag_overpass_10min_bucket_artifact"].sum()),
        "peri_urban_low_frp_count": int(df54["flag_peri_urban_low_frp"].sum()),
        "low_obs_le5_count": int(df54["flag_low_obs_le5"].sum()),
        "high_frp_ge50mw_count": int(df54["flag_high_frp_ge50mw"].sum()),
        "detections_le_2_count": int((df54["active_detection_count"] <= 2).sum()),
    }


def analyze_villarrica_and_esquel(ev: gpd.GeoDataFrame, det: gpd.GeoDataFrame, lnk: pd.DataFrame) -> tuple[dict, dict]:
    det_lnk = det.merge(lnk[["detection_uid", "current_event_id"]], on="detection_uid", how="left")

    # Villarrica within 10 km of crater
    vil_rows = []
    for _, r in ev.iterrows():
        d = haversine_km(float(r["centroid_lat"]), float(r["centroid_lon"]), VILLARRICA_LAT, VILLARRICA_LON)
        if d <= 10.0:
            grp = det_lnk[det_lnk["current_event_id"] == r["event_id"]]
            vil_rows.append({
                "event_id": r["event_id"],
                "lifecycle_status": r["lifecycle_status"],
                "evidence_tier": r["evidence_tier"],
                "first_seen_utc": str(r["first_seen_utc"]),
                "last_seen_utc": str(r["last_seen_utc"]),
                "active_detection_count": int(r["active_detection_count"]),
                "overpass_count": int(r["overpass_count"]),
                "frp_total_mw": float(r["frp_total_mw"]),
                "frp_max_mw": float(r["frp_max_mw"]),
                "dist_crater_km": round(d, 3),
                "firms_types": {str(k): int(v) for k, v in grp["firms_type"].value_counts(dropna=False).to_dict().items()},
                "night_count": int((grp["daynight"] == "N").sum()),
                "day_count": int((grp["daynight"] == "D").sum()),
            })
    vil_df = pd.DataFrame(vil_rows).sort_values("first_seen_utc")
    vil_df.to_csv(OUT_DIR / "villarrica_all_events.csv", index=False)

    # Esquel / Trevelin EVT-20260220-4317S-7166W-b38d2321
    esq_id = "EVT-20260220-4317S-7166W-b38d2321"
    esq_ev = ev[ev["event_id"] == esq_id].iloc[0]
    esq_det = det_lnk[det_lnk["current_event_id"] == esq_id].sort_values("acq_datetime_utc")

    # Distance to Cholila/Alerces 2026 and Epuyen 2026
    cholila = ev[ev["event_id"] == "EVT-20260104-4270S-7190W-0b5a1b37"].iloc[0]
    d_cholila = haversine_km(float(esq_ev["centroid_lat"]), float(esq_ev["centroid_lon"]), float(cholila["centroid_lat"]), float(cholila["centroid_lon"]))

    pass_groups = []
    for (dt_d, tm_h), grp in esq_det.groupby(["acq_date", "acq_time_hhmm"]):
        pass_groups.append({
            "acq_date": str(dt_d),
            "acq_time_hhmm": str(tm_h),
            "count": int(len(grp)),
            "frp_sum_mw": round(float(grp["frp_mw"].sum()), 2),
            "frp_max_mw": round(float(grp["frp_mw"].max()), 2),
            "confidence": grp["confidence_raw"].value_counts().to_dict(),
            "scan_max": float(grp["scan_km"].max()),
            "daynight": grp["daynight"].unique().tolist(),
        })

    esquel_detail = {
        "event_id": esq_id,
        "lifecycle_status": str(esq_ev["lifecycle_status"]),
        "evidence_tier": str(esq_ev["evidence_tier"]),
        "first_seen_utc": str(esq_ev["first_seen_utc"]),
        "last_seen_utc": str(esq_ev["last_seen_utc"]),
        "duration_hours": float(esq_ev["duration_hours"]),
        "active_detection_count": int(esq_ev["active_detection_count"]),
        "overpass_count": int(esq_ev["overpass_count"]),
        "true_overpass_count_30min": count_true_overpasses_30min(pd.to_datetime(esq_det["acq_datetime_utc"]).tolist()),
        "frp_total_mw": float(esq_ev["frp_total_mw"]),
        "frp_max_mw": float(esq_ev["frp_max_mw"]),
        "frp_mean_mw": float(esq_ev["frp_mean_mw"]),
        "thermal_envelope_km2": float(esq_ev["thermal_envelope_km2"]),
        "nearest_locality": str(esq_ev["nearest_locality_name"]),
        "nearest_locality_km": float(esq_ev["nearest_locality_km"]),
        "dist_to_cholila_megafire_centroid_km": round(d_cholila, 2),
        "days_after_cholila_last_seen": round((pd.Timestamp(esq_ev["first_seen_utc"]) - pd.Timestamp(cholila["last_seen_utc"])).total_seconds() / 86400.0, 2),
        "lat_span_deg": round(float(esq_det["latitude"].max() - esq_det["latitude"].min()), 5),
        "lon_span_deg": round(float(esq_det["longitude"].max() - esq_det["longitude"].min()), 5),
        "passes": pass_groups,
    }
    (OUT_DIR / "esquel_event_detail.json").write_text(json.dumps(esquel_detail, indent=2), encoding="utf-8")

    return {
        "total_events_within_10km": int(len(vil_df)),
        "by_evidence_tier": vil_df["evidence_tier"].value_counts().to_dict(),
        "total_detections_within_10km": int(vil_df["active_detection_count"].sum()),
    }, esquel_detail


def run_sensitivity(records: list[DetectionRecord], baseline_ev: gpd.GeoDataFrame, baseline_lnk: pd.DataFrame) -> list[dict]:
    base_canon_ids = set(baseline_ev[baseline_ev["lifecycle_status"] != "merged"]["event_id"].tolist())
    base_det_tier = baseline_lnk.merge(
        baseline_ev[["event_id", "evidence_tier"]], left_on="current_event_id", right_on="event_id", how="left"
    ).set_index("detection_uid")["evidence_tier"].to_dict()

    configs = [
        (1.5, 120.0),
        (2.0, 120.0),
        (2.5, 120.0),
        (3.5, 120.0),  # baseline
        (5.0, 120.0),
        (7.0, 120.0),
        (3.5, 24.0),
        (3.5, 48.0),
        (3.5, 72.0),
        (3.5, 168.0),
        (2.0, 72.0),
    ]
    out = []
    for rad, gap in configs:
        t0 = time.time()
        res = associate_detections(records, base_assoc_km=rad, max_gap_hours=gap)
        elapsed = round(time.time() - t0, 2)
        canon = [e for e in res.events if e.lifecycle_status != "merged"]
        canon_ids = {e.event_id for e in canon}
        tier_counts = {}
        for e in canon:
            tier_counts[e.evidence_tier] = tier_counts.get(e.evidence_tier, 0) + 1
        rec_lt50 = sum(1 for e in canon if e.evidence_tier in {"confirmed_wildfire", "probable_wildfire"} and e.active_detection_count < 50)

        ev_tier_map = {e.event_id: e.evidence_tier for e in res.events}
        det_changed_tier = sum(
            1 for l in res.links
            if ev_tier_map.get(l.current_event_id) != base_det_tier.get(l.detection_uid)
        )

        out.append({
            "base_assoc_km": rad,
            "max_gap_hours": gap,
            "elapsed_sec": elapsed,
            "events_total": len(res.events),
            "events_canonical": len(canon),
            "merges_total": len(res.merges),
            "recovered_lt50": rec_lt50,
            "tier_counts_canonical": tier_counts,
            "baseline_canon_id_retention_pct": round(len(base_canon_ids & canon_ids) / len(base_canon_ids) * 100.0, 2),
            "detections_changing_evidence_tier": det_changed_tier,
        })
    (OUT_DIR / "sensitivity_analysis.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    ev, det, lnk, mrg, records = load_v1_detections_as_records()
    quant = analyze_quantitative(ev, det, lnk)
    rec54_summary = analyze_54_recovered(ev, det, lnk)
    vil_summary, esq_detail = analyze_villarrica_and_esquel(ev, det, lnk)
    (OUT_DIR / "historical_quantitative.json").write_text(json.dumps({
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "quantitative": quant,
        "recovered_54_summary": rec54_summary,
        "villarrica_summary": vil_summary,
        "esquel_summary": esq_detail,
    }, indent=2), encoding="utf-8")
    run_sensitivity(records, ev, lnk)
    print("Saved historical_quantitative.json, recovered_54_events.csv, villarrica_all_events.csv, esquel_event_detail.json, sensitivity_analysis.json")
