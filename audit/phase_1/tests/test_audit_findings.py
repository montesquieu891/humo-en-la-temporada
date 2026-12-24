"""Independent Audit Reproduction Suite for HUMO Phase 1 Confirmed Findings.

Each test reproduces a specific, verified defect in the Phase 1 engine without
modifying any production code, data, or database.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import Transformer
from shapely import transform as shapely_transform, wkt as shapely_wkt

from humo_platform.config import Settings
from humo_platform.engine.associator import associate_detections
from humo_platform.engine.classifier import classify_event_evidence
from humo_platform.engine.geo import compute_thermal_envelope, haversine_km
from humo_platform.ingestion.deduplicator import deduplicate_and_reconcile
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.pipeline import HumoPipeline


def _make_det(
    lat: float,
    lon: float,
    acq_date: str,
    acq_time: int,
    sat: str = "N",
    instr: str = "VIIRS",
    prod: str = "VIIRS_SNPP_SP",
    frp: float = 25.0,
    conf: object = "h",
    scan: float = 0.4,
    track: float = 0.4,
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
    return normalize_firms_dataframe(pd.DataFrame([row]), "audit", "audit.csv", prod)[0]


def test_aud001_villarrica_type0_and_nrt_classified_as_confirmed_wildfire():
    """AUD-001: Villarrica volcanic detections without type=1 (SP type=0 or NRT) become confirmed_wildfire."""
    df_vil = pd.read_csv("data/raw/firms_crudo_sp_norte2.csv")
    vil_type1 = df_vil[df_vil["type"] == 1].head(10).drop(columns=["type"]).copy()
    nrt_recs = normalize_firms_dataframe(vil_type1, "r1", "vil_nrt.csv", "VIIRS_SNPP_NRT")
    res = associate_detections(nrt_recs)
    assert any(e.evidence_tier == "confirmed_wildfire" for e in res.events)

    # Also verify historical v1.0.0 already contains confirmed_wildfire events at Villarrica crater (<3 km)
    ev = gpd.read_parquet("data/platform/derived/v1.0.0/fire_events.parquet")
    near_vil = [
        e for _, e in ev.iterrows()
        if haversine_km(float(e["centroid_lat"]), float(e["centroid_lon"]), -39.420, -71.939) <= 3.0
        and e["evidence_tier"] == "confirmed_wildfire"
    ]
    assert len(near_vil) == 5


def test_aud002_multipolygon_falls_back_to_inflated_convex_hull_mismatching_area():
    """AUD-002: Disconnected footprints trigger convex hull polygon whose area >> reported thermal_envelope_km2."""
    pts = [(-42.500, -71.500, 0.375), (-42.540, -71.500, 0.375)]  # ~4.45 km apart
    wkt_poly, reported_km2 = compute_thermal_envelope(pts)
    poly = shapely_wkt.loads(wkt_poly)
    to_utm = Transformer.from_crs("EPSG:4326", "EPSG:32719", always_xy=True)
    stored_km2 = shapely_transform(poly, lambda c: np.column_stack(to_utm.transform(c[:, 0], c[:, 1]))).area / 1e6
    assert stored_km2 > reported_km2 * 4.0


def test_aud002b_viirs_nadir_buffer_radius_floor_inflates_area_3x():
    """AUD-002b: max(radius_km, 0.375) treats VIIRS 375m pixel width as radius, inflating area 3.12x."""
    _, env_km2 = compute_thermal_envelope([(-42.5, -71.5, 0.1875)])
    true_pixel_km2 = 0.375 * 0.375  # 0.140625 km2
    assert env_km2 / true_pixel_km2 > 3.1


def test_aud003_late_arriving_detection_creates_zombie_event_and_dangling_fk(tmp_path: Path):
    """AUD-003: Ingesting Day 2 then Day 1 leaves Day 2 event as a zombie row in DB and dangling FK in Parquet."""
    pipe = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'db.sqlite'}", data_dir=tmp_path / "platform"))
    d2 = _make_det(-42.905, -71.605, "2025-02-21", 430, frp=35.0)
    d1 = _make_det(-42.900, -71.600, "2025-02-20", 430, frp=25.0)

    pipe._process_normalized_batch([d2], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42", export_version="late1")
    e2_id = pipe.repo.load_all_events()[0].event_id

    pipe._process_normalized_batch([d1], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42", export_version="late2")
    db_events = pipe.repo.load_all_events()
    pq_events = gpd.read_parquet(tmp_path / "platform" / "derived" / "vlate2" / "fire_events.parquet")
    pq_links = pd.read_parquet(tmp_path / "platform" / "derived" / "vlate2" / "event_detection_links.parquet")

    assert len(db_events) == 2  # Zombie E2 remains in DB!
    assert len(pq_events) == 1  # E2 absent from Parquet!
    assert e2_id in set(pq_links["initial_event_id"])
    assert e2_id not in set(pq_events["event_id"])  # Dangling FK!


def test_aud004_single_overpass_crossing_10min_bucket_becomes_confirmed_wildfire():
    """AUD-004: Two pixels 1 minute apart in the same overpass (05:39 & 05:40) yield overpass_count=2 -> confirmed_wildfire."""
    d1 = _make_det(-42.500, -71.500, "2025-02-20", 539, frp=5.0, conf="n")
    d2 = _make_det(-42.503, -71.500, "2025-02-20", 540, frp=5.0, conf="n")
    res = associate_detections([d1, d2])
    assert res.events[0].overpass_count == 2
    assert res.events[0].evidence_tier == "confirmed_wildfire"


def test_aud005_nrt_sp_reconciliation_one_to_many_pixel_loss_and_reverse_order():
    """AUD-005: 1 SP pixel supersedes 3 NRT pixels (1-to-many loss), and reverse arrival fails to supersede."""
    nrt = [
        _make_det(-42.900, -71.600, "2025-02-20", 430, prod="VIIRS_SNPP_NRT", frp=20.0, ftype=None),
        _make_det(-42.903, -71.600, "2025-02-20", 430, prod="VIIRS_SNPP_NRT", frp=45.0, ftype=None),
        _make_det(-42.900, -71.604, "2025-02-20", 430, prod="VIIRS_SNPP_NRT", frp=35.0, ftype=None),
    ]
    sp = [_make_det(-42.9015, -71.6015, "2025-02-20", 430, prod="VIIRS_SNPP_SP", frp=30.0, ftype=0)]
    res_1to3 = deduplicate_and_reconcile(sp, existing_uids={r.detection_uid for r in nrt}, active_nrt_existing=nrt)
    assert len(res_1to3.nrt_superseded_pairs) == 3

    nrt_fresh = [_make_det(-42.900, -71.600, "2025-02-20", 430, prod="VIIRS_SNPP_NRT", frp=20.0, ftype=None)]
    res_rev = deduplicate_and_reconcile(nrt_fresh, existing_uids={sp[0].detection_uid}, active_nrt_existing=[])
    assert len(res_rev.unique_new) == 1
    assert res_rev.unique_new[0].superseded_by is None


def test_aud006_event_wide_last_seen_absorbs_unrelated_ignition_near_old_pixel():
    """AUD-006: Fire advances 20 km over 20 days; Day-21 ignition 3 km from Day-0 pixel (23 km from front) is absorbed."""
    base = datetime(2025, 2, 1, 5, 0, tzinfo=timezone.utc)
    dets = []
    for day in range(21):
        dt = base + timedelta(days=day)
        dets.append(_make_det(-42.500 + day / 111.195, -71.500, dt.strftime("%Y-%m-%d"), 500))
    dt21 = base + timedelta(days=21)
    dets.append(_make_det(-42.500 - 3.0 / 111.195, -71.500, dt21.strftime("%Y-%m-%d"), 500))
    res = associate_detections(dets)
    assert len(res.events) == 1


def test_aud006b_transitive_merge_chain_canonical_id_mismatch():
    """AUD-006b: Transitive merge C->B then B->A leaves C.canonical_event_id==B while C's links point to A."""
    dA = _make_det(-42.500, -71.500, "2025-02-01", 400)
    dB = _make_det(-42.550, -71.500, "2025-02-01", 500)
    dC = _make_det(-42.600, -71.500, "2025-02-01", 600)
    dBC = _make_det(-42.575, -71.500, "2025-02-01", 1600)
    dAB = _make_det(-42.525, -71.500, "2025-02-02", 400)
    res = associate_detections([dA, dB, dC, dBC, dAB])
    ev_map = {e.event_id: e for e in res.events}
    lnk_map = {l.detection_uid: l for l in res.links}
    idA = lnk_map[dA.detection_uid].initial_event_id
    idB = lnk_map[dB.detection_uid].initial_event_id
    idC = lnk_map[dC.detection_uid].initial_event_id
    assert ev_map[idC].canonical_event_id == idB
    assert lnk_map[dC.detection_uid].current_event_id == idA


