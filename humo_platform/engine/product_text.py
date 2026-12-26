"""Plain-language wording for people who read an event. The stored codes (`evidence_tier`) do not change.

Evidence: research/autonomous_engine_recovery/EXPERIMENT_RESULTS.md. In 2016-2022 only 18 of 38 events coded
``probable_wildfire`` matched a mapped fire of 10 ha or more, so the wording states what was measured (heat, passes).
A code without wording raises `UnknownCode`: silence about a flag would read as "no problem found".
"""
from __future__ import annotations

import math
from datetime import datetime
from typing import Iterable, Mapping, Optional

from pydantic import ValidationError

from humo_platform.engine.evidence_policy import effective_stance
from humo_platform.models.domain import ExternalEvidenceRecord


class UnknownCode(KeyError):
    """A machine code has no Spanish wording. Add it to the vocabulary; never print the code."""

    def __init__(self, group: str, code: object) -> None:
        super().__init__(f"no Spanish wording for {group} code {code!r}")


def say(group: str, table: Mapping[str, str], code: str) -> str:
    try:
        return table[code]
    except (KeyError, TypeError):
        raise UnknownCode(group, code) from None


# R6 (`probable_wildfire`) also fires with a single intense pass and R7 with two pixels of one pass, so neither may say
# "persistente" or "repetida".
LABELS_ES = {
    "externally_confirmed_wildfire": "Incendio documentado por una fuente externa",
    "probable_wildfire": "Anomalía térmica vista en más de una pasada o intensa, sin confirmar como incendio",
    "suspected_wildfire": "Anomalía térmica con más de un foco de calor, sin confirmar como incendio",
    "thermal_detection": "Detección térmica aislada, información insuficiente",
    "volcanic_or_persistent_source": "Fuente de calor volcánica o fija, según FIRMS, el catálogo o un documento",
    "other_thermal_anomaly": "Otra anomalía térmica (agua, baja confianza u origen distinto documentado)",
    "unclassified": "Anomalía térmica sin clasificar",
}
# When the external status is known it says more than the tier.
STATUS_LABELS_ES = {
    "externally_refuted": "Calor con otro origen, según un documento",
    "conflicting": "Sin conclusión: las fuentes externas se contradicen",
    "burned_area_supported": "Superficie quemada vista por satélite, sin documento que diga qué la quemó",
}

# A document can report a fire that was lit on purpose and under control. That is never an "incendio forestal".
BURN = "agricultural_or_controlled_burn"
CONTROLLED_BURN_ES = "Quema controlada o agrícola, según un documento"
FIRE_OR_BURN_ES = "Fuego documentado: las fuentes no coinciden en si fue un incendio o una quema controlada"
INCONSISTENT_DOCUMENT_ES = "Sin conclusión: el documento se contradice sobre el origen del calor"

# The engine measures these against the newest detection it processed, not against today.
LIFECYCLE_ES = {
    "candidate": "Un solo foco de calor en los datos procesados.",
    "active": "Había focos de calor recientes al cierre de los datos procesados. No dice si el fuego sigue activo hoy.",
    "cooling": "Sin focos de calor nuevos en el último día de datos procesados. No dice que el fuego se haya apagado.",
    "closed": "Sin focos de calor nuevos en los últimos días de datos procesados. No dice que el fuego se haya apagado.",
    "merged": "Evento unido a otro.",
}

COVERAGE_NOTE_ES = (
    "HUMO parte de focos de calor satelitales y no ve todos los incendios. Entre 2012 y 2022, VIIRS S-NPP no detectó 43 de 118 "
    "incendios mapeados de 10 ha o más en los Andes patagónicos argentinos: 36 %, aproximadamente entre 28 y 45 %. "
    "Entre los de 10 a 25 ha no detectó 23 de 38: 61 %, aproximadamente entre 45 y 74 %. De los menores de 10 ha no hay medición. "
    "Es una medición interna, sin validación independiente. Que no haya un evento no significa que no hubo un incendio."
)
NO_AREA_ES = "Sin dato. Los focos de calor no miden superficie: la zona que cubren no equivale a hectáreas quemadas."

