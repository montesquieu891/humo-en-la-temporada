"""Registered methods, predicates and the class of every stored field (EPISTEMIC_CORE_SPEC sections 3 and 4.2).

Every method is born `pending`: no Scientific Gate has been approved, so nothing here can be published (E-08).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Optional

GateStatus = Literal["pending", "approved", "approved_with_scope", "rejected", "retired"]


@dataclass(frozen=True)
class PredicateSpec:
    predicate: str
    level: str                          # only class allowed
    keys: tuple[str, ...]               # () when the value is a scalar
    unit: Optional[str]
    label_es: str                       # becomes display_label (user-facing, Spanish)


@dataclass(frozen=True)
class MethodSpec:
    method_id: str
    method_version: str
    module: str
    output_level: str                   # class the method produces
    code_ref: str
    gate_status: GateStatus = "pending"
    gate_scope: Optional[str] = None
    min_coverage: Optional[float] = None
    valid_range: dict[str, tuple[Optional[float], Optional[float]]] = field(default_factory=dict)


PREDICATES = {p.predicate: p for p in (
    PredicateSpec("event_grouping", "inference",
                  ("detection_count", "overpass_count", "sensor_count", "first_seen_utc", "last_seen_utc",
                   "duration_hours"), None,
                  "Agrupación de detecciones hecha por HUMO"),
    PredicateSpec("thermal_event_class", "inference",
                  ("evidence_tier", "thermal_persistence_tier", "rule_id"), None,
                  "Clasificación térmica de HUMO (no es una confirmación)"),
    PredicateSpec("thermal_envelope_area", "estimate", (), "km2",
                  "Envolvente de detecciones térmicas (no es superficie quemada)"),
    PredicateSpec("fire_radiative_power", "estimate",
                  ("frp_max_mw", "frp_mean_mw", "frp_max_overpass_sum_mw"), "MW",
                  "Potencia radiativa estimada por el proveedor"),
    PredicateSpec("nearest_reference_locality", "estimate",
                  ("name", "distance_km"), "km",
                  "Distancia del centro del evento a la localidad de referencia más cercana"),
)}

METHOD_OF = {
    "event_grouping": "spatiotemporal_association",
    "thermal_event_class": "evidence_rules",
    "thermal_envelope_area": "thermal_envelope_union",
    "fire_radiative_power": "frp_aggregation",
    "nearest_reference_locality": "nearest_locality_haversine",
}

VALID_RANGE = {
    "event_grouping": {"detection_count": (1, None), "overpass_count": (1, None), "duration_hours": (0, None)},
    "thermal_event_class": {},
    "thermal_envelope_area": {"value": (0, 1_000_000)},
    "fire_radiative_power": {"frp_max_mw": (0, None), "frp_mean_mw": (0, None), "frp_max_overpass_sum_mw": (0, None)},
    "nearest_reference_locality": {"distance_km": (0, 20_015.1)},      # half the circumference, radius 6371 km
}


def core_methods(method_version: str, code_ref: str) -> dict[tuple[str, str], MethodSpec]:
    out = {}
    for pred, mid in METHOD_OF.items():
        out[(mid, method_version)] = MethodSpec(
            mid, method_version, "event", PREDICATES[pred].level, code_ref, valid_range=VALID_RANGE[pred])
    return out


# Class of each stored field. "administrative" states nothing about the phenomenon. A new field without a class breaks
# tests/test_epistemic_registry.py on purpose: somebody has to decide what it claims.
DETECTION_FIELD_CLASS: dict[str, frozenset[str]] = {
    "observation": frozenset(("acq_datetime_utc brightness_primary_k brightness_secondary_k").split()),
    "detection": frozenset(("latitude longitude confidence_raw firms_type").split()),
    "inference": frozenset(("confidence_tier source_class").split()),
    "estimate": frozenset(("frp_mw scan_km track_km footprint_radius_km").split()),
    "administrative": frozenset(("detection_uid run_id source_product sensor_family satellite instrument processing_tier version "
        "acq_date acq_time_hhmm acq_datetime_local daynight superseded_by raw_file_or_url raw_metadata_json "
        "ingested_at_utc").split()),
}
EVENT_FIELD_CLASS: dict[str, frozenset[str]] = {
    "inference": frozenset(("lifecycle_status evidence_tier thermal_persistence_tier canonical_event_id first_seen_utc "
        "last_seen_utc duration_hours detection_count active_detection_count pre_merge_detection_count "
        "overpass_count sensor_count sensors_json nominal_high_count low_conf_count nearest_locality_name "
        "corroboration_flags_json").split()),
    "estimate": frozenset(("pre_merge_frp_total_mw frp_total_mw frp_max_mw frp_mean_mw frp_max_overpass_sum_mw centroid_lat "
        "centroid_lon thermal_envelope_wkt thermal_envelope_km2 nearest_locality_km").split()),
    "blocked_until_ie2": frozenset(("external_confirmation_status external_evidence_json").split()),
    "administrative": frozenset(("event_id event_uuid area_projection_epsg geometry_semantics geometry_representation "
        "uncertainty_flags_json classification_rationale_json engine_version updated_at_utc").split()),
}
