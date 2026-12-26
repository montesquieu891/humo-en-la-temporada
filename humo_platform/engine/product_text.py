"""Plain-language wording for people who read an event. The stored codes (`evidence_tier`) do not change.

Evidence: research/autonomous_engine_recovery/EXPERIMENT_RESULTS.md. In 2016-2022 only 18 of 38 events coded
``probable_wildfire`` matched a mapped fire of 10 ha or more, so the wording states what was measured (heat, persistence).
"""
from __future__ import annotations

from typing import Iterable, Optional

LABELS_ES = {
    "externally_confirmed_wildfire": "Incendio documentado por una fuente externa",
    "probable_wildfire": "Anomalía térmica persistente, sin confirmar como incendio",
    "suspected_wildfire": "Anomalía térmica repetida, sin confirmar como incendio",
    "thermal_detection": "Detección térmica aislada, información insuficiente",
    "volcanic_or_persistent_source": "Fuente de calor volcánica o fija, según FIRMS, el catálogo o un documento",
    "other_thermal_anomaly": "Otra anomalía térmica (agua, baja confianza u origen distinto documentado)",
    "unclassified": "Anomalía térmica sin clasificar",
}

COVERAGE_NOTE_ES = (
    "HUMO parte de focos satelitales y no ve todos los incendios. Entre 2012 y 2022, VIIRS S-NPP no detectó 43 de 118 "
    "incendios mapeados de 10 ha o más en los Andes patagónicos argentinos (23 de 38 entre 10 y 25 ha). "
    "Es una medición interna, sin validación independiente. Que no haya un evento no significa que no hubo un incendio."
)
NO_AREA_ES = "Sin dato. Los focos no miden superficie: la envolvente térmica no son hectáreas quemadas."


def burned_area_statements(evidence: Iterable[dict]) -> list[str]:
    """Hectares only when an image or a document that supports the event gives them, always with the source."""
    out = []
    for e in evidence:
        if e.get("superseded_by_record_id") or e.get("stance") != "supports":
            continue
        # Sentinel-2 records without observation_status predate v1.3.1 (wrong radiometry).
        if e.get("s2_scar_observed") and e.get("observation_status") and e.get("s2_burned_area_ha") is not None:
            out.append(f"{e['s2_burned_area_ha']:.1f} ha con cicatriz en Sentinel-2, medidas solo dentro de la envolvente térmica (suele quedar por debajo del total)")
        if e.get("evidence_domain") == "documentary" and e.get("reported_burned_ha") is not None:
            out.append(f"{e['reported_burned_ha']:.1f} ha informadas por {e.get('source_agency')}")
    return out


def describe_event(evidence_tier: str, uncertainty_flags: Iterable[str], evidence: Iterable[dict] = (), site_history: Optional[dict] = None) -> dict:
    flags = set(uncertainty_flags)
    warnings = []
    if "recurrent_heat_site_requires_verification" in flags and site_history:
        warnings.append(
            f"En este lugar hubo calor en {site_history['distinct_months']} meses distintos de los 36 previos. "
            "Puede ser una fuente recurrente (basural, industria, volcán). No descarta un incendio: hay que verificarlo."
        )
    if "proximity_to_known_emission_point_requires_verification" in flags:
        warnings.append("Está cerca de un punto conocido de emisión de calor. No descarta un incendio: hay que verificarlo.")
    if "conflicting_external_evidence" in flags:
        warnings.append("Las fuentes externas se contradicen.")
    return {"label": LABELS_ES[evidence_tier], "burned_area": burned_area_statements(evidence) or [NO_AREA_ES], "warnings": warnings, "coverage": COVERAGE_NOTE_ES}
