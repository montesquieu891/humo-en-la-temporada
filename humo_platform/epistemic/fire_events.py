"""Turns one stored event into five draft assertions (EPISTEMIC_CORE_SPEC section 8). In memory only: no command runs it.

Tested on synthetic events. It has not been run on any published export: those hold the reserved audit events.
"""
from __future__ import annotations

import json
from typing import Any, Mapping, Sequence

from humo_platform.epistemic.identity import detection_set_sha256
from humo_platform.epistemic.registry import METHOD_OF, PREDICATES
from humo_platform.epistemic.types import Coverage, Estimate, Inference, InputRef, NotQuantified, Resolution, Subject

ADAPTER_VERSION = 1

FLAG_TO_LIMITATIONS = {
    "no_external_wildfire_confirmation": {"thermal_event_class": "no_external_confirmation"},
    "no_burned_area_sentinel2_validation": {},               # no Sentinel-2 record: says nothing about the thermal result
    "no_meteorological_smoke_dispersion_data": {},           # concerns none of these predicates
    "single_satellite_only": {"*": "single_satellite"},
    "single_overpass_only": {"event_grouping": "single_overpass", "thermal_event_class": "single_overpass"},
    "contains_nrt_without_static_source_type": {"thermal_event_class": "nrt_without_source_type"},
    "contains_type3_water_edge_detections": {"thermal_event_class": "water_edge_detections"},
    "high_share_low_confidence_detections": {"event_grouping": "low_confidence_share",
                                             "thermal_event_class": "low_confidence_share"},
    "mixed_volcanic_and_vegetation_thermal_signal": {"thermal_event_class": "mixed_volcanic_signal"},
    "proximity_to_cataloged_volcano_requires_verification": {"thermal_event_class": "near_cataloged_volcano"},
    "multi_day_observation_gap_possible_cloud_occlusion": {"event_grouping": "observation_gap_over_48h"},
    "high_off_nadir_scan_angle_pixel_growth": {"thermal_envelope_area": "off_nadir_pixel_growth",
                                               "fire_radiative_power": "off_nadir_pixel_growth"},
    # ESP-04, PROPOSED: flags added in 1.3.1 and 1.3.2. All of them qualify how the event is read, none changes its
    # grouping, area or power, so they only limit the thermal class. "No scar" is worded so it cannot read as "no fire".
    "unverified_external_references_not_counted": {"thermal_event_class": "external_references_not_counted"},
    "sentinel2_scar_signal_not_attributable": {"thermal_event_class": "scar_signal_not_attributable"},
    "sentinel2_observed_no_scar_above_threshold": {"thermal_event_class": "no_scar_above_threshold_is_not_absence"},
    "conflicting_external_evidence": {"thermal_event_class": "conflicting_external_evidence"},
    "proximity_to_known_emission_point_requires_verification": {"thermal_event_class": "near_known_emission_point"},
    "source_label_by_proximity_only": {"thermal_event_class": "source_label_by_proximity_only"},
    "recurrent_heat_site_requires_verification": {"thermal_event_class": "recurrent_heat_site"},
    "external_evidence_inherited_from_merged_event": {"thermal_event_class": "external_evidence_covers_part_of_event"},
    "event_split_after_data_change": {"event_grouping": "split_after_data_change", "thermal_event_class": "split_after_data_change"},
    "unknown_detection_confidence": {"thermal_event_class": "unknown_detection_confidence"},
    "fire_power_not_reported": {"fire_radiative_power": "power_missing_in_some_detections", "thermal_event_class": "power_missing_in_some_detections"},
}
FIXED_LIMITATIONS = {
    "event_grouping": ("not_agency_incident", "cloud_gaps_not_observed"),
    "thermal_event_class": ("no_validated_error_rate",),
    "thermal_envelope_area": ("not_burned_area", "cloud_gaps_not_observed"),
    "fire_radiative_power": ("overpass_sampling_only",),
    "nearest_reference_locality": ("distance_from_centroid", "reference_localities_incomplete"),
}
UNCERTAINTY_REASON = {
    "event_grouping": "association_sensitivity_not_measured",
    "thermal_event_class": "no_validated_error_rate",
    "thermal_envelope_area": "no_clear_sky_opportunity_count",
    "fire_radiative_power": "provider_uncertainty_not_ingested",
    "nearest_reference_locality": "centroid_uncertainty_not_measured",
}
NOT_PUBLISHABLE_UNTIL_IE2 = {"externally_confirmed", "externally_refuted"}


