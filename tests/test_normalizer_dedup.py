"""Tests for FIRMS normalization, deterministic UIDs, and NRT->SP reconciliation."""
from __future__ import annotations

import pandas as pd

from humo_platform.ingestion.deduplicator import deduplicate_and_reconcile
from humo_platform.ingestion.normalizer import normalize_firms_dataframe


def test_normalize_viirs_and_modis():
    viirs_df = pd.DataFrame(
        [
            {
                "latitude": -42.90,
                "longitude": -71.60,
                "bright_ti4": 335.2,
                "bright_ti5": 290.1,
                "scan": 0.4,
                "track": 0.4,
                "acq_date": "2025-02-20",
                "acq_time": 430,
                "satellite": "N",
                "instrument": "VIIRS",
                "confidence": "h",
                "version": "2",
                "frp": 42.5,
                "daynight": "N",
                "type": 0,
            }
        ]
    )
    modis_df = pd.DataFrame(
        [
            {
                "latitude": -42.91,
                "longitude": -71.61,
                "brightness": 320.0,
                "bright_t31": 288.0,
                "scan": 1.0,
                "track": 1.0,
                "acq_date": "2025-02-20",
                "acq_time": 1415,
                "satellite": "Terra",
                "instrument": "MODIS",
                "confidence": 85,
                "version": "6.1",
                "frp": 55.0,
                "daynight": "D",
            }
        ]
    )
    v_recs = normalize_firms_dataframe(viirs_df, run_id="r1", raw_file_or_url="test", source_product="VIIRS_SNPP_SP")
    m_recs = normalize_firms_dataframe(modis_df, run_id="r1", raw_file_or_url="test", source_product="MODIS_NRT")

    assert len(v_recs) == 1
    assert v_recs[0].acq_time_hhmm == "0430"
    assert v_recs[0].confidence_tier == "high"
    assert v_recs[0].source_class == "presumed_vegetation"
    assert v_recs[0].processing_tier == "SP"

    assert len(m_recs) == 1
    assert m_recs[0].sensor_family == "MODIS"
    assert m_recs[0].confidence_tier == "high"
    assert m_recs[0].source_class == "unknown_nrt"
    assert m_recs[0].processing_tier == "NRT"


def test_dedup_exact_and_nrt_to_sp_reconciliation_preserves_cross_satellite():
    nrt_snpp = pd.DataFrame(
        [
            {
                "latitude": -42.9000,
                "longitude": -71.6000,
                "bright_ti4": 330.0,
                "bright_ti5": 290.0,
                "scan": 0.4,
                "track": 0.4,
                "acq_date": "2025-02-20",
                "acq_time": 430,
                "satellite": "N",
                "instrument": "VIIRS",
                "confidence": "n",
                "version": "2.0NRT",
                "frp": 20.0,
                "daynight": "N",
            }
        ]
    )
    sp_snpp = pd.DataFrame(
        [
            {
                "latitude": -42.9005,
                "longitude": -71.6005,
                "bright_ti4": 331.0,
                "bright_ti5": 290.0,
                "scan": 0.4,
                "track": 0.4,
                "acq_date": "2025-02-20",
                "acq_time": 431,
                "satellite": "N",
                "instrument": "VIIRS",
                "confidence": "h",
                "version": "2",
                "frp": 22.0,
                "daynight": "N",
                "type": 0,
            }
        ]
    )
    sp_noaa20 = pd.DataFrame(
        [
            {
                "latitude": -42.9002,
                "longitude": -71.6002,
                "bright_ti4": 332.0,
                "bright_ti5": 290.0,
                "scan": 0.4,
                "track": 0.4,
                "acq_date": "2025-02-20",
                "acq_time": 431,
                "satellite": "N20",
                "instrument": "VIIRS",
                "confidence": "h",
                "version": "2",
                "frp": 24.0,
                "daynight": "N",
                "type": 0,
            }
        ]
    )

    r_nrt = normalize_firms_dataframe(nrt_snpp, "r1", "nrt.csv", "VIIRS_SNPP_NRT")
    r_sp = normalize_firms_dataframe(sp_snpp, "r2", "sp.csv", "VIIRS_SNPP_SP")
    r_n20 = normalize_firms_dataframe(sp_noaa20, "r2", "n20.csv", "VIIRS_NOAA20_SP")

    res = deduplicate_and_reconcile(
        incoming=r_sp + r_n20 + r_nrt,  # duplicate NRT check
        existing_uids={r_nrt[0].detection_uid},
        active_nrt_existing=r_nrt,
    )
    assert res.exact_duplicates_dropped == 1
    assert len(res.unique_new) == 2  # both SNPP_SP and NOAA20_SP kept
    assert len(res.nrt_superseded_pairs) == 1
    assert res.nrt_superseded_pairs[0] == (r_nrt[0].detection_uid, r_sp[0].detection_uid)
