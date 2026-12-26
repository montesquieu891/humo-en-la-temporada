"""Adversarial Red Team suite RT-01 through RT-20 (100% synthetic data, zero reserved files)."""
from __future__ import annotations

import os
import shutil
import socket
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import pytest
from shapely.geometry import box
from sqlalchemy import func, select

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import rt_synth as S
from humo_platform.burn.imagery import BoxGrid, SceneSet, Sentinel2, find_scenes
from humo_platform.engine.associator import associate_detections
from humo_platform.engine.classifier import classify_event_evidence, tier_from_assessment
from humo_platform.engine.evidence_policy import assess_external_evidence, effective_stance
from humo_platform.engine.geo import circular_mean_lon, compute_thermal_envelope
from humo_platform.engine.product_text import (
    CONTROLLED_BURN_ES,
    WARNINGS_ES,
    burned_area_statements,
    describe_event,
)
from humo_platform.epistemic.types import Coverage, InputRef, NotQuantified, Subject
from humo_platform.ingestion.firms_client import (
    FirmsApiError,
    FirmsClient,
    FirmsRateLimitError,
    FirmsSchemaError,
    FirmsTruncatedError,
)
from humo_platform.ingestion.firms_csv import parse_firms_csv
from humo_platform.intelligence.contracts import Finding
from humo_platform.intelligence.resolver import resolve
from humo_platform.models.domain import ExternalEvidenceRecord
from humo_platform.models.evidence_family import INHERITED_EVIDENCE_FLAG, family_of
from humo_platform.models.orm import EventSnapshotORM, FireEventORM
from humo_platform.storage.repository import (
    EventRepository,
    reconstruct_detection_state,
)
from humo_platform.time_utils import ensure_utc
from humo_platform.validation.s2_dnbr import SceneAccessError

SHA_A = "a" * 64
SHA_B = "b" * 64
SHA_C = "c" * 64


# ---------------------------------------------------------------------------
# RT-01: Converging merge & late-arrival merge preserve evidence & flag
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "stance,hypothesis,label,expected_status,expected_tier",
    [
        ("supports", "vegetation_fire", "wildfire", "externally_confirmed", "externally_confirmed_wildfire"),
        ("refutes", "vegetation_fire", "false_positive", "externally_refuted", "other_thermal_anomaly"),
    ],
)
def test_rt01_converging_and_late_arrival_merge_preserve_evidence(
    tmp_path, stance, hypothesis, label, expected_status, expected_tier
):
    # Two separate events (6 km apart at t=0), bridged at t=2h by a detection 3 km from each.
    d_a = S.row(north_km=0.0, hours=0.0)
    d_b = S.row(north_km=6.0, hours=0.0)
    d_bridge = S.row(north_km=3.0, hours=2.0)

    init_out = S.events([d_a, d_b])
    assert len(S.canonical(init_out)) == 2
    ev_a = next(e for e in init_out.events if abs(e.centroid_lat - S.LAT) < 0.01)
    ev_b = next(e for e in init_out.events if e.event_id != ev_a.event_id)

    doc_b = S.document(record_id=f"DOC-{stance}", stance=stance, hypothesis=hypothesis, phenomenon_label=label)

    # 1) Associator path: converging merge with pre-existing evidence on ev_b
    merged_out = associate_detections(
        S.dets([d_a, d_b, d_bridge]),
        existing_links={l.detection_uid: l for l in init_out.links},
        external_evidence_by_event={ev_b.event_id: [doc_b]},
    )
    canon_evs = S.canonical(merged_out)
    assert len(canon_evs) == 1
    canon = canon_evs[0]
    assert canon.external_confirmation_status == expected_status
    assert canon.evidence_tier == expected_tier
    assert INHERITED_EVIDENCE_FLAG in canon.uncertainty_flags_json

    # 2) Repository path: persist initial 2 events, attach doc_b to ev_b, then run late-arrival merge
    pipe = S.pipeline(tmp_path, name=f"rt01_{stance}.db")
    S.run(pipe, [d_a, d_b])
    pipe.repo.attach_external_evidence(ev_b.event_id, [doc_b])
    S.run(pipe, [d_bridge])

    with pipe.repo.SessionLocal() as ses:
        db_canon = ses.get(FireEventORM, canon.event_id)
        assert db_canon is not None
        assert db_canon.lifecycle_status != "merged"
        assert db_canon.external_confirmation_status == expected_status
        assert db_canon.evidence_tier == expected_tier
        assert INHERITED_EVIDENCE_FLAG in db_canon.uncertainty_flags_json


