"""Tests for humo_platform.evidence: model, registry, provenance graph, and documentary_evidence engine."""
from __future__ import annotations

from datetime import date

import pytest

from humo_platform.epistemic.types import Subject
from humo_platform.evidence.engine import DocumentaryEvidenceEngine
from humo_platform.evidence.model import (
    DateWindow,
    EvidenceItem,
    canonical_url,
    is_specific_url,
    valid_sha256,
)
from humo_platform.evidence.provenance import independent_lines, trace
from humo_platform.evidence.registry import SourceRegistry, load_registry
from humo_platform.intelligence.contracts import Finding

SHA_A = "a" * 64
SHA_B = "b" * 64
SHA_C = "c" * 64


def _item(iid: str = "I1", **kw) -> EvidenceItem:
    base = dict(
        item_id=iid,
        subject_event_id="EVT-1",
        hypothesis="vegetation_fire",
        stance="supports",
        statement="Incendio forestal confirmado por brigadistas en terreno.",
        declared_level="primary",
        issuing_body="SNMF",
        basis="field",
        verification="verified",
        source_url="https://www.argentina.gob.ar/sites/default/files/2025/01/reporte_diario_15-01-2025.pdf",
        content_sha256=SHA_A,
    )
    return EvidenceItem(**(base | kw))


# ---------------------------------------------------------------- model helpers
def test_date_window_parse():
    assert DateWindow.parse("2025") == DateWindow(earliest=date(2025, 1, 1), latest=date(2025, 12, 31))
    assert DateWindow.parse("2025-02") == DateWindow(earliest=date(2025, 2, 1), latest=date(2025, 2, 28))
    assert DateWindow.parse("2024-02") == DateWindow(earliest=date(2024, 2, 1), latest=date(2024, 2, 29))
    assert DateWindow.parse("2025-01-15") == DateWindow(earliest=date(2025, 1, 15), latest=date(2025, 1, 15))
    assert DateWindow.parse("2025-01-15T12:00:00Z") == DateWindow(earliest=date(2025, 1, 15), latest=date(2025, 1, 15))
    assert DateWindow.parse("2025-01-10/2025-01-15") == DateWindow(earliest=date(2025, 1, 10), latest=date(2025, 1, 15))
    assert DateWindow.parse("2025-01-15/2025-01-10") is None
    assert DateWindow.parse("not-a-date") is None
    assert DateWindow.parse(None) is None


def test_canonical_url_and_is_specific_url():
    u1 = "https://www.anbariloche.com.ar/noticias/2025/03/03/97392-incendio-parque-nahuel-huapi/?utm_source=x&fbclid=1#top"
    u2 = "http://anbariloche.com.ar/amp/noticias/2025/03/03/97392-incendio-parque-nahuel-huapi/"
    assert canonical_url(u1) == canonical_url(u2)
    assert is_specific_url(u1) is True
    assert is_specific_url("https://www.argentina.gob.ar/sites/default/files/2025/01/parte.pdf") is True
    assert is_specific_url("https://www.argentina.gob.ar/") is False
    assert is_specific_url("https://rionegro.gov.ar/ambiente") is False
    assert is_specific_url(None) is False


def test_valid_sha256():
    assert valid_sha256("0" * 64) is True
    assert valid_sha256("abcdef0123456789" * 4) is True
    assert valid_sha256("TODO") is False
    assert valid_sha256("A" * 64) is False
    assert valid_sha256("a" * 63) is False
    assert valid_sha256(None) is False


# ---------------------------------------------------------------- source registry
def test_source_registry_v1_loads_and_resolves():
    reg = load_registry()
    assert reg.version == "1.0"
    for expected in (
        "snmf", "conaf", "apn", "splif_rn", "spmf_chubut",
        "defensa_civil", "bomberos_voluntarios", "senapred",
        "nasa_firms", "effis_gwis", "press_anb",
    ):
        assert expected in reg.sources

    ids, complete = reg.resolve("APN / SNMF / SPMF Chubut")
    assert complete is True
    assert ids == frozenset({"apn", "snmf", "spmf_chubut"})

    assert reg.by_url("https://www.anbariloche.com.ar/noticias/2025/01/27/96949-epuyen") == "press_anb"
    assert reg.upstream(["effis_gwis"]) == frozenset({"effis_gwis", "nasa_firms"})
    assert reg.kind("snmf") == "institution"
    assert reg.kind("press_anb") == "press"
    assert reg.kind("effis_gwis") == "compiler"
    assert reg.satellite("nasa_firms") == "only"


def test_source_registry_validation_errors():
    with pytest.raises(ValueError, match="duplicate"):
        SourceRegistry({
            "version": "1.0",
            "sources": [
                {"source_id": "a", "kind": "institution", "aliases": ["A"], "hosts": [], "compiles_from": [], "satellite_dependence": "none"},
                {"source_id": "a", "kind": "institution", "aliases": ["B"], "hosts": [], "compiles_from": [], "satellite_dependence": "none"},
            ],
        })
    with pytest.raises(ValueError, match="unknown upstream"):
        SourceRegistry({
            "version": "1.0",
            "sources": [
                {"source_id": "a", "kind": "compiler", "aliases": ["A"], "hosts": [], "compiles_from": ["missing"], "satellite_dependence": "only"},
            ],
        })


