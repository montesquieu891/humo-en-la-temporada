"""Audit Script 1: Detection Pipeline, NRT->SP Reconciliation, Reproducibility & Idempotency."""
from __future__ import annotations

import glob
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import pandas as pd
from sqlalchemy import create_engine, text

from humo_platform.config import Settings
from humo_platform.engine.associator import associate_detections
from humo_platform.engine.classifier import classify_event_evidence
from humo_platform.engine.geo import haversine_km
from humo_platform.ingestion.deduplicator import deduplicate_and_reconcile
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.pipeline import HumoPipeline

OUT_DIR = Path("audit/phase_1/outputs")
TMP_DIR = Path("audit/phase_1/tmp")
OUT_DIR.mkdir(parents=True, exist_ok=True)
TMP_DIR.mkdir(parents=True, exist_ok=True)

POSTGIS_URL = "postgresql+psycopg://humo:humo_dev_password@localhost:5433/humo"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def audit_raw_datasets() -> dict:
    hist_files = sorted(glob.glob("data/raw/firms_crudo_sp*.csv"))
    hist_summary = []
    all_hist_dfs = []
    for p in hist_files:
        df = pd.read_csv(p)
        all_hist_dfs.append((p, df))
        hist_summary.append({
            "file": p.replace("\\", "/"),
            "rows": int(len(df)),
            "date_min": str(df["acq_date"].min()),
            "date_max": str(df["acq_date"].max()),
            "satellites": df["satellite"].value_counts(dropna=False).to_dict(),
            "instruments": df["instrument"].value_counts(dropna=False).to_dict(),
            "types": {str(k): int(v) for k, v in df["type"].value_counts(dropna=False).to_dict().items()},
            "confidence": {str(k): int(v) for k, v in df["confidence"].value_counts(dropna=False).to_dict().items()},
            "daynight": {str(k): int(v) for k, v in df["daynight"].value_counts(dropna=False).to_dict().items()},
            "frp_min": float(df["frp"].min()),
            "frp_max": float(df["frp"].max()),
            "frp_zero_count": int((df["frp"] == 0).sum()),
            "frp_neg_count": int((df["frp"] < 0).sum()),
            "scan_ge_065_count": int((df["scan"] >= 0.65).sum()),
        })

    # Exact UID duplicates across historical CSVs
    norm_rows = []
    for p, df in all_hist_dfs:
        recs = normalize_firms_dataframe(df, "audit", p, "VIIRS_SNPP_SP")
        for idx, r in enumerate(recs):
            norm_rows.append({
                "uid": r.detection_uid,
                "file": p.replace("\\", "/"),
                "row_idx": idx,
                "acq_date": r.acq_date,
                "acq_time": r.acq_time_hhmm,
                "lat": r.latitude,
                "lon": r.longitude,
                "frp": r.frp_mw,
                "conf": r.confidence_raw,
                "type": r.firms_type,
            })
    rdf = pd.DataFrame(norm_rows)
    dups_df = rdf[rdf.duplicated("uid", keep=False)].sort_values(["uid", "file"])

    # Multisensor pilot CSVs
    pilot_files = sorted(glob.glob("data/platform/raw/multisensor_pilot_2025/*.csv"))
    pilot_summary = []
    modis_conf_audit = {}
    for p in pilot_files:
        df = pd.read_csv(p)
        recs = normalize_firms_dataframe(df, "audit", p, Path(p).name.split("_2025")[0])
        pilot_summary.append({
            "file": p.replace("\\", "/"),
            "rows": int(len(df)),
            "satellites": df["satellite"].value_counts(dropna=False).to_dict(),
            "instruments": df["instrument"].value_counts(dropna=False).to_dict(),
            "types": {str(k): int(v) for k, v in df["type"].value_counts(dropna=False).to_dict().items()} if "type" in df else "NO_TYPE",
            "scan_min": float(df["scan"].min()),
            "scan_max": float(df["scan"].max()),
            "scan_ge_065_count": int((df["scan"] >= 0.65).sum()),
            "frp_min": float(df["frp"].min()),
            "frp_max": float(df["frp"].max()),
        })
        if "MODIS" in p:
            confs = pd.to_numeric(df["confidence"], errors="coerce")
            modis_conf_audit = {
                "total_modis": int(len(df)),
                "conf_lt_30_nasa_low": int((confs < 30).sum()),
                "conf_30_to_49_nasa_nominal_downgraded_to_low": int(((confs >= 30) & (confs < 50)).sum()),
                "conf_50_to_79_nominal": int(((confs >= 50) & (confs < 80)).sum()),
                "conf_ge_80_high": int((confs >= 80).sum()),
                "downgraded_pct": round(float(((confs >= 30) & (confs < 50)).sum() / len(df) * 100.0), 2),
                "scan_ge_065_pct": round(float((df["scan"] >= 0.65).sum() / len(df) * 100.0), 2),
                "min_confidence_value": int(confs.min()),
                "max_confidence_value": int(confs.max()),
            }

    return {
        "historical_files": hist_summary,
        "historical_total_rows": int(len(rdf)),
        "historical_unique_uids": int(rdf["uid"].nunique()),
        "historical_exact_uid_duplicates": dups_df.to_dict(orient="records"),
        "multisensor_pilot_files": pilot_summary,
        "modis_confidence_and_scan_audit": modis_conf_audit,
    }


