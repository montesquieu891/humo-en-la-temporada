"""Phase 1.2 Independent Adversarial Verification Script for HUMO v1.1.0."""
from __future__ import annotations

import json
import shutil
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sqlalchemy import create_engine, text

from humo_platform.config import Settings
from humo_platform.engine.associator import associate_detections
from humo_platform.engine.classifier import classify_event_evidence
from humo_platform.engine.geo import haversine_km
from humo_platform.ingestion.deduplicator import deduplicate_and_reconcile
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.models.domain import ExternalEvidenceRecord
from humo_platform.pipeline import HumoPipeline

OUT_DIR = Path("audit/phase_1_2/outputs")
TMP_DIR = Path("audit/phase_1_2/tmp")
OUT_DIR.mkdir(parents=True, exist_ok=True)
TMP_DIR.mkdir(parents=True, exist_ok=True)


def _det(
    lat: float,
    lon: float,
    acq_date: str,
    acq_time: int,
    sat: str = "N",
    instr: str = "VIIRS",
    prod: str = "VIIRS_SNPP_SP",
    frp: float = 25.0,
    conf: object = "h",
    scan: float = 0.375,
    track: float = 0.375,
    ftype: int | None = 0,
):
    row = {
        "latitude": lat,
        "longitude": lon,
        "acq_date": acq_date,
        "acq_time": acq_time,
        "satellite": sat,
        "instrument": instr,
        "confidence": conf,
        "version": "2",
        "frp": frp,
        "daynight": "N",
        "scan": scan,
        "track": track,
    }
    if instr == "MODIS":
        row["brightness"] = 330.0
        row["bright_t31"] = 290.0
    else:
        row["bright_ti4"] = 335.0
        row["bright_ti5"] = 290.0
    if ftype is not None:
        row["type"] = ftype
    return normalize_firms_dataframe(pd.DataFrame([row]), "p12", "adv.csv", prod)[0]


def probe_1_experiments_a_to_j() -> dict:
    # A: two nearby fires (2.0, 3.5, 3.8 km)
    exp_a = {}
    for sep in [2.0, 3.5, 3.8]:
        dlat = sep / 111.195
        res = associate_detections([
            _det(-42.5, -71.5, "2025-02-20", 430),
            _det(-42.5 + dlat, -71.5, "2025-02-20", 430),
            _det(-42.5, -71.5, "2025-02-20", 1730),
            _det(-42.5 + dlat, -71.5, "2025-02-20", 1730),
        ])
        exp_a[f"sep_{sep}km"] = sum(1 for e in res.events if e.lifecycle_status != "merged")

    # B: spatial magnet (20-day advancing fire + Day 21 ignition 3 km from Day 0 pixel)
    base = datetime(2025, 2, 1, 5, 0, tzinfo=timezone.utc)
    dets_b = [_det(-42.5 + d / 111.195, -71.5, (base + timedelta(days=d)).strftime("%Y-%m-%d"), 500) for d in range(21)]
    dets_b.append(_det(-42.5 - 3.0 / 111.195, -71.5, (base + timedelta(days=21)).strftime("%Y-%m-%d"), 500))
    res_b = associate_detections(dets_b)

    # C: 119.5h vs 120.5h
    c0 = _det(-42.5, -71.5, "2025-02-01", 500)
    c1 = _det(-42.5, -71.5, "2025-02-06", 430)  # 119.5h
    c2 = _det(-42.5, -71.5, "2025-02-06", 530)  # 120.5h
    res_c_in = associate_detections([c0, c1])
    res_c_out = associate_detections([c0, c2])

    # E: single-linkage 14 km chain + transitive C->B->A
    dets_chain = [_det(-42.5 + (i * 3.5) / 111.195, -71.5, (base + timedelta(days=i * 3)).strftime("%Y-%m-%d"), 500) for i in range(5)]
    res_chain = associate_detections(dets_chain)

    # G: 4.3 km separation with off-nadir MODIS
    dlat_g = 4.3 / 111.195
    res_g = associate_detections([
        _det(-42.5, -71.5, "2025-02-20", 430),
        _det(-42.5 + dlat_g, -71.5, "2025-02-20", 430),
        _det(-42.5 + dlat_g, -71.5, "2025-02-20", 1415, sat="Terra", instr="MODIS", prod="MODIS_SP", conf=85, scan=2.5, track=1.5),
    ])

    # I: 05:39 & 05:40 single overpass
    res_i = associate_detections([
        _det(-42.5, -71.5, "2025-02-20", 539, frp=5.0, conf="n"),
        _det(-42.503, -71.5, "2025-02-20", 540, frp=5.0, conf="n"),
    ])

    # J: Antimeridian
    res_j = associate_detections([
        _det(-17.0, 179.99, "2025-02-20", 430),
        _det(-17.0, -179.99, "2025-02-20", 1730),
    ])

    return {
        "exp_a_canonical_counts": exp_a,
        "exp_b_spatial_magnet_canonical": sum(1 for e in res_b.events if e.lifecycle_status != "merged"),
        "exp_c_119_5h_vs_120_5h_canonical": [len(res_c_in.events), len(res_c_out.events)],
        "exp_e_14km_chain_still_merges_canonical": len(res_chain.events),
        "exp_g_4_3km_offnadir_modis_canonical": sum(1 for e in res_g.events if e.lifecycle_status != "merged"),
        "exp_i_0539_0540_overpasses_and_tier": [res_i.events[0].overpass_count, res_i.events[0].evidence_tier],
        "exp_j_antimeridian_centroid_lon_and_km2": [res_j.events[0].centroid_lon, res_j.events[0].thermal_envelope_km2],
    }