def test_rt01_merge_preserves_contradiction_across_associator_and_repository(tmp_path):
    d_a = S.row(north_km=0.0, hours=0.0)
    d_b = S.row(north_km=6.0, hours=0.0)
    d_bridge = S.row(north_km=3.0, hours=2.0)

    init_out = S.events([d_a, d_b])
    ev_a = next(e for e in init_out.events if abs(e.centroid_lat - S.LAT) < 0.01)
    ev_b = next(e for e in init_out.events if e.event_id != ev_a.event_id)

    doc_sup = S.document(record_id="DOC-SUP", source_agency="Agency A", stance="supports")
    doc_ref = S.document(record_id="DOC-REF", source_agency="Agency B", stance="refutes", phenomenon_label="false_positive")

    merged_out = associate_detections(
        S.dets([d_a, d_b, d_bridge]),
        existing_links={l.detection_uid: l for l in init_out.links},
        external_evidence_by_event={ev_a.event_id: [doc_sup], ev_b.event_id: [doc_ref]},
    )
    canon = S.canonical(merged_out)[0]
    assert canon.external_confirmation_status == "conflicting"
    assert INHERITED_EVIDENCE_FLAG in canon.uncertainty_flags_json

    pipe = S.pipeline(tmp_path, name="rt01_conflict.db")
    S.run(pipe, [d_a, d_b])
    pipe.repo.attach_external_evidence(ev_a.event_id, [doc_sup])
    pipe.repo.attach_external_evidence(ev_b.event_id, [doc_ref])
    S.run(pipe, [d_bridge])

    with pipe.repo.SessionLocal() as ses:
        db_canon = ses.get(FireEventORM, canon.event_id)
        assert db_canon.external_confirmation_status == "conflicting"
        assert INHERITED_EVIDENCE_FLAG in db_canon.uncertainty_flags_json


# ---------------------------------------------------------------------------
# RT-02: Tightened association parameters split event -> typed error & clean DB
# ---------------------------------------------------------------------------
def test_rt02_tightened_params_split_is_declared_and_loses_nothing(tmp_path):
    """The run used to be refused. That also refused every later run when FIRMS corrected a detection, so a split is now declared."""
    rows = [S.row(north_km=0.0, hours=0.0), S.row(north_km=3.0, hours=2.0)]
    pipe = S.pipeline(tmp_path, name="rt02.db", base_assoc_km=5.0, max_gap_hours=48.0)
    S.run(pipe, rows)
    with pipe.repo.SessionLocal() as ses:
        original = ses.scalars(select(FireEventORM)).one().event_id

    S.run(S.pipeline(tmp_path, name="rt02.db", base_assoc_km=1.0, max_gap_hours=48.0), rows)
    with pipe.repo.SessionLocal() as ses:
        parts = {e.event_id: e for e in ses.scalars(select(FireEventORM))}
    assert len(parts) == 2 and original in parts
    assert all(e.detection_count == 1 and "event_split_after_data_change" in e.uncertainty_flags_json for e in parts.values())


