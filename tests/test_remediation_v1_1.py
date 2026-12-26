"""Comprehensive regression & property-based tests for HUMO Phase 1.1 (AUD-001 to AUD-015)."""
from __future__ import annotations

import glob
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings as hyp_settings, strategies as st
from pyproj import Transformer
from shapely import transform as shapely_transform, wkt as shapely_wkt

from humo_platform.config import Settings
from humo_platform.engine.associator import associate_detections
from humo_platform.engine.classifier import classify_event_evidence, count_independent_overpasses
from humo_platform.engine.geo import choose_local_utm_epsg, compute_thermal_envelope, haversine_km
from humo_platform.ingestion.deduplicator import deduplicate_and_reconcile
from humo_platform.ingestion.normalizer import canonicalize_satellite, normalize_firms_dataframe
from humo_platform.models.domain import ExternalEvidenceRecord
from humo_platform.pipeline import HumoPipeline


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
    return normalize_firms_dataframe(pd.DataFrame([row]), "t", "test.csv", prod)[0]


# 1 & 2. Villarrica NRT and SP coherence (AUD-001)
def test_villarrica_nrt_and_sp_both_volcanic_never_confirmed_wildfire():
    if not Path("data/raw/firms_crudo_sp_norte2.csv").exists():
        pytest.skip("data/raw/firms_crudo_sp_norte2.csv is not in Git: restore it with src/respaldo_datos.py (docs/platform/OPERATIONS.md)")
    df_vil = pd.read_csv("data/raw/firms_crudo_sp_norte2.csv")
    vil_raw = df_vil[df_vil["type"] == 1].head(10).copy()

    sp_recs = normalize_firms_dataframe(vil_raw, "r1", "sp.csv", "VIIRS_SNPP_SP")
    nrt_recs = normalize_firms_dataframe(vil_raw.drop(columns=["type"]), "r1", "nrt.csv", "VIIRS_SNPP_NRT")

    res_sp = associate_detections(sp_recs)
    res_nrt = associate_detections(nrt_recs)

    assert len(res_sp.events) == len(res_nrt.events)
    for ev in res_sp.events + res_nrt.events:
        assert ev.evidence_tier == "volcanic_or_persistent_source"
        assert ev.external_confirmation_status == "unverified"


# 3. External confirmation gate (AUD-010)
def test_external_confirmation_required_for_externally_confirmed_wildfire():
    dets = [
        _det(-42.900, -71.600, "2025-02-20", 430, frp=45.0),
        _det(-42.901, -71.601, "2025-02-20", 1730, frp=55.0),
    ]
    res_unverified = associate_detections(dets)
    ev = res_unverified.events[0]
    assert ev.evidence_tier == "probable_wildfire"
    assert ev.external_confirmation_status == "unverified"
    assert "no_external_wildfire_confirmation" in json.loads(ev.uncertainty_flags_json)

    ext = ExternalEvidenceRecord(
        source_agency="APN-PN-Los-Alerces",
        record_id="PARTE-2025-042",
        evidence_type="official_incident_report",
        verified_at_utc=datetime(2025, 2, 21, 12, 0, tzinfo=timezone.utc),
        status="confirmed",
    )
    # v1.3.1: a bare claim no longer confirms; it needs a verified, archived and matching document.
    res_claim = associate_detections(dets, external_evidence_by_event={ev.event_id: [ext]})
    assert res_claim.events[0].external_confirmation_status == "unverified"
    ext = ext.model_copy(update=dict(
        verification_class="verified_primary_source", source_url="https://example.org/parte-042.pdf",
        archive_sha256="0" * 64, temporal_match=True, spatial_match=True, phenomenon_label="wildfire",
    ))
    res_verified = associate_detections(dets, external_evidence_by_event={ev.event_id: [ext]})
    assert res_verified.events[0].evidence_tier == "externally_confirmed_wildfire"
    assert res_verified.events[0].external_confirmation_status == "externally_confirmed"


# 4. Two nearby independent fires stay separate even with off-nadir MODIS
def test_two_independent_nearby_fires_with_offnadir_modis_stay_separate():
    dlat = 4.3 / 111.195
    f1 = _det(-42.500, -71.500, "2025-02-20", 430, frp=30.0)
    f2 = _det(-42.500 + dlat, -71.500, "2025-02-20", 430, frp=30.0)
    f2_modis = _det(
        -42.500 + dlat, -71.500, "2025-02-20", 1415,
        sat="Terra", instr="MODIS", prod="MODIS_SP", conf=85, scan=2.5, track=1.5, frp=50.0,
    )
    res = associate_detections([f1, f2, f2_modis])
    assert sum(1 for e in res.events if e.lifecycle_status != "merged") == 2
    assert len(res.merges) == 0