# Flags that change how the event must be read.
WARNINGS_ES = {
    "recurrent_heat_site_requires_verification": "En este lugar hubo calor en varios meses anteriores. Puede ser una fuente recurrente (basural, industria, volcán). No descarta un incendio: hay que verificarlo.",
    "proximity_to_known_emission_point_requires_verification": "Está cerca de un punto conocido de emisión de calor. No descarta un incendio: hay que verificarlo.",
    "proximity_to_cataloged_volcano_requires_verification": "Está cerca de un volcán del catálogo. No descarta un incendio: hay que verificarlo.",
    "mixed_volcanic_and_vegetation_thermal_signal": "Hay focos de calor sobre un volcán y también fuera de él: el evento puede mezclar dos orígenes.",
    # Added by other tracks.
    "external_evidence_inherited_from_merged_event": "El documento habla de solo una parte de este evento: HUMO lo recibió de otro evento que después se unió a este. Lo que dice puede no valer para el resto.",
    "source_label_by_proximity_only": "Figura como fuente volcánica solo por estar cerca de un volcán. FIRMS no lo marca así y no hay un documento que lo diga. No descarta un incendio: hay que verificarlo.",
    "conflicting_external_evidence": "Las fuentes externas se contradicen.",
    "event_split_after_data_change": "Antes formaba un solo evento con otro. Se separaron al corregirse los datos o cambiar los parámetros: un documento asociado puede hablar de la otra parte.",
}
# Flags that say what is weak or missing.
LIMITATIONS_ES = {
    "no_external_wildfire_confirmation": "No hay un documento externo verificado que diga que fue un incendio.",
    "no_burned_area_sentinel2_validation": "No hay una imagen Sentinel-2 utilizable para buscar la cicatriz.",
    "sentinel2_observed_no_scar_above_threshold": "Se miró Sentinel-2 y no se vio una cicatriz por encima del umbral. No descarta un incendio: puede ser chico, de baja severidad o la imagen puede ser de otra fecha.",
    "sentinel2_scar_signal_not_attributable": "Sentinel-2 muestra un cambio, pero no se puede atribuir a este evento.",
    "no_meteorological_smoke_dispersion_data": "HUMO no tiene datos de humo ni de viento para este evento.",
    "unverified_external_references_not_counted": "Hay referencias externas sin verificar. No se tuvieron en cuenta.",
    "single_satellite_only": "Lo vio un solo satélite.",
    "single_overpass_only": "Se vio en una sola pasada del satélite.",
    "contains_nrt_without_static_source_type": "Incluye datos casi inmediatos, que no indican si la fuente es fija.",
    "contains_type3_water_edge_detections": "Incluye focos de calor sobre agua o costa, que suelen ser reflejos.",
    "high_share_low_confidence_detections": "Tres de cada diez focos de calor o más son de baja confianza.",
    "unknown_detection_confidence": "Algunos focos de calor traen un código de confianza que HUMO no reconoce.",
    "fire_power_not_reported": "Algunos focos de calor no traen la potencia: la potencia del evento puede ser mayor que la indicada.",
    "multi_day_observation_gap_possible_cloud_occlusion": "Hubo dos días o más sin focos de calor en el medio. Puede ser por nubes, no por falta de fuego.",
    "high_off_nadir_scan_angle_pixel_growth": "Algunos focos de calor se vieron muy de costado: la posición es menos precisa.",
}


Window = Optional[tuple[datetime, datetime]]


def _effective(e: dict, *, window: Window = None, policy_version: str = "v1.3.3") -> Optional[ExternalEvidenceRecord]:
    """The record if the evidence policy lets it count, for or against. One too incomplete to be checked does not count."""
    try:
        rec = ExternalEvidenceRecord(**e)
    except (ValidationError, TypeError):
        return None
    return rec if not rec.superseded_by_record_id and effective_stance(rec, event_window=window, policy_version=policy_version)[0] in {"supports", "refutes"} else None


def _area(x: object) -> Optional[str]:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x <= 0:
        return None
    return f"{x:.0f}" if x >= 100 else f"{x:.1f}"