def probe_2_adversarial_classification() -> dict:
    # P2A: Real wildfire (type=0) 2.5 km from Villarrica crater during active eruption (type=1, 10 det)
    vil_dets = [
        _det(-39.420, -71.939, "2025-02-01", 500 + i * 100 if i < 2 else 500, ftype=1)
        if i == 0 else _det(-39.420, -71.939, f"2025-02-0{1+i}", 500, ftype=1)
        for i in range(6)
    ]
    # Wildfire spreading 2.5 km -> 8 km south of crater
    wf_dets = [
        _det(-39.420 - (2.5 + d * 1.5) / 111.195, -71.939, f"2025-02-0{2+d}", 600, ftype=0, frp=80.0)
        for d in range(4)
    ]
    res_p2a = associate_detections(vil_dets + wf_dets)
    can_p2a = [e for e in res_p2a.events if e.lifecycle_status != "merged"]

    # P2B: Villarrica NRT (type=None) with 1 outlier pixel at 5.8 km connected by 3.0 km bridge -> max_radius > 5.0 km!
    nrt_vil = [
        _det(-39.420, -71.939, f"2025-02-0{1+i}", 500, prod="VIIRS_SNPP_NRT", ftype=None)
        for i in range(6)
    ]
    nrt_bridge = _det(-39.420 - 3.0 / 111.195, -71.939, "2025-02-06", 1700, prod="VIIRS_SNPP_NRT", ftype=None)
    nrt_outlier = _det(-39.420 - 6.0 / 111.195, -71.939, "2025-02-07", 500, prod="VIIRS_SNPP_NRT", ftype=None)
    res_p2b = associate_detections(nrt_vil + [nrt_bridge, nrt_outlier])
    can_p2b = [e for e in res_p2b.events if e.lifecycle_status != "merged"]

    # P2C: Check recurring Bariloche anomaly & Dina Huapi 0.32 MW in v1.1.0
    ev11 = gpd.read_parquet("data/platform/derived/v1.1.0/fire_events.parquet")
    can11 = ev11[ev11["lifecycle_status"] != "merged"]
    bariloche_recurring = can11[
        (can11["centroid_lat"].between(-41.19, -41.15)) & (can11["centroid_lon"].between(-71.37, -71.33))
    ][["event_id", "first_seen_utc", "active_detection_count", "frp_total_mw", "evidence_tier"]].to_dict(orient="records")
    low_frp_peri = can11[
        (can11["frp_total_mw"] < 1.0) & (can11["evidence_tier"].isin(["probable_wildfire", "suspected_wildfire"]))
    ][["event_id", "nearest_locality_name", "nearest_locality_km", "frp_total_mw", "evidence_tier"]].to_dict(orient="records")

    # P2D: Whitespace / inconclusive ExternalEvidenceRecord
    d_test = [_det(-42.5, -71.5, "2025-02-20", 500), _det(-42.5, -71.5, "2025-02-21", 500)]
    cls_ws = classify_event_evidence(d_test, external_evidence=[
        ExternalEvidenceRecord(source_agency="   ", record_id="123", evidence_type="report", verified_at_utc=datetime.now(timezone.utc), status="confirmed")
    ])
    cls_inc = classify_event_evidence(d_test, external_evidence=[
        ExternalEvidenceRecord(source_agency="SNMF", record_id="123", evidence_type="report", verified_at_utc=datetime.now(timezone.utc), status="inconclusive")
    ])

    return {
        "p2a_wildfire_2_5km_from_active_villarrica": {
            "canonical_events_count": len(can_p2a),
            "tiers": [e.evidence_tier for e in can_p2a],
            "wildfire_absorbed_into_volcano": len(can_p2a) == 1 and can_p2a[0].evidence_tier == "volcanic_or_persistent_source",
        },
        "p2b_villarrica_nrt_with_6km_outlier_flips_to_wildfire": {
            "canonical_events_count": len(can_p2b),
            "evidence_tier": can_p2b[0].evidence_tier,
            "rationale": json.loads(can_p2b[0].classification_rationale_json),
            "flipped_to_probable_wildfire": can_p2b[0].evidence_tier == "probable_wildfire",
        },
        "p2c_uncataloged_bariloche_recurring_events": bariloche_recurring,
        "p2c_sub_1mw_probable_or_suspected_events": low_frp_peri,
        "p2d_whitespace_or_inconclusive_external_rejected": (
            cls_ws.evidence_tier != "externally_confirmed_wildfire" and cls_inc.evidence_tier != "externally_confirmed_wildfire"
        ),
    }