def audit_nrt_sp_reconciliation_edge_cases() -> dict:
    # 1. One-to-many superseding bug: 1 SP detection supersedes MULTIPLE adjacent NRT pixels within 0.45 km
    nrt_rows = [
        {"latitude": -42.9000, "longitude": -71.6000, "bright_ti4": 330.0, "bright_ti5": 290.0, "scan": 0.375, "track": 0.375,
         "acq_date": "2025-02-20", "acq_time": 430, "satellite": "N", "instrument": "VIIRS", "confidence": "n",
         "version": "2.0NRT", "frp": 20.0, "daynight": "N"},
        {"latitude": -42.9030, "longitude": -71.6000, "bright_ti4": 335.0, "bright_ti5": 290.0, "scan": 0.375, "track": 0.375,
         "acq_date": "2025-02-20", "acq_time": 430, "satellite": "N", "instrument": "VIIRS", "confidence": "h",
         "version": "2.0NRT", "frp": 45.0, "daynight": "N"},
        {"latitude": -42.9000, "longitude": -71.6040, "bright_ti4": 332.0, "bright_ti5": 290.0, "scan": 0.375, "track": 0.375,
         "acq_date": "2025-02-20", "acq_time": 430, "satellite": "N", "instrument": "VIIRS", "confidence": "h",
         "version": "2.0NRT", "frp": 35.0, "daynight": "N"},
    ]
    sp_rows = [
        {"latitude": -42.9015, "longitude": -71.6015, "bright_ti4": 333.0, "bright_ti5": 290.0, "scan": 0.375, "track": 0.375,
         "acq_date": "2025-02-20", "acq_time": 430, "satellite": "N", "instrument": "VIIRS", "confidence": "h",
         "version": "2", "frp": 30.0, "daynight": "N", "type": 0},
    ]
    nrt_recs = normalize_firms_dataframe(pd.DataFrame(nrt_rows), "r1", "nrt.csv", "VIIRS_SNPP_NRT")
    sp_recs = normalize_firms_dataframe(pd.DataFrame(sp_rows), "r2", "sp.csv", "VIIRS_SNPP_SP")
    res_1to_many = deduplicate_and_reconcile(
        incoming=sp_recs,
        existing_uids={r.detection_uid for r in nrt_recs},
        active_nrt_existing=nrt_recs,
    )

    # 2. Reverse arrival order: SP arrives first, late NRT arrives second
    nrt_fresh = normalize_firms_dataframe(pd.DataFrame(nrt_rows[:1]), "r3", "nrt_late.csv", "VIIRS_SNPP_NRT")
    res_reverse = deduplicate_and_reconcile(
        incoming=nrt_fresh,
        existing_uids={sp_recs[0].detection_uid},
        active_nrt_existing=[],  # SP is in DB, not NRT
    )

    # 3. Satellite string mismatch ('N20' vs 'NOAA-20')
    nrt_n20 = normalize_firms_dataframe(pd.DataFrame([
        {"latitude": -42.9000, "longitude": -71.6000, "bright_ti4": 330.0, "bright_ti5": 290.0, "scan": 0.4, "track": 0.4,
         "acq_date": "2025-02-20", "acq_time": 430, "satellite": "NOAA-20", "instrument": "VIIRS", "confidence": "n",
         "version": "2.0NRT", "frp": 20.0, "daynight": "N"}
    ]), "r1", "nrt.csv", "VIIRS_NOAA20_NRT")
    sp_n20 = normalize_firms_dataframe(pd.DataFrame([
        {"latitude": -42.9002, "longitude": -71.6002, "bright_ti4": 331.0, "bright_ti5": 290.0, "scan": 0.4, "track": 0.4,
         "acq_date": "2025-02-20", "acq_time": 430, "satellite": "N20", "instrument": "VIIRS", "confidence": "h",
         "version": "2", "frp": 22.0, "daynight": "N", "type": 0}
    ]), "r2", "sp.csv", "VIIRS_NOAA20_SP")
    res_sat_mismatch = deduplicate_and_reconcile(
        incoming=sp_n20,
        existing_uids={nrt_n20[0].detection_uid},
        active_nrt_existing=nrt_n20,
    )

    # 4. NRT on Villarrica (no 'type' column) -> classified as confirmed_wildfire
    df_vil = pd.read_csv("data/raw/firms_crudo_sp_norte2.csv")
    vil_type1 = df_vil[df_vil["type"] == 1].head(10).drop(columns=["type"]).copy()
    vil_nrt = normalize_firms_dataframe(vil_type1, "r1", "vil_nrt.csv", "VIIRS_SNPP_NRT")
    vil_assoc = associate_detections(vil_nrt)

    return {
        "one_to_many_superseding": {
            "nrt_count": len(nrt_recs),
            "sp_count": len(sp_recs),
            "superseded_pairs_count": len(res_1to_many.nrt_superseded_pairs),
            "nrt_frp_total_mw": sum(r.frp_mw for r in nrt_recs),
            "sp_frp_total_mw": sum(r.frp_mw for r in sp_recs),
            "bug_confirmed": len(res_1to_many.nrt_superseded_pairs) == 3,
        },
        "reverse_arrival_sp_before_nrt": {
            "nrt_inserted": len(res_reverse.unique_new),
            "nrt_marked_superseded": res_reverse.unique_new[0].superseded_by if res_reverse.unique_new else None,
            "superseded_pairs_count": len(res_reverse.nrt_superseded_pairs),
            "bug_confirmed": len(res_reverse.unique_new) == 1 and res_reverse.unique_new[0].superseded_by is None,
        },
        "satellite_alias_mismatch_noaa20_vs_n20": {
            "nrt_satellite": nrt_n20[0].satellite,
            "sp_satellite": sp_n20[0].satellite,
            "superseded_pairs_count": len(res_sat_mismatch.nrt_superseded_pairs),
            "bug_confirmed": len(res_sat_mismatch.nrt_superseded_pairs) == 0,
        },
        "villarrica_nrt_without_type_column": {
            "input_detections": len(vil_nrt),
            "events_count": len(vil_assoc.events),
            "evidence_tiers": [e.evidence_tier for e in vil_assoc.events],
            "source_classes": sorted({r.source_class for r in vil_nrt}),
            "bug_confirmed": any(e.evidence_tier == "confirmed_wildfire" for e in vil_assoc.events),
        },
    }