# ---------------------------------------------------------------------------
# RT-03..RT-06, RT-13: Documentary evidence policy rejections
# ---------------------------------------------------------------------------
def test_rt03_distant_document_rejected_despite_spatial_match_true():
    doc = S.document(record_id="RT03", spatial_distance_km=400.0, spatial_match=True)
    res = assess_external_evidence([doc])
    assert res.status == "unverified"
    assert res.not_counted and res.not_counted[0]["reason"] == "spatial_distance_exceeds_tolerance"


def test_rt04_anachronistic_document_rejected_despite_temporal_match_true():
    doc = S.document(record_id="RT04", event_date_reported="1999-01-01", temporal_match=True)
    res = assess_external_evidence([doc], event_window=(S.T0, S.T0 + timedelta(hours=12)))
    assert res.status == "unverified"
    assert res.not_counted and res.not_counted[0]["reason"] == "temporal_date_inconsistent"


def test_rt05_todo_sha256_rejected():
    doc = S.document(record_id="RT05", archive_sha256="TODO")
    res = assess_external_evidence([doc])
    assert res.status == "unverified"
    assert res.not_counted and res.not_counted[0]["reason"] == "invalid_archive_sha256"


def test_rt06_controlled_burn_does_not_confirm_wildfire():
    doc = S.document(record_id="RT06", phenomenon_label="agricultural_or_controlled_burn")
    res = assess_external_evidence([doc])
    assert res.status == "unverified"
    assert res.not_counted and res.not_counted[0]["reason"] == "controlled_burn_cannot_confirm_wildfire"
    assert tier_from_assessment(res) != "externally_confirmed_wildfire"


def test_rt13_circular_satellite_only_document_cannot_confirm():
    doc = S.document(record_id="RT13", derived_from_satellite_only=True)
    st, reason = effective_stance(doc)
    assert st == "unverified"
    assert reason == "circular_satellite_source"
    res = assess_external_evidence([doc])
    assert res.status == "unverified"


# ---------------------------------------------------------------------------
# RT-07: Wildfire near cataloged volcano under proximity_free_v1 & mixed-signal
# ---------------------------------------------------------------------------
def test_rt07_volcano_proximity_free_and_mixed_signal():
    villarrica_lat, villarrica_lon = -39.420, -71.939
    veg_rows = [S.row(lat=villarrica_lat + 0.02, lon=villarrica_lon, north_km=0.1 * k, hours=12 * k, typ=0) for k in range(4)]
    res_free = classify_event_evidence(S.dets(veg_rows), classification_policy="proximity_free_v1")
    assert res_free.evidence_tier == "probable_wildfire"
    assert "proximity_to_cataloged_volcano_requires_verification" in res_free.uncertainty_flags

    mixed_rows = [S.row(lat=villarrica_lat, lon=villarrica_lon, hours=0, typ=1)] + veg_rows[1:]
    res_mixed = classify_event_evidence(S.dets(mixed_rows), classification_policy="proximity_free_v1")
    assert res_mixed.evidence_tier == "unclassified"
    assert "mixed_volcanic_and_vegetation_thermal_signal" in res_mixed.uncertainty_flags


# ---------------------------------------------------------------------------
# RT-08: 3-way transitive merge chain (C->B->A) + cycle detection
# ---------------------------------------------------------------------------
def test_rt08_three_way_transitive_merge_and_cycle_detection():
    top, members = family_of("C", {"A": None, "B": "A", "C": "B"})
    assert top == "A"
    assert members == ["B", "C"]

    with pytest.raises(ValueError, match="Cycle"):
        family_of("A", {"A": "B", "B": "A"})

    # 3 separate events A (0km), B (6km), C (12km), bridged by D1 (3km) and D2 (9km)
    r_a = S.row(north_km=0.0, hours=0.0)
    r_b = S.row(north_km=6.0, hours=0.0)
    r_c = S.row(north_km=12.0, hours=0.0)
    init = S.events([r_a, r_b, r_c])
    assert len(S.canonical(init)) == 3

    r_d1 = S.row(north_km=3.0, hours=2.0)
    r_d2 = S.row(north_km=9.0, hours=3.0)
    merged = associate_detections(
        S.dets([r_a, r_b, r_c, r_d1, r_d2]),
        existing_links={l.detection_uid: l for l in init.links},
    )
    canon = S.canonical(merged)
    assert len(canon) == 1
    assert canon[0].detection_count == 5


