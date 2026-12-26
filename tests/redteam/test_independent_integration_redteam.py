"""Independent cross-module integration red-team tests (IR-01..IR-10).

Every detection, date, document, and event here is synthetic.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest
from pydantic import ValidationError
from sqlalchemy import func, inspect, select

from humo_platform.config import Settings
from humo_platform.engine.classifier import classify_event_evidence
from humo_platform.engine.evidence_policy import assess_external_evidence, effective_stance
from humo_platform.engine.reference_sources import REFERENCE_VOLCANO_CATALOG
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.models.domain import ExternalEvidenceRecord
from humo_platform.models.orm import Base, DetectionORM, EventSnapshotORM, FireEventORM
from humo_platform.pipeline import HumoPipeline
from humo_platform.storage.repository import EventRepository, ReconciliationIntegrityError
from tests.redteam.rt_synth import (
    LAT,
    LON,
    T0,
    UTC,
    canonical,
    dets,
    document,
    pipeline,
    row,
    run,
)


def _create_three_events_and_merge(pipe: HumoPipeline):
    """Create canonical C and two initially separate children A and B, then bridge-merge A and B into C."""
    # Canonical C at origin (2 overpasses -> probable_wildfire), Child A at +5.0 km east, Child B at -5.0 km east.
    # Default base_assoc_km=3.5 km keeps them separate in run 1.
    r1 = run(
        pipe,
        [
            row(east_km=0.0, hours=0, sat="N", conf="h", frp=30.0),
            row(east_km=0.0, hours=12, sat="N", conf="h", frp=25.0),
            row(east_km=5.0, hours=0, sat="N", conf="n", frp=12.0),
            row(east_km=-5.0, hours=0, sat="N", conf="n", frp=12.0),
        ],
    )
    assert r1["events_canonical"] == 3
    all_evs = pipe.repo.load_all_events()
    ev_c = min(all_evs, key=lambda e: abs(e.centroid_lon - LON))
    ev_a = max(all_evs, key=lambda e: e.centroid_lon)
    ev_b = min(all_evs, key=lambda e: e.centroid_lon)
    assert len({ev_c.event_id, ev_a.event_id, ev_b.event_id}) == 3
    return ev_c, ev_a, ev_b


def _bridge_merge(pipe: HumoPipeline, **kw):
    """Bridge A (+5.0 km) and B (-5.0 km) to C (0.0 km) with intermediate detections within 3.5 km."""
    return run(
        pipe,
        [
            row(east_km=2.5, hours=13, sat="N", conf="n", frp=15.0),
            row(east_km=-2.5, hours=14, sat="N", conf="n", frp=15.0),
        ],
        **kw,
    )


def test_ir01_contradictory_inherited_evidence_across_merged_children(tmp_path):
    """IR-01: Child A supports wildfire, Child B refutes as landfill, both merge into C -> C is conflicting."""
    pipe = pipeline(tmp_path, "ir01.db")
    ev_c, ev_a, ev_b = _create_three_events_and_merge(pipe)

    doc_wildfire = document(
        record_id="IR01-WF",
        source_agency="Servicio Forestal",
        stance="supports",
        hypothesis="vegetation_fire",
        phenomenon_label="wildfire",
        verification_class="verified_primary_source",
    )
    doc_landfill = document(
        record_id="IR01-LF",
        source_agency="Municipalidad",
        stance="supports",
        hypothesis="non_wildfire_origin",
        phenomenon_label="landfill_urban",
        verification_class="verified_secondary_source",
    )
    pipe.repo.attach_external_evidence(ev_a.event_id, [doc_wildfire])
    pipe.repo.attach_external_evidence(ev_b.event_id, [doc_landfill])

    res = _bridge_merge(pipe)
    assert res["events_canonical"] == 1

    post_events = pipe.repo.load_all_events()
    canon = next(e for e in post_events if e.lifecycle_status != "merged")
    assert canon.external_confirmation_status == "conflicting"
    assert canon.evidence_tier != "externally_confirmed_wildfire"
    assert canon.evidence_tier == "probable_wildfire"  # thermal tier preserved

    explained = pipe.repo.explain_event(canon.event_id)
    assert explained is not None
    assert explained["external_confirmation_status"] == "conflicting"
    assert explained["evidence_tier"] == "probable_wildfire"
    assert explained["plain_language_es"]["label"] == "Sin conclusión: las fuentes externas se contradicen"
    assert "Las fuentes externas se contradicen." in explained["plain_language_es"]["warnings"]
    inherited_ids = {item["event_id"] for item in explained["inherited_external_evidence"]}
    expected_inherited = {ev_a.event_id, ev_b.event_id} - {canon.event_id}
    assert expected_inherited <= inherited_ids


def test_ir02_merged_events_mixed_quality_evidence_and_conflicting_labels(tmp_path):
    """IR-02: Unverified newer stub on canonical + verified primary on child -> primary survives; conflicting phenomenon_label preserved."""
    pipe = pipeline(tmp_path, "ir02.db")
    ev_c, ev_a, ev_b = _create_three_events_and_merge(pipe)

    # Canonical has a newer unverified stub with same identity/hypothesis/label as child A's verified primary
    stub_on_c = document(
        record_id="IR02-SHARED",
        source_agency="CONAF",
        evidence_type="official_report",
        stance="supports",
        hypothesis="vegetation_fire",
        phenomenon_label="wildfire",
        verification_class="unverified_reference",
        verified_at_utc=T0 + timedelta(days=10),
    )
    primary_on_a = document(
        record_id="IR02-SHARED",
        source_agency="CONAF",
        evidence_type="official_report",
        stance="supports",
        hypothesis="vegetation_fire",
        phenomenon_label="wildfire",
        verification_class="verified_primary_source",
        verified_at_utc=T0 + timedelta(days=1),
    )
    pipe.repo.attach_external_evidence(ev_c.event_id, [stub_on_c])
    pipe.repo.attach_external_evidence(ev_a.event_id, [primary_on_a])

    # Merge A and B into C first (B has no evidence yet)
    _bridge_merge(pipe)
    canon = next(e for e in pipe.repo.load_all_events() if e.lifecycle_status != "merged")
    explained_1 = pipe.repo.explain_event(canon.event_id)
    assert explained_1["evidence_tier"] == "externally_confirmed_wildfire"
    assert explained_1["external_confirmation_status"] == "externally_confirmed"
    assert any(
        e["record_id"] == "IR02-SHARED" and e["verification_class"] == "verified_primary_source"
        for e in explained_1["external_evidence"]
    )

    # Now attach a conflicting phenomenon_label on merged child B -> both labels preserved in merged family
    other_label_on_b = document(
        record_id="IR02-OTHER",
        source_agency="Bomberos",
        evidence_type="official_report",
        stance="supports",
        hypothesis="non_wildfire_origin",
        phenomenon_label="landfill_urban",
        verification_class="verified_secondary_source",
        verified_at_utc=T0 + timedelta(days=2),
    )
    out = pipe.repo.attach_external_evidence(ev_b.event_id, [other_label_on_b])
    assert out["canonical_event_id"] == canon.event_id
    assert out["external_confirmation_status"] == "conflicting"

    explained_2 = pipe.repo.explain_event(canon.event_id)
    labels = {e["phenomenon_label"] for e in explained_2["external_evidence"]}
    assert {"wildfire", "landfill_urban"} <= labels


def test_ir03_a_refused_batch_writes_nothing_and_a_split_is_declared(tmp_path, monkeypatch):
    """IR-03: a refused batch leaves the database as it was; a split with new detections is stored whole and declared."""
    db_url = f"sqlite:///{(tmp_path / 'ir03.db').as_posix()}"
    pipe1 = HumoPipeline(
        Settings(database_url=db_url, data_dir=tmp_path / "data", firms_key=None, base_assoc_km=2.5)
    )
    r1 = run(
        pipe1,
        [
            row(east_km=0.0, hours=0, sat="N", conf="h", frp=20.0),
            row(east_km=2.0, hours=0, sat="N", conf="h", frp=20.0),
        ],
    )
    assert r1["events_canonical"] == 1

    with pipe1.repo.SessionLocal() as session:
        det_count_before = session.scalar(select(func.count()).select_from(DetectionORM))
        ev_count_before = session.scalar(select(func.count()).select_from(FireEventORM))
    assert det_count_before == 2
    assert ev_count_before == 1

    # Shrink base_assoc_km so the 2 existing detections split into 2 events, while simultaneously
    # feeding a brand-new detection at east_km=10.0. First with a refusal of the integrity check, then without it.
    pipe2 = HumoPipeline(
        Settings(database_url=db_url, data_dir=tmp_path / "data", firms_key=None, base_assoc_km=0.5)
    )
    def refuse(*_):
        raise ReconciliationIntegrityError("synthetic refusal")

    new = [row(east_km=10.0, hours=1, sat="N", conf="h", frp=18.0)]
    with monkeypatch.context() as m, pytest.raises(ReconciliationIntegrityError):
        m.setattr(pipe2.repo, "validate_reconciliation_batch", refuse)
        run(pipe2, new)

    with pipe2.repo.SessionLocal() as session:
        det_count_after = session.scalar(select(func.count()).select_from(DetectionORM))
        ev_count_after = session.scalar(select(func.count()).select_from(FireEventORM))
        all_dets = session.scalars(select(DetectionORM)).all()

    assert det_count_after == det_count_before == 2
    assert ev_count_after == ev_count_before == 1
    assert all(d.longitude < LON + 0.05 for d in all_dets)  # east_km=10.0 was never inserted

    run(pipe2, new)
    with pipe2.repo.SessionLocal() as session:
        events = session.scalars(select(FireEventORM)).all()
    assert len(events) == 3 and sum(e.detection_count for e in events) == 3
    assert sum("event_split_after_data_change" in e.uncertainty_flags_json for e in events) == 2


def test_ir04_wildfire_near_cataloged_volcano_policies_and_mixed_signal(tmp_path):
    """IR-04: Default vs proximity_free_v1 near cataloged volcano + mixed volcanic/vegetation signal."""
    villarrica = next(v for v in REFERENCE_VOLCANO_CATALOG if v.source_id == "GVP-357120")

    # 1. Vegetation-typed detections (typ=0) inside Villarrica edifice (1.0 km north) across 2 overpasses
    edifice_dets = dets(
        [
            row(lat=villarrica.latitude, lon=villarrica.longitude, north_km=0.5, hours=0, conf="h", typ=0, frp=30.0),
            row(lat=villarrica.latitude, lon=villarrica.longitude, north_km=0.6, hours=12, conf="h", typ=0, frp=28.0),
        ]
    )
    res_legacy = classify_event_evidence(edifice_dets, classification_policy="legacy_v1_3")
    res_prox_free = classify_event_evidence(edifice_dets, classification_policy="proximity_free_v1")

    assert res_legacy.evidence_tier == "volcanic_or_persistent_source"
    assert res_legacy.classification_rationale["rule_id"] == "R3_VOLCANIC_OR_STATIC_SOURCE"

    assert res_prox_free.evidence_tier == "probable_wildfire"
    assert "proximity_to_cataloged_volcano_requires_verification" in res_prox_free.uncertainty_flags

    # 2. Mixed volcanic + vegetation signal: 1 volcano-typed/edifice detection + 2 non-volcanic detections outside caution radius (6.5 km)
    mixed_dets = dets(
        [
            row(lat=villarrica.latitude, lon=villarrica.longitude, north_km=0.5, hours=0, conf="h", typ=1, frp=25.0),
            row(lat=villarrica.latitude, lon=villarrica.longitude, north_km=6.2, hours=1, conf="h", typ=0, frp=22.0),
            row(lat=villarrica.latitude, lon=villarrica.longitude, north_km=6.5, hours=12, conf="h", typ=0, frp=24.0),
        ]
    )
    res_mixed_legacy = classify_event_evidence(mixed_dets, classification_policy="legacy_v1_3")
    res_mixed_prox = classify_event_evidence(mixed_dets, classification_policy="proximity_free_v1")

    for res in (res_mixed_legacy, res_mixed_prox):
        assert res.evidence_tier == "unclassified"
        assert res.classification_rationale["rule_id"] == "R3B_MIXED_VOLCANIC_AND_NON_VOLCANIC_AMBIGUOUS"
        assert "mixed_volcanic_and_vegetation_thermal_signal" in res.uncertainty_flags


def test_ir05_recurrent_thermal_site_with_verified_wildfire_document(tmp_path):
    """IR-05: Recurrent thermal site + verified wildfire document confirms wildfire while warning persists."""
    pipe = pipeline(tmp_path, "ir05.db")
    # Ingest 3 prior distinct months (>30 days before T0 = 2014-01-10) at the same location
    prior_rows = [
        row(hours=-24 * 120, conf="n", frp=12.0),  # ~2013-09
        row(hours=-24 * 90, conf="n", frp=12.0),   # ~2013-10
        row(hours=-24 * 60, conf="n", frp=12.0),   # ~2013-11
    ]
    run(pipe, prior_rows)

    # Now ingest target event at T0 (0 and +12 hours)
    run(
        pipe,
        [
            row(hours=0, conf="h", frp=35.0),
            row(hours=12, conf="h", frp=30.0),
        ],
    )
    target_ev = max(canonical(type("Out", (), {"events": pipe.repo.load_all_events()})), key=lambda e: e.first_seen_utc)

    # Attach verified primary wildfire document
    doc = document(
        record_id="IR05-DOC",
        stance="supports",
        hypothesis="vegetation_fire",
        phenomenon_label="wildfire",
        verification_class="verified_primary_source",
    )
    out = pipe.repo.attach_external_evidence(target_ev.event_id, [doc])
    assert out["evidence_tier"] == "externally_confirmed_wildfire"
    assert out["external_confirmation_status"] == "externally_confirmed"

    explained = pipe.repo.explain_event(target_ev.event_id)
    assert "recurrent_heat_site_requires_verification" in explained["what_remains_uncertain"]
    assert any("meses distintos" in w for w in explained["plain_language_es"]["warnings"])


def test_ir06_late_documentary_evidence_and_temporal_consistency(tmp_path):
    """IR-06: Historical 2013 fire verified in 2026 & 9-month post-fire yearbook accepted; pre-event & unparseable rejected."""
    ev_start = datetime(2013, 2, 15, 10, 0, tzinfo=UTC)
    ev_end = datetime(2013, 2, 17, 18, 0, tzinfo=UTC)
    window = (ev_start, ev_end)
    verified_2026 = datetime(2026, 6, 1, 12, 0, tzinfo=UTC)

    yearbook = document(
        record_id="IR06-YEARBOOK",
        verified_at_utc=verified_2026,
        event_date_reported="2013-02-15/2013-02-17",
        published_date="2013-11-15",  # 9 months post-fire
    )
    st_ok, why_ok = effective_stance(yearbook, event_window=window, policy_version="v1.3.3")
    assert st_ok == "supports"
    assert why_ok == "verified_primary_source"

    pre_event = document(
        record_id="IR06-PRE",
        verified_at_utc=verified_2026,
        event_date_reported="2013-02-15",
        published_date="2013-02-10",  # before ev_start - 1d
    )
    st_pre, why_pre = effective_stance(pre_event, event_window=window, policy_version="v1.3.3")
    assert st_pre == "unverified"
    assert why_pre == "temporal_date_inconsistent"

    bad_event_date = document(
        record_id="IR06-BAD-ED",
        verified_at_utc=verified_2026,
        event_date_reported="15-feb-2013",
        published_date="2013-11-15",
    )
    st_bad_ed, why_bad_ed = effective_stance(bad_event_date, event_window=window, policy_version="v1.3.3")
    assert st_bad_ed == "unverified"
    assert why_bad_ed == "temporal_date_inconsistent"

    bad_pub_date = document(
        record_id="IR06-BAD-PD",
        verified_at_utc=verified_2026,
        event_date_reported="2013-02-15",
        published_date="not-a-date",
    )
    st_bad_pd, why_bad_pd = effective_stance(bad_pub_date, event_window=window, policy_version="v1.3.3")
    assert st_bad_pd == "unverified"
    assert why_bad_pd == "temporal_date_inconsistent"

    # End-to-end assessment with all four: only the valid yearbook counts
    assessment = assess_external_evidence([yearbook, pre_event, bad_event_date, bad_pub_date], event_window=window)
    assert assessment.status == "externally_confirmed"
    assert len(assessment.not_counted) == 3


def test_ir07_geographically_imprecise_documentary_records(tmp_path):
    """IR-07: Locality within event_radius_km + 15 km accepted; exceeding tolerance, standalone >25 km, negative/NaN rejected."""
    # Two detections separated by 4 km -> centroid radius ~2.0 km -> tolerance ~17.0 km
    spread_dets = dets(
        [
            row(north_km=-2.0, hours=0, conf="h", frp=20.0),
            row(north_km=2.0, hours=12, conf="h", frp=20.0),
        ]
    )
    within_tol = document(record_id="IR07-OK", spatial_distance_km=16.5)
    over_tol = document(record_id="IR07-OVER", spatial_distance_km=17.5)

    res_ok = classify_event_evidence(spread_dets, external_evidence=[within_tol])
    assert res_ok.evidence_tier == "externally_confirmed_wildfire"
    assert res_ok.external_confirmation_status == "externally_confirmed"

    res_over = classify_event_evidence(spread_dets, external_evidence=[over_tol])
    assert res_over.external_confirmation_status == "unverified"
    assert res_over.evidence_tier != "externally_confirmed_wildfire"
    assert "unverified_external_references_not_counted" in res_over.uncertainty_flags

    # Standalone (event_radius_km=None): 24.5 km accepted, 25.5 km rejected
    st_24, _ = effective_stance(document(record_id="IR07-24", spatial_distance_km=24.5), event_radius_km=None)
    st_25, why_25 = effective_stance(document(record_id="IR07-25", spatial_distance_km=25.5), event_radius_km=None)
    assert st_24 == "supports"
    assert st_25 == "unverified"
    assert why_25 == "spatial_distance_exceeds_tolerance"

    # Negative and NaN distances rejected
    for bad_dist in (-0.1, float("nan"), float("inf")):
        st_bad, why_bad = effective_stance(document(record_id=f"IR07-BAD-{bad_dist}", spatial_distance_km=bad_dist))
        assert st_bad == "unverified"
        assert why_bad == "spatial_distance_exceeds_tolerance"


def test_ir08_incomplete_and_malformed_inputs(tmp_path):
    """IR-08: Unparseable dates, missing required columns, label/hypothesis mismatches, and corrupt JSON."""
    # 1. Unparseable acq_date in FIRMS DataFrame
    bad_date_df = pd.DataFrame([row() | {"acq_date": "2014/99/99"}])
    with pytest.raises(ValueError):
        normalize_firms_dataframe(bad_date_df, run_id="ir08", raw_file_or_url="synthetic")

    # 2. Missing required column (latitude)
    missing_col_df = pd.DataFrame([row()]).drop(columns=["latitude"])
    with pytest.raises(KeyError):
        normalize_firms_dataframe(missing_col_df, run_id="ir08", raw_file_or_url="synthetic")

    # 3. Non-wildfire labels on vegetation_fire + supports
    for bad_label in ("agricultural_or_controlled_burn", "volcanic", "landfill_urban", "inconclusive"):
        rec = document(record_id=f"IR08-VF-{bad_label}", hypothesis="vegetation_fire", stance="supports", phenomenon_label=bad_label)
        st, why = effective_stance(rec)
        assert st == "unverified"
        assert why in {"controlled_burn_cannot_confirm_wildfire", "phenomenon_label_contradicts_wildfire_hypothesis"}

    # 4. Wildfire/inconclusive labels on non_wildfire_origin + supports
    for bad_nw_label in ("wildfire", "inconclusive", "unverifiable_cloud_occluded"):
        rec = document(record_id=f"IR08-NW-{bad_nw_label}", hypothesis="non_wildfire_origin", stance="supports", phenomenon_label=bad_nw_label)
        st, why = effective_stance(rec)
        assert st == "unverified"
        assert why == "phenomenon_label_contradicts_non_wildfire_hypothesis"

    # 5. Corrupt JSON in ExternalEvidenceRecord validation / persisted event flags
    with pytest.raises(ValidationError):
        ExternalEvidenceRecord.model_validate_json("{corrupt json")

    pipe = pipeline(tmp_path, "ir08.db")
    run(pipe, [row(hours=0, conf="h", frp=20.0)])
    ev = pipe.repo.load_all_events()[0]
    with pipe.repo.SessionLocal.begin() as session:
        orm_ev = session.get(FireEventORM, ev.event_id)
        orm_ev.uncertainty_flags_json = "{not-valid-json"
    with pytest.raises(json.JSONDecodeError):
        pipe.repo.explain_event(ev.event_id)


def test_ir09_supersession_chains_cycles_and_idempotent_reprocessing(tmp_path):
    """IR-09: R1->R2->R3 keeps R1 superseded; R1<->R2 cycle does not hang; idempotent re-runs preserve inherited status with zero snapshot bloat."""
    # 1. Multi-step supersession chain: R1 (refutes) -> R2 (inconclusive) -> R3 (supports wildfire)
    r1 = document(
        record_id="R1",
        stance="supports",
        hypothesis="non_wildfire_origin",
        phenomenon_label="landfill_urban",
        superseded_by_record_id="R2",
        superseded_reason="corrected by R2",
    )
    r2 = document(
        record_id="R2",
        stance="inconclusive",
        hypothesis="vegetation_fire",
        phenomenon_label="inconclusive",
        superseded_by_record_id="R3",
        superseded_reason="superseded by R3",
    )
    r3 = document(
        record_id="R3",
        stance="supports",
        hypothesis="vegetation_fire",
        phenomenon_label="wildfire",
    )
    chain_assessment = assess_external_evidence([r1, r2, r3])
    assert chain_assessment.status == "externally_confirmed"
    superseded_ids = {x["record_id"] for x in chain_assessment.not_counted}
    assert superseded_ids == {"R1", "R2"}

    # 2. Cycle R1 <-> R2 does not hang and does not falsely supersede
    c1 = document(
        record_id="C1",
        stance="supports",
        hypothesis="vegetation_fire",
        phenomenon_label="wildfire",
        superseded_by_record_id="C2",
        superseded_reason="cycle",
    )
    c2 = document(
        record_id="C2",
        stance="supports",
        hypothesis="non_wildfire_origin",
        phenomenon_label="landfill_urban",
        superseded_by_record_id="C1",
        superseded_reason="cycle",
    )
    cycle_assessment = assess_external_evidence([c1, c2])
    assert cycle_assessment.status == "conflicting"

    # 3. Repeated idempotent pipeline runs preserve inherited status with zero snapshot bloat
    pipe = pipeline(tmp_path, "ir09.db")
    ev_c, ev_a, _ = _create_three_events_and_merge(pipe)
    pipe.repo.attach_external_evidence(ev_a.event_id, [document(record_id="IR09-DOC")])
    _bridge_merge(pipe)

    with pipe.repo.SessionLocal() as session:
        snaps_after_merge = session.scalar(select(func.count()).select_from(EventSnapshotORM))

    # Re-ingest exact same detections twice -> no-op runs
    same_rows = [
        row(east_km=0.0, hours=0, sat="N", conf="h", frp=30.0),
        row(east_km=0.0, hours=12, sat="N", conf="h", frp=25.0),
        row(east_km=5.0, hours=0, sat="N", conf="n", frp=12.0),
        row(east_km=-5.0, hours=0, sat="N", conf="n", frp=12.0),
        row(east_km=2.5, hours=13, sat="N", conf="n", frp=15.0),
        row(east_km=-2.5, hours=14, sat="N", conf="n", frp=15.0),
    ]
    run(pipe, same_rows)
    run(pipe, same_rows)

    with pipe.repo.SessionLocal() as session:
        snaps_after_reruns = session.scalar(select(func.count()).select_from(EventSnapshotORM))
    assert snaps_after_reruns == snaps_after_merge

    canon = next(e for e in pipe.repo.load_all_events() if e.lifecycle_status != "merged")
    explained = pipe.repo.explain_event(canon.event_id)
    assert explained["evidence_tier"] == "externally_confirmed_wildfire"
    assert explained["external_confirmation_status"] == "externally_confirmed"
    if ev_a.event_id != canon.event_id:
        assert any(item["event_id"] == ev_a.event_id for item in explained["inherited_external_evidence"])


def test_ir10_migrations_schema_idempotency_and_geoparquet_roundtrip(tmp_path):
    """IR-10: init_schema idempotency, ORM-vs-SQL migration parity, and GeoParquet export+reload with inherited/conflicting events."""
    repo = EventRepository(f"sqlite:///{(tmp_path / 'ir10_schema.db').as_posix()}")
    repo.init_schema()
    repo.init_schema()  # idempotent second call

    insp = inspect(repo.engine)
    db_tables = set(insp.get_table_names())
    orm_tables = set(Base.metadata.tables.keys())
    assert orm_tables <= db_tables

    # Check every ORM table & column is accounted for in SQL migrations
    migrations_dir = Path(__file__).resolve().parents[2] / "migrations"
    sql_corpus = "\n".join(p.read_text(encoding="utf-8") for p in sorted(migrations_dir.glob("*.sql"))).lower()
    for table_name, table in Base.metadata.tables.items():
        assert table_name.lower() in sql_corpus, f"ORM table {table_name} missing from SQL migrations"
        for col in table.columns:
            assert col.name.lower() in sql_corpus, f"ORM column {table_name}.{col.name} missing from SQL migrations"

    # GeoParquet round-trip with merged + conflicting inherited events
    pipe = pipeline(tmp_path, "ir10_geo.db")
    ev_c, ev_a, ev_b = _create_three_events_and_merge(pipe)
    pipe.repo.attach_external_evidence(ev_a.event_id, [document(record_id="IR10-WF")])
    pipe.repo.attach_external_evidence(
        ev_b.event_id,
        [document(record_id="IR10-LF", hypothesis="non_wildfire_origin", phenomenon_label="landfill_urban")],
    )
    res = _bridge_merge(pipe, export_version="ir10_test")
    out_dir = Path(res["export_dir"])
    canon = next(e for e in pipe.repo.load_all_events() if e.lifecycle_status != "merged")

    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["counts"]["fire_events"] == 3
    assert manifest["counts"]["fire_events_canonical"] == 1
    assert manifest["counts"]["event_merges"] == 2

    ev_gdf = gpd.read_parquet(out_dir / "fire_events.parquet")
    det_gdf = gpd.read_parquet(out_dir / "detections.parquet")
    assert ev_gdf.crs is not None and ev_gdf.crs.to_epsg() == 4326
    assert det_gdf.crs is not None and det_gdf.crs.to_epsg() == 4326
    assert not ev_gdf.loc[ev_gdf["lifecycle_status"] != "merged", "geometry"].is_empty.any()
    assert ev_gdf.loc[ev_gdf["lifecycle_status"] == "merged", "geometry"].is_empty.all()

    canon_row = ev_gdf.loc[ev_gdf["event_id"] == canon.event_id].iloc[0]
    assert canon_row["external_confirmation_status"] == "conflicting"
    assert canon_row["evidence_tier"] == "probable_wildfire"
    assert (ev_gdf["lifecycle_status"] == "merged").sum() == 2