def test_aud006c_merged_child_event_double_counts_in_v1_0_0():
    """AUD-006c: Summing detection_count / frp_total_mw over fire_events double-counts merged child rows."""
    ev = gpd.read_parquet("data/platform/derived/v1.0.0/fire_events.parquet")
    assert int(ev["detection_count"].sum()) > 17672
    assert int(ev[ev["lifecycle_status"] != "merged"]["detection_count"].sum()) == 17672


def test_aud007_modis_confidence_30_49_downgraded_and_nadir_scan_flagged():
    """AUD-007: MODIS confidence 30-49 (NASA nominal) is mapped to 'low', and nadir scan=1.0 triggers off-nadir flag."""
    m = _make_det(-42.9, -71.6, "2025-02-20", 1415, sat="Terra", instr="MODIS", prod="MODIS_SP", conf=45, scan=1.0, track=1.0)
    assert m.confidence_tier == "low"
    cls = classify_event_evidence([m])
    assert "high_off_nadir_scan_angle_pixel_growth" in cls.uncertainty_flags


def test_aud008_provider_correction_silently_dropped_or_duplicated(tmp_path: Path):
    """AUD-008: Re-ingesting corrected FRP/type on same UID is silently ignored; 1.1m shift creates duplicate."""
    pipe = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'db.sqlite'}", data_dir=tmp_path / "platform"))
    orig = _make_det(-42.50000, -71.50000, "2025-02-20", 430, frp=10.0, conf="l", ftype=0)
    corr = _make_det(-42.50000, -71.50000, "2025-02-20", 430, frp=150.0, conf="h", ftype=1)
    shift = _make_det(-42.50001, -71.50000, "2025-02-20", 430, frp=150.0, conf="h", ftype=1)

    pipe._process_normalized_batch([orig], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    r_corr = pipe._process_normalized_batch([corr], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    assert r_corr["records_inserted"] == 0
    assert pipe.repo.load_all_detections_ordered()[0].frp_mw == 10.0

    r_shift = pipe._process_normalized_batch([shift], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    assert r_shift["records_inserted"] == 1
    assert len(pipe.repo.load_all_detections_ordered()) == 2