# ---------------------------------------------------------------------------
# RT-09: Recurrent heat site annotation never forces non-fire classification
# ---------------------------------------------------------------------------
def test_rt09_recurrent_site_never_forces_non_fire():
    rows = [S.row(hours=12 * k) for k in range(3)]
    cls = classify_event_evidence(
        S.dets(rows),
        site_history={"status": "recurrent", "distinct_months": 6, "window_months": 36},
        classification_policy="proximity_free_v1",
    )
    assert cls.evidence_tier not in {"other_thermal_anomaly", "volcanic_or_persistent_source"}
    assert "recurrent_heat_site_requires_verification" in cls.uncertainty_flags

    # In intelligence/resolver, R5 recurrent_source_to_verify is neutral, never documented_other_origin
    subj = Subject(type="event", id="EV-RT09")
    f_site = Finding(
        question="site_context",
        subject=subj,
        engine_id="site",
        engine_version="1.0",
        epistemic_level="inference",
        result_status="value",
        stance="neutral",
        value={"months": 6},
        recurrent_or_static=True,
        uncertainty=NotQuantified(reason="empirical_threshold"),
        inputs=(InputRef(kind="detection_set", ref="EV-RT09", content_sha256=SHA_A, epistemic_level="observation"),),
    )
    f_therm = Finding(
        question="thermal_signal",
        subject=subj,
        engine_id="therm",
        engine_version="1.0",
        epistemic_level="inference",
        result_status="value",
        stance="supports",
        value={"tier": "probable_wildfire"},
        uncertainty=NotQuantified(reason="uncalibrated"),
        inputs=(InputRef(kind="detection_set", ref="EV-RT09", content_sha256=SHA_A, epistemic_level="observation"),),
    )
    concl = resolve([f_site, f_therm])
    assert concl.conclusion == "recurrent_source_to_verify"
    assert concl.rule_id == "R5"


# ---------------------------------------------------------------------------
# RT-10: Corrupt/empty/truncated/rate-limited FIRMS response raises typed error
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "payload,exc_cls",
    [
        (b"", FirmsApiError),
        (b"<html><body>502 Bad Gateway</body></html>", FirmsApiError),
        (b"Exceeding allowed transaction limit of 5000 per 10 minutes", FirmsRateLimitError),
        (
            b"latitude,longitude,bright_ti4,bright_ti5,scan,track,acq_date,acq_time,satellite,instrument,confidence,version,frp,daynight,type\n"
            b"-42.3,-71.3,330.0,290.0,0.4,0.4,2014-01-10\n",
            FirmsTruncatedError,
        ),
        (b"latitude,longitude,frp\n-42.3,-71.3,10.0\n", FirmsSchemaError),
    ],
)
def test_rt10_corrupt_firms_csv_raises_typed_error(payload, exc_cls):
    with pytest.raises(exc_cls):
        parse_firms_csv(payload, source_product="VIIRS_SNPP_SP")


def test_rt10_firms_client_never_returns_empty_on_rate_limit(monkeypatch):
    class _FakeResp:
        status_code = 200
        content = b"Transaction limit exceeded"
        text = "Transaction limit exceeded"

    client = FirmsClient(api_key="TESTKEY1234567890", pause_sec=0.0)
    monkeypatch.setattr(client, "_get", lambda url: _FakeResp())
    with pytest.raises(FirmsRateLimitError):
        client._fetch_window("VIIRS_SNPP_SP", "-72,-43,-71,-42", "2014-01-10", 1)


