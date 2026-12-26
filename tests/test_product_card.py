"""Tests for humo_platform.product: epistemic separation, uncertainty, wording, rendering, and examples."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from humo_platform.engine import product_text as PT
from humo_platform.epistemic.types import (
    CalibratedProbability,
    Detection,
    Ensemble,
    Estimate,
    Interval,
    NotQuantified,
    Observation,
)
from humo_platform.intelligence.contracts import Finding
from humo_platform.intelligence.resolver import Conclusion, resolve
from humo_platform.product import examples as EX
from humo_platform.product import language as L
from humo_platform.product import vocabulary as V
from humo_platform.product.card import EventFacts, UnknownCode, build_card, missing_codes
from humo_platform.product.render import render_html, render_text

T0 = datetime(2099, 1, 15, 5, 12, tzinfo=timezone.utc)
NQ = lambda reason: {"kind": "not_quantified", "reason": reason}


def _finding(
    eid: str,
    question: str,
    value,
    *,
    status: str = "value",
    stance: str = "neutral",
    level: str = "",
    unc=None,
    **kw,
) -> Finding:
    level = level or ("external_confirmation" if question == "documentary_evidence" else "inference")
    return Finding(
        question=question,
        subject={"type": "event", "id": eid},
        engine_id=f"test-{question.replace('_', '-')}",
        engine_version="0",
        epistemic_level=level,
        result_status=status,
        stance=stance,
        value=value,
        uncertainty=unc or NQ("no_event_specific_error"),
        inputs=[
            {"kind": "external_record", "ref": "synthetic", "epistemic_level": "external_confirmation"}
            if question == "documentary_evidence"
            else {"kind": "detection_set", "ref": eid, "epistemic_level": "detection"}
        ],
        **kw,
    )


def _facts(eid: str = "EVT-TEST", **kw) -> EventFacts:
    defaults = dict(
        event_id=eid,
        data_through=T0 + timedelta(hours=12),
        first_seen=T0,
        last_seen=T0 + timedelta(hours=6),
        latitude=-41.123456,
        longitude=-71.654321,
        position_uncertainty_m=375.0,
        place_name="Paraje Test",
        place_distance_km=5.0,
    )
    defaults.update(kw)
    return EventFacts(**defaults)


def test_vocabulary_has_no_forbidden_phrases():
    texts: list[str] = []
    for title, _sym, what, empty in V.SECTIONS.values():
        texts.extend([title, what, empty])
    for c in [*V.CONCLUSIONS.values(), V.CONTROLLED_BURN]:
        texts.extend([c.headline, c.meaning])
    for table in (
        V.CONTRADICTIONS,
        V.QUESTIONS,
        V.CAVEATS,
        V.SET_ASIDE,
        V.PREDICATES,
        V.STATUS,
        V.STANCES,
        V.MATURITY,
        V.NOTES,
        V.CALIBRATIONS,
        V.VERIFY,
    ):
        texts.extend(table.values())
    for group in V.VALUES.values():
        texts.extend(group.values())
    texts.extend(k.label for k in V.KEYS.values())
    texts.append(f"Probabilidad calibrada de {V.PROBABILITY_MEANING['thermal_signal']}.")

    bad = {t: p for t in texts if t and (p := L.forbidden_phrases(t))}
    assert bad == {}


def test_inherited_evidence_flag_wording_in_engine_and_vocabulary():
    code = "external_evidence_inherited_from_merged_event"
    assert code in PT.WARNINGS_ES
    assert code in V.NOTES
    for text in (PT.WARNINGS_ES[code], V.NOTES[code]):
        assert "solo una parte" in text.lower()
        assert "unió" in text.lower() or "uni" in text.lower()
        assert L.forbidden_phrases(text) == []

    # Renders cleanly on an EventCard as a note on documentary_evidence
    eid = "EVT-MERGED"
    docs = [{"title": "Parte A", "agency": "SPLIF", "published_date": "16/01/2099"}]
    f_doc = _finding(
        eid,
        "documentary_evidence",
        {"document_status": "externally_confirmed", "phenomenon": "wildfire", "documents": docs},
        stance="supports",
        unc=NQ("documentary"),
        limitations=(code,),
    )
    f_grp = _finding(eid, "event_grouping", {"detections": 5, "fronts_2km": 1})
    findings = [f_grp, f_doc]
    card = build_card(_facts(eid), findings, resolve(findings), as_of=T0 + timedelta(hours=14), source_ids=["VIIRS_SNPP_SP"])
    ext_sec = next(s for s in card.sections if s.level == "external_confirmation")
    assert any(V.NOTES[code] in item.notes for item in ext_sec.items)


def test_epistemic_separation_places_items_in_distinct_sections():
    eid = "EVT-SEP"
    det = Detection(
        subject={"type": "event", "id": eid},
        predicate="thermal_detections",
        result_status="value",
        value={"detections": 10, "overpasses": 3, "satellites": 1, "low_confidence_detections": 0},
        phenomenon_start=T0,
        phenomenon_end=T0 + timedelta(hours=6),
        processed_at=T0 + timedelta(hours=8),
        source_ids=["VIIRS_SNPP_SP"],
        method_id="m",
        method_version="1",
        config_hash="synthetic0",
        coverage={"footprint_ref": "x"},
        resolution={"spatial_m": 375},
        uncertainty=NQ("sensor_pixel_375m"),
    )
    obs = Observation(
        subject={"type": "event", "id": eid},
        predicate="optical_scenes",
        result_status="value",
        value={"pre_date": "2099-01-10", "post_date": "2099-01-20", "clear_share": 0.9},
        phenomenon_start=T0,
        phenomenon_end=T0 + timedelta(hours=6),
        processed_at=T0 + timedelta(hours=8),
        source_ids=["sentinel2_l2a"],
        method_id="m",
        method_version="1",
        config_hash="synthetic0",
        coverage={"footprint_ref": "x"},
        resolution={"spatial_m": 20},
        uncertainty=NQ("sentinel2_dnbr"),
    )
    f_inf = _finding(eid, "event_grouping", {"detections": 10, "fronts_2km": 1}, level="inference")
    f_est = _finding(
        eid,
        "burned_surface",
        42.0,
        stance="supports",
        level="estimate",
        unit="ha",
        unc={"kind": "interval", "lower": 30, "upper": 80, "level": None, "basis": "test"},
    )
    f_ext = _finding(
        eid,
        "documentary_evidence",
        {"document_status": "externally_confirmed", "phenomenon": "wildfire", "documents": [{"title": "Parte", "agency": "SNMF"}]},
        stance="supports",
        level="external_confirmation",
        unc=NQ("documentary"),
    )
    findings = [f_inf, f_est, f_ext]
    card = build_card(
        _facts(eid),
        findings,
        resolve(findings),
        as_of=T0 + timedelta(hours=14),
        assertions=[det, obs],
        source_ids=["VIIRS_SNPP_SP"],
    )
    by_level = {s.level: s for s in card.sections}
    assert list(by_level) == ["observation", "detection", "inference", "estimate", "simulation", "forecast", "external_confirmation"]
    assert len(by_level["observation"].items) == 1 and by_level["observation"].symbol == "○"
    assert len(by_level["detection"].items) == 1 and by_level["detection"].symbol == "●"
    assert len(by_level["inference"].items) == 1 and by_level["inference"].symbol == "∴"
    assert len(by_level["estimate"].items) == 1 and by_level["estimate"].symbol == "≈"
    assert len(by_level["external_confirmation"].items) == 1 and by_level["external_confirmation"].symbol == "■"
    assert by_level["simulation"].items == () and "no simula" in by_level["simulation"].empty
    assert by_level["forecast"].items == () and "no pronostica" in by_level["forecast"].empty


def test_controlled_burn_wording_overrides_wildfire_headline():
    eid = "EVT-BURN"
    docs = [{"title": "Permiso de quema", "agency": "Provincia", "published_date": "16/01/2099"}]
    f_grp = _finding(eid, "event_grouping", {"detections": 4, "fronts_2km": 1})
    f_doc = _finding(
        eid,
        "documentary_evidence",
        {"document_status": "externally_refuted", "phenomenon": "agricultural_or_controlled_burn", "documents": docs},
        stance="contradicts",
        unc=NQ("documentary"),
    )
    findings = [f_grp, f_doc]
    card = build_card(_facts(eid), findings, resolve(findings), as_of=T0 + timedelta(hours=14), source_ids=["VIIRS_SNPP_SP"])
    assert card.headline == V.CONTROLLED_BURN.headline
    assert "quema controlada" in card.headline.lower()
    assert "incendio" not in card.headline.lower()


def test_uncertainty_display_and_no_false_precision():
    # Coordinates: 375 m -> 3 decimals; 2 km -> 2 decimals; None -> 1500 m (2 decimals, sin dato)
    assert L.coordinates(-41.123456, -71.654321, 375.0) == "-41.123, -71.654 (± 400 m)"
    assert L.coordinates(-41.123456, -71.654321, 2000.0) == "-41.12, -71.65 (± 2,0 km)"
    assert L.coordinates(-41.123456, -71.654321, None) == "-41.12, -71.65 (precisión sin dato)"

    # Interval uncertainty rounds bounds outward and avoids false precision
    q_int = L.quantity(83.4, "ha", Interval(lower=60, upper=210, level=None, basis="test"))
    assert "entre 60 y 210 ha" in q_int
    assert L.forbidden_phrases(q_int) == []

    # Ensemble uncertainty
    q_ens = L.quantity(15.2, "ha", Ensemble(n_members=20, quantiles={"p10": 10.1, "p90": 24.8}))
    assert "20 corridas" in q_ens

    # NotQuantified
    q_nq = L.quantity(214.37, "MW", NotQuantified(reason="frp_depends_on_view_and_clouds"))
    assert "margen de error no calculado" in q_nq
    assert L.forbidden_phrases(q_nq) == []

    # Invalid interval rejected
    with pytest.raises(ValueError, match="outside its own interval"):
        L.quantity(50.0, "ha", Interval(lower=60, upper=100, level=0.9, basis="test"))
    with pytest.raises(ValueError, match="zero-width"):
        L.quantity(50.0, "ha", Interval(lower=50, upper=50, level=0.9, basis="test"))

    # Calibrated probability
    cal = L.calibrated(CalibratedProbability(p=0.76, calibration_ref="ref"), "coincidir", "Andes")
    assert "Probabilidad calibrada" in cal and "75 %" in cal
    assert L.forbidden_phrases(cal) == []


def test_language_forbidden_phrases_and_clean():
    assert "confirmation" in L.forbidden_phrases("Incendio confirmado en el parque.")
    assert "bare foco" in L.forbidden_phrases("Se vieron 3 focos ayer.")
    assert L.forbidden_phrases("Se vieron 3 focos de calor ayer.") == []
    assert "false precision" in L.forbidden_phrases("Superficie: 12.34567 ha.")
    assert "machine code" in L.forbidden_phrases("Codigo internal_code_here.")
    assert "uncalibrated probability" in L.forbidden_phrases("Es probable que haya fuego.")
    assert L.forbidden_phrases("Probabilidad calibrada de incendio.") == []

    cleaned = L.clean("  Hola\u200e\n\tmundo   ", limit=8)
    assert isinstance(cleaned, L.External)
    assert cleaned == "Hola mu…"


def test_card_refuses_unsupported_conclusions_and_bad_keys():
    eid = "EVT-BAD"
    f_grp = _finding(eid, "event_grouping", {"detections": 2, "fronts_2km": 1})
    bad_conclusion = resolve([f_grp]).model_copy(update={"conclusion": "documented_fire", "decisive": ()})
    with pytest.raises(ValueError):
        build_card(_facts(eid), [f_grp], bad_conclusion, as_of=T0 + timedelta(hours=14), source_ids=["VIIRS_SNPP_SP"])

    f_refused = _finding(eid, "event_grouping", {"thermal_envelope_ha": 10.0})
    with pytest.raises(ValueError, match="not shown to people"):
        build_card(_facts(eid), [f_refused], resolve([f_refused]), as_of=T0 + timedelta(hours=14), source_ids=["VIIRS_SNPP_SP"])

    with pytest.raises(UnknownCode):
        build_card(_facts(eid), [f_grp], resolve([f_grp]), as_of=T0 + timedelta(hours=14), source_ids=["UNKNOWN_SRC"])

    assert "note:brand_new_note" in missing_codes([_finding(eid, "event_grouping", {"detections": 1}, limitations=("brand_new_note",))])


def test_render_html_and_text_safety_and_completeness():
    card = EX.contradiction()
    html = render_html(card)
    txt = render_text(card)

    assert "Content-Security-Policy" in html
    assert "<script" not in html.lower()
    assert "Contradicciones" in html and "CONTRADICCIONES" in txt
    assert "EJEMPLO CON DATOS INVENTADOS" in html and "EJEMPLO CON DATOS INVENTADOS" in txt
    assert "Fuentes y licencias" in html and "FUENTES Y LICENCIAS" in txt

    # External text with HTML tags is escaped
    eid = "EVT-XSS"
    f_grp = _finding(eid, "event_grouping", {"detections": 2, "fronts_2km": 1})
    c_xss = build_card(
        _facts(eid, place_name="<script>alert(1)</script>"),
        [f_grp],
        resolve([f_grp]),
        as_of=T0 + timedelta(hours=14),
        source_ids=["VIIRS_SNPP_SP"],
    )
    rendered = render_html(c_xss)
    assert "<script>alert(1)</script>" not in rendered
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in rendered


def test_all_examples_build_pass_wording_and_match_disk():
    examples_dir = Path(__file__).resolve().parents[1] / "docs" / "product" / "examples"
    for name, make in EX.EXAMPLES.items():
        card = make()
        html = render_html(card)
        txt = render_text(card)
        assert (examples_dir / f"{name}.html").read_text(encoding="utf-8") == html
        assert (examples_dir / f"{name}.txt").read_text(encoding="utf-8") == txt
