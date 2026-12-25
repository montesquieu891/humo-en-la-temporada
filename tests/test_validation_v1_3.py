"""Automated tests for HUMO Phase 1.3 External Scientific Validation."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, text

from humo_platform.cli import main as cli_main
from humo_platform.config import Settings
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.models.domain import ExternalEvidenceRecord
from humo_platform.pipeline import HumoPipeline
from humo_platform.validation.loader import load_external_evidence_file
from humo_platform.validation.legacy_metrics_v1_3 import compute_validation_metrics


def _det(lat: float, lon: float, acq_date: str, acq_time: int, frp: float = 35.0):
    row = {
        "latitude": lat,
        "longitude": lon,
        "acq_date": acq_date,
        "acq_time": acq_time,
        "satellite": "N",
        "instrument": "VIIRS",
        "confidence": "h",
        "version": "2",
        "frp": frp,
        "daynight": "N",
        "scan": 0.375,
        "track": 0.375,
        "bright_ti4": 335.0,
        "bright_ti5": 290.0,
        "type": 0,
    }
    return normalize_firms_dataframe(pd.DataFrame([row]), "p13", "t.csv", "VIIRS_SNPP_SP")[0]


def test_external_evidence_rejects_blank_agency_id_or_naive_datetime():
    with pytest.raises(ValidationError):
        ExternalEvidenceRecord(
            source_agency="   ",
            record_id="REC-1",
            evidence_type="official_agency_report",
            verified_at_utc=datetime(2025, 2, 20, 12, 0, tzinfo=timezone.utc),
            status="confirmed",
        )
    with pytest.raises(ValidationError):
        ExternalEvidenceRecord(
            source_agency="SNMF",
            record_id="   ",
            evidence_type="official_agency_report",
            verified_at_utc=datetime(2025, 2, 20, 12, 0, tzinfo=timezone.utc),
            status="confirmed",
        )
    with pytest.raises(ValidationError):
        ExternalEvidenceRecord(
            source_agency="SNMF",
            record_id="REC-1",
            evidence_type="official_agency_report",
            verified_at_utc=datetime(2025, 2, 20, 12, 0),
            status="confirmed",
        )


def test_attach_external_evidence_sqlite_transitions_and_persists_across_pipeline_runs(tmp_path: Path, monkeypatch):
    db_url = f"sqlite:///{tmp_path / 'v13.db'}"
    pipe = HumoPipeline(Settings(database_url=db_url, data_dir=tmp_path / "platform"))
    d1 = _det(-42.900, -71.600, "2025-02-20", 430, frp=45.0)
    d2 = _det(-42.901, -71.601, "2025-02-20", 1730, frp=55.0)
    d3 = _det(-41.174, -71.354, "2025-02-20", 500, frp=8.0)
    d4 = _det(-41.175, -71.355, "2025-02-20", 1800, frp=9.0)
    d5 = _det(-41.500, -71.200, "2025-02-20", 600, frp=30.0)
    d6 = _det(-41.501, -71.201, "2025-02-20", 1900, frp=35.0)
    pipe._process_normalized_batch([d1, d2, d3, d4, d5, d6], "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-41")

    evs = {round(e.centroid_lat, 2): e.event_id for e in pipe.repo.load_all_events()}
    eid_wf = evs[-42.90]
    eid_lf = evs[-41.17]
    eid_inc = evs[-41.50]

    ev_json = tmp_path / "ext.json"
    ev_json.write_text(
        json.dumps(
            {
                "records": [
                    {
                        "event_id": eid_wf,
                        "source_agency": "APN",
                        "record_id": "APN-2025-01",
                        "evidence_type": "official_agency_report",
                        "verified_at_utc": "2025-02-22T12:00:00Z",
                        "status": "confirmed",
                        "phenomenon_label": "wildfire",
                        "verification_class": "verified_primary_source",
                        "source_url": "https://example.org/parte.pdf",
                        "archive_sha256": "0" * 64,
                        "consulted_at_utc": "2025-02-22T12:00:00Z",
                        "temporal_match": True,
                        "spatial_match": True,
                        "reported_burned_ha": 320.0,
                    },
                    {
                        "event_id": eid_lf,
                        "source_agency": "Municipalidad de Bariloche",
                        "record_id": "BARI-VERT-01",
                        "evidence_type": "municipal_facility_registry",
                        "verified_at_utc": "2025-02-22T12:00:00Z",
                        "status": "refuted",
                        "verification_class": "verified_primary_source",
                        "source_url": "https://example.org/parte.pdf",
                        "archive_sha256": "0" * 64,
                        "consulted_at_utc": "2025-02-22T12:00:00Z",
                        "temporal_match": True,
                        "spatial_match": True,
                        "phenomenon_label": "landfill_urban",
                    },
                    {
                        "event_id": eid_inc,
                        "source_agency": "Copernicus Sentinel-2 L2A",
                        "record_id": "S2-CLOUD-01",
                        "evidence_type": "sentinel2_dnbr",
                        "verified_at_utc": "2025-02-22T12:00:00Z",
                        "status": "inconclusive",
                        "phenomenon_label": "unverifiable_cloud_occluded",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setenv("HUMO_DATABASE_URL", db_url)
    assert cli_main(["attach-external-evidence", "--file", str(ev_json)]) == 0
    # Idempotent second attach
    summary2 = load_external_evidence_file(pipe.repo, ev_json)
    assert summary2["events_updated"] == 3

    by_id = {e.event_id: e for e in pipe.repo.load_all_events()}
    assert by_id[eid_wf].evidence_tier == "externally_confirmed_wildfire"
    assert by_id[eid_wf].external_confirmation_status == "externally_confirmed"
    assert by_id[eid_lf].evidence_tier == "other_thermal_anomaly"
    assert by_id[eid_lf].external_confirmation_status == "externally_refuted"
    assert by_id[eid_inc].evidence_tier == "probable_wildfire"
    assert by_id[eid_inc].external_confirmation_status == "unverified"

    # Survives a subsequent incremental pipeline run
    d_new = _det(-43.200, -71.500, "2025-02-25", 500, frp=20.0)
    pipe._process_normalized_batch([d_new], "incremental", ["VIIRS_SNPP_SP"], "-72,-43.5,-71,-41")
    by_id_after = {e.event_id: e for e in pipe.repo.load_all_events()}
    assert by_id_after[eid_wf].evidence_tier == "externally_confirmed_wildfire"
    assert by_id_after[eid_lf].evidence_tier == "other_thermal_anomaly"


def test_validation_metrics_reproducible_on_v1_3_benchmark():
    metrics_path = Path("data/platform/validation/v1_3/validation_metrics.json")
    assert metrics_path.exists()
    stored = json.loads(metrics_path.read_text(encoding="utf-8"))
    recomputed = compute_validation_metrics(stored["events"])
    assert recomputed["total_sample_events"] == stored["total_sample_events"] == 38
    assert recomputed["verifiability_rate"] == stored["verifiability_rate"]
    assert recomputed["hypotheses"]["H1_probable_ge10_confirmed_rate"]["passed"] is True
    assert recomputed["hypotheses"]["H2_villarrica_volcanic_rate"]["passed"] is True


@pytest.mark.skipif(not os.getenv("HUMO_TEST_POSTGIS_URL"), reason="HUMO_TEST_POSTGIS_URL not set")
def test_postgis_external_evidence_table_populated():
    eng = create_engine(os.environ["HUMO_TEST_POSTGIS_URL"], future=True)
    with eng.connect() as conn:
        has_tbl = conn.execute(text("SELECT to_regclass('public.external_evidence')")).scalar_one()
        assert has_tbl is not None
        n_ext = conn.execute(text("SELECT COUNT(*) FROM external_evidence")).scalar_one()
        n_conf = conn.execute(
            text("SELECT COUNT(*) FROM fire_events WHERE evidence_tier = 'externally_confirmed_wildfire'")
        ).scalar_one()
        n_unsupported = conn.execute(text("SELECT COUNT(*) FROM fire_events WHERE evidence_tier = 'externally_confirmed_wildfire' AND external_confirmation_status <> 'externally_confirmed'")).scalar_one()
        assert n_ext >= 0
        # v1.3.1: no minimum number of confirmations is asserted (the old ">= 15" rewarded confirming).
        if n_ext > 0:
            assert n_conf >= 1
        assert n_unsupported == 0
    eng.dispose()
