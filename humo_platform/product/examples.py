"""Six SYNTHETIC cards. Nothing here is a real event: the points are in the open ocean and the year is 2099, on purpose.

Run `python -m humo_platform.product.examples docs/product/examples` to write them.
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from humo_platform.epistemic.types import Detection, Estimate, Observation
from humo_platform.intelligence.contracts import Finding
from humo_platform.intelligence.resolver import resolve
from humo_platform.product.card import EventCard, EventFacts, build_card
from humo_platform.product.render import render_html, render_text
from humo_platform.product.vocabulary import Source

T0 = datetime(2099, 1, 15, 5, 12, tzinfo=timezone.utc)
NQ = lambda reason: {"kind": "not_quantified", "reason": reason}
CAL = "recovery-lab-0.1/e4_signal_meaning"


def _finding(eid: str, question: str, value: Any, *, status: str = "value", stance: str = "neutral", level: str = "", unc: dict | None = None, **kw) -> Finding:
    level = level or ("external_confirmation" if question == "documentary_evidence" else "inference")
    return Finding(
        question=question, subject={"type": "event", "id": eid}, engine_id=f"ejemplo-{question.replace('_', '-')}", engine_version="0",
        epistemic_level=level, result_status=status, stance=stance, value=value, uncertainty=unc or NQ("no_event_specific_error"),
        inputs=[{"kind": "external_record", "ref": "synthetic", "epistemic_level": "external_confirmation"} if question == "documentary_evidence"
                else {"kind": "detection_set", "ref": eid, "epistemic_level": "detection"}], **kw)


def _card(facts: EventFacts, findings: list[Finding], **kw) -> EventCard:
    return build_card(facts, findings, resolve(findings), synthetic=True, **kw)


def _assertion(cls, eid: str, predicate: str, value: Any, last: datetime, source: str, *, status: str = "value", unc: dict | None = None, limitations=(), **kw):
    return cls(
        subject={"type": "event", "id": eid}, predicate=predicate, result_status=status, value=value, phenomenon_start=T0, phenomenon_end=last,
        processed_at=last + timedelta(hours=3), source_ids=[source], method_id="synthetic", method_version="0", config_hash="synthetic0",
        coverage={"footprint_ref": "synthetic"}, resolution={"spatial_m": 375}, uncertainty=unc or NQ("sensor_pixel_375m"), limitations=limitations, **kw)


def _heat(eid: str, n: int, passes: int, last: datetime, low: int = 0):
    return _assertion(Detection, eid, "thermal_detections", {"detections": n, "overpasses": passes, "satellites": 1, "low_confidence_detections": low}, last, "VIIRS_SNPP_SP")


def _scenes(eid: str, pre: str, post: str, clear: float):
    seen = datetime.fromisoformat(post).replace(hour=14, tzinfo=timezone.utc)
    return _assertion(Observation, eid, "optical_scenes", {"pre_date": pre, "post_date": post, "clear_share": clear}, seen, "sentinel2_l2a", unc=NQ("sentinel2_dnbr"))


def _grouping(eid: str, n: int, fronts: int) -> Finding:
    return _finding(eid, "event_grouping", {"detections": n, "fronts_2km": fronts}, unc=NQ("grouping_error_not_event_specific"), basis=("firms_detections",), maturity="partially_verified")


def _site(eid: str, code: str, months: int) -> Finding:
    return _finding(eid, "site_context", {"recurrence": code, "distinct_months": months, "window_months": 36}, recurrent_or_static=code == "recurrent", unc=NQ("no_labelled_non_fire_reference"),
                    basis=("36_month_history",), limitations=("does_not_exclude_fire",) if months else ())


def _signal(eid: str, p: float) -> Finding:
    return _finding(eid, "thermal_signal", p, stance="supports" if p >= 0.5 else "neutral", unc={"kind": "calibrated_probability", "p": p, "calibration_ref": CAL}, basis=("detection_count",),
                    limitations=("final_detection_count",))


def _facts(eid: str, place: str, last: datetime, *, lag_h: float = 280, unc: float = 400, lat: float = -45.01234567, lon: float = -58.03456789) -> EventFacts:
    return EventFacts(event_id=eid, data_through=last + timedelta(hours=lag_h), first_seen=T0, last_seen=last, latitude=lat, longitude=lon,
                      position_uncertainty_m=unc, place_name=place, place_distance_km=7.4)


def documented_fire() -> EventCard:
    e, last = "EJEMPLO-1", T0 + timedelta(hours=61)
    docs = [{"title": "Parte diario inventado N.º 0", "agency": "Servicio de Manejo del Fuego de Provincia Ejemplo", "published_date": "17/01/2099", "url": "https://example.org/parte-0", "reported_burned_ha": 120}]
    return _card(
        _facts(e, "Villa Ejemplo", last),
        [_grouping(e, 31, 2), _site(e, "not_recurrent", 0), _signal(e, 0.76),
         _finding(e, "burned_surface", 83.4, stance="supports", level="estimate", unit="ha", unc={"kind": "interval", "lower": 60, "upper": 210, "level": None, "basis": "synthetic"},
                  basis=("sentinel2_dnbr",), limitations=("measured_only_inside_detection_area",)),
         _finding(e, "documentary_evidence", {"document_status": "externally_confirmed", "phenomenon": "wildfire", "documents": docs}, stance="supports", unc=NQ("documentary"), maturity="partially_verified")],
        as_of=last + timedelta(days=12),
        assertions=[_scenes(e, "2099-01-11", "2099-01-26", 0.97), _heat(e, 31, 6, last, 2),
                    _assertion(Estimate, e, "radiative_power", {"frp_max_overpass_sum_mw": 214.37}, last, "VIIRS_SNPP_SP", unc=NQ("frp_depends_on_view_and_clouds"),
                               inputs=[{"kind": "detection_set", "ref": "synthetic", "epistemic_level": "detection"}])],
        extra_sources=[Source("Servicio de Manejo del Fuego de Provincia Ejemplo (inventado)", "")])


def scar_without_document() -> EventCard:
    e, last = "EJEMPLO-2", T0 + timedelta(hours=9)
    return _card(
        _facts(e, "Paraje Ejemplo", last, lag_h=500),
        [_grouping(e, 3, 1), _site(e, "not_recurrent", 1), _signal(e, 0.18),
         _finding(e, "burned_surface", 6.4, stance="supports", level="estimate", unit="ha", unc={"kind": "interval", "lower": 4, "upper": 21, "level": None, "basis": "synthetic"}, basis=("sentinel2_dnbr",),
                  limitations=("measured_only_inside_detection_area", "does_not_separate_controlled_burn"))],
        as_of=last + timedelta(days=40),
        assertions=[_scenes(e, "2099-01-10", "2099-01-30", 0.92), _heat(e, 3, 2, last)])


def recurrent_unusual() -> EventCard:
    e, last = "EJEMPLO-3", T0 + timedelta(hours=35)
    return _card(
        _facts(e, "Localidad Ejemplo", last),
        [_grouping(e, 14, 1), _site(e, "recurrent", 9),
         _finding(e, "thermal_signal", {"signal": "above_site_usual"}, unc=NQ("calibration_not_valid_at_recurrent_sites"), basis=("36_month_history",)),
         _finding(e, "burned_surface", {"scar": "scar_signal_not_robust"}, limitations=("not_supported_is_not_absence",), basis=("sentinel2_dnbr",))],
        as_of=last + timedelta(days=12),
        assertions=[_scenes(e, "2099-01-11", "2099-01-26", 0.88), _heat(e, 14, 4, last, 1)])


def contradiction() -> EventCard:
    e, last = "EJEMPLO-4", T0 + timedelta(hours=24)
    docs = [{"title": "Informe inventado: quema en el predio municipal de residuos", "agency": "Municipio Ejemplo", "published_date": "20/01/2099", "url": "https://example.org/informe-0"}]
    return _card(
        _facts(e, "Municipio Ejemplo", last),
        [_grouping(e, 8, 1), _site(e, "recurrent", 5),
         _finding(e, "burned_surface", {"scar": "burn_scar_detected"}, stance="supports", basis=("sentinel2_dnbr",), limitations=("does_not_separate_controlled_burn",)),
         _finding(e, "documentary_evidence", {"document_status": "externally_refuted", "phenomenon": "landfill_urban", "documents": docs}, stance="contradicts", unc=NQ("documentary"), maturity="partially_verified")],
        as_of=last + timedelta(days=12),
        assertions=[_scenes(e, "2099-01-11", "2099-01-26", 0.95), _heat(e, 8, 3, last)],
        extra_sources=[Source("Municipio Ejemplo (inventado)", "")])


def insufficient() -> EventCard:
    e = "EJEMPLO-5"
    return _card(
        _facts(e, "Estancia Ejemplo", T0, lag_h=6, unc=800),
        [_grouping(e, 1, 1), _finding(e, "site_context", None, status="insufficient_data", unc=NQ("ingested_detections_only")), _signal(e, 0.03)],
        as_of=T0 + timedelta(hours=8),
        assertions=[_heat(e, 1, 1, T0, 1)])


def failed_imagery() -> EventCard:
    e, last = "EJEMPLO-6", T0 + timedelta(hours=48)
    return _card(
        _facts(e, "Cordón Ejemplo", last, lag_h=2),
        [_grouping(e, 19, 1), _site(e, "not_recurrent", 0), _signal(e, 0.64), _finding(e, "burned_surface", None, status="failed", unc=NQ("access_error"))],
        as_of=last + timedelta(days=3),
        assertions=[_assertion(Observation, e, "optical_scenes", None, last, "sentinel2_l2a", status="failed", unc=NQ("access_error"), run_id="synthetic"), _heat(e, 19, 4, last)])


EXAMPLES = {
    "1_incendio_documentado": documented_fire,
    "2_cicatriz_sin_documento": scar_without_document,
    "3_fuente_recurrente_senal_inusual": recurrent_unusual,
    "4_contradiccion": contradiction,
    "5_informacion_insuficiente": insufficient,
    "6_imagen_fallida": failed_imagery,
}


def write(folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for name, make in EXAMPLES.items():
        card = make()
        for ext, render in (("html", render_html), ("txt", render_text)):
            p = folder / f"{name}.{ext}"
            p.write_text(render(card), encoding="utf-8", newline="\n")
            out.append(p)
    return out


if __name__ == "__main__":
    print("\n".join(map(str, write(Path(sys.argv[1] if len(sys.argv) > 1 else "docs/product/examples")))))
