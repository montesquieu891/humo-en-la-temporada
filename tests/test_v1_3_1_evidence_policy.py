"""Phase 1.3.1: evidence governance (contradictions, unverifiable references, circularity, storage history)."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from itertools import permutations
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from humo_platform.config import Settings
from humo_platform.engine.classifier import classify_event_evidence
from humo_platform.engine.evidence_policy import assess_external_evidence, effective_stance
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.models.domain import ExternalEvidenceRecord
from humo_platform.models.orm import ExternalEvidenceHistoryORM, ExternalEvidenceORM
from humo_platform.pipeline import HumoPipeline
from humo_platform.validation.loader import load_external_evidence_file

NOW = datetime(2026, 12, 25, 9, 0, tzinfo=timezone.utc)
V13_BUNDLE = Path("data/platform/validation/v1_3/external_evidence_v1_3.json")


def doc(rid="DOC-1", **kw) -> ExternalEvidenceRecord:
    base = dict(
        source_agency="SNMF", record_id=rid, evidence_type="official_document", verified_at_utc=NOW, consulted_at_utc=NOW, stance="supports",
        hypothesis="vegetation_fire", verification_class="verified_primary_source", phenomenon_label="wildfire",
        source_url="https://example.org/doc/1.pdf", archive_sha256="a" * 64, temporal_match=True, spatial_match=True,
    )
    return ExternalEvidenceRecord(**{**base, **kw})


def landfill(rid="LF-1", **kw) -> ExternalEvidenceRecord:
    return doc(rid, **{"hypothesis": "non_wildfire_origin", "phenomenon_label": "landfill_urban", "source_agency": "Municipalidad", **kw})


def sat(status="burn_scar_detected", **kw) -> ExternalEvidenceRecord:
    base = dict(
        source_agency="Copernicus", record_id="S2-1", evidence_type="sentinel2_dnbr", verified_at_utc=NOW, observation_status=status,
        stance="supports" if status == "burn_scar_detected" else "inconclusive", s2_pre_item_id="A", s2_post_item_id="B",
        s2_scar_observed={"burn_scar_detected": True, "no_scar_detected": False}.get(status),
    )
    return ExternalEvidenceRecord(**{**base, **kw})


def dets():
    rows = [dict(latitude=-42.9, longitude=-71.6, acq_date="2025-02-20", acq_time=t, satellite="N", instrument="VIIRS", confidence="h", version="2", frp=45.0,
                 daynight="N", scan=0.375, track=0.375, bright_ti4=335.0, bright_ti5=290.0, type=0) for t in (430, 1730)]
    return normalize_firms_dataframe(pd.DataFrame(rows), "t", "t.csv", "VIIRS_SNPP_SP")


# ---------------------------------------------------------------- what a single record may claim
@pytest.mark.parametrize("change", [
    {"verification_class": "unverified_reference"}, {"verification_class": "invalid_reference"}, {"source_url": None}, {"archive_sha256": None},
    {"temporal_match": False}, {"temporal_match": None}, {"spatial_match": False}, {"spatial_match": None}, {"derived_from_satellite_only": True}, {"s2_pre_item_id": "S2X"},
])
def test_documentary_record_missing_any_requirement_never_counts(change):
    rec = doc(**change)
    assert effective_stance(rec)[0] == "unverified"
    assert assess_external_evidence([rec]).status == "unverified"


def test_status_confirmed_alone_no_longer_confirms():
    rec = ExternalEvidenceRecord(source_agency="APN", record_id="X", evidence_type="official_agency_report", verified_at_utc=NOW, status="confirmed", source_url="https://www.argentina.gob.ar/")
    assert rec.stance == "supports" and assess_external_evidence([rec]).status == "unverified"


def test_satellite_never_confirms_nor_refutes_a_wildfire():
    a = assess_external_evidence([sat()])
    assert (a.status, a.support_level) == ("burned_area_supported", "satellite")
    assert assess_external_evidence([sat("no_scar_detected")]).status == "unverified"
    assert effective_stance(sat("no_scar_detected", stance="refutes"))[0] == "unverified"
    assert effective_stance(sat(hypothesis="vegetation_fire"))[0] == "unverified"


def test_satellite_record_without_v131_status_does_not_count():
    assert effective_stance(sat(observation_status=None))[0] == "unverified"


# ---------------------------------------------------------------- combinations
@pytest.mark.parametrize("records,status,balance", [
    ([], "unverified", "insufficient"),
    ([doc()], "externally_confirmed", "favourable"),
    ([landfill()], "externally_refuted", "unfavourable"),
    ([doc(stance="refutes")], "externally_refuted", "unfavourable"),
    ([doc(), landfill()], "conflicting", "contradictory"),
    ([doc(), doc("DOC-2", stance="refutes")], "conflicting", "contradictory"),
    ([sat(), landfill()], "conflicting", "contradictory"),
    ([sat(), doc(), landfill()], "conflicting", "contradictory"),
    ([sat("no_scar_detected"), doc()], "externally_confirmed", "favourable"),
    ([doc(), landfill(verification_class="unverified_reference")], "externally_confirmed", "favourable"),
    ([landfill(), doc(verification_class="unverified_reference")], "externally_refuted", "unfavourable"),
    ([doc(stance="inconclusive"), landfill(stance="inconclusive")], "unverified", "insufficient"),
])
def test_combination_is_order_independent_and_never_silences_a_side(records, status, balance):
    for perm in permutations(records):
        a = assess_external_evidence(perm)
        assert (a.status, a.balance) == (status, balance)
        assert len(a.favourable) + len(a.unfavourable) + len(a.not_counted) == len(records)


def test_many_favourable_records_do_not_outvote_one_unfavourable():
    a = assess_external_evidence([doc(f"D{i}") for i in range(20)] + [landfill()])
    assert a.status == "conflicting" and a.unfavourable == ["LF-1"] and len(a.favourable) == 20


def test_supersession_needs_a_reason_and_a_usable_replacement():
    with pytest.raises(ValueError):
        landfill(superseded_by_record_id="DOC-1")
    old = landfill(superseded_by_record_id="DOC-1", superseded_reason="Municipality corrected the location.")
    assert assess_external_evidence([doc(), old]).status == "externally_confirmed"
    assert assess_external_evidence([doc(verification_class="unverified_reference"), old]).status == "externally_refuted"
    assert assess_external_evidence([old]).status == "externally_refuted"


# ---------------------------------------------------------------- classifier
def test_conflict_keeps_thermal_tier_and_lists_both_sides():
    base = classify_event_evidence(dets())
    r = classify_event_evidence(dets(), external_evidence=[doc(), landfill()])
    assert r.evidence_tier == base.evidence_tier == "probable_wildfire"
    assert r.external_confirmation_status == "conflicting"
    assert {"conflicting_external_evidence", "no_external_wildfire_confirmation"} <= set(r.uncertainty_flags)
    a = r.classification_rationale["external_evidence_assessment"]
    assert a["favourable"] == ["DOC-1"] and a["unfavourable"] == ["LF-1"]


@pytest.mark.parametrize("status,present,absent", [
    ("burn_scar_detected", None, "no_burned_area_sentinel2_validation"),
    ("no_scar_detected", "sentinel2_observed_no_scar_above_threshold", "no_burned_area_sentinel2_validation"),
    ("scar_signal_not_robust", "sentinel2_scar_signal_not_attributable", "no_burned_area_sentinel2_validation"),
    ("insufficient_clear_observations", "no_burned_area_sentinel2_validation", "sentinel2_observed_no_scar_above_threshold"),
])
def test_sentinel2_flags_match_the_observation(status, present, absent):
    r = classify_event_evidence(dets(), external_evidence=[sat(status)])
    assert absent not in r.uncertainty_flags and (present is None or present in r.uncertainty_flags)
    assert ("sentinel2_burned_surface_detected" in r.corroboration_flags) == (status == "burn_scar_detected")
    assert r.evidence_tier == "probable_wildfire"  # satellite evidence never changes the tier


def test_pre_v131_sentinel2_records_set_no_flags():
    old = sat(observation_status=None, s2_scar_observed=False)
    r = classify_event_evidence(dets(), external_evidence=[old])
    assert "no_burned_area_sentinel2_validation" in r.uncertainty_flags and "sentinel2_observed_no_scar_above_threshold" not in r.uncertainty_flags


# ---------------------------------------------------------------- storage
def _pipe(tmp_path):
    pipe = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'e.db'}", data_dir=tmp_path / "platform"))
    pipe._process_normalized_batch(dets(), "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-41")
    return pipe, pipe.repo.load_all_events()[0].event_id


def test_history_keeps_every_version_and_conflict_survives_reprocessing(tmp_path):
    pipe, eid = _pipe(tmp_path)
    pipe.repo.attach_external_evidence(eid, [doc()])
    pipe.repo.attach_external_evidence(eid, [doc()])  # identical: no new history row
    pipe.repo.attach_external_evidence(eid, [doc(claim="corrected text")])
    out = pipe.repo.attach_external_evidence(eid, [landfill()])
    assert out["external_confirmation_status"] == "conflicting"
    with Session(pipe.repo.engine) as s:
        assert s.scalar(select(func.count()).select_from(ExternalEvidenceORM)) == 2
        hist = s.scalars(select(ExternalEvidenceHistoryORM)).all()
        assert len(hist) == 3 and {h.resulting_status for h in hist} == {"externally_confirmed", "conflicting"}
    pipe._process_normalized_batch(dets(), "incremental", ["VIIRS_SNPP_SP"], "-72,-43,-71,-41")
    ev = pipe.repo.load_all_events()[0]
    assert ev.external_confirmation_status == "conflicting" and ev.evidence_tier == "probable_wildfire"


def test_phase_1_3_bundle_confirms_nothing_under_v131_policy():
    by: dict[str, list] = {}
    for r in json.loads(V13_BUNDLE.read_text(encoding="utf-8"))["records"]:
        by.setdefault(r["event_id"], []).append(ExternalEvidenceRecord.model_validate(r))
    assert len(by) > 20
    assert {assess_external_evidence(v).status for v in by.values()} == {"unverified"}


# ---------------------------------------------------------------- PostGIS
PG = pytest.mark.skipif(not os.getenv("HUMO_TEST_POSTGIS_URL"), reason="HUMO_TEST_POSTGIS_URL not set")


@PG
@pytest.mark.parametrize("bad", ["stance = 'maybe'", "evidence_domain = 'satellite', hypothesis = 'vegetation_fire'", "verification_class = 'verified_primary_source', archive_sha256 = NULL", "superseded_by_record_id = 'X', superseded_reason = NULL"])
def test_postgis_constraints_reject_ungoverned_evidence(bad):
    eng = create_engine(os.environ["HUMO_TEST_POSTGIS_URL"], future=True)
    with eng.connect() as conn:
        if not conn.execute(text("SELECT count(*) FROM external_evidence")).scalar_one():
            pytest.skip("no evidence loaded")
        with pytest.raises(IntegrityError):
            conn.execute(text(f"UPDATE external_evidence SET {bad} WHERE evidence_id = (SELECT min(evidence_id) FROM external_evidence)"))
        conn.rollback()
    eng.dispose()


@PG
def test_postgis_every_confirmed_event_has_a_traceable_document():
    eng = create_engine(os.environ["HUMO_TEST_POSTGIS_URL"], future=True)
    with eng.connect() as conn:
        orphans = conn.execute(text("""
            SELECT count(*) FROM fire_events f WHERE f.external_confirmation_status = 'externally_confirmed' AND NOT EXISTS (
              SELECT 1 FROM external_evidence e WHERE e.event_id = f.event_id AND e.evidence_domain = 'documentary' AND e.stance = 'supports'
                 AND e.verification_class IN ('verified_primary_source','verified_secondary_source') AND e.temporal_match AND e.spatial_match)""")).scalar_one()
        assert orphans == 0
    eng.dispose()
