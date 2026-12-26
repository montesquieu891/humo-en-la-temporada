"""SYNTHETIC. Equivalence against associator_reference.py, RT-01 evidence inheritance, and RT-02 split collision."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from benchmarks.associator_reference import associate_detections as ref_associate
from benchmarks.equivalence import digest, light, persisted_state
from benchmarks.synthetic import firms_frame
from humo_platform.engine.associator import associate_detections
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.models.domain import ExternalEvidenceRecord
from humo_platform.models.evidence_family import INHERITED_EVIDENCE_FLAG, INHERITED_EVIDENCE_KEY

T0 = datetime(2022, 3, 1, 5, 0, tzinfo=timezone.utc)


def _det(uid: str, hours: float, lat: float, lon: float, source_class: str = "presumed_vegetation") -> SimpleNamespace:
    dt = T0 + timedelta(hours=hours)
    return SimpleNamespace(
        detection_uid=uid,
        run_id="run1",
        source_product="VIIRS_SNPP_SP",
        sensor_family="VIIRS",
        processing_tier="SP",
        satellite="SNPP",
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
        source_class=source_class,
        daynight="N",
        version="2",
        raw_file_or_url="synthetic.csv",
        raw_metadata_json="{}",
        ingested_at_utc=T0,
        superseded_by=None,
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
        archive_sha256="c" * 64,
        temporal_match=True,
        spatial_match=True,
    )


def test_sha256_equivalence_against_reference_on_synthetic_and_incremental() -> None:
    df = firms_frame(400, mode="archive")
    recs = normalize_firms_dataframe(df, run_id="bench", raw_file_or_url="synthetic.csv", source_product="VIIRS_SNPP_SP")
    dets = light(recs)

    ref_now = max(d.acq_datetime_utc for d in dets)
    opt_full = associate_detections(dets, reference_now_utc=ref_now)
    ref_full = ref_associate(dets, reference_now_utc=ref_now)
    assert digest(opt_full) == digest(ref_full)

    # Incremental + late-arrival pass: omit 60 detections, persist state, then re-associate all
    dets_chrono = sorted(dets, key=lambda d: d.acq_datetime_utc)
    partial = dets_chrono[:-60]
    opt_1 = associate_detections(partial, reference_now_utc=ref_now)
    ref_1 = ref_associate(partial, reference_now_utc=ref_now)
    assert digest(opt_1) == digest(ref_1)

    state_opt = persisted_state(opt_1)
    state_ref = persisted_state(ref_1)
    opt_2 = associate_detections(dets, reference_now_utc=ref_now, **state_opt)
    ref_2 = ref_associate(dets, reference_now_utc=ref_now, **state_ref)
    assert digest(opt_2) == digest(ref_2)


def test_rt01_merge_evidence_inheritance_direct_transitive_and_conflict() -> None:
    # Three fronts ~5 km apart that converge via bridging detections: C -> B -> A
    # 1 deg lat ~ 111 km -> 0.045 deg ~ 5.0 km; bridge at 0.0225 deg (~2.5 km from each)
    d_a = _det("da", 0.0, -41.500, -71.500)
    d_b = _det("db", 1.0, -41.545, -71.500)
    d_c = _det("dc", 2.0, -41.590, -71.500)
    d_bridge_ab = _det("dab", 12.0, -41.5225, -71.500)
    d_bridge_bc = _det("dbc", 24.0, -41.5675, -71.500)
    dets = [d_a, d_b, d_c, d_bridge_ab, d_bridge_bc]

    # First run without bridges to discover initial event IDs
    base = associate_detections([d_a, d_b, d_c], reference_now_utc=T0 + timedelta(hours=30))
    id_by_uid = {l.detection_uid: l.initial_event_id for l in base.links}
    eid_a, eid_b, eid_c = id_by_uid["da"], id_by_uid["db"], id_by_uid["dc"]
    assert len({eid_a, eid_b, eid_c}) == 3

    # Attach supporting evidence to C (3-way transitive child) and refuting evidence to B, supporting to A
    ext_map = {
        eid_a: [_ext("DOC-A", stance="supports", days=0)],
        eid_b: [_ext("DOC-B", stance="refutes", days=1)],
        eid_c: [_ext("DOC-C", stance="supports", days=2)],
    }
    out = associate_detections(
        dets,
        external_evidence_by_event=ext_map,
        reference_now_utc=T0 + timedelta(hours=30),
    )
    by_id = {e.event_id: e for e in out.events}
    assert by_id[eid_b].lifecycle_status == "merged"
    assert by_id[eid_c].lifecycle_status == "merged"
    canon = by_id[eid_a]
    assert canon.lifecycle_status != "merged"
    assert canon.external_confirmation_status == "conflicting"
    assert INHERITED_EVIDENCE_FLAG in canon.uncertainty_flags_json
    assert INHERITED_EVIDENCE_KEY in canon.classification_rationale_json


def test_rt01_late_arrival_reconciliation_inherits_evidence() -> None:
    # Run 1: d_late arrives first and forms EVT_LATE with external evidence
    d_early = _det("dearly", 0.0, -41.500, -71.500)
    d_late = _det("dlate", 12.0, -41.510, -71.500)
    out1 = associate_detections([d_late], reference_now_utc=T0 + timedelta(hours=24))
    eid_late = out1.events[0].event_id

    # Run 2: d_early arrives (earlier timestamp) and absorbs d_late into EVT_EARLY; EVT_LATE is reconciled as merged
    state1 = persisted_state(out1)
    out2 = associate_detections(
        [d_early, d_late],
        external_evidence_by_event={eid_late: [_ext("DOC-LATE", stance="supports")]},
        reference_now_utc=T0 + timedelta(hours=24),
        **state1,
    )
    by_id = {e.event_id: e for e in out2.events}
    assert by_id[eid_late].lifecycle_status == "merged"
    canon_id = by_id[eid_late].canonical_event_id
    assert canon_id is not None
    canon = by_id[canon_id]
    assert canon.external_confirmation_status == "externally_confirmed"
    assert INHERITED_EVIDENCE_FLAG in canon.uncertainty_flags_json


def test_rt02_split_is_declared_in_candidate_miss_and_late_arrival() -> None:
    # Case 1: prev_link.initial_event_id already exists in events_by_id when candidates is empty
    d1 = _det("d1", 0.0, -41.500, -71.500)
    d2 = _det("d2", 200.0, -41.500, -71.500)  # > max_gap_hours=120h -> no candidates
    link_d1 = SimpleNamespace(detection_uid="d1", initial_event_id="EVT-SHARED")
    link_d2 = SimpleNamespace(detection_uid="d2", initial_event_id="EVT-SHARED")
    out = associate_detections([d1, d2], existing_links={"d1": link_d1, "d2": link_d2}, reference_now_utc=T0 + timedelta(hours=210))
    assert len(out.events) == 2 and "EVT-SHARED" in {e.event_id for e in out.events}
    assert all("event_split_after_data_change" in e.uncertainty_flags_json for e in out.events)

    # Case 2: late-arrival reconciliation where linked_now for old_eid points to >1 canonical roots
    d_early_a = _det("dea", 0.0, -41.000, -71.000)
    d_early_b = _det("deb", 0.0, -42.000, -71.000)
    da = _det("da", 1.0, -41.001, -71.000)
    db = _det("db", 1.0, -42.001, -71.000)
    link_a = SimpleNamespace(detection_uid="da", initial_event_id="EVT-OLD")
    link_b = SimpleNamespace(detection_uid="db", initial_event_id="EVT-OLD")
    out = associate_detections(
        [d_early_a, d_early_b, da, db],
        existing_links={"da": link_a, "db": link_b},
        existing_events_meta={"EVT-OLD": {"event_uuid": "00000000-0000-0000-0000-000000000001"}},
        reference_now_utc=T0 + timedelta(hours=10),
    )
    live = [e for e in out.events if e.lifecycle_status != "merged"]
    old = next(e for e in out.events if e.event_id == "EVT-OLD")
    assert len(live) == 2 and sum(e.detection_count for e in live) == 4
    assert old.lifecycle_status == "merged" and old.canonical_event_id in {e.event_id for e in live}
    assert all("event_split_after_data_change" in e.uncertainty_flags_json for e in live)
