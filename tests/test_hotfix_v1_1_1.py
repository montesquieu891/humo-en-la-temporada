"""Comprehensive regression tests for HUMO Phase 1.1.1 (VER-001 through VER-007)."""
from __future__ import annotations

import glob
import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from humo_platform.config import Settings
from humo_platform.engine.associator import associate_detections
from humo_platform.engine.classifier import classify_event_evidence
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.pipeline import HumoPipeline
from humo_platform.storage.repository import reconstruct_detection_state
from humo_platform.time_utils import UTCDateTime, ensure_utc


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
        "bright_ti4": 335.0,
        "bright_ti5": 290.0,
    }
    if ftype is not None:
        row["type"] = ftype
    return normalize_firms_dataframe(pd.DataFrame([row]), "p111", "hotfix.csv", prod)[0]


# --------------------------------------------------------------------------- VER-001
def test_ver001_sqlite_nrt_sp_both_orders_equivalent_and_aware_utc(tmp_path: Path):
    nrt1 = _det(-42.5000, -71.5000, "2025-02-20", 430, prod="VIIRS_SNPP_NRT", frp=20.0, ftype=None)
    sp1 = _det(-42.5005, -71.5005, "2025-02-20", 430, prod="VIIRS_SNPP_SP", frp=22.0, ftype=0)

    p_nrt_first = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'nrt_first.db'}", data_dir=tmp_path / "d1"))
    p_nrt_first._process_normalized_batch([nrt1], "incremental", ["VIIRS_SNPP_NRT"], "-72,-43,-71,-42")
    r_nrt_sp = p_nrt_first._process_normalized_batch([sp1], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")

    nrt2 = _det(-42.5000, -71.5000, "2025-02-20", 430, prod="VIIRS_SNPP_NRT", frp=20.0, ftype=None)
    sp2 = _det(-42.5005, -71.5005, "2025-02-20", 430, prod="VIIRS_SNPP_SP", frp=22.0, ftype=0)
    p_sp_first = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'sp_first.db'}", data_dir=tmp_path / "d2"))
    p_sp_first._process_normalized_batch([sp2], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    r_sp_nrt = p_sp_first._process_normalized_batch([nrt2], "incremental", ["VIIRS_SNPP_NRT"], "-72,-43,-71,-42")

    assert r_nrt_sp["records_superseded_nrt"] == 1
    assert r_nrt_sp["events_canonical"] == r_sp_nrt["events_canonical"] == 1

    d_a = p_nrt_first.repo.load_all_detections_ordered()
    d_b = p_sp_first.repo.load_all_detections_ordered()
    assert len(d_a) == len(d_b) == 2
    for row in d_a + d_b:
        assert row.acq_datetime_utc.tzinfo == timezone.utc
        assert row.ingested_at_utc.tzinfo == timezone.utc

    sup_a = [r for r in d_a if r.processing_tier == "NRT"][0].superseded_by
    sup_b = [r for r in d_b if r.processing_tier == "NRT"][0].superseded_by
    assert sup_a == sup_b == sp1.detection_uid
    ev_a = [e for e in p_nrt_first.repo.load_all_events() if e.lifecycle_status != "merged"][0]
    ev_b = [e for e in p_sp_first.repo.load_all_events() if e.lifecycle_status != "merged"][0]
    assert ev_a.active_detection_count == ev_b.active_detection_count == 1
    assert ev_a.frp_total_mw == ev_b.frp_total_mw == 22.0
    assert ev_a.evidence_tier == ev_b.evidence_tier


def test_ver001_naive_datetime_rejected_and_offset_normalized_to_utc(tmp_path: Path):
    naive = datetime(2025, 2, 20, 4, 30)
    with pytest.raises(ValueError, match="Naive datetime rejected"):
        ensure_utc(naive)

    tz_m3 = timezone(timedelta(hours=-3))
    aware_m3 = datetime(2025, 2, 20, 1, 30, tzinfo=tz_m3)
    assert ensure_utc(aware_m3) == datetime(2025, 2, 20, 4, 30, tzinfo=timezone.utc)

    base_det = _det(-42.5, -71.5, "2025-02-20", 430)
    with pytest.raises(ValidationError, match="Naive datetime rejected"):
        base_det.model_copy(update={"acq_datetime_utc": naive}, deep=True)
        from humo_platform.models.domain import DetectionRecord
        DetectionRecord(**{**base_det.model_dump(), "acq_datetime_utc": naive})

    # UTCDateTime TypeDecorator roundtrip on SQLite
    eng = create_engine(f"sqlite:///{tmp_path / 'tz.db'}", future=True)
    with eng.begin() as conn:
        conn.execute(text("CREATE TABLE tz_test (id INTEGER PRIMARY KEY, dt DATETIME NOT NULL)"))
        with pytest.raises(ValueError, match="Naive datetime rejected"):
            conn.execute(
                text("INSERT INTO tz_test (id, dt) VALUES (:id, :dt)").bindparams(
                    id=1, dt=UTCDateTime().process_bind_param(naive, eng.dialect)
                )
            )
        bound = UTCDateTime().process_bind_param(aware_m3, eng.dialect)
        conn.execute(text("INSERT INTO tz_test (id, dt) VALUES (:id, :dt)"), {"id": 1, "dt": bound})
        raw_val = conn.execute(text("SELECT dt FROM tz_test WHERE id = 1")).scalar_one()
        dt_parsed = datetime.fromisoformat(raw_val) if isinstance(raw_val, str) else raw_val
        restored = UTCDateTime().process_result_value(dt_parsed, eng.dialect)
        assert restored == datetime(2025, 2, 20, 4, 30, tzinfo=timezone.utc)


@pytest.mark.skipif(not os.getenv("HUMO_TEST_POSTGIS_URL"), reason="HUMO_TEST_POSTGIS_URL not set")
def test_ver001_postgres_utc_roundtrip():
    eng = create_engine(os.environ["HUMO_TEST_POSTGIS_URL"], future=True)
    tz_m3 = timezone(timedelta(hours=-3))
    aware_m3 = datetime(2025, 2, 20, 1, 30, tzinfo=tz_m3)
    with eng.begin() as conn:
        conn.execute(text("CREATE TEMP TABLE tz_pg_test (id INT, dt TIMESTAMPTZ NOT NULL) ON COMMIT DROP"))
        bound = UTCDateTime().process_bind_param(aware_m3, eng.dialect)
        conn.execute(text("INSERT INTO tz_pg_test (id, dt) VALUES (1, :dt)"), {"dt": bound})
        got = conn.execute(text("SELECT dt FROM tz_pg_test WHERE id = 1")).scalar_one()
        restored = UTCDateTime().process_result_value(got, eng.dialect)
        assert restored == datetime(2025, 2, 20, 4, 30, tzinfo=timezone.utc)


# --------------------------------------------------------------------------- VER-002
@pytest.mark.skipif(not os.getenv("HUMO_TEST_POSTGIS_URL"), reason="HUMO_TEST_POSTGIS_URL not set")
def test_ver002_migration_002_compatible_with_populated_v1_0_0_and_idempotent():
    url = make_url(os.environ["HUMO_TEST_POSTGIS_URL"])
    admin_url = url.set(database="postgres")
    temp_db = "humo_p111_test_mig_v100"
    admin_eng = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    sql_002 = Path("migrations/002_v1_1_0_hardening.sql").read_text(encoding="utf-8")

    try:
        with admin_eng.connect() as conn:
            conn.execute(text(f"DROP DATABASE IF EXISTS {temp_db}"))
            conn.execute(text(f"CREATE DATABASE {temp_db} WITH TEMPLATE humo"))
        temp_eng = create_engine(url.set(database=temp_db), isolation_level="AUTOCOMMIT", future=True)
        with temp_eng.connect() as conn:
            raw_conn = conn.connection.driver_connection
            with raw_conn.cursor() as cur:
                cur.execute(sql_002)
                cur.execute(sql_002)  # Idempotent re-run
            n_events = conn.execute(text("SELECT COUNT(*) FROM fire_events")).scalar_one()
            n_legacy_confirmed = conn.execute(
                text("SELECT COUNT(*) FROM fire_events WHERE evidence_tier = 'confirmed_wildfire'")
            ).scalar_one()
            n_rationale = conn.execute(
                text("SELECT COUNT(*) FROM fire_events WHERE classification_rationale_json LIKE '%migrated_from_schema%'")
            ).scalar_one()
            assert n_events == 158
            assert n_legacy_confirmed == 0
            assert n_rationale == 158
        temp_eng.dispose()
    finally:
        with admin_eng.connect() as conn:
            conn.execute(text(f"DROP DATABASE IF EXISTS {temp_db}"))
        admin_eng.dispose()


# --------------------------------------------------------------------------- VER-003
def test_ver003_late_arrival_merged_at_utc_db_geoparquet_parity(tmp_path: Path):
    pipe = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'db.sqlite'}", data_dir=tmp_path / "platform"))
    d2 = _det(-42.905, -71.605, "2025-02-21", 430)
    d1 = _det(-42.900, -71.600, "2025-02-20", 430)
    d10 = _det(-41.500, -71.200, "2025-03-02", 430)

    pipe._process_normalized_batch([d2], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    pipe._process_normalized_batch([d1], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    pipe._process_normalized_batch([d10], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42", export_version="sync")

    db_merges = pipe.repo.load_all_merges()
    assert len(db_merges) == 1
    db_merged_at = db_merges[0].merged_at_utc.isoformat()
    pq_merges = pd.read_parquet(tmp_path / "platform" / "derived" / "vsync" / "event_merges.parquet")
    assert len(pq_merges) == 1
    pq_merged_at = pd.Timestamp(pq_merges.iloc[0]["merged_at_utc"]).tz_convert("UTC").isoformat()
    assert db_merged_at == pq_merged_at == "2025-02-21T04:30:00+00:00"


def test_ver003_reverse_3day_chain_no_duplicate_merges_and_transitive_closure(tmp_path: Path):
    pipe = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'db3.sqlite'}", data_dir=tmp_path / "platform"))
    d3 = _det(-42.910, -71.610, "2025-02-22", 430)
    d2 = _det(-42.905, -71.605, "2025-02-21", 430)
    d1 = _det(-42.900, -71.600, "2025-02-20", 430)

    pipe._process_normalized_batch([d3], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    pipe._process_normalized_batch([d2], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    pipe._process_normalized_batch([d1], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42", export_version="rev3")

    db_merges = pipe.repo.load_all_merges()
    pq_merges = pd.read_parquet(tmp_path / "platform" / "derived" / "vrev3" / "event_merges.parquet")
    assert len(db_merges) == len(pq_merges) == 2

    events = {e.event_id: e for e in pipe.repo.load_all_events()}
    links = pipe.repo.load_all_links()
    id1 = links[d1.detection_uid].initial_event_id
    id3 = links[d3.detection_uid].initial_event_id
    assert events[id3].canonical_event_id == id1
    assert links[d3.detection_uid].current_event_id == id1


# --------------------------------------------------------------------------- VER-004
def test_ver004_volcanic_persistence_villarrica_sp_and_nrt():
    vil_sp = [_det(-39.420, -71.939, f"2025-02-0{1+i}", 500, ftype=1) for i in range(4)]
    vil_nrt = [_det(-39.420, -71.939, f"2025-02-0{1+i}", 500, prod="VIIRS_SNPP_NRT", ftype=None) for i in range(4)]
    r_sp = associate_detections(vil_sp)
    r_nrt = associate_detections(vil_nrt)
    assert len(r_sp.events) == len(r_nrt.events) == 1
    assert r_sp.events[0].evidence_tier == r_nrt.events[0].evidence_tier == "volcanic_or_persistent_source"


def test_ver004_independent_nearby_wildfire_not_absorbed_and_not_confirmed():
    vil = [_det(-39.420, -71.939, f"2025-02-0{1+i}", 500, ftype=1) for i in range(6)]
    wf = [_det(-39.420 - (3.3 + d * 1.2) / 111.195, -71.939, f"2025-02-0{2+d}", 600, ftype=0, frp=80.0) for d in range(4)]
    res = associate_detections(vil + wf)
    canon = [e for e in res.events if e.lifecycle_status != "merged"]
    assert len(canon) == 2
    tiers = sorted(e.evidence_tier for e in canon)
    assert tiers == ["probable_wildfire", "volcanic_or_persistent_source"]
    wf_ev = [e for e in canon if e.evidence_tier == "probable_wildfire"][0]
    assert wf_ev.external_confirmation_status == "unverified"
    assert "proximity_to_cataloged_volcano_requires_verification" in json.loads(wf_ev.uncertainty_flags_json)


def test_ver004_mixed_volcanic_and_vegetation_detections_unclassified_with_uncertainty():
    # Single mixed batch where 2 detections are inside crater (type=1) and 3 are outside edifice (>3 km, type=0)
    mixed = [
        _det(-39.420, -71.939, "2025-02-01", 500, ftype=1, frp=20.0),
        _det(-39.422, -71.939, "2025-02-01", 1700, ftype=1, frp=25.0),
        _det(-39.420 - 3.5 / 111.195, -71.939, "2025-02-02", 500, ftype=0, frp=60.0),
        _det(-39.420 - 4.8 / 111.195, -71.939, "2025-02-02", 1700, ftype=0, frp=70.0),
        _det(-39.420 - 5.5 / 111.195, -71.939, "2025-02-03", 500, ftype=0, frp=75.0),
    ]
    cls = classify_event_evidence(mixed)
    assert cls.evidence_tier == "unclassified"
    assert cls.classification_rationale["rule_id"] == "R3B_MIXED_VOLCANIC_AND_NON_VOLCANIC_AMBIGUOUS"
    assert "mixed_volcanic_and_vegetation_thermal_signal" in cls.uncertainty_flags


def test_ver004_wildfire_expanding_toward_villarrica_stays_separate_from_crater():
    vil = [_det(-39.420, -71.939, f"2025-02-0{1+i}", 500, ftype=1) for i in range(6)]
    # Wildfire starts 6 km south and expands inward toward 2.2 km from Villarrica
    wf = [
        _det(-39.420 - 6.0 / 111.195, -71.939, "2025-02-02", 600, ftype=0, frp=65.0),
        _det(-39.420 - 4.5 / 111.195, -71.939, "2025-02-03", 600, ftype=0, frp=75.0),
        _det(-39.420 - 3.2 / 111.195, -71.939, "2025-02-04", 600, ftype=0, frp=85.0),
        _det(-39.420 - 2.2 / 111.195, -71.939, "2025-02-05", 600, ftype=0, frp=90.0),
    ]
    res = associate_detections(vil + wf)
    canon = [e for e in res.events if e.lifecycle_status != "merged"]
    assert len(canon) == 2
    assert len(res.merges) == 0


# --------------------------------------------------------------------------- VER-005
def test_ver005_provider_updates_preserve_revision_history_and_reconstruct_state(tmp_path: Path):
    pipe = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'db.sqlite'}", data_dir=tmp_path / "platform"))
    orig = _det(-42.5, -71.5, "2025-02-20", 430, frp=10.0, conf="l", ftype=0)
    rev1 = _det(-42.5, -71.5, "2025-02-20", 430, frp=150.0, conf="h", ftype=1)
    rev2 = _det(-42.5, -71.5, "2025-02-20", 430, frp=125.0, conf="h", ftype=0)

    r1 = pipe._process_normalized_batch([orig], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    r2 = pipe._process_normalized_batch([rev1], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    r3 = pipe._process_normalized_batch([rev2], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    r4 = pipe._process_normalized_batch([rev2], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")

    assert r1["records_inserted"] == 1
    assert r2["records_updated"] == 1
    assert r3["records_updated"] == 1
    assert r4["records_updated"] == 0

    stored = pipe.repo.load_all_detections_ordered()[0]
    assert stored.frp_mw == 125.0
    meta = json.loads(stored.raw_metadata_json)
    assert meta["original_state"]["values"]["frp_mw"] == 10.0
    assert len(meta["revision_history"]) == 2
    assert meta["revision_history"][0]["changes"]["frp_mw"] == {"previous": 10.0, "new": 150.0}
    assert meta["revision_history"][1]["changes"]["frp_mw"] == {"previous": 150.0, "new": 125.0}

    s0 = reconstruct_detection_state(stored.raw_metadata_json, revision_index=0)
    s1 = reconstruct_detection_state(stored.raw_metadata_json, revision_index=1)
    s2 = reconstruct_detection_state(stored.raw_metadata_json, revision_index=2)
    assert s0["values"]["frp_mw"] == 10.0 and s0["values"]["firms_type"] == 0
    assert s1["values"]["frp_mw"] == 150.0 and s1["values"]["firms_type"] == 1
    assert s2["values"]["frp_mw"] == 125.0 and s2["values"]["firms_type"] == 0


# --------------------------------------------------------------------------- VER-006
def test_ver006_known_limitations_documented_without_arbitrary_threshold_tuning():
    # Single-linkage chain (14 km) remains intact because base_assoc_km=3.5 is NOT arbitrarily lowered
    chain = [
        _det(-42.500 + (i * 2.8) / 111.195, -71.500, f"2025-02-{10 + i:02d}", 500, frp=25.0)
        for i in range(6)
    ]
    res_chain = associate_detections(chain)
    assert sum(1 for e in res_chain.events if e.lifecycle_status != "merged") == 1

    # Low-FRP periurban anomaly remains unverified without external / territorial data
    peri = [
        _det(-41.098, -71.170, "2025-02-20", 430, frp=0.16, conf="n"),
        _det(-41.099, -71.171, "2025-02-20", 1730, frp=0.16, conf="n"),
    ]
    res_peri = associate_detections(peri)
    assert res_peri.events[0].external_confirmation_status == "unverified"
    assert "no_external_wildfire_confirmation" in json.loads(res_peri.events[0].uncertainty_flags_json)


# --------------------------------------------------------------------------- VER-007
def test_ver007_multisensor_pilot_speed_and_consistency():
    pilot_files = sorted(glob.glob("data/platform/raw/multisensor_pilot_2025/*.csv"))
    if not pilot_files:
        pytest.skip("multisensor_pilot_2025 is not in Git: restore it with src/respaldo_datos.py (docs/platform/OPERATIONS.md)")
    assert len(pilot_files) == 4
    recs = []
    for p in pilot_files:
        df = pd.read_csv(p)
        src = Path(p).name.split("_2025")[0]
        recs.extend(normalize_firms_dataframe(df, "p111", p, src))

    t0 = time.perf_counter()
    res = associate_detections(recs)
    elapsed = time.perf_counter() - t0
    canon = [e for e in res.events if e.lifecycle_status != "merged"]
    assert len(canon) == 2
    assert [e.overpass_count for e in canon] == [86, 81]
    assert elapsed < 5.0
