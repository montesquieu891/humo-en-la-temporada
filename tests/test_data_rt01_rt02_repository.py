"""SYNTHETIC. Tests for RT-01 (merged family external evidence in repository) and RT-02 (refusal-to-write)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import func, select

from humo_platform.models.domain import (
    DetectionRecord,
    EventDetectionLinkRecord,
    EventMergeRecord,
    ExternalEvidenceRecord,
    FireEventRecord,
)
from humo_platform.models.evidence_family import INHERITED_EVIDENCE_FLAG, INHERITED_EVIDENCE_KEY
from humo_platform.models.orm import ExternalEvidenceHistoryORM, FireEventORM
from humo_platform.storage.repository import EventRepository, ReconciliationIntegrityError

T0 = datetime(2022, 2, 1, 5, 0, tzinfo=timezone.utc)


def _det(uid: str, hours: float = 0.0, lat: float = -41.5, lon: float = -71.5) -> DetectionRecord:
    dt = T0 + timedelta(hours=hours)
    return DetectionRecord(
        detection_uid=uid,
        run_id="run1",
        source_product="VIIRS_SNPP_SP",
        sensor_family="VIIRS",
        processing_tier="SP",
        satellite="N",
        instrument="VIIRS",
        acq_datetime_utc=dt,
        acq_date=dt.strftime("%Y-%m-%d"),
        acq_time_hhmm=dt.strftime("%H%M"),
        acq_datetime_local=dt.strftime("%Y-%m-%dT%H:%M:%S"),
        latitude=lat,
        longitude=lon,
        brightness_primary_k=335.0,
        brightness_secondary_k=292.0,
        frp_mw=15.0,
        scan_km=0.4,
        track_km=0.4,
        footprint_radius_km=0.4,
        confidence_raw="n",
        confidence_tier="nominal",
        firms_type=0,
        source_class="presumed_vegetation",
        daynight="N",
        version="2",
        raw_file_or_url="synthetic.csv",
        raw_metadata_json="{}",
        ingested_at_utc=T0,
    )


def _event(
    event_id: str,
    status: str = "active",
    canonical_event_id: str | None = None,
    detection_count: int = 1,
) -> FireEventRecord:
    return FireEventRecord(
        event_id=event_id,
        event_uuid=f"00000000-0000-0000-0000-{abs(hash(event_id)) % 10**12:012d}",
        lifecycle_status=status,
        evidence_tier="unclassified",
        thermal_persistence_tier="single_detection" if detection_count <= 1 else "multi_overpass_persistent",
        external_confirmation_status="unverified",
        external_evidence_json="[]",
        canonical_event_id=canonical_event_id,
        first_seen_utc=T0,
        last_seen_utc=T0 + timedelta(hours=12),
        duration_hours=12.0,
        detection_count=detection_count,
        active_detection_count=detection_count,
        pre_merge_detection_count=1 if status == "merged" else None,
        pre_merge_frp_total_mw=15.0 if status == "merged" else None,
        overpass_count=0 if status == "merged" else 2,
        sensor_count=0 if status == "merged" else 1,
        sensors_json="[]" if status == "merged" else '["VIIRS_SNPP_SP"]',
        nominal_high_count=detection_count,
        low_conf_count=0,
        frp_total_mw=0.0 if status == "merged" else 15.0 * detection_count,
        frp_max_mw=0.0 if status == "merged" else 15.0,
        frp_mean_mw=0.0 if status == "merged" else 15.0,
        frp_max_overpass_sum_mw=0.0 if status == "merged" else 15.0,
        centroid_lat=-41.5,
        centroid_lon=-71.5,
        thermal_envelope_wkt="MULTIPOLYGON EMPTY" if status == "merged" else "MULTIPOLYGON (((-71.51 -41.51, -71.49 -41.51, -71.49 -41.49, -71.51 -41.49, -71.51 -41.51)))",
        thermal_envelope_km2=0.0 if status == "merged" else 1.0,
        area_projection_epsg=32719,
        nearest_locality_name="Bariloche",
        nearest_locality_km=10.0,
        uncertainty_flags_json="[]",
        corroboration_flags_json="[]",
        classification_rationale_json="{}",
        engine_version="1.3.2",
        updated_at_utc=T0,
    )


def _link(uid: str, initial_id: str, current_id: str) -> EventDetectionLinkRecord:
    return EventDetectionLinkRecord(
        detection_uid=uid,
        initial_event_id=initial_id,
        current_event_id=current_id,
        associated_at_utc=T0,
        association_distance_km=0.1,
        time_since_prev_hours=0.0,
        association_reason="spatiotemporal_front_match",
    )


def _ext(rid: str, stance: str = "supports", days: int = 0) -> ExternalEvidenceRecord:
    return ExternalEvidenceRecord(
        source_agency="SPLIF",
        record_id=rid,
        evidence_type="official_report",
        verified_at_utc=T0 + timedelta(days=days),
        stance=stance,
        phenomenon_label="wildfire",
        verification_class="verified_primary_source",
        source_url=f"https://example.org/{rid}",
        archive_sha256="b" * 64,
        temporal_match=True,
        spatial_match=True,
    )


def test_rt01_attach_to_child_after_merge_updates_canonical_and_explain(tmp_path: Path) -> None:
    repo = EventRepository(f"sqlite:///{tmp_path / 'rt01.db'}")
    repo.init_schema()
    d1, d2 = _det("d1", 0.0), _det("d2", 14.0)
    repo.insert_detections_idempotent([d1, d2])

    ev_canon = _event("EVT-CANON", status="active", detection_count=2)
    ev_child = _event("EVT-CHILD", status="merged", canonical_event_id="EVT-CANON", detection_count=0)
    links = [_link("d1", "EVT-CANON", "EVT-CANON"), _link("d2", "EVT-CHILD", "EVT-CANON")]
    merge = EventMergeRecord(
        merge_id="m1",
        merged_event_id="EVT-CHILD",
        canonical_event_id="EVT-CANON",
        merged_at_utc=T0 + timedelta(hours=14),
        trigger_detection_uid="d2",
        merge_distance_km=0.2,
        reason="converging_fire_fronts_within_spatiotemporal_radius",
    )
    repo.reconcile_events_transactional([ev_canon, ev_child], links, [merge], run_id="r1")

    res = repo.attach_external_evidence("EVT-CHILD", [_ext("R1", stance="supports")])
    assert res["event_id"] == "EVT-CHILD"
    assert res["canonical_event_id"] == "EVT-CANON"
    assert res["evidence_count"] == 1
    assert res["external_confirmation_status"] == "externally_confirmed"

    explained = repo.explain_event("EVT-CANON")
    assert explained is not None
    assert INHERITED_EVIDENCE_FLAG in explained["what_remains_uncertain"]
    assert explained["inherited_external_evidence"][0]["event_id"] == "EVT-CHILD"
    assert INHERITED_EVIDENCE_KEY in explained["classification_rationale"]
    assert len(explained["external_evidence"]) == 1

    with repo.SessionLocal() as session:
        h = session.scalars(select(ExternalEvidenceHistoryORM)).one()
        assert h.resulting_status == "externally_confirmed"


def test_rt01_attach_before_merge_and_contradiction_preserved(tmp_path: Path) -> None:
    repo = EventRepository(f"sqlite:///{tmp_path / 'rt01_conflict.db'}")
    repo.init_schema()
    d1, d2 = _det("d1", 0.0), _det("d2", 14.0)
    repo.insert_detections_idempotent([d1, d2])

    # Before merge: two separate events, attach refutes to child
    ev_a = _event("EVT-A", status="active", detection_count=1)
    ev_b = _event("EVT-B", status="active", detection_count=1)
    repo.reconcile_events_transactional(
        [ev_a, ev_b],
        [_link("d1", "EVT-A", "EVT-A"), _link("d2", "EVT-B", "EVT-B")],
        [],
        run_id="r1",
    )
    repo.attach_external_evidence("EVT-B", [_ext("R-REFUTE", stance="refutes")])

    # Now EVT-B merges into EVT-A, and EVT-A gets a supporting report
    ev_a2 = _event("EVT-A", status="active", detection_count=2)
    ev_b2 = _event("EVT-B", status="merged", canonical_event_id="EVT-A", detection_count=0)
    repo.reconcile_events_transactional(
        [ev_a2, ev_b2],
        [_link("d1", "EVT-A", "EVT-A"), _link("d2", "EVT-B", "EVT-A")],
        [],
        run_id="r2",
    )
    res = repo.attach_external_evidence("EVT-A", [_ext("R-SUPP", stance="supports", days=1)])
    assert res["canonical_event_id"] == "EVT-A"
    assert res["evidence_count"] == 2
    assert res["external_confirmation_status"] == "conflicting"


def test_rt01_event_without_detections_uses_assessment_and_annotate_inherited(tmp_path: Path) -> None:
    repo = EventRepository(f"sqlite:///{tmp_path / 'rt01_nodet.db'}")
    repo.init_schema()
    ev_canon = _event("EVT-CANON", status="active", detection_count=0)
    ev_child = _event("EVT-CHILD", status="merged", canonical_event_id="EVT-CANON", detection_count=0)
    repo.upsert_events([ev_canon, ev_child])

    res = repo.attach_external_evidence("EVT-CHILD", [_ext("R1", stance="supports")])
    assert res["canonical_event_id"] == "EVT-CANON"
    assert res["external_confirmation_status"] == "externally_confirmed"
    explained = repo.explain_event("EVT-CANON")
    assert explained is not None
    assert INHERITED_EVIDENCE_FLAG in explained["what_remains_uncertain"]
    assert explained["inherited_external_evidence"][0]["event_id"] == "EVT-CHILD"


def test_rt02_refusal_to_write_rejects_bad_batches_atomically(tmp_path: Path) -> None:
    repo = EventRepository(f"sqlite:///{tmp_path / 'rt02.db'}")
    repo.init_schema()
    d1, d2 = _det("d1", 0.0), _det("d2", 12.0)
    repo.insert_detections_idempotent([d1, d2])

    # 1. Duplicate event_id
    with pytest.raises(ReconciliationIntegrityError, match="Duplicate event_id"):
        repo.reconcile_events_transactional(
            [_event("EVT-1", detection_count=1), _event("EVT-1", detection_count=1)],
            [_link("d1", "EVT-1", "EVT-1")],
            [],
            run_id="bad1",
        )
    assert repo.load_all_events() == []

    # 2. Missing target event
    with pytest.raises(ReconciliationIntegrityError, match="missing current_event_id"):
        repo.reconcile_events_transactional(
            [_event("EVT-1", detection_count=1)],
            [_link("d1", "EVT-1", "EVT-MISSING")],
            [],
            run_id="bad2",
        )
    assert repo.load_all_events() == []

    # 3. Link targeting merged event
    with pytest.raises(ReconciliationIntegrityError, match="targets merged event"):
        repo.reconcile_events_transactional(
            [_event("EVT-1", status="merged", canonical_event_id="EVT-2", detection_count=0), _event("EVT-2", detection_count=0)],
            [_link("d1", "EVT-1", "EVT-1")],
            [],
            run_id="bad3",
        )
    assert repo.load_all_events() == []

    # 4. detection_count mismatch
    with pytest.raises(ReconciliationIntegrityError, match="detection_count"):
        repo.reconcile_events_transactional(
            [_event("EVT-1", detection_count=2)],
            [_link("d1", "EVT-1", "EVT-1")],
            [],
            run_id="bad4",
        )
    assert repo.load_all_events() == []

    # Persist valid initial state with EVT-1 (d1, d2)
    repo.reconcile_events_transactional(
        [_event("EVT-1", detection_count=2)],
        [_link("d1", "EVT-1", "EVT-1"), _link("d2", "EVT-1", "EVT-1")],
        [],
        run_id="ok1",
    )

    # 5. Split lineage: EVT-1's links split across EVT-1 and EVT-2 without merge
    with pytest.raises(ReconciliationIntegrityError, match="Split lineage"):
        repo.reconcile_events_transactional(
            [_event("EVT-1", detection_count=1), _event("EVT-2", detection_count=1)],
            [_link("d1", "EVT-1", "EVT-1"), _link("d2", "EVT-1", "EVT-2")],
            [],
            run_id="bad5",
        )
    # DB remains intact at ok1 state
    with repo.SessionLocal() as session:
        assert session.scalar(select(func.count()).select_from(FireEventORM)) == 1