def audit_clean_room_reproducibility() -> dict:
    db1_dir = TMP_DIR / "repro_a"
    db2_dir = TMP_DIR / "repro_b"
    for d in (db1_dir, db2_dir):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)

    p1 = HumoPipeline(Settings(database_url=f"sqlite:///{db1_dir / 'db.sqlite'}", data_dir=db1_dir / "platform"))
    r1_a = p1.reconstruct_history(raw_glob="data/raw/firms_crudo_sp*.csv", export_version="repro-a")
    snap_after_r1 = p1.repo.SessionLocal().execute(text("SELECT COUNT(*) FROM event_snapshots")).scalar_one()
    r2_a = p1.reconstruct_history(raw_glob="data/raw/firms_crudo_sp*.csv", export_version=None)
    snap_after_r2 = p1.repo.SessionLocal().execute(text("SELECT COUNT(*) FROM event_snapshots")).scalar_one()

    p2 = HumoPipeline(Settings(database_url=f"sqlite:///{db2_dir / 'db.sqlite'}", data_dir=db2_dir / "platform"))
    r1_b = p2.reconstruct_history(raw_glob="data/raw/firms_crudo_sp*.csv", export_version="repro-b")

    # Compare Parquet SHA-256 and semantic contents
    dir_a = db1_dir / "platform" / "derived" / "vrepro-a"
    dir_b = db2_dir / "platform" / "derived" / "vrepro-b"
    dir_prod = Path("data/platform/derived/v1.0.0")

    sha_comparison = {}
    for fname in ["detections.parquet", "fire_events.parquet", "event_detection_links.parquet", "event_merges.parquet"]:
        sha_a = sha256_file(dir_a / fname)
        sha_b = sha256_file(dir_b / fname)
        sha_p = sha256_file(dir_prod / fname)
        sha_comparison[fname] = {
            "repro_a_sha256": sha_a,
            "repro_b_sha256": sha_b,
            "prod_v1_0_0_sha256": sha_p,
            "byte_identical_a_vs_b": sha_a == sha_b,
            "byte_identical_a_vs_prod": sha_a == sha_p,
        }

    ev_a = gpd.read_parquet(dir_a / "fire_events.parquet")
    ev_b = gpd.read_parquet(dir_b / "fire_events.parquet")
    ev_p = gpd.read_parquet(dir_prod / "fire_events.parquet")

    # Semantic equality checks
    semantic_equal_a_b = bool(
        (ev_a["event_id"].tolist() == ev_b["event_id"].tolist())
        and (ev_a["active_detection_count"].tolist() == ev_b["active_detection_count"].tolist())
        and (ev_a["frp_total_mw"].tolist() == ev_b["frp_total_mw"].tolist())
        and (ev_a["evidence_tier"].tolist() == ev_b["evidence_tier"].tolist())
        and (ev_a["thermal_envelope_km2"].tolist() == ev_b["thermal_envelope_km2"].tolist())
        and (ev_a.geometry.to_wkt().tolist() == ev_b.geometry.to_wkt().tolist())
    )
    semantic_equal_a_prod = bool(
        (ev_a["event_id"].tolist() == ev_p["event_id"].tolist())
        and (ev_a["active_detection_count"].tolist() == ev_p["active_detection_count"].tolist())
        and (ev_a["frp_total_mw"].tolist() == ev_p["frp_total_mw"].tolist())
        and (ev_a["evidence_tier"].tolist() == ev_p["evidence_tier"].tolist())
        and (ev_a["thermal_envelope_km2"].tolist() == ev_p["thermal_envelope_km2"].tolist())
    )
    # Note lifecycle_status comparison (depends on max(acq_datetime_utc) which is fixed in static data)
    lifecycle_equal_a_prod = bool(ev_a["lifecycle_status"].tolist() == ev_p["lifecycle_status"].tolist())

    return {
        "run_a_1": r1_a,
        "run_a_2_idempotent": r2_a,
        "run_b_1": r1_b,
        "event_snapshots_after_run1": int(snap_after_r1),
        "event_snapshots_after_run2": int(snap_after_r2),
        "parquet_sha256_comparison": sha_comparison,
        "semantic_equal_a_vs_b": semantic_equal_a_b,
        "semantic_equal_a_vs_prod_v1_0_0": semantic_equal_a_prod,
        "lifecycle_equal_a_vs_prod_v1_0_0": lifecycle_equal_a_prod,
    }


