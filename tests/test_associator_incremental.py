"""Tests for deterministic spatiotemporal association, incremental equivalence, and front merging."""
from __future__ import annotations

import pandas as pd

from humo_platform.engine.associator import associate_detections
from humo_platform.ingestion.normalizer import normalize_firms_dataframe


def _make_df(rows: list[dict]) -> list:
    return normalize_firms_dataframe(pd.DataFrame(rows), run_id="r1", raw_file_or_url="test.csv", source_product="VIIRS_SNPP_SP")


def test_batch_equals_incremental_and_preserves_small_fires():
    rows = [
        {"latitude": -43.160, "longitude": -71.640, "bright_ti4": 330, "bright_ti5": 290, "scan": 0.4, "track": 0.4,
         "acq_date": "2026-02-24", "acq_time": 500, "satellite": "N", "instrument": "VIIRS", "confidence": "n",
         "version": "2", "frp": 15.0, "daynight": "N", "type": 0},
        {"latitude": -43.164, "longitude": -71.643, "bright_ti4": 332, "bright_ti5": 290, "scan": 0.4, "track": 0.4,
         "acq_date": "2026-02-24", "acq_time": 1730, "satellite": "N", "instrument": "VIIRS", "confidence": "h",
         "version": "2", "frp": 26.0, "daynight": "D", "type": 0},
        {"latitude": -43.162, "longitude": -71.641, "bright_ti4": 329, "bright_ti5": 289, "scan": 0.4, "track": 0.4,
         "acq_date": "2026-02-25", "acq_time": 510, "satellite": "N", "instrument": "VIIRS", "confidence": "n",
         "version": "2", "frp": 12.0, "daynight": "N", "type": 0},
    ]
    dets = _make_df(rows)

    # Full batch
    batch_res = associate_detections(dets)
    assert len(batch_res.events) == 1
    ev = batch_res.events[0]
    assert ev.active_detection_count == 3
    assert ev.evidence_tier == "probable_wildfire"  # small 3-detection fire NOT discarded, and unconfirmed externally!
    assert ev.external_confirmation_status == "unverified"

    # Day-by-day incremental
    inc_day1 = associate_detections(dets[:2])
    links_day1 = {l.detection_uid: l for l in inc_day1.links}
    meta_day1 = {e.event_id: (e.event_uuid,) for e in inc_day1.events}
    inc_day2 = associate_detections(dets, existing_links=links_day1, existing_events_meta=meta_day1)

    assert len(inc_day2.events) == 1
    assert inc_day2.events[0].event_id == batch_res.events[0].event_id
    assert inc_day2.events[0].frp_total_mw == batch_res.events[0].frp_total_mw


def test_converging_fronts_merge_and_preserve_initial_event_id():
    # Two fronts ~5.5 km apart initially, then a bridging detection connects both
    rows = [
        {"latitude": -42.800, "longitude": -71.600, "bright_ti4": 330, "bright_ti5": 290, "scan": 0.4, "track": 0.4,
         "acq_date": "2025-02-20", "acq_time": 400, "satellite": "N", "instrument": "VIIRS", "confidence": "h",
         "version": "2", "frp": 30.0, "daynight": "N", "type": 0},
        {"latitude": -42.850, "longitude": -71.600, "bright_ti4": 330, "bright_ti5": 290, "scan": 0.4, "track": 0.4,
         "acq_date": "2025-02-20", "acq_time": 405, "satellite": "N", "instrument": "VIIRS", "confidence": "h",
         "version": "2", "frp": 25.0, "daynight": "N", "type": 0},
        {"latitude": -42.825, "longitude": -71.600, "bright_ti4": 340, "bright_ti5": 292, "scan": 0.4, "track": 0.4,
         "acq_date": "2025-02-21", "acq_time": 400, "satellite": "N", "instrument": "VIIRS", "confidence": "h",
         "version": "2", "frp": 60.0, "daynight": "N", "type": 0},
    ]
    dets = _make_df(rows)
    res = associate_detections(dets, base_assoc_km=3.5)

    assert len(res.merges) == 1
    canon_id = res.merges[0].canonical_event_id
    merged_id = res.merges[0].merged_event_id
    assert canon_id != merged_id

    # Second detection retains initial_event_id == merged_id, while current_event_id == canon_id
    link_second = next(l for l in res.links if l.detection_uid == dets[1].detection_uid)
    assert link_second.initial_event_id == merged_id
    assert link_second.current_event_id == canon_id
    assert link_second.association_reason == "merged_into_canonical"


def test_volcano_type1_never_classified_as_wildfire():
    rows = [
        {"latitude": -39.420, "longitude": -71.930, "bright_ti4": 330, "bright_ti5": 290, "scan": 0.4, "track": 0.4,
         "acq_date": "2025-02-20", "acq_time": 400, "satellite": "N", "instrument": "VIIRS", "confidence": "n",
         "version": "2", "frp": 15.0, "daynight": "N", "type": 1},
        {"latitude": -39.425, "longitude": -71.932, "bright_ti4": 335, "bright_ti5": 290, "scan": 0.4, "track": 0.4,
         "acq_date": "2025-02-20", "acq_time": 1700, "satellite": "N", "instrument": "VIIRS", "confidence": "h",
         "version": "2", "frp": 25.0, "daynight": "D", "type": 0},
    ]
    dets = _make_df(rows)
    res = associate_detections(dets)
    assert len(res.events) == 1
    assert res.events[0].evidence_tier == "volcanic_or_persistent_source"