def probe_3_adversarial_late_arrival_and_sync() -> dict:
    # P3A: 3-step reverse arrival (Day 3 -> Day 2 -> Day 1)
    d3a = TMP_DIR / "p3a"
    if d3a.exists():
        shutil.rmtree(d3a)
    p3a = HumoPipeline(Settings(database_url=f"sqlite:///{d3a / 'db.sqlite'}", data_dir=d3a / "platform"))
    det3 = _det(-42.910, -71.610, "2025-02-22", 430, frp=30.0)
    det2 = _det(-42.905, -71.605, "2025-02-21", 430, frp=35.0)
    det1 = _det(-42.900, -71.600, "2025-02-20", 430, frp=25.0)
    p3a._process_normalized_batch([det3], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    p3a._process_normalized_batch([det2], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    p3a._process_normalized_batch([det1], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42", export_version="p3a")
    ev3a = p3a.repo.load_all_events()
    mrg3a = p3a.repo.load_all_merges()

    # P3B: Late arrival followed by unrelated Day 10 event -> does merged_at_utc diverge between DB and GeoParquet?
    d3b = TMP_DIR / "p3b"
    if d3b.exists():
        shutil.rmtree(d3b)
    p3b = HumoPipeline(Settings(database_url=f"sqlite:///{d3b / 'db.sqlite'}", data_dir=d3b / "platform"))
    p3b._process_normalized_batch([det2], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    p3b._process_normalized_batch([det1], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    det10 = _det(-41.500, -71.200, "2025-03-02", 430, frp=20.0)  # unrelated Day 10
    p3b._process_normalized_batch([det10], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42", export_version="p3b")
    db_merges_b = p3b.repo.load_all_merges()
    pq_merges_b = pd.read_parquet(d3b / "platform" / "derived" / "vp3b" / "event_merges.parquet")
    db_merged_at = db_merges_b[0].merged_at_utc.replace(tzinfo=timezone.utc).isoformat()
    pq_merged_at = pd.Timestamp(pq_merges_b.iloc[0]["merged_at_utc"]).tz_convert("UTC").isoformat() if pd.Timestamp(pq_merges_b.iloc[0]["merged_at_utc"]).tzinfo else pd.Timestamp(pq_merges_b.iloc[0]["merged_at_utc"]).tz_localize("UTC").isoformat()

    # P3C: Late detection causes previously single event's 2 detections to belong to 2 DIFFERENT canonical events!
    # Run 1: two detections 3.4 km apart on Day 2 -> 1 event E2.
    # Run 2: two detections on Day 1: one 1.0 km north of E2[0] (E1a), one 5.0 km south of E2[0] but 2.0 km south of E2[1] (E1b, 6.0 km from E1a).
    # In Run 2 chronological order: E1a absorbs E2[0], E1b absorbs E2[1] -> E2's initial_event_id splits across E1a and E1b!
    d3c = TMP_DIR / "p3c"
    if d3c.exists():
        shutil.rmtree(d3c)
    p3c = HumoPipeline(Settings(database_url=f"sqlite:///{d3c / 'db.sqlite'}", data_dir=d3c / "platform"))
    e2_a = _det(-42.500, -71.500, "2025-02-21", 430)
    e2_b = _det(-42.530, -71.500, "2025-02-21", 430)  # ~3.34 km south -> 1 event E2
    p3c._process_normalized_batch([e2_a, e2_b], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    e1_a = _det(-42.490, -71.500, "2025-02-20", 430)  # 1.1 km N of e2_a, 4.4 km N of e2_b
    e1_b = _det(-42.550, -71.500, "2025-02-20", 430)  # 5.5 km S of e2_a, 2.2 km S of e2_b, 6.7 km S of e1_a
    p3c._process_normalized_batch([e1_a, e1_b], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    links_c = p3c.repo.load_all_links()
    ev_c = {e.event_id: e for e in p3c.repo.load_all_events()}
    e2_id = links_c[e2_a.detection_uid].initial_event_id

    return {
        "p3a_3step_reverse_arrival": {
            "canonical_events": sum(1 for e in ev3a if e.lifecycle_status != "merged"),
            "merged_events": sum(1 for e in ev3a if e.lifecycle_status == "merged"),
            "merges_table_count": len(mrg3a),
            "merge_pairs": [(m.merged_event_id, m.canonical_event_id) for m in mrg3a],
            "all_merged_point_to_canon": all(
                e.canonical_event_id == [x.event_id for x in ev3a if x.lifecycle_status != "merged"][0]
                for e in ev3a if e.lifecycle_status == "merged"
            ),
        },
        "p3b_merged_at_utc_db_vs_geoparquet_divergence": {
            "db_merged_at_utc": db_merged_at,
            "geoparquet_merged_at_utc": pq_merged_at,
            "diverged": db_merged_at != pq_merged_at,
        },
        "p3c_late_split_across_two_canonicals": {
            "e2_initial_id": e2_id,
            "e2_a_current": links_c[e2_a.detection_uid].current_event_id,
            "e2_b_current": links_c[e2_b.detection_uid].current_event_id,
            "e2_canonical_recorded": ev_c[e2_id].canonical_event_id,
            "split_occurred_two_targets": links_c[e2_a.detection_uid].current_event_id != links_c[e2_b.detection_uid].current_event_id,
        },
    }


def probe_4_nrt_sp_and_provider_updates() -> dict:
    # P4A: 3x3 dense grid arrival-order invariance
    nrt = []
    sp = []
    for i in range(3):
        for j in range(3):
            nrt.append(_det(-42.5 + i * 0.0034, -71.5 + j * 0.0045, "2025-02-20", 430, prod="VIIRS_SNPP_NRT", frp=10.0 + i + j, ftype=None))
            sp.append(_det(-42.5 + i * 0.0034 + 0.0005, -71.5 + j * 0.0045 + 0.0005, "2025-02-20", 430, prod="VIIRS_SNPP_SP", frp=12.0 + i + j, ftype=0))

    d4 = TMP_DIR / "p4a"
    orders = {}
    for name, seq in [("nrt_first", [nrt, sp]), ("sp_first", [sp, nrt]), ("same_batch", [nrt + sp])]:
        sub = d4 / name
        if sub.exists():
            shutil.rmtree(sub)
        pipe = HumoPipeline(Settings(database_url=f"sqlite:///{sub / 'db.sqlite'}", data_dir=sub / "platform"))
        try:
            for batch in seq:
                pipe._process_normalized_batch(batch, "incremental", ["VIIRS_SNPP_NRT", "VIIRS_SNPP_SP"], "-72,-43,-71,-42")
            ev = [e for e in pipe.repo.load_all_events() if e.lifecycle_status != "merged"]
            orders[name] = {
                "status": "ok",
                "active_detections": sum(e.active_detection_count for e in ev),
                "frp_total": round(sum(e.frp_total_mw for e in ev), 2),
                "superseded_nrt": sum(1 for d in pipe.repo.load_all_detections_ordered() if d.superseded_by is not None),
            }
        except Exception as exc:
            orders[name] = {"status": "crashed", "error_type": type(exc).__name__, "error": str(exc)}

    # P4B: Scalability benchmark N=500 NRT + N=500 SP
    big_nrt = [_det(-42.5 + (k % 50) * 0.005, -71.5 + (k // 50) * 0.005, "2025-02-20", 430, prod="VIIRS_SNPP_NRT", ftype=None) for k in range(500)]
    big_sp = [_det(-42.5 + (k % 50) * 0.005 + 0.0005, -71.5 + (k // 50) * 0.005 + 0.0005, "2025-02-20", 430, prod="VIIRS_SNPP_SP", ftype=0) for k in range(500)]
    t0 = time.time()
    res_500 = deduplicate_and_reconcile(big_sp, existing_uids={r.detection_uid for r in big_nrt}, active_nrt_existing=big_nrt)
    t_500 = round(time.time() - t0, 3)

    # P4C: Provider update revision audit trail check
    d4c = TMP_DIR / "p4c"
    if d4c.exists():
        shutil.rmtree(d4c)
    p4c = HumoPipeline(Settings(database_url=f"sqlite:///{d4c / 'db.sqlite'}", data_dir=d4c / "platform"))
    orig = _det(-42.5, -71.5, "2025-02-20", 430, frp=10.0, conf="l", ftype=0)
    corr = _det(-42.5, -71.5, "2025-02-20", 430, frp=150.0, conf="h", ftype=1)
    p4c._process_normalized_batch([orig], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    p4c._process_normalized_batch([corr], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    stored_det = p4c.repo.load_all_detections_ordered()[0]

    return {
        "p4a_3x3_arrival_order_invariance": orders,
        "p4a_strictly_invariant": orders["nrt_first"] == orders["sp_first"] == orders["same_batch"],
        "p4b_500x500_bipartite_sec": t_500,
        "p4b_500x500_matched": len(res_500.nrt_superseded_pairs),
        "p4c_provider_update_raw_metadata_json": json.loads(stored_det.raw_metadata_json),
        "p4c_prior_frp_10_preserved_in_history": "10.0" in stored_det.raw_metadata_json or "prior" in stored_det.raw_metadata_json,
    }


def probe_5_migration_and_postgis() -> dict:
    # P5A: Test 002_v1_1_0_hardening.sql on a temporary populated clone of `humo` (v1.0.0)
    mig_result = {"clone_created": False, "migration_succeeded": False, "error": None}
    try:
        subprocess.run(
            ["docker", "exec", "humo_postgis", "psql", "-U", "humo", "-d", "postgres", "-c", "DROP DATABASE IF EXISTS humo_p12_mig_test;"],
            check=True, capture_output=True, text=True,
        )
        subprocess.run(
            ["docker", "exec", "humo_postgis", "psql", "-U", "humo", "-d", "postgres", "-c", "CREATE DATABASE humo_p12_mig_test WITH TEMPLATE humo;"],
            check=True, capture_output=True, text=True,
        )
        mig_result["clone_created"] = True
        sql_002 = Path("migrations/002_v1_1_0_hardening.sql").read_text(encoding="utf-8")
        proc = subprocess.run(
            ["docker", "exec", "-i", "humo_postgis", "psql", "-U", "humo", "-d", "humo_p12_mig_test", "-v", "ON_ERROR_STOP=1"],
            input=sql_002, capture_output=True, text=True,
        )
        mig_result["migration_succeeded"] = proc.returncode == 0
        mig_result["error"] = proc.stderr.strip()[:400] if proc.returncode != 0 else None
    finally:
        subprocess.run(
            ["docker", "exec", "humo_postgis", "psql", "-U", "humo", "-d", "postgres", "-c", "DROP DATABASE IF EXISTS humo_p12_mig_test;"],
            capture_output=True, text=True,
        )

    # P5B: Check docker-compose.yml mount
    dc_txt = Path("docker-compose.yml").read_text(encoding="utf-8")
    compose_mounts_002 = "002_v1_1_0_hardening.sql" in dc_txt

    # P5C: PostGIS MULTIPOLYGON EMPTY & GeoParquet covering check
    eng = create_engine("postgresql+psycopg://humo:humo_dev_password@localhost:5433/humo_v1_1_0")
    with eng.connect() as c:
        empty_check = c.execute(text(
            "SELECT COUNT(*) AS n_merged, "
            "SUM(CASE WHEN ST_IsValid(thermal_envelope_geom) THEN 1 ELSE 0 END) AS n_valid, "
            "SUM(CASE WHEN ST_IsEmpty(thermal_envelope_geom) THEN 1 ELSE 0 END) AS n_empty "
            "FROM fire_events WHERE lifecycle_status = 'merged'"
        )).mappings().one()

    pf_ev = pq.read_metadata("data/platform/derived/v1.1.0/fire_events.parquet")
    geo_meta = json.loads(pf_ev.metadata[b"geo"].decode())
    has_covering = bool(geo_meta.get("columns", {}).get("geometry", {}).get("covering"))

    return {
        "p5a_migration_002_on_populated_v1_0_0_clone": mig_result,
        "p5b_docker_compose_mounts_002": compose_mounts_002,
        "p5c_merged_multipolygon_empty_in_postgis": dict(empty_check),
        "p5c_geoparquet_has_covering_bbox": has_covering,
    }


if __name__ == "__main__":
    out = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "probe_1_experiments_a_to_j": probe_1_experiments_a_to_j(),
        "probe_2_adversarial_classification": probe_2_adversarial_classification(),
        "probe_3_adversarial_late_arrival": probe_3_adversarial_late_arrival_and_sync(),
        "probe_4_nrt_sp_and_provider": probe_4_nrt_sp_and_provider_updates(),
        "probe_5_migration_and_postgis": probe_5_migration_and_postgis(),
    }
    (OUT_DIR / "adversarial_verification.json").write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print("Saved adversarial_verification.json")