# ---------------------------------------------------------------- provenance & independence
def test_relayed_press_shares_origin_with_primary_institution():
    reg = load_registry()
    primary = _item("P1", issuing_body="SPLIF Rio Negro", declared_level="primary")
    press = _item(
        "N1",
        issuing_body="ANBariloche",
        attributed_to=("SPLIF",),
        declared_level="secondary",
        source_url="https://www.anbariloche.com.ar/noticias/2025/01/27/96949-epuyen-el-fuego",
        content_sha256=SHA_B,
    )
    provs = trace([primary, press], reg)
    assert provs[0].level == "primary"
    assert provs[1].level == "secondary"
    assert provs[0].origins <= provs[1].origins
    assert independent_lines(provs) == 1


def test_unattributed_press_is_undetermined_and_cannot_add_a_line():
    reg = load_registry()
    primary = _item("P1", issuing_body="SNMF", declared_level="primary")
    unattributed = _item(
        "N1",
        issuing_body="ANBariloche",
        attributed_to=(),
        derived_from=(),
        basis="undetermined",
        declared_level="secondary",
        source_url="https://www.anbariloche.com.ar/noticias/2025/01/27/96949-epuyen-el-fuego",
        content_sha256=SHA_B,
    )
    provs = trace([primary, unattributed], reg)
    assert provs[1].determined is False
    assert independent_lines(provs) == 1


def test_citation_loop_marks_undetermined():
    reg = load_registry()
    a = _item("A", issuing_body="SNMF", derived_from=("B",), content_sha256=SHA_A)
    b = _item(
        "B",
        issuing_body="APN",
        derived_from=("A",),
        source_url="https://www.argentina.gob.ar/noticias/apn-parte-20250115",
        content_sha256=SHA_B,
    )
    provs = trace([a, b], reg)
    assert provs[0].determined is False
    assert provs[1].determined is False
    assert independent_lines(provs) == 1


def test_satellite_only_circularity():
    reg = load_registry()
    effis = _item(
        "E1",
        issuing_body="EFFIS",
        basis="institutional",
        declared_level="derived",
        source_url="https://effis.jrc.ec.europa.eu/apps/effis_current_situation/index.html",
        content_sha256=SHA_A,
    )
    text_sat = _item(
        "T1",
        issuing_body="Defensa Civil",
        basis="undetermined",
        statement="Se detectaron focos de calor VIIRS en la zona.",
        source_url="https://www.argentina.gob.ar/noticias/defensa-civil-12345",
        content_sha256=SHA_B,
    )
    provs = trace([effis, text_sat], reg)
    assert provs[0].satellite is True
    assert provs[1].satellite is True


def test_duplicate_url_or_sha_merges_and_flags_inconsistency():
    reg = load_registry()
    a = _item("A", issuing_body="SNMF", declared_level="primary", content_sha256=SHA_A)
    b = _item(
        "B",
        issuing_body="APN",
        declared_level="secondary",
        source_url="https://www.argentina.gob.ar/sites/default/files/2025/01/otro_12345.pdf",
        content_sha256=SHA_A,  # same sha as A
    )
    provs = trace([a, b], reg)
    assert provs[0].origins == provs[1].origins
    assert provs[0].inconsistent is True
    assert independent_lines(provs) == 1

    c = _item(
        "C",
        issuing_body="CONAF",
        declared_level="primary",
        source_url="https://www.conaf.cl/incendios/reporte-20250115/",
        content_sha256=SHA_C,
    )
    provs2 = trace([a, c], reg)
    assert independent_lines(provs2) == 2


# ---------------------------------------------------------------- documentary_evidence engine
def test_documentary_evidence_engine_conforms_to_finding():
    eng = DocumentaryEvidenceEngine()
    subj = Subject(type="event", id="EVT-1")

    empty = eng.assess(subj, items=[])
    assert isinstance(empty, Finding)
    assert empty.result_status == "insufficient_data"
    assert empty.stance == "neutral"

    snmf = _item("I1", issuing_body="SNMF", content_sha256=SHA_A)
    conaf = _item(
        "I2",
        issuing_body="CONAF",
        source_url="https://www.conaf.cl/incendios/reporte-20250115/",
        content_sha256=SHA_B,
    )
    sat_only = _item(
        "I3",
        issuing_body="EFFIS",
        basis="satellite_only",
        source_url="https://effis.jrc.ec.europa.eu/apps/effis_current_situation/index.html",
        content_sha256=SHA_C,
    )
    res = eng.assess(subj, items=[snmf, conaf, sat_only])
    assert isinstance(res, Finding)
    assert res.question == "documentary_evidence"
    assert res.epistemic_level == "external_confirmation"
    assert res.result_status == "value"
    assert res.stance == "supports"
    assert res.value["independent_lines"] == 2
    assert res.value["excluded_count"] == 1
    assert "satellite_only_excluded" in res.limitations

    refuting = _item(
        "I4",
        issuing_body="Municipalidad de Bariloche",
        hypothesis="non_wildfire_origin",
        stance="supports",
        source_url="https://www.bariloche.gov.ar/noticias/2025/01/15/vertedero-12345",
        content_sha256="d" * 64,
    )
    contested = eng.assess(subj, items=[snmf, refuting])
    assert contested.stance == "contested"
    assert contested.value["status"] == "conflicting"
