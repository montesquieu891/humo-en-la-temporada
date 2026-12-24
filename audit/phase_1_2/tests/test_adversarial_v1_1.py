"""Phase 1.2 Independent Adversarial Test Suite for HUMO v1.1.0.

Tests marked AUDIT REPRODUCTION verify confirmed regressions/gaps in frozen v1.1.0
without modifying production code.
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from humo_platform.config import Settings
from humo_platform.engine.associator import associate_detections
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.pipeline import HumoPipeline


def _det(lat: float, lon: float, acq_date: str, acq_time: int, prod: str = "VIIRS_SNPP_SP", frp: float = 25.0, conf: object = "h", ftype: int | None = 0):
    row = {
        "latitude": lat, "longitude": lon, "acq_date": acq_date, "acq_time": acq_time,
        "satellite": "N", "instrument": "VIIRS", "confidence": conf, "version": "2",
        "frp": frp, "daynight": "N", "scan": 0.375, "track": 0.375,
        "bright_ti4": 335.0, "bright_ti5": 290.0,
    }
    if ftype is not None:
        row["type"] = ftype
    return normalize_firms_dataframe(pd.DataFrame([row]), "p12", "adv.csv", prod)[0]


def test_ver001_sqlite_incremental_nrt_sp_crashes_with_typeerror(tmp_path: Path):
    """VER-001: HumoPipeline crashes on SQLite when reconciling incoming SP against stored NRT (naive vs aware datetime)."""
    pipe = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'db.sqlite'}", data_dir=tmp_path / "platform"))
    nrt = _det(-42.5, -71.5, "2025-02-20", 430, prod="VIIRS_SNPP_NRT", frp=20.0, ftype=None)
    sp = _det(-42.5005, -71.5005, "2025-02-20", 430, prod="VIIRS_SNPP_SP", frp=22.0, ftype=0)

    pipe._process_normalized_batch([nrt], "incremental", ["VIIRS_SNPP_NRT"], "-72,-43,-71,-42")
    with pytest.raises(TypeError, match="offset-naive and offset-aware datetimes"):
        pipe._process_normalized_batch([sp], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")


def test_ver002_migration_002_fails_on_populated_v1_0_0_db():
    """VER-002: migrations/002_v1_1_0_hardening.sql fails on a populated v1.0.0 PostGIS clone due to CHECK constraint."""
    try:
        subprocess.run(
            ["docker", "exec", "humo_postgis", "psql", "-U", "humo", "-d", "postgres", "-c", "DROP DATABASE IF EXISTS humo_p12_mig_test;"],
            check=True, capture_output=True, text=True,
        )
        subprocess.run(
            ["docker", "exec", "humo_postgis", "psql", "-U", "humo", "-d", "postgres", "-c", "CREATE DATABASE humo_p12_mig_test WITH TEMPLATE humo;"],
            check=True, capture_output=True, text=True,
        )
        sql_002 = Path("migrations/002_v1_1_0_hardening.sql").read_text(encoding="utf-8")
        proc = subprocess.run(
            ["docker", "exec", "-i", "humo_postgis", "psql", "-U", "humo", "-d", "humo_p12_mig_test", "-v", "ON_ERROR_STOP=1"],
            input=sql_002, capture_output=True, text=True,
        )
        assert proc.returncode != 0
        assert "fire_events_evidence_tier_check" in proc.stderr
    finally:
        subprocess.run(
            ["docker", "exec", "humo_postgis", "psql", "-U", "humo", "-d", "postgres", "-c", "DROP DATABASE IF EXISTS humo_p12_mig_test;"],
            capture_output=True, text=True,
        )


def test_ver003_late_arrival_merged_at_utc_diverges_between_db_and_geoparquet(tmp_path: Path):
    """VER-003: Unrelated later Day 10 event shifts ref_now, causing GeoParquet merged_at_utc to diverge from DB."""
    pipe = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'db.sqlite'}", data_dir=tmp_path / "platform"))
    d2 = _det(-42.905, -71.605, "2025-02-21", 430)
    d1 = _det(-42.900, -71.600, "2025-02-20", 430)
    d10 = _det(-41.500, -71.200, "2025-03-02", 430)

    pipe._process_normalized_batch([d2], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    pipe._process_normalized_batch([d1], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    pipe._process_normalized_batch([d10], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42", export_version="sync")

    db_merged_at = pipe.repo.load_all_merges()[0].merged_at_utc.replace(tzinfo=timezone.utc).isoformat()
    pq_merges = pd.read_parquet(tmp_path / "platform" / "derived" / "vsync" / "event_merges.parquet")
    pq_merged_at = pd.Timestamp(pq_merges.iloc[0]["merged_at_utc"]).tz_convert("UTC").isoformat()
    assert db_merged_at != pq_merged_at


def test_ver004_wildfire_near_active_villarrica_absorbed_into_volcano():
    """VER-004: Spreading wildfire (type=0, 80 MW) 2.5 km from Villarrica crater is absorbed and classified volcanic."""
    vil = [_det(-39.420, -71.939, f"2025-02-0{1+i}", 500, ftype=1) for i in range(6)]
    wf = [_det(-39.420 - (2.5 + d * 1.5) / 111.195, -71.939, f"2025-02-0{2+d}", 600, ftype=0, frp=80.0) for d in range(4)]
    res = associate_detections(vil + wf)
    canon = [e for e in res.events if e.lifecycle_status != "merged"]
    assert len(canon) == 1
    assert canon[0].evidence_tier == "volcanic_or_persistent_source"


def test_ver005_provider_update_overwrites_without_revision_history(tmp_path: Path):
    """VER-005: apply_provider_updates overwrites FRP without preserving prior value in raw_metadata_json."""
    pipe = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'db.sqlite'}", data_dir=tmp_path / "platform"))
    orig = _det(-42.5, -71.5, "2025-02-20", 430, frp=10.0, conf="l", ftype=0)
    corr = _det(-42.5, -71.5, "2025-02-20", 430, frp=150.0, conf="h", ftype=1)
    pipe._process_normalized_batch([orig], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    pipe._process_normalized_batch([corr], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-42")
    stored = pipe.repo.load_all_detections_ordered()[0]
    assert stored.frp_mw == 150.0
    assert "10.0" not in stored.raw_metadata_json