# ---------------------------------------------------------------------------
# RT-11: Naive datetimes rejected; timezone offsets normalized to UTC
# ---------------------------------------------------------------------------
def test_rt11_naive_datetimes_rejected_and_offsets_normalized():
    naive = datetime(2014, 1, 10, 5, 0)
    with pytest.raises(ValueError, match="Naive datetime"):
        ensure_utc(naive)

    tz_m3 = timezone(timedelta(hours=-3))
    aware = datetime(2014, 1, 10, 2, 0, tzinfo=tz_m3)
    assert ensure_utc(aware) == datetime(2014, 1, 10, 5, 0, tzinfo=timezone.utc)

    with pytest.raises(ValueError):
        ExternalEvidenceRecord(
            source_agency="A",
            record_id="R1",
            evidence_type="official_report",
            verified_at_utc=naive,
            stance="supports",
            hypothesis="vegetation_fire",
            verification_class="verified_primary_source",
        )


# ---------------------------------------------------------------------------
# RT-12: Contradictory documents, unverified supersession, relayed press copies
# ---------------------------------------------------------------------------
def test_rt12_contradiction_supersession_and_relayed_press():
    supports = [S.document(record_id=f"SUP-{i}", source_agency=f"Ag-{i}", stance="supports") for i in range(20)]
    refutes = [S.document(record_id="REF-1", source_agency="Ag-Ref", stance="refutes", phenomenon_label="false_positive")]
    res = assess_external_evidence(supports + refutes)
    assert res.status == "conflicting"
    assert res.balance == "contradictory"
    assert len(res.favourable) == 20
    assert len(res.unfavourable) == 1

    # Supersession by an unverified document is rejected: original keeps counting
    orig = S.document(record_id="ORIG", stance="supports", superseded_by_record_id="BAD-SUP", superseded_reason="typo")
    bad_sup = S.document(record_id="BAD-SUP", archive_sha256="TODO", stance="refutes")
    res_sup = assess_external_evidence([orig, bad_sup])
    assert res_sup.status == "externally_confirmed"
    assert res_sup.favourable == ["ORIG"]

    # Relayed press copies sharing independence_group count as 1 independent line
    relayed = [
        S.document(record_id=f"PRESS-{i}", source_agency=f"Outlet-{i}", independence_group="wire_copy_1")
        for i in range(3)
    ]
    res_rel = assess_external_evidence(relayed)
    assert res_rel.independent_sources == 1


# ---------------------------------------------------------------------------
# RT-15: Geospatial boundary stress
# ---------------------------------------------------------------------------
def test_rt15_geospatial_boundary_stress():
    # Antimeridian crossing: lon 179.99 and -179.99 are ~2.2 km apart
    assert abs(circular_mean_lon([179.99, -179.99])) > 179.0
    env_wkt, area_km2, _epsg = compute_thermal_envelope([(0.0, 179.99, 0.4), (0.0, -179.99, 0.4)])
    assert env_wkt.startswith("MULTIPOLYGON")
    assert area_km2 > 0.0

    # NaN, out-of-range, zero radius, polar cap must raise ValueError
    with pytest.raises(ValueError):
        compute_thermal_envelope([(float("nan"), 0.0, 0.4)])
    with pytest.raises(ValueError):
        compute_thermal_envelope([(95.0, 0.0, 0.4)])
    with pytest.raises(ValueError):
        compute_thermal_envelope([(0.0, 185.0, 0.4)])
    with pytest.raises(ValueError):
        compute_thermal_envelope([(0.0, 0.0, 0.0)])
    with pytest.raises(ValueError):
        compute_thermal_envelope([(89.99, 0.0, 5.0)])