def audit_late_arrival_and_provider_corrections() -> dict:
    # A. Late-arriving detection (Day 2 first, Day 1 second)
    late_dir = TMP_DIR / "late_arrival"
    if late_dir.exists():
        shutil.rmtree(late_dir)
    late_dir.mkdir(parents=True)
    p_late = HumoPipeline(Settings(database_url=f"sqlite:///{late_dir / 'db.sqlite'}", data_dir=late_dir / "platform"))

    df_d2 = pd.DataFrame([{
        "latitude": -42.905, "longitude": -71.605, "bright_ti4": 332.0, "bright_ti5": 290.0,
        "scan": 0.4, "track": 0.4, "acq_date": "2025-02-21", "acq_time": 430,
        "satellite": "N", "instrument": "VIIRS", "confidence": "h", "version": "2",
        "frp": 35.0, "daynight": "N", "type": 0,
    }])
    df_d1 = pd.DataFrame([{
        "latitude": -42.900, "longitude": -71.600, "bright_ti4": 330.0, "bright_ti5": 290.0,
        "scan": 0.4, "track": 0.4, "acq_date": "2025-02-20", "acq_time": 430,
        "satellite": "N", "instrument": "VIIRS", "confidence": "h", "version": "2",
        "frp": 25.0, "daynight": "N", "type": 0,
    }])
    r_d2 = normalize_firms_dataframe(df_d2, "pending", "d2.csv", "VIIRS_SNPP_SP")
    r_d1 = normalize_firms_dataframe(df_d1, "pending", "d1.csv", "VIIRS_SNPP_SP")

    res_run1 = p_late._process_normalized_batch(r_d2, "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42", export_version="late1")
    e2_id = p_late.repo.load_all_events()[0].event_id

    res_run2 = p_late._process_normalized_batch(r_d1, "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42", export_version="late2")
    db_events = p_late.repo.load_all_events()
    db_links = p_late.repo.load_all_links()
    db_merges = p_late.repo.load_all_merges()

    pq_events = gpd.read_parquet(late_dir / "platform" / "derived" / "vlate2" / "fire_events.parquet")
    pq_links = pd.read_parquet(late_dir / "platform" / "derived" / "vlate2" / "event_detection_links.parquet")

    dangling_initial_ids = [
        eid for eid in pq_links["initial_event_id"].tolist()
        if eid not in set(pq_events["event_id"].tolist())
    ]

    # B. Provider corrections (same key updated vs 1.1m coordinate shift)
    corr_dir = TMP_DIR / "provider_corr"
    if corr_dir.exists():
        shutil.rmtree(corr_dir)
    corr_dir.mkdir(parents=True)
    p_corr = HumoPipeline(Settings(database_url=f"sqlite:///{corr_dir / 'db.sqlite'}", data_dir=corr_dir / "platform"))

    orig = pd.DataFrame([{
        "latitude": -42.50000, "longitude": -71.50000, "bright_ti4": 325.0, "bright_ti5": 290.0,
        "scan": 0.4, "track": 0.4, "acq_date": "2025-02-20", "acq_time": 430,
        "satellite": "N", "instrument": "VIIRS", "confidence": "l", "version": "2",
        "frp": 10.0, "daynight": "N", "type": 0,
    }])
    corr_same_key = orig.copy()
    corr_same_key["frp"] = 150.0
    corr_same_key["confidence"] = "h"
    corr_same_key["type"] = 1

    corr_shifted_coord = orig.copy()
    corr_shifted_coord["latitude"] = -42.50001  # ~1.11 m shift
    corr_shifted_coord["frp"] = 150.0

    p_corr._process_normalized_batch(normalize_firms_dataframe(orig, "pending", "orig.csv", "VIIRS_SNPP_SP"), "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    res_same = p_corr._process_normalized_batch(normalize_firms_dataframe(corr_same_key, "pending", "corr1.csv", "VIIRS_SNPP_SP"), "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    dets_after_same = p_corr.repo.load_all_detections_ordered()

    res_shift = p_corr._process_normalized_batch(normalize_firms_dataframe(corr_shifted_coord, "pending", "corr2.csv", "VIIRS_SNPP_SP"), "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    dets_after_shift = p_corr.repo.load_all_detections_ordered()

    return {
        "late_arrival_experiment": {
            "run1_event_id": e2_id,
            "run2_db_event_ids": [e.event_id for e in db_events],
            "run2_db_events_count": len(db_events),
            "run2_db_merges_count": len(db_merges),
            "run2_db_e2_lifecycle_status": next(e.lifecycle_status for e in db_events if e.event_id == e2_id),
            "run2_db_e2_canonical_event_id": next(e.canonical_event_id for e in db_events if e.event_id == e2_id),
            "run2_db_e2_active_detection_count": next(e.active_detection_count for e in db_events if e.event_id == e2_id),
            "run2_db_links_to_e2": sum(1 for l in db_links.values() if l.current_event_id == e2_id),
            "run2_geoparquet_events_count": int(len(pq_events)),
            "run2_geoparquet_dangling_initial_event_ids": dangling_initial_ids,
        },
        "provider_correction_experiment": {
            "same_uid_corrected_frp_inserted": res_same["records_inserted"],
            "same_uid_frp_in_db": dets_after_same[0].frp_mw,
            "same_uid_type_in_db": dets_after_same[0].firms_type,
            "shifted_1m_inserted": res_shift["records_inserted"],
            "total_detections_after_1m_shift": len(dets_after_shift),
            "total_frp_after_1m_shift": sum(d.frp_mw for d in dets_after_shift),
        },
    }


def audit_live_postgis_readonly() -> dict:
    try:
        eng = create_engine(POSTGIS_URL, future=True)
        with eng.connect() as conn:
            runs = conn.execute(text(
                "SELECT run_id, mode, status, records_fetched, records_inserted, records_deduplicated, records_superseded "
                "FROM ingestion_runs ORDER BY started_at_utc"
            )).mappings().all()
            counts = {
                t: int(conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar_one())
                for t in ["ingestion_runs", "detections", "fire_events", "event_detection_links", "event_merges", "event_snapshots"]
            }
            indexes = conn.execute(text(
                "SELECT tablename, indexname, indexdef FROM pg_indexes WHERE schemaname='public' ORDER BY tablename, indexname"
            )).mappings().all()
            geom_check = conn.execute(text(
                "SELECT COUNT(*) AS n_all, "
                "SUM(CASE WHEN ST_IsValid(thermal_envelope_geom) THEN 1 ELSE 0 END) AS n_valid, "
                "SUM(CASE WHEN ST_IsEmpty(thermal_envelope_geom) THEN 1 ELSE 0 END) AS n_empty "
                "FROM fire_events"
            )).mappings().one()
            return {
                "reachable": True,
                "runs": [dict(r) for r in runs],
                "table_counts": counts,
                "indexes": [dict(i) for i in indexes],
                "geom_check": dict(geom_check),
            }
    except Exception as exc:
        return {"reachable": False, "error": str(exc)}


if __name__ == "__main__":
    det_audit = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "raw_and_pilot_datasets": audit_raw_datasets(),
        "nrt_sp_reconciliation_edge_cases": audit_nrt_sp_reconciliation_edge_cases(),
    }
    (OUT_DIR / "detection_audit.json").write_text(json.dumps(det_audit, indent=2, default=str), encoding="utf-8")

    repro_audit = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "clean_room_reproducibility": audit_clean_room_reproducibility(),
        "late_arrival_and_provider_corrections": audit_late_arrival_and_provider_corrections(),
        "live_postgis_readonly": audit_live_postgis_readonly(),
    }
    (OUT_DIR / "reproducibility_audit.json").write_text(json.dumps(repro_audit, indent=2, default=str), encoding="utf-8")
    print("Saved detection_audit.json and reproducibility_audit.json")
