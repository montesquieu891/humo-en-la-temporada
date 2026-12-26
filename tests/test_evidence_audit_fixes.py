"""Tests for Front B evidence policy & persistence audit fixes (EP-01..EP-08)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import func, select

from humo_platform.config import Settings
from humo_platform.engine.classifier import classify_event_evidence
from humo_platform.engine.evidence_policy import (
    MAX_LOCALITY_OFFSET_KM,
    MAX_STANDALONE_SPATIAL_KM,
    assess_external_evidence,
    effective_stance,
)
from humo_platform.epistemic.types import Subject
from humo_platform.evidence.engine import DocumentaryEvidenceEngine
from humo_platform.evidence.model import EvidenceItem
from humo_platform.evidence.registry import load_registry
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.models.domain import DetectionRecord, ExternalEvidenceRecord, FireEventRecord
from humo_platform.models.evidence_family import merge_family_evidence
from humo_platform.models.orm import DetectionORM
from humo_platform.pipeline import HumoPipeline
from humo_platform.storage.repository import EventRepository, ReconciliationIntegrityError

NOW = datetime(2026, 12, 25, 9, 0, tzinfo=timezone.utc)
EV_START = datetime(2025, 2, 20, 4, 0, tzinfo=timezone.utc)
EV_END = datetime(2025, 2, 20, 18, 0, tzinfo=timezone.utc)
EV_WIN = (EV_START, EV_END)


def _doc(rid: str = "DOC-1", **kw) -> ExternalEvidenceRecord:
    base = dict(
        source_agency="SNMF",
        record_id=rid,
        evidence_type="official_document",
        verified_at_utc=NOW,
        consulted_at_utc=NOW,
        stance="supports",
        hypothesis="vegetation_fire",
        verification_class="verified_primary_source",
        phenomenon_label="wildfire",
        source_url="https://example.org/doc/1.pdf",
        archive_sha256="a" * 64,
        temporal_match=True,
        spatial_match=True,
    )
    return ExternalEvidenceRecord(**{**base, **kw})


def _det_df(rows: list[dict]) -> list[DetectionRecord]:
    return normalize_firms_dataframe(pd.DataFrame(rows), "run-test", "test.csv", "VIIRS_SNPP_SP")


# ------------------------------------------------------------------ EP-01: Spatial tolerance
def test_ep01_spatial_tolerance_constants_and_bounds():
    assert MAX_LOCALITY_OFFSET_KM == 15.0
    assert MAX_STANDALONE_SPATIAL_KM == 25.0

    # Standalone (event_radius_km=None): <= 25.0 passes, > 25.0 rejected
    assert effective_stance(_doc(spatial_distance_km=25.0))[0] == "supports"
    assert effective_stance(_doc(spatial_distance_km=25.1)) == ("unverified", "spatial_distance_exceeds_tolerance")

    # With event_radius_km=3.0: <= 18.0 passes, > 18.0 rejected
    assert effective_stance(_doc(spatial_distance_km=18.0), event_radius_km=3.0)[0] == "supports"
    assert effective_stance(_doc(spatial_distance_km=18.1), event_radius_km=3.0) == (
        "unverified",
        "spatial_distance_exceeds_tolerance",
    )

    # Negative or non-finite values rejected
    for bad in (-0.1, float("nan"), float("inf"), float("-inf")):
        assert effective_stance(_doc(spatial_distance_km=bad), event_radius_km=5.0) == (
            "unverified",
            "spatial_distance_exceeds_tolerance",
        )


def test_ep01_classifier_passes_event_radius_km():
    # Two detections ~0.1 deg apart (~11 km apart -> radius from centroid ~5.5 km -> max allowed ~20.5 km)
    dets = _det_df([
        dict(latitude=-42.90, longitude=-71.60, acq_date="2025-02-20", acq_time=430, satellite="N", instrument="VIIRS", confidence="h", version="2", frp=45.0, daynight="N", scan=0.375, track=0.375, bright_ti4=335.0, bright_ti5=290.0, type=0),
        dict(latitude=-42.80, longitude=-71.60, acq_date="2025-02-20", acq_time=1730, satellite="N", instrument="VIIRS", confidence="h", version="2", frp=45.0, daynight="N", scan=0.375, track=0.375, bright_ti4=335.0, bright_ti5=290.0, type=0),
    ])
    ok_res = classify_event_evidence(dets, external_evidence=[_doc(spatial_distance_km=19.0)])
    assert ok_res.external_confirmation_status == "externally_confirmed"

    bad_res = classify_event_evidence(dets, external_evidence=[_doc(spatial_distance_km=22.0)])
    assert bad_res.external_confirmation_status == "unverified"


# ------------------------------------------------------------------ EP-02 & EP-03: Temporal windows & late evidence
def test_ep02_historical_2012_fire_verified_in_2026_is_accepted():
    rec = _doc(event_date_reported="2012-02-15", published_date="2012-02-16", verified_at_utc=NOW)
    assert effective_stance(rec)[0] == "supports"
    old_win = (datetime(2012, 2, 14, 0, 0, tzinfo=timezone.utc), datetime(2012, 2, 16, 0, 0, tzinfo=timezone.utc))
    assert effective_stance(rec, event_window=old_win)[0] == "supports"


@pytest.mark.parametrize("field,val", [
    ("event_date_reported", "not-a-date"),
    ("published_date", "2025-13-45"),
    ("event_date_reported", "1999-12-31"),
    ("published_date", "1999-06-01"),
    ("event_date_reported", "2026-12-27"),  # > verified_at_utc (2026-12-25) + 1 day
    ("published_date", "2027-01-10"),
])
def test_ep02_invalid_or_out_of_era_dates_rejected_in_all_modes(field, val):
    rec = _doc(**{field: val})
    assert effective_stance(rec) == ("unverified", "temporal_date_inconsistent")
    assert effective_stance(rec, event_window=EV_WIN) == ("unverified", "temporal_date_inconsistent")


def test_ep02_whitespace_date_is_treated_as_empty():
    rec = _doc(event_date_reported="   ", published_date=" ")
    assert effective_stance(rec)[0] == "supports"
    assert effective_stance(rec, event_window=EV_WIN)[0] == "supports"


def test_ep03_late_publication_allowed_and_pre_event_rejected():
    # Late publication 1.5 years after event, verified later -> ALLOWED
    late = _doc(event_date_reported="2025-02-20", published_date="2026-08-01", verified_at_utc=NOW)
    assert effective_stance(late, event_window=EV_WIN)[0] == "supports"

    # Pre-event publication -> REJECTED
    early_pub = _doc(event_date_reported="2025-02-20", published_date="2025-02-18", verified_at_utc=NOW)
    assert effective_stance(early_pub, event_window=EV_WIN) == ("unverified", "temporal_date_inconsistent")

    # Reported event date outside +/- 30 days -> REJECTED
    off_report = _doc(event_date_reported="2025-04-01", published_date="2025-04-02", verified_at_utc=NOW)
    assert effective_stance(off_report, event_window=EV_WIN) == ("unverified", "temporal_date_inconsistent")


# ------------------------------------------------------------------ EP-04: Category & hypothesis coherence
@pytest.mark.parametrize("hyp,label,expected_reason", [
    ("vegetation_fire", "agricultural_or_controlled_burn", "controlled_burn_cannot_confirm_wildfire"),
    ("vegetation_fire", "inconclusive", "phenomenon_label_contradicts_wildfire_hypothesis"),
    ("vegetation_fire", "unverifiable_cloud_occluded", "phenomenon_label_contradicts_wildfire_hypothesis"),
    ("vegetation_fire", "volcanic", "phenomenon_label_contradicts_wildfire_hypothesis"),
    ("non_wildfire_origin", "wildfire", "phenomenon_label_contradicts_non_wildfire_hypothesis"),
    ("non_wildfire_origin", "inconclusive", "phenomenon_label_contradicts_non_wildfire_hypothesis"),
    ("non_wildfire_origin", "unverifiable_cloud_occluded", "phenomenon_label_contradicts_non_wildfire_hypothesis"),
])
def test_ep04_hypothesis_phenomenon_coherence(hyp, label, expected_reason):
    rec = _doc(hypothesis=hyp, stance="supports", phenomenon_label=label)
    assert effective_stance(rec) == ("unverified", expected_reason)


def test_ep04_valid_non_wildfire_origin_accepted():
    rec = _doc(hypothesis="non_wildfire_origin", stance="supports", phenomenon_label="landfill_urban")
    assert effective_stance(rec)[0] == "supports"


# ------------------------------------------------------------------ EP-05: Multi-step supersession chains & cycles
def test_ep05_transitive_supersession_and_cycles():
    r_c = _doc("C", stance="supports")
    r_b = _doc("B", hypothesis="non_wildfire_origin", phenomenon_label="landfill_urban", superseded_by_record_id="C", superseded_reason="Replaced by C")
    r_a = _doc("A", hypothesis="non_wildfire_origin", phenomenon_label="volcanic", superseded_by_record_id="B", superseded_reason="Replaced by B")
    a = assess_external_evidence([r_a, r_b, r_c])
    assert a.status == "externally_confirmed"
    assert a.favourable == ["C"]
    assert a.unfavourable == []

    # An unverified end of the chain supersedes nobody: B keeps counting. A does not come back, because B, usable, replaced it.
    r_c_unv = _doc("C", verification_class="unverified_reference")
    a_unv = assess_external_evidence([r_a, r_b, r_c_unv])
    assert a_unv.status == "externally_refuted"
    assert set(a_unv.unfavourable) == {"B"}

    # Cycle A -> B -> A does NOT supersede either
    cyc_a = _doc("A", superseded_by_record_id="B", superseded_reason="Cycle")
    cyc_b = _doc("B", hypothesis="non_wildfire_origin", phenomenon_label="landfill_urban", superseded_by_record_id="A", superseded_reason="Cycle")
    a_cyc = assess_external_evidence([cyc_a, cyc_b])
    assert a_cyc.status == "conflicting"
    assert set(a_cyc.favourable) == {"A"} and set(a_cyc.unfavourable) == {"B"}


# ------------------------------------------------------------------ EP-06: Merge family deduplication
def test_ep06_merge_family_dedup_keeps_different_phenomenon_and_prefers_verified():
    t_old = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)
    t_new = datetime(2026, 6, 1, 0, 0, tzinfo=timezone.utc)

    # Different phenomenon_label -> both kept
    r1 = _doc("R1", phenomenon_label="wildfire", verified_at_utc=t_old)
    r2 = _doc("R1", phenomenon_label="landfill_urban", hypothesis="vegetation_fire", verified_at_utc=t_old)
    # Use identical (agency, record_id, evidence_type, stance, hypothesis) but different phenomenon_label
    chosen_diff, _ = merge_family_evidence("E1", ["E2"], {"E1": [r1], "E2": [r2]})
    assert len(chosen_diff) == 2

    # Identical key: verified_primary_source beats newer unverified_reference
    verified_older = _doc("R2", verification_class="verified_primary_source", verified_at_utc=t_old)
    unverified_newer = _doc("R2", verification_class="unverified_reference", verified_at_utc=t_new)
    chosen_pref, _ = merge_family_evidence("E1", ["E2"], {"E1": [unverified_newer], "E2": [verified_older]})
    assert len(chosen_pref) == 1
    assert chosen_pref[0].verification_class == "verified_primary_source"


# ------------------------------------------------------------------ EP-07: Repository & Pipeline atomicity + explain_event
def test_ep07_attach_no_detections_uses_event_window_and_resets_conflicting_tier(tmp_path: Path):
    repo = EventRepository(f"sqlite:///{tmp_path / 'ep07.db'}")
    repo.init_schema()
    ev = FireEventRecord(
        event_id="EVT-NODET",
        event_uuid="00000000-0000-0000-0000-000000000001",
        lifecycle_status="closed",
        evidence_tier="externally_confirmed_wildfire",
        thermal_persistence_tier="multi_overpass_persistent",
        external_confirmation_status="externally_confirmed",
        first_seen_utc=EV_START,
        last_seen_utc=EV_END,
        duration_hours=14.0,
        detection_count=0,
        active_detection_count=0,
        overpass_count=2,
        sensor_count=1,
        sensors_json='["VIIRS_SNPP_SP"]',
        nominal_high_count=0,
        low_conf_count=0,
        frp_total_mw=0.0,
        frp_max_mw=0.0,
        frp_mean_mw=0.0,
        centroid_lat=-42.9,
        centroid_lon=-71.6,
        thermal_envelope_wkt="MULTIPOLYGON EMPTY",
        thermal_envelope_km2=0.0,
        uncertainty_flags_json="[]",
        corroboration_flags_json="[]",
        classification_rationale_json="{}",
        engine_version="1.3.3",
        updated_at_utc=NOW,
    )
    repo.upsert_events([ev])

    # Out-of-window event_date_reported must be rejected even with 0 detections
    out_of_win = _doc("D-OOW", event_date_reported="2024-01-01", published_date="2024-01-02")
    res_oow = repo.attach_external_evidence("EVT-NODET", [out_of_win])
    assert res_oow["external_confirmation_status"] == "unverified"

    # Conflicting evidence resets externally_confirmed_wildfire -> unclassified
    pro = _doc("D-PRO", event_date_reported="2025-02-20", published_date="2025-02-21")
    con = _doc(
        "D-CON",
        hypothesis="non_wildfire_origin",
        phenomenon_label="landfill_urban",
        event_date_reported="2025-02-20",
        published_date="2025-02-21",
    )
    res_conf = repo.attach_external_evidence("EVT-NODET", [pro, con])
    assert res_conf["external_confirmation_status"] == "conflicting"
    assert res_conf["evidence_tier"] == "unclassified"

    explained = repo.explain_event("EVT-NODET")
    assert explained is not None
    assert explained["plain_language_es"]["label"] == "Sin conclusión: las fuentes externas se contradicen"
    assert "Último foco de calor:" in explained["plain_language_es"]["lifecycle"]


def test_ep07_pipeline_preflight_validation_leaves_zero_orphaned_detections(tmp_path: Path, monkeypatch):
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'atomic.db'}", derived_dir=tmp_path / "derived")
    pipe = HumoPipeline(settings)
    dets = _det_df([
        dict(latitude=-42.9, longitude=-71.6, acq_date="2025-02-20", acq_time=430, satellite="N", instrument="VIIRS", confidence="h", version="2", frp=45.0, daynight="N", scan=0.375, track=0.375, bright_ti4=335.0, bright_ti5=290.0, type=0),
    ])

    def _fail_validation(events, links):
        raise ReconciliationIntegrityError("simulated RT-02 integrity failure")

    monkeypatch.setattr(pipe.repo, "validate_reconciliation_batch", _fail_validation)
    with pytest.raises(ReconciliationIntegrityError):
        pipe._process_normalized_batch(dets, mode="incremental", sources=["VIIRS_SNPP_SP"], bbox="-72,-43,-71,-42")

    with pipe.repo.SessionLocal() as session:
        det_count = session.scalar(select(func.count()).select_from(DetectionORM))
    assert det_count == 0


# ------------------------------------------------------------------ EP-08: DocumentaryEvidenceEngine maturity
def test_ep08_documentary_engine_maturity_for_undetermined_origin():
    engine = DocumentaryEvidenceEngine()
    subject = Subject(type="event", id="EVT-1")
    reg = load_registry()

    it_known = EvidenceItem(
        item_id="I1",
        subject_event_id="EVT-1",
        hypothesis="vegetation_fire",
        stance="supports",
        declared_level="primary",
        issuing_body="SNMF",
        basis="field",
        verification="verified",
        content_sha256="b" * 64,
        source_url="https://www.argentina.gob.ar/sites/default/files/2025/01/reporte.pdf",
    )
    f_known = engine.assess(subject, items=[it_known], registry=reg)
    assert f_known.maturity == "experimental"  # no result of this engine has been validated

    it_unknown = EvidenceItem(
        item_id="I2",
        subject_event_id="EVT-1",
        hypothesis="vegetation_fire",
        stance="supports",
        declared_level="secondary",
        issuing_body="UnknownBlog",
        basis="undetermined",
        verification="verified",
        content_sha256="c" * 64,
        source_url="https://unknown-blog.example.org/2.html",
    )
    f_unknown = engine.assess(subject, items=[it_unknown], registry=reg)
    assert "undetermined_origin" in f_unknown.limitations
    assert f_unknown.maturity == "experimental"
