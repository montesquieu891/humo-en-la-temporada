"""Independent verification V2: evidence, source classification and product wording. All data invented."""
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from humo_platform.engine.classifier import classify_event_evidence
from humo_platform.engine.evidence_policy import assess_external_evidence
from humo_platform.engine.product_text import burned_area_statements
from humo_platform.engine.reference_sources import REFERENCE_VOLCANO_CATALOG
from humo_platform.engine.site_history import SiteHistory
from humo_platform.epistemic.types import Subject
from humo_platform.evidence import DateWindow, DocumentaryEvidenceEngine, EvidenceItem, Location, Revision, load_registry
from humo_platform.models.domain import ExternalEvidenceRecord
from humo_platform.product.card import missing_codes

T0 = datetime(2014, 1, 10, 5, 0, tzinfo=timezone.utc)
WINDOW = (T0, T0 + timedelta(hours=36))


def doc(**kw):
    return ExternalEvidenceRecord(**(dict(
        source_agency="Agencia Inventada", record_id="D1", evidence_type="official_report", verified_at_utc=T0 + timedelta(days=60), stance="supports",
        hypothesis="vegetation_fire", phenomenon_label="wildfire", verification_class="verified_primary_source", source_url="https://example.org/doc-1",
        archive_sha256="a" * 64, temporal_match=True, spatial_match=True) | kw))


def fire(lat=-42.3, lon=-71.3, n=12, frp=20.0):
    return [SimpleNamespace(latitude=lat + 0.002 * (k % 3), longitude=lon, acq_datetime_utc=T0 + timedelta(hours=12 * (k % 4)), satellite="N",
                            instrument="VIIRS", sensor_family="VIIRS", frp_mw=frp, confidence_tier="high", source_class="vegetation_fire",
                            scan_km=0.4, superseded_by=None) for k in range(n)]


def item(**kw):
    return EvidenceItem(**(dict(item_id="I1", subject_event_id="EV-1", hypothesis="vegetation_fire", stance="supports", issuing_body="SNMF",
                                declared_level="primary", basis="field", verification="verified", source_url="https://example.org/parte-1",
                                content_sha256="a" * 64) | kw))


def assess(*items, event="EV-1"):
    return DocumentaryEvidenceEngine().assess(Subject(type="event", id=event), items=items)


# --- RT-04
def test_rt04_correction_chain_does_not_resurrect_the_first_version():
    a = doc(record_id="A", superseded_by_record_id="B", superseded_reason="corrected")
    b = doc(record_id="B", stance="refutes", superseded_by_record_id="C", superseded_reason="corrected again")
    c = doc(record_id="C", stance="refutes")
    r = assess_external_evidence([a, b, c], event_window=WINDOW)
    assert r.status == "externally_refuted" and r.favourable == []


# --- RT-06
def test_rt06_distance_that_is_not_a_number_is_not_a_match():
    assert assess_external_evidence([doc(spatial_distance_km=float("nan"))], event_window=WINDOW).status == "unverified"


def test_rt06_event_date_that_cannot_be_read_is_not_a_match():
    assert assess_external_evidence([doc(event_date_reported="01/01/1999")], event_window=WINDOW).status == "unverified"


# --- RT-08
def test_rt08_label_given_by_proximity_alone_says_so():
    v = next(v for v in REFERENCE_VOLCANO_CATALOG if "Lan" in v.name)
    r = classify_event_evidence(fire(v.latitude + 0.01, v.longitude, frp=120.0))
    assert r.evidence_tier == "volcanic_or_persistent_source"  # published label, unchanged by the brief
    assert "source_label_by_proximity_only" in r.uncertainty_flags


# --- RT-12
def test_rt12_one_old_detection_far_away_does_not_cover_the_archive():
    dets = [SimpleNamespace(latitude=-15.0, longitude=-60.0, acq_datetime_utc=T0 - timedelta(days=1400)),
            SimpleNamespace(latitude=-42.3, longitude=-71.3, acq_datetime_utc=T0)]
    assert SiteHistory(dets).at(-42.3, -71.3, T0)["status"] == "insufficient_history"


# --- RT-16
def test_rt16_rejected_mcd64a1_record_sets_no_corroboration():
    bad = doc(record_id="M", evidence_type="modis_mcd64a1", evidence_domain="satellite", hypothesis="burned_surface",
              verification_class="satellite_observation", observation_status=None, source_url=None)
    r = classify_event_evidence(fire(), external_evidence=[bad])
    assert r.external_confirmation_status == "unverified"
    assert "mcd64a1_burned_surface_detected" not in r.corroboration_flags


def test_rt16_rejected_sentinel2_record_sets_no_corroboration():
    bad = doc(record_id="S", evidence_type="sentinel2_dnbr", evidence_domain="satellite", hypothesis="burned_surface", s2_scar_observed=True,
              verification_class="satellite_observation", observation_status="burn_scar_detected", source_url=None)
    r = classify_event_evidence(fire(), external_evidence=[bad])
    assert r.external_confirmation_status == "unverified"
    assert "sentinel2_burned_surface_detected" not in r.corroboration_flags


