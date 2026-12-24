"""Integration test: reconstruct historical Patagonia events from local raw FIRMS CSVs."""
from __future__ import annotations

import glob
from pathlib import Path

import pytest

from humo_platform.config import Settings
from humo_platform.pipeline import HumoPipeline


@pytest.mark.skipif(not glob.glob("data/raw/firms_crudo_sp*.csv"), reason="Local raw FIRMS CSVs not present")
def test_historical_patagonia_reconstruction_deterministic(tmp_path: Path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'hist.db'}",
        data_dir=tmp_path / "platform",
    )
    pipe = HumoPipeline(settings)
    res1 = pipe.reconstruct_history(raw_glob="data/raw/firms_crudo_sp*.csv", export_version="hist-check")
    res2 = pipe.reconstruct_history(raw_glob="data/raw/firms_crudo_sp*.csv", export_version=None)

    assert res1["records_fetched"] == 17676
    assert res1["records_inserted"] == 17672  # 4 exact raw duplicates removed
    assert res2["records_inserted"] == 0
    assert res2["records_deduplicated"] == 17676
    assert res1["events_canonical"] == res2["events_canonical"]

    # Verify explain_event works on a real reconstructed event and no Villarrica confirmed_wildfire exists
    events = pipe.repo.load_all_events()
    probable = [e for e in events if e.evidence_tier == "probable_wildfire" and e.lifecycle_status != "merged"]
    assert len(probable) > 20
    assert not any(e.evidence_tier == "externally_confirmed_wildfire" for e in events)
    card = pipe.repo.explain_event(probable[0].event_id)
    assert card is not None
    assert card["spatial_evidence"]["geometry_semantics"] == "thermal_detection_envelope_not_burned_area"
    assert card["external_confirmation_status"] == "unverified"