# ---------------------------------------------------------------------------
# RT-16: Burn imagery access error -> status="failed", never clouds/absent
# ---------------------------------------------------------------------------
def test_rt16_burn_imagery_access_error_returns_failed():
    geom = box(-71.35, -42.35, -71.25, -42.25)
    grid = BoxGrid(geom, 20)
    item = {
        "id": "S2_FAKE_1",
        "properties": {"datetime": "2014-01-15T14:00:00Z", "eo:cloud_cover": 5.0, "s2:processing_baseline": "02.14"},
        "assets": {a: {"href": a} for a in ("nir08", "swir22", "scl")},
    }

    def _failing_reader(g, items, band):
        raise SceneAccessError("403 Forbidden from Planetary Computer")

    src = Sentinel2(search=lambda *a, **kw: [item], reader=_failing_reader, offset=lambda i, h: "already_applied")
    ss: SceneSet = find_scenes(src, grid, S.T0 - timedelta(days=20), S.T0 + timedelta(days=20), S.T0)
    assert ss.status == "failed"
    assert ss.unreadable == 1
    assert ss.scenes == []


# ---------------------------------------------------------------------------
# RT-17: Product text ignores unverified ha, words every flag, distinguishes burns
# ---------------------------------------------------------------------------
def test_rt17_product_text_safety_and_wording():
    unverified_doc = S.document(record_id="U1", archive_sha256="TODO", reported_burned_ha=9999.0).model_dump(mode="json")
    assert burned_area_statements([unverified_doc]) == []

    # Inherited evidence flag must be worded
    desc = describe_event(
        evidence_tier="externally_confirmed_wildfire",
        uncertainty_flags=[INHERITED_EVIDENCE_FLAG],
        evidence=[S.document(record_id="V1").model_dump(mode="json")],
        external_status="externally_confirmed",
    )
    assert WARNINGS_ES[INHERITED_EVIDENCE_FLAG] in desc["warnings"]

    # Controlled burn is distinguished from wildfire
    burn_doc = S.document(
        record_id="B1",
        phenomenon_label="agricultural_or_controlled_burn",
        reported_burned_ha=12.5,
    ).model_dump(mode="json")
    burn_desc = describe_event(
        evidence_tier="other_thermal_anomaly",
        uncertainty_flags=[],
        evidence=[burn_doc],
        external_status="unverified",
    )
    assert burn_desc["label"] == CONTROLLED_BURN_ES


# ---------------------------------------------------------------------------
# RT-18: Reserved-data barrier blocks open, sqlite3, pyarrow, subprocess, socket
# ---------------------------------------------------------------------------
def test_rt18_reserved_data_barrier_enforced(tmp_path):
    if os.environ.get("HUMO_RESERVED_AUDIT") == "1":
        pytest.skip("barrier lifted for audit")

    with pytest.raises(PermissionError, match="reserved"):
        open("data/raw/firms_crudo_sp.csv")
    with pytest.raises(PermissionError, match="reserved"):
        sqlite3.connect("data/platform/humo_platform.db")
    with pytest.raises(PermissionError, match="reserved"):
        pq.read_table("data/platform/derived/v1.3.1/events.parquet")
    with pytest.raises(PermissionError, match="reserved"):
        subprocess.run([sys.executable, "-c", "open('data/raw/firms_x.csv')"])
    with pytest.raises(PermissionError, match="network"):
        socket.create_connection(("192.0.2.1", 80), timeout=1)


