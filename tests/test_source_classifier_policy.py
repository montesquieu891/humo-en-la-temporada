"""Rule R3: distance to a catalogued volcano must not decide what an event is (opt-in policy; synthetic detections)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from humo_platform.engine.classifier import classify_event_evidence
from humo_platform.ingestion.normalizer import normalize_firms_dataframe

T0 = datetime(2020, 1, 15, 5, 0, tzinfo=timezone.utc)
VILLARRICA = (-39.420, -71.939)
FREE = {"classification_policy": "proximity_free_v1"}


def dets(rows):
    """rows: (lat, lon, datetime, FIRMS type)"""
    return normalize_firms_dataframe(pd.DataFrame([{
        "latitude": la, "longitude": lo, "bright_ti4": 330.0, "bright_ti5": 288.0, "scan": 0.4, "track": 0.4, "acq_date": t.strftime("%Y-%m-%d"),
        "acq_time": int(t.strftime("%H%M")), "satellite": "N", "instrument": "VIIRS", "confidence": "n", "version": "2", "frp": 10.0, "daynight": "N", "type": ty,
    } for la, lo, t, ty in rows]), "r1", "synthetic.csv", "VIIRS_SNPP_SP")


def forest_fire_on_the_flank(firms_type=0):
    la, lo = VILLARRICA[0] + 0.02, VILLARRICA[1]  # 2.2 km from the summit
    return dets([(la + 0.001 * k, lo, T0 + timedelta(hours=12 * k), firms_type) for k in range(4)])


def test_vegetation_detections_near_a_volcano_are_relabelled_only_by_the_legacy_rule():
    d = forest_fire_on_the_flank()
    legacy, free = classify_event_evidence(d), classify_event_evidence(d, **FREE)
    assert legacy.evidence_tier == "volcanic_or_persistent_source" and legacy.classification_rationale["static_share"] == 0.0
    assert free.evidence_tier == "probable_wildfire"
    assert "proximity_to_cataloged_volcano_requires_verification" in free.uncertainty_flags


def test_same_detections_get_the_same_tier_near_and_far_from_a_volcano():
    far = dets([(-42.5 + 0.001 * k, -71.5, T0 + timedelta(hours=12 * k), 0) for k in range(4)])
    assert classify_event_evidence(far, **FREE).evidence_tier == classify_event_evidence(forest_fire_on_the_flank(), **FREE).evidence_tier


def test_firms_volcano_type_still_decides_without_proximity():
    assert classify_event_evidence(forest_fire_on_the_flank(1), **FREE).evidence_tier == "volcanic_or_persistent_source"
    mixed = forest_fire_on_the_flank(1)[:1] + forest_fire_on_the_flank(0)[1:]
    r = classify_event_evidence(mixed, **FREE)
    assert r.evidence_tier == "unclassified" and "mixed_volcanic_and_vegetation_thermal_signal" in r.uncertainty_flags


def test_default_policy_is_the_legacy_one_and_unknown_policies_fail():
    d = forest_fire_on_the_flank()
    assert classify_event_evidence(d) == classify_event_evidence(d, classification_policy="legacy_v1_3")
    assert "classification_policy" not in classify_event_evidence(d).classification_rationale
    with pytest.raises(ValueError):
        classify_event_evidence(d, classification_policy="typo")