class UnsupportedEvent(ValueError):
    pass


def _limitations(predicate: str, flags: Sequence[str]) -> tuple[str, ...]:
    out = {"irregular_revisit", *FIXED_LIMITATIONS[predicate]}      # hence temporal_s stays None
    for f in flags:
        if f not in FLAG_TO_LIMITATIONS:
            raise UnsupportedEvent(f"flag without a mapping: {f}")
        t = FLAG_TO_LIMITATIONS[f]
        out.update(v for k, v in t.items() if k in (predicate, "*"))
    return tuple(sorted(out))


def adapt_event(ev: Mapping[str, Any], detections: Sequence[Mapping[str, Any]], *, config_hash: str,
                processed_at, localities_version: str, localities_sha256: str) -> list:
    if ev["lifecycle_status"] == "merged":
        return []
    if ev["external_confirmation_status"] in NOT_PUBLISHABLE_UNTIL_IE2:
        raise UnsupportedEvent(f"{ev['event_id']}: external evidence cannot be published before IE-2")
    if len(detections) != ev["active_detection_count"]:
        raise UnsupportedEvent(f"{ev['event_id']}: {len(detections)} detections, expected "
                               f"{ev['active_detection_count']}")

    dset = InputRef(kind="detection_set", ref=ev["event_id"], epistemic_level="detection",
                    content_sha256=detection_set_sha256(detections))
    layer = InputRef(kind="layer_version", ref=localities_version, epistemic_level="estimate",
                     content_sha256=localities_sha256)
    sources = tuple(sorted({f"firms:{d['source_product']}" for d in detections}))
    flags = json.loads(ev["uncertainty_flags_json"])
    rule = json.loads(ev["classification_rationale_json"])["rule_id"]
    values = {
        "event_grouping": {"detection_count": int(ev["active_detection_count"]),
                           "overpass_count": int(ev["overpass_count"]), "sensor_count": int(ev["sensor_count"]),
                           "first_seen_utc": ev["first_seen_utc"].isoformat(),
                           "last_seen_utc": ev["last_seen_utc"].isoformat(),
                           "duration_hours": float(ev["duration_hours"])},
        "thermal_event_class": {"evidence_tier": ev["evidence_tier"],
                                "thermal_persistence_tier": ev["thermal_persistence_tier"], "rule_id": rule},
        "thermal_envelope_area": float(ev["thermal_envelope_km2"]),
        "fire_radiative_power": {k: float(ev[k]) for k in ("frp_max_mw", "frp_mean_mw", "frp_max_overpass_sum_mw")},
        "nearest_reference_locality": {"name": ev["nearest_locality_name"],
                                       "distance_km": float(ev["nearest_locality_km"])},
    }
    out = []
    if "fire_power_not_reported" in flags and not values["fire_radiative_power"]["frp_max_mw"]:
        del values["fire_radiative_power"]  # nothing was reported: 0 MW would be read as a measurement
    for pred, value in values.items():
        spec = PREDICATES[pred]
        near = pred == "nearest_reference_locality"
        cls = {"inference": Inference, "estimate": Estimate}[spec.level]
        out.append(cls(
            subject=Subject(type="event", id=ev["event_id"]), predicate=pred, result_status="value", value=value,
            unit=spec.unit, phenomenon_start=ev["first_seen_utc"], phenomenon_end=ev["last_seen_utc"],
            processed_at=processed_at, source_ids=sources + (("humo:reference_localities",) if near else ()),
            method_id=METHOD_OF[pred], method_version=f"{ev['engine_version']}+ec{ADAPTER_VERSION}",
            config_hash=config_hash, coverage=Coverage(footprint_ref=f"fire_events/{ev['event_id']}"),
            resolution=Resolution(spatial_m=375 if all(d["sensor_family"] == "VIIRS" for d in detections) else 1000),
            uncertainty=NotQuantified(reason=UNCERTAINTY_REASON[pred]),
            limitations=_limitations(pred, flags), inputs=(dset, layer) if near else (dset,)))
    return out