# 5. Single overpass crossing 10-min bucket or UTC midnight (AUD-004)
def test_single_overpass_crossing_10min_bucket_and_utc_midnight_counts_as_one():
    p1 = _det(-42.500, -71.500, "2025-02-20", 539, frp=5.0, conf="n")
    p2 = _det(-42.503, -71.500, "2025-02-20", 540, frp=5.0, conf="n")
    r_10m = associate_detections([p1, p2])
    assert r_10m.events[0].overpass_count == 1
    assert r_10m.events[0].evidence_tier == "suspected_wildfire"

    m1 = _det(-42.500, -71.500, "2025-02-20", 2359, frp=5.0, conf="n")
    m2 = _det(-42.503, -71.500, "2025-02-21", 0, frp=5.0, conf="n")
    r_mid = associate_detections([m1, m2])
    assert r_mid.events[0].overpass_count == 1


# 6. Out-of-order late detections: zero zombie rows, zero dangling FKs (AUD-003)
def test_late_arriving_detection_reconciles_without_zombies_or_dangling_fks(tmp_path: Path):
    pipe = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'db.sqlite'}", data_dir=tmp_path / "platform"))
    d2 = _det(-42.905, -71.605, "2025-02-21", 430, frp=35.0)
    d1 = _det(-42.900, -71.600, "2025-02-20", 430, frp=25.0)

    pipe._process_normalized_batch([d2], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42", export_version="l1")
    e2_id = pipe.repo.load_all_events()[0].event_id

    pipe._process_normalized_batch([d1], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42", export_version="l2")
    db_events = pipe.repo.load_all_events()
    canon_events = [e for e in db_events if e.lifecycle_status != "merged"]
    merged_events = [e for e in db_events if e.lifecycle_status == "merged"]
    assert len(canon_events) == 1
    assert len(merged_events) == 1
    assert merged_events[0].event_id == e2_id
    assert merged_events[0].canonical_event_id == canon_events[0].event_id
    assert merged_events[0].active_detection_count == 0
    assert merged_events[0].frp_total_mw == 0.0

    # GeoParquet FK integrity
    pq_events = gpd.read_parquet(tmp_path / "platform" / "derived" / "vl2" / "fire_events.parquet")
    pq_links = pd.read_parquet(tmp_path / "platform" / "derived" / "vl2" / "event_detection_links.parquet")
    ev_ids = set(pq_events["event_id"])
    assert set(pq_links["initial_event_id"]).issubset(ev_ids)
    assert set(pq_links["current_event_id"]).issubset(ev_ids)


# 7. NRT <-> SP reconciliation in both orders, 1-to-1, and alias normalization (AUD-005)
def test_nrt_sp_reconciliation_symmetric_one_to_one_and_aliases():
    nrt_grid = [
        _det(-42.900, -71.600, "2025-02-20", 430, sat="NOAA-20", prod="VIIRS_NOAA20_NRT", frp=20.0, ftype=None),
        _det(-42.903, -71.600, "2025-02-20", 430, sat="NOAA-20", prod="VIIRS_NOAA20_NRT", frp=45.0, ftype=None),
        _det(-42.900, -71.604, "2025-02-20", 430, sat="NOAA-20", prod="VIIRS_NOAA20_NRT", frp=35.0, ftype=None),
    ]
    sp_one = [_det(-42.9015, -71.6015, "2025-02-20", 430, sat="N20", prod="VIIRS_NOAA20_SP", frp=30.0, ftype=0)]

    assert canonicalize_satellite("NOAA-20") == canonicalize_satellite("N20") == "NOAA-20"
    res_1to1 = deduplicate_and_reconcile(
        sp_one, existing_uids={r.detection_uid for r in nrt_grid}, active_nrt_existing=nrt_grid
    )
    assert len(res_1to1.nrt_superseded_pairs) == 1  # Strictly 1-to-1, NOT 3!

    # Reverse order: SP already in DB, late NRT arrives
    nrt_single = [_det(-42.9016, -71.6016, "2025-02-20", 430, sat="NOAA-20", prod="VIIRS_NOAA20_NRT", frp=20.0, ftype=None)]
    res_rev = deduplicate_and_reconcile(
        nrt_single, existing_uids={sp_one[0].detection_uid}, active_sp_existing=sp_one
    )
    assert len(res_rev.nrt_superseded_pairs) == 1
    assert res_rev.unique_new[0].superseded_by == sp_one[0].detection_uid


# 8. Transitive merges C -> B then B -> A (AUD-006b) & zero double counting (AUD-006c)
def test_transitive_merge_closure_and_zero_double_counting(tmp_path: Path):
    pipe = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'db.sqlite'}", data_dir=tmp_path / "platform"))
    dA = _det(-42.500, -71.500, "2025-02-01", 400, frp=10.0)
    dB = _det(-42.550, -71.500, "2025-02-01", 500, frp=20.0)
    dC = _det(-42.600, -71.500, "2025-02-01", 600, frp=30.0)
    dBC = _det(-42.575, -71.500, "2025-02-01", 1600, frp=40.0)
    dAB = _det(-42.525, -71.500, "2025-02-02", 400, frp=50.0)
    pipe._process_normalized_batch([dA, dB, dC, dBC, dAB], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")

    events = pipe.repo.load_all_events()
    links = pipe.repo.load_all_links()
    ev_map = {e.event_id: e for e in events}
    idA = links[dA.detection_uid].initial_event_id
    idC = links[dC.detection_uid].initial_event_id

    assert ev_map[idC].canonical_event_id == idA
    assert links[dC.detection_uid].current_event_id == idA
    assert sum(e.detection_count for e in events) == 5
    assert sum(e.frp_total_mw for e in events) == 150.0

    card_c = pipe.repo.explain_event(idC)
    assert card_c is not None
    assert card_c["observations"]["pre_merge_detection_count"] == 1
    assert len(card_c["how_it_was_linked"]["sample_detections"]) == 1


# 8b. Event-wide last_seen_utc must NOT absorb unrelated ignition near old burned-out pixel (AUD-006)
def test_per_detection_temporal_gating_prevents_old_pixel_absorption():
    base = datetime(2025, 2, 1, 5, 0, tzinfo=timezone.utc)
    dets = []
    for day in range(21):
        dt = base + timedelta(days=day)
        dets.append(_det(-42.500 + day / 111.195, -71.500, dt.strftime("%Y-%m-%d"), 500))
    dt21 = base + timedelta(days=21)
    dets.append(_det(-42.500 - 3.0 / 111.195, -71.500, dt21.strftime("%Y-%m-%d"), 500))
    res = associate_detections(dets)
    assert sum(1 for e in res.events if e.lifecycle_status != "merged") == 2


# 9. Discontinuous MultiPolygon geometry matches reported area (AUD-002)
def test_discontinuous_multipolygon_area_matches_reported_area():
    pts = [(-42.500, -71.500, 0.2116), (-42.540, -71.500, 0.2116)]
    wkt_poly, reported_km2, epsg = compute_thermal_envelope(pts)
    geom = shapely_wkt.loads(wkt_poly)
    assert geom.geom_type == "MultiPolygon"
    assert len(geom.geoms) == 2
    to_utm = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)
    stored_km2 = shapely_transform(geom, lambda c: np.column_stack(to_utm.transform(c[:, 0], c[:, 1]))).area / 1e6
    assert abs(stored_km2 - reported_km2) / reported_km2 < 0.005


# 10 & 11. MODIS confidence tiers, nadir scan, and VIIRS nadir equal-area footprint (AUD-007, AUD-009)
def test_modis_confidence_and_viirs_nadir_footprint_accuracy():
    m_low = _det(-42.9, -71.6, "2025-02-20", 1415, sat="Terra", instr="MODIS", prod="MODIS_SP", conf=25, scan=1.0, track=1.0)
    m_nom = _det(-42.9, -71.6, "2025-02-20", 1415, sat="Terra", instr="MODIS", prod="MODIS_SP", conf=35, scan=1.0, track=1.0)
    m_high = _det(-42.9, -71.6, "2025-02-20", 1415, sat="Terra", instr="MODIS", prod="MODIS_SP", conf=85, scan=1.0, track=1.0)
    assert m_low.confidence_tier == "low"
    assert m_nom.confidence_tier == "nominal"
    assert m_high.confidence_tier == "high"
    cls = classify_event_evidence([m_nom])
    assert "high_off_nadir_scan_angle_pixel_growth" not in cls.uncertainty_flags

    v_nadir = _det(-42.5, -71.5, "2025-02-20", 430, scan=0.375, track=0.375)
    _, env_km2, _ = compute_thermal_envelope([(-42.5, -71.5, v_nadir.footprint_radius_km)])
    assert 0.135 <= env_km2 <= 0.145  # True 0.375*0.375 = 0.1406 km2


# 12 & 13. Real multisensor pilot CSVs + deterministic content_sha256 & zero snapshot bloat (AUD-011)
def test_multisensor_pilot_and_deterministic_content_sha256(tmp_path: Path):
    pilot_files = sorted(glob.glob("data/platform/raw/multisensor_pilot_2025/*.csv"))
    if not pilot_files:
        pytest.skip("multisensor_pilot_2025 is not in Git: restore it with src/respaldo_datos.py (docs/platform/OPERATIONS.md)")
    assert len(pilot_files) == 4
    recs = []
    for p in pilot_files:
        df = pd.read_csv(p)
        src = Path(p).name.split("_2025")[0]
        recs.extend(normalize_firms_dataframe(df, "p1", p, src))

    p1 = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'p1.db'}", data_dir=tmp_path / "d1"))
    p1._process_normalized_batch(recs, "multisensor_pilot", ["ALL"], "-72,-43.3,-71,-42.6", export_version="p1")
    # Second idempotent run must NOT duplicate snapshots
    from sqlalchemy import select, func
    from humo_platform.models.orm import EventSnapshotORM
    with p1.repo.SessionLocal() as s:
        snaps1 = s.scalar(select(func.count()).select_from(EventSnapshotORM))
    p1._process_normalized_batch(recs, "multisensor_pilot", ["ALL"], "-72,-43.3,-71,-42.6")
    with p1.repo.SessionLocal() as s:
        snaps2 = s.scalar(select(func.count()).select_from(EventSnapshotORM))
    assert snaps1 == snaps2

    # Clean second DB produces identical content_sha256
    p2 = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'p2.db'}", data_dir=tmp_path / "d2"))
    p2._process_normalized_batch(recs, "multisensor_pilot", ["ALL"], "-72,-43.3,-71,-42.6", export_version="p2")
    m1 = json.loads((tmp_path / "d1" / "derived" / "vp1" / "manifest.json").read_text(encoding="utf-8"))
    m2 = json.loads((tmp_path / "d2" / "derived" / "vp2" / "manifest.json").read_text(encoding="utf-8"))
    for fname in m1["files"]:
        assert m1["files"][fname]["content_sha256"] == m2["files"][fname]["content_sha256"]


