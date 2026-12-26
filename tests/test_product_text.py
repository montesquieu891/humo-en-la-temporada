"""Wording of stored events (engine/product_text.py). All records are synthetic."""
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from humo_platform.engine import product_text as P
from humo_platform.models.domain import ExternalConfirmationStatus, LifecycleStatus
from humo_platform.product.language import forbidden_phrases

DOC = {"source_agency": "SNMF", "record_id": "d", "evidence_type": "report", "verified_at_utc": "2020-01-20T00:00:00Z", "stance": "supports",
       "evidence_domain": "documentary", "verification_class": "verified_primary_source", "source_url": "https://example.org/d", "archive_sha256": "a" * 64,
       "temporal_match": True, "spatial_match": True, "phenomenon_label": "wildfire", "reported_burned_ha": 40.0}
S2 = {"source_agency": "Copernicus", "record_id": "s", "evidence_type": "sentinel2_dnbr", "verified_at_utc": "2020-01-20T00:00:00Z", "stance": "supports",
      "s2_scar_observed": True, "observation_status": "burn_scar_detected", "s2_burned_area_ha": 12.0, "s2_pre_item_id": "A", "s2_post_item_id": "B"}
CONFIRMED = "externally_confirmed_wildfire"


@pytest.mark.parametrize("record", [
    DOC | {"verification_class": "unverified_reference"},
    DOC | {"archive_sha256": None},
    DOC | {"spatial_match": False},
    DOC | {"derived_from_satellite_only": True},
    {k: v for k, v in DOC.items() if k != "record_id"},
    S2 | {"s2_pre_item_id": None},
    *[r | {k: bad} for r, k in ((DOC, "reported_burned_ha"), (S2, "s2_burned_area_ha")) for bad in (float("nan"), float("inf"), -3.0, 0.0, "40", True)],
])
def test_no_hectares_from_unverified_records_or_impossible_numbers(record):
    assert P.burned_area_statements([record]) == []


def test_hectares_of_usable_records_name_the_source():
    s2, doc = P.burned_area_statements([S2, DOC])
    assert "12.0 ha" in s2 and "queda" in s2 and "40.0 ha informadas por SNMF" in doc


@pytest.mark.parametrize("tier,label,expected,banned", [
    (CONFIRMED, "wildfire", "Incendio documentado", "Quema"),
    (CONFIRMED, "agricultural_or_controlled_burn", "Quema controlada o agrícola", "ncendio"),
    (CONFIRMED, "volcanic", "contradice", "Incendio documentado"),
])
def test_label_follows_what_the_document_says(tier, label, expected, banned):
    got = P.describe_event(tier, [], [DOC | {"phenomenon_label": label}])["label"]
    assert expected in got and banned not in got


def test_controlled_burn_recorded_as_other_origin():
    r = DOC | {"hypothesis": "non_wildfire_origin", "phenomenon_label": "agricultural_or_controlled_burn"}
    card = P.describe_event("other_thermal_anomaly", [], [r], external_status="externally_refuted")
    assert card["label"] == P.CONTROLLED_BURN_ES and "incendio" not in card["burned_area"][0].lower()


def test_documents_that_disagree_on_fire_or_burn():
    got = P.describe_event(CONFIRMED, [], [DOC, DOC | {"record_id": "e", "phenomenon_label": "agricultural_or_controlled_burn"}])["label"]
    assert "incendio" in got and "quema" in got


def test_every_flag_the_engine_can_emit_has_wording_and_unknown_ones_fail():
    src = "".join(p.read_text(encoding="utf-8") for p in (Path(P.__file__).parent).glob("*.py"))
    emitted = set(re.findall(r'uncertainty_flags\.append\(\s*"([a-z0-9_]+)"', src))
    assert len(emitted) >= 18 and emitted <= set(P.WARNINGS_ES) | set(P.LIMITATIONS_ES)
    with pytest.raises(P.UnknownCode, match="brand_new_flag"):
        P.describe_event("unclassified", ["brand_new_flag"])
    with pytest.raises(P.UnknownCode):
        P.describe_event("new_tier", [])


@pytest.mark.parametrize("flag,words", [
    ("external_evidence_inherited_from_merged_event", "solo una parte"),
    ("source_label_by_proximity_only", "solo por estar cerca"),
    ("proximity_to_cataloged_volcano_requires_verification", "volcán"),
    ("recurrent_heat_site_requires_verification", "varios meses"),
])
def test_flags_that_change_the_reading_are_warnings_even_without_site_history(flag, words):
    assert words in P.describe_event("unclassified", [flag])["warnings"][0]


def test_lifecycle_is_about_processed_data_not_today():
    assert set(P.LIFECYCLE_ES) == set(LifecycleStatus.__args__) and set(P.STATUS_LABELS_ES) <= set(ExternalConfirmationStatus.__args__)
    d = P.describe_event("suspected_wildfire", [], lifecycle_status="active", last_seen_utc=datetime(2020, 1, 15, 5, 0, tzinfo=timezone.utc))
    assert "No dice si el fuego sigue activo hoy" in d["lifecycle"] and "15/01/2020 05:00 UTC" in d["lifecycle"]
    assert "lifecycle" not in P.describe_event("suspected_wildfire", [])


def test_short_archive_is_not_silent():
    assert any("archivo" in x for x in P.describe_event("unclassified", [], site_history={"status": "insufficient_history", "distinct_months": 0})["limitations"])


def test_own_wording_makes_no_forbidden_claim():
    texts = [P.COVERAGE_NOTE_ES, P.NO_AREA_ES, P.CONTROLLED_BURN_ES, *P.burned_area_statements([S2])]
    for table in (P.LABELS_ES, P.STATUS_LABELS_ES, P.LIFECYCLE_ES, P.WARNINGS_ES, P.LIMITATIONS_ES):
        texts += table.values()
    assert {t: b for t in texts if (b := forbidden_phrases(t))} == {}
    assert "28 a 45 %" in P.COVERAGE_NOTE_ES or "28 y 45 %" in P.COVERAGE_NOTE_ES
