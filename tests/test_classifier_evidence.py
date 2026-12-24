"""Tests for evidence-based classification and explicit uncertainty flags."""
from __future__ import annotations

import pandas as pd

from humo_platform.engine.classifier import classify_event_evidence
from humo_platform.ingestion.normalizer import normalize_firms_dataframe


def test_single_detection_is_unconfirmed_and_not_discarded():
    df = pd.DataFrame(
        [
            {
                "latitude": -42.5, "longitude": -71.5, "bright_ti4": 325.0, "bright_ti5": 288.0,
                "scan": 0.72, "track": 0.70, "acq_date": "2025-02-10", "acq_time": 500,
                "satellite": "N", "instrument": "VIIRS", "confidence": "n", "version": "2",
                "frp": 10.0, "daynight": "N", "type": 0,
            }
        ]
    )
    dets = normalize_firms_dataframe(df, "r1", "test.csv", "VIIRS_SNPP_SP")
    res = classify_event_evidence(dets)
    assert res.evidence_tier == "thermal_detection"
    assert res.thermal_persistence_tier == "single_detection"
    assert res.external_confirmation_status == "unverified"
    assert "single_overpass_only" in res.uncertainty_flags
    assert "high_off_nadir_scan_angle_pixel_growth" in res.uncertainty_flags
    assert "no_burned_area_sentinel2_validation" in res.uncertainty_flags
    assert "no_external_wildfire_confirmation" in res.uncertainty_flags


def test_multisensor_corroboration_flag():
    df1 = pd.DataFrame(
        [
            {
                "latitude": -42.9, "longitude": -71.6, "bright_ti4": 340.0, "bright_ti5": 290.0,
                "scan": 0.4, "track": 0.4, "acq_date": "2025-02-20", "acq_time": 430,
                "satellite": "N", "instrument": "VIIRS", "confidence": "h", "version": "2",
                "frp": 40.0, "daynight": "N", "type": 0,
            }
        ]
    )
    df2 = pd.DataFrame(
        [
            {
                "latitude": -42.901, "longitude": -71.601, "brightness": 330.0, "bright_t31": 289.0,
                "scan": 1.0, "track": 1.0, "acq_date": "2025-02-20", "acq_time": 1410,
                "satellite": "Terra", "instrument": "MODIS", "confidence": 90, "version": "6.1",
                "frp": 50.0, "daynight": "D", "type": 0,
            }
        ]
    )
    d1 = normalize_firms_dataframe(df1, "r1", "a.csv", "VIIRS_SNPP_SP")
    d2 = normalize_firms_dataframe(df2, "r1", "b.csv", "MODIS_SP")
    res = classify_event_evidence(d1 + d2)
    assert res.evidence_tier == "probable_wildfire"
    assert res.thermal_persistence_tier == "multi_sensor_corroborated"
    assert "multi_sensor_corroborated" in res.corroboration_flags
    assert "high_off_nadir_scan_angle_pixel_growth" not in res.uncertainty_flags
    assert "single_satellite_only" not in res.uncertainty_flags