# ---------------------------------------------------------------------------
# RT-19: Epistemic contract rejects simulation/forecast, non-neutral site_context, unverified absence
# ---------------------------------------------------------------------------
def test_rt19_epistemic_contract_rejections():
    subj = Subject(type="event", id="EV-RT19")
    unc = NotQuantified(reason="test")

    for bad_level in ("simulation", "forecast"):
        with pytest.raises(ValueError, match="simulation or a forecast"):
            Finding(
                question="thermal_signal",
                subject=subj,
                engine_id="e",
                engine_version="1",
                epistemic_level="inference",
                result_status="value",
                stance="supports",
                value=1,
                uncertainty=unc,
                inputs=(InputRef(kind="assertion", ref="sim1", epistemic_level=bad_level),),
            )

    with pytest.raises(ValueError, match="cannot take the stance"):
        Finding(
            question="site_context",
            subject=subj,
            engine_id="e",
            engine_version="1",
            epistemic_level="inference",
            result_status="value",
            stance="contradicts",
            value={"r": True},
            recurrent_or_static=True,
            uncertainty=unc,
            inputs=(InputRef(kind="detection_set", ref="EV-RT19", content_sha256=SHA_A, epistemic_level="observation"),),
        )

    with pytest.raises(ValueError, match="verified_absence requires coverage"):
        Finding(
            question="burned_surface",
            subject=subj,
            engine_id="e",
            engine_version="1",
            epistemic_level="inference",
            result_status="verified_absence",
            stance="neutral",
            uncertainty=unc,
            coverage=None,
            inputs=(InputRef(kind="stac_item", ref="S2-1", epistemic_level="observation"),),
        )


# ---------------------------------------------------------------------------
# RT-14 & RT-20: NRT->SP reconciliation + provider updates; idempotent re-runs
# ---------------------------------------------------------------------------
def test_rt14_nrt_to_sp_reconciliation_and_provider_updates(tmp_path):
    pipe = S.pipeline(tmp_path, name="rt14.db")
    nrt_row = S.row(sat="N", frp=12.0, conf="n", typ=...)
    S.run(pipe, [nrt_row], product="VIIRS_SNPP_NRT")

    # Provider update on NRT (frp 12 -> 18) + SP arrival at exact same coords/time
    nrt_updated = S.row(sat="N", frp=18.0, conf="h", typ=...)
    S.run(pipe, [nrt_updated], product="VIIRS_SNPP_NRT")

    sp_row = S.row(sat="N", frp=18.5, conf="h", typ=0)
    S.run(pipe, [sp_row], product="VIIRS_SNPP_SP")

    from humo_platform.models.orm import DetectionORM
    with pipe.repo.SessionLocal() as ses:
        evs = ses.scalars(select(FireEventORM).where(FireEventORM.lifecycle_status != "merged")).all()
        assert len(evs) == 1
        # Must not double-count NRT + SP into 2 active detections
        assert evs[0].active_detection_count == 1
        active_dets = ses.scalars(select(DetectionORM).where(DetectionORM.superseded_by.is_(None))).all()
        assert len(active_dets) == 1

        # Verify revision history on NRT detection
        nrt_det = ses.scalars(select(DetectionORM).where(DetectionORM.processing_tier == "NRT")).one()
        hist = reconstruct_detection_state(nrt_det.raw_metadata_json, revision_index=-1)
        assert hist["has_revisions"] is True
        assert hist["total_revisions"] >= 1
        assert hist["values"]["frp_mw"] == 18.0


def test_rt20_idempotent_reruns_zero_snapshot_bloat(tmp_path):
    pipe = S.pipeline(tmp_path, name="rt20.db")
    rows = [S.row(north_km=0.0, hours=0.0), S.row(north_km=0.5, hours=12.0)]

    r1 = S.run(pipe, rows)
    with pipe.repo.SessionLocal() as ses:
        snaps_1 = ses.scalar(select(func.count(EventSnapshotORM.snapshot_id)))
        evs_1 = ses.scalars(select(FireEventORM).order_by(FireEventORM.event_id)).all()
        ids_1 = [e.event_id for e in evs_1]

    r2 = S.run(pipe, rows)
    with pipe.repo.SessionLocal() as ses:
        snaps_2 = ses.scalar(select(func.count(EventSnapshotORM.snapshot_id)))
        evs_2 = ses.scalars(select(FireEventORM).order_by(FireEventORM.event_id)).all()
        ids_2 = [e.event_id for e in evs_2]

    assert ids_1 == ids_2
    assert snaps_1 == snaps_2