# --- RT-17
def test_rt17_no_hectares_from_a_document_rejected_for_this_event():
    other_fire = doc(event_date_reported="2012-01-10", published_date="2012-01-12", reported_burned_ha=5000.0)
    r = classify_event_evidence(fire(), external_evidence=[other_fire])
    assert r.external_confirmation_status == "unverified"
    assert burned_area_statements([other_fire.model_dump(mode="json")], WINDOW) == []


# --- RT-18
def test_rt18_documentary_burned_surface_is_not_called_satellite():
    r = assess_external_evidence([doc(hypothesis="burned_surface")], event_window=WINDOW)
    assert r.support_level != "satellite" and "SATELLITE" not in r.rule_id


def test_rt18_denying_burned_surface_does_not_refute_the_event():
    assert assess_external_evidence([doc(hypothesis="burned_surface", stance="refutes")], event_window=WINDOW).status != "externally_refuted"


# --- New: regressions of the v1.3.3 date rule against 677e2e5
def test_document_about_a_permanent_source_still_counts_when_older_than_the_event():
    landfill = doc(hypothesis="non_wildfire_origin", phenomenon_label="landfill_urban", published_date="2010-05-01")
    assert assess_external_evidence([landfill], event_window=WINDOW).status == "externally_refuted"


def test_report_published_two_days_before_the_first_satellite_detection_still_counts():
    early = doc(event_date_reported="2014-01-07", published_date="2014-01-08")
    assert assess_external_evidence([early], event_window=WINDOW).status == "externally_confirmed"


def test_hectares_of_a_confirmed_old_fire_are_shown_when_verified_years_later():
    d = doc(event_date_reported="2014-01-10", published_date="2014-01-12", reported_burned_ha=120.0,
            verified_at_utc=datetime(2026, 11, 1, tzinfo=timezone.utc))
    assert classify_event_evidence(fire(), external_evidence=[d]).external_confirmation_status == "externally_confirmed"
    assert burned_area_statements([d.model_dump(mode="json")], WINDOW)


# --- New: DocumentaryEvidenceEngine (declares maturity "verified")
@pytest.mark.parametrize("change", [
    {"location": Location(kind="printed_coordinates", lat=-20.0, lon=-60.0, distance_km=2400.0)},
    {"subject_event_id": "ANOTHER-EVENT"},
    {"revision": Revision(replaced_by="I2", reason="wrong event")},
    {"source_url": "javascript:alert(1)"},
], ids=["2400_km_away", "other_event", "replaced", "not_http"])
def test_documentary_engine_does_not_confirm_with(change):
    f = assess(item(**change))
    assert not (f.stance == "supports" and f.value["status"] == "externally_confirmed")


def test_documentary_engine_finding_can_be_shown_on_the_card():
    assert missing_codes([assess(item())]) == []


# --- New: source registry
def test_registry_does_not_mix_two_provincial_services():
    assert load_registry().resolve("SPMF Neuquén")[0] == {"spmf_neuquen"}


def test_registry_does_not_assign_a_shared_host_to_one_institution():
    assert load_registry().by_url("https://www.argentina.gob.ar/parquesnacionales/parte-123") != "snmf"


# --- New: explain_event drops the external status that describe_event needs
def test_explain_event_of_contradictory_evidence_says_there_is_no_conclusion(tmp_path):
    import pandas as pd
    from sqlalchemy import select
    from humo_platform.config import Settings
    from humo_platform.ingestion.normalizer import normalize_firms_dataframe
    from humo_platform.models.orm import FireEventORM
    from humo_platform.pipeline import HumoPipeline

    rows = [{"latitude": -42.3, "longitude": -71.3, "bright_ti4": 330.0, "bright_ti5": 290.0, "scan": 0.4, "track": 0.4, "acq_date": f"2014-01-{10 + k}",
             "acq_time": 500, "satellite": "N", "instrument": "VIIRS", "confidence": "n", "version": "2", "frp": 10.0, "daynight": "N", "type": 0} for k in range(3)]
    pipe = HumoPipeline(Settings(database_url=f"sqlite:///{(tmp_path / 'v2.db').as_posix()}", data_dir=tmp_path / "data", firms_key=None))
    recs = normalize_firms_dataframe(pd.DataFrame(rows), run_id="v2", raw_file_or_url="synthetic", source_product="VIIRS_SNPP_SP")
    pipe._process_normalized_batch(recs, mode="incremental", sources=["VIIRS_SNPP_SP"], bbox=pipe.settings.bbox)
    with pipe.repo.SessionLocal() as s:
        event_id = s.scalars(select(FireEventORM)).one().event_id
    out = pipe.repo.attach_external_evidence(event_id, [doc(), doc(record_id="D2", stance="refutes")])
    assert out["external_confirmation_status"] == "conflicting"
    assert pipe.repo.explain_event(event_id)["plain_language_es"]["label"].startswith("Sin conclusión")
