"""Tests for SQLite/PostGIS persistence idempotency and versioned GeoParquet export."""
from __future__ import annotations

import json
import os
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest

from humo_platform.config import Settings
from humo_platform.engine.associator import associate_detections
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.pipeline import HumoPipeline
from humo_platform.storage.geoparquet import export_versioned_geoparquet
from humo_platform.storage.repository import EventRepository


def test_sqlite_idempotency_and_geoparquet_export(tmp_path: Path):
    raw_csv = tmp_path / "firms_sample.csv"
    pd.DataFrame(
        [
            {"latitude": -42.90, "longitude": -71.60, "bright_ti4": 335, "bright_ti5": 290, "scan": 0.4, "track": 0.4,
             "acq_date": "2025-02-20", "acq_time": 430, "satellite": "N", "instrument": "VIIRS", "confidence": "h",
             "version": "2", "frp": 40.0, "daynight": "N", "type": 0},
            {"latitude": -42.902, "longitude": -71.602, "bright_ti4": 336, "bright_ti5": 291, "scan": 0.4, "track": 0.4,
             "acq_date": "2025-02-20", "acq_time": 1730, "satellite": "N", "instrument": "VIIRS", "confidence": "h",
             "version": "2", "frp": 50.0, "daynight": "D", "type": 0},
        ]
    ).to_csv(raw_csv, index=False)

    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        data_dir=tmp_path / "platform",
    )
    pipe = HumoPipeline(settings)
    r1 = pipe.reconstruct_history(raw_glob=str(raw_csv), export_version="1.0.0-test")
    assert r1["records_inserted"] == 2
    assert r1["events_total"] == 1

    # Second run must be strictly idempotent (0 inserted, 2 deduplicated)
    r2 = pipe.reconstruct_history(raw_glob=str(raw_csv), export_version=None)
    assert r2["records_inserted"] == 0
    assert r2["records_deduplicated"] == 2
    assert r2["events_total"] == 1

    out_dir = settings.derived_dir / "v1.0.0-test"
    assert (out_dir / "manifest.json").exists()
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["counts"]["fire_events"] == 1
    assert manifest["geometry_semantics"] == "thermal_detection_envelope_not_burned_area"

    ev_gdf = gpd.read_parquet(out_dir / "fire_events.parquet")
    assert len(ev_gdf) == 1
    assert ev_gdf.crs.to_epsg() == 4326

    # Reject overwriting immutable version by default
    with pytest.raises(FileExistsError):
        export_versioned_geoparquet(
            settings.derived_dir, "1.0.0-test", [], [], [], [], "1.0.0", "abc", overwrite=False
        )


@pytest.mark.skipif(not os.getenv("HUMO_TEST_POSTGIS_URL"), reason="HUMO_TEST_POSTGIS_URL not set")
def test_postgis_integration_roundtrip():
    from sqlalchemy import text

    url = os.environ["HUMO_TEST_POSTGIS_URL"]
    repo = EventRepository(url)
    repo.init_schema()
    summary = repo.get_status_summary()
    assert summary["database_url_dialect"] == "postgresql"
    assert summary["fire_events_total"] >= 0

    with repo.engine.connect() as conn:
        n_valid = conn.execute(
            text("SELECT COUNT(*) FROM fire_events WHERE ST_IsValid(thermal_envelope_geom)")
        ).scalar_one()
        n_all = conn.execute(text("SELECT COUNT(*) FROM fire_events")).scalar_one()
        assert n_valid == n_all
        n_gist = conn.execute(
            text(
                "SELECT COUNT(*) FROM pg_indexes WHERE schemaname='public' AND indexdef ILIKE '%USING gist%'"
            )
        ).scalar_one()
        assert n_gist >= 3
        if n_all > 0:
            n_near_futalaufquen = conn.execute(
                text(
                    "SELECT COUNT(*) FROM fire_events "
                    "WHERE lifecycle_status != 'merged' "
                    "AND ST_DWithin(centroid_geom::geography, "
                    "ST_SetSRID(ST_MakePoint(-71.600, -42.895), 4326)::geography, 15000)"
                )
            ).scalar_one()
            assert n_near_futalaufquen >= 1