def burned_area_statements(evidence: Iterable[dict], window: Window = None) -> list[str]:
    """Hectares only from a record the evidence policy accepts, always with the source. A number from an unverified document
    would be remembered whatever the caveat says, so it is not printed. `window` = first and last detection of the event:
    without it the dates of a document can only be checked against its own."""
    out = []
    for e in evidence:
        rec = _effective(e, window=window)
        if rec is None or rec.stance != "supports":
            continue
        # Sentinel-2 records without observation_status predate v1.3.1 (wrong radiometry): the policy rejects them.
        if rec.s2_scar_observed and (ha := _area(e.get("s2_burned_area_ha"))):
            out.append(
                f"{ha} ha con cicatriz en Sentinel-2, medidas solo dentro de la zona con calor detectado. "
                "Suele quedar por debajo del total: en 14 casos comparados dio, en general, entre el 17 % y el 99 % de la superficie mapeada."
            )
        if rec.evidence_domain == "documentary" and (ha := _area(e.get("reported_burned_ha"))):
            what = (" como quema controlada o agrícola" if rec.phenomenon_label == BURN
                    else ", que atribuye el calor a otro origen" if rec.hypothesis == "non_wildfire_origin" else "")
            out.append(f"{ha} ha informadas por {rec.source_agency}{what}")
    return out


def _label(tier: str, external_status: Optional[str], evidence: Iterable[dict]) -> str:
    label = say("evidence tier", LABELS_ES, tier)
    if external_status == "conflicting":
        return STATUS_LABELS_ES["conflicting"]
    origins = {r.phenomenon_label for e in evidence if (r := _effective(e, policy_version="v1.3.1")) and r.evidence_domain == "documentary"}
    documented = tier == "externally_confirmed_wildfire"
    if origins == {BURN} and (documented or tier == "other_thermal_anomaly"):
        return CONTROLLED_BURN_ES
    if documented and BURN in origins:
        return FIRE_OR_BURN_ES
    if documented and origins & {"volcanic", "landfill_urban", "false_positive"}:
        return INCONSISTENT_DOCUMENT_ES
    return label if documented else STATUS_LABELS_ES.get(external_status, label)


def _lifecycle(status: str, last_seen_utc: Optional[datetime]) -> str:
    text = say("lifecycle", LIFECYCLE_ES, status)
    return f"{text} Último foco de calor: {last_seen_utc:%d/%m/%Y %H:%M} UTC." if last_seen_utc else text


def describe_event(
    evidence_tier: str,
    uncertainty_flags: Iterable[str],
    evidence: Iterable[dict] = (),
    site_history: Optional[dict] = None,
    *,
    external_status: Optional[str] = None,
    lifecycle_status: Optional[str] = None,
    last_seen_utc: Optional[datetime] = None,
    first_seen_utc: Optional[datetime] = None,
) -> dict:
    warnings, evidence = [], list(evidence)
    window = (first_seen_utc, last_seen_utc) if first_seen_utc and last_seen_utc else None
    flags = set(uncertainty_flags)
    unknown = flags - set(WARNINGS_ES) - set(LIMITATIONS_ES)
    if unknown:
        raise UnknownCode("uncertainty flag", sorted(unknown))
    for code, text in WARNINGS_ES.items():
        if code not in flags:
            continue
        if code == "recurrent_heat_site_requires_verification" and site_history:
            text = text.replace("en varios meses anteriores", f"en {site_history['distinct_months']} meses distintos de los {site_history.get('window_months', 36)} previos")
        warnings.append(text)
    limitations = [text for code, text in LIMITATIONS_ES.items() if code in flags]
    if site_history and site_history.get("status") == "insufficient_history":
        limitations.append("El archivo de focos de calor es corto: no alcanza para saber si en este lugar hay calor seguido.")
    out = {
        "label": _label(evidence_tier, external_status, evidence),
        "burned_area": burned_area_statements(evidence, window) or [NO_AREA_ES],
        "warnings": warnings,
        "limitations": limitations,
        "coverage": COVERAGE_NOTE_ES,
    }
    if lifecycle_status:
        out["lifecycle"] = _lifecycle(lifecycle_status, last_seen_utc)
    return out