# 14. Provider attribute correction updates existing detection without duplication (AUD-008)
def test_provider_correction_updates_attributes_without_duplication(tmp_path: Path):
    pipe = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'db.sqlite'}", data_dir=tmp_path / "platform"))
    orig = _det(-42.5, -71.5, "2025-02-20", 430, frp=10.0, conf="l", ftype=0)
    corr = _det(-42.5, -71.5, "2025-02-20", 430, frp=150.0, conf="h", ftype=1)
    r1 = pipe._process_normalized_batch([orig], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    r2 = pipe._process_normalized_batch([corr], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    assert r1["records_inserted"] == 1
    assert r2["records_inserted"] == 0
    assert r2["records_updated"] == 1
    dets = pipe.repo.load_all_detections_ordered()
    assert len(dets) == 1
    assert dets[0].frp_mw == 150.0
    assert dets[0].firms_type == 1


# 15. Antimeridian & UTM zone selection (AUD-013)
def test_antimeridian_circular_centroid_and_utm_zone():
    assert choose_local_utm_epsg(-42.9, -72.2) == 32718
    assert choose_local_utm_epsg(-42.9, -71.5) == 32719
    a1 = _det(-17.0, 179.99, "2025-02-20", 430)
    a2 = _det(-17.0, -179.99, "2025-02-20", 1730)
    res = associate_detections([a1, a2])
    assert abs(res.events[0].centroid_lon) > 179.0


# 16. Property-based test (Hypothesis): arrival-order invariance & zero double-counting
@hyp_settings(max_examples=15, deadline=None)
@given(
    offsets=st.lists(
        st.tuples(
            st.floats(min_value=-0.04, max_value=0.04),
            st.floats(min_value=-0.04, max_value=0.04),
            st.integers(min_value=0, max_value=72),
            st.floats(min_value=1.0, max_value=100.0),
        ),
        min_size=1,
        max_size=8,
    )
)
def test_property_zero_double_counting_and_fk_integrity(offsets):
    base = datetime(2025, 2, 1, 4, 0, tzinfo=timezone.utc)
    dets = []
    for idx, (dlat, dlon, dh, frp) in enumerate(offsets):
        dt = base + timedelta(hours=dh, minutes=idx)
        dets.append(
            _det(
                round(-42.5 + dlat, 5),
                round(-71.5 + dlon, 5),
                dt.strftime("%Y-%m-%d"),
                int(dt.strftime("%H%M")),
                frp=round(frp, 2),
            )
        )
    res = associate_detections(dets)
    ev_ids = {e.event_id for e in res.events}
    # Referential integrity
    assert all(l.initial_event_id in ev_ids and l.current_event_id in ev_ids for l in res.links)
    # Zero double counting
    assert sum(e.detection_count for e in res.events) == len({d.detection_uid for d in dets})
    assert abs(sum(e.frp_total_mw for e in res.events) - sum(d.frp_mw for d in {x.detection_uid: x for x in dets}.values())) < 0.1
