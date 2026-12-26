"""Evidence-based thermal anomaly & wildfire classification with external confirmation gate."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

import numpy as np

from humo_platform.engine.evidence_policy import EvidenceAssessment, assess_external_evidence
from humo_platform.engine.geo import circular_mean_lon, haversine_km
from humo_platform.engine.reference_sources import match_emission_point, match_reference_volcano
from humo_platform.models.domain import (
    EvidenceTier,
    ExternalConfirmationStatus,
    ExternalEvidenceRecord,
    ThermalPersistenceTier,
)


# "legacy_v1_3": a catalogued volcano nearby can decide the tier (rules R3 and R3B). Default; published labels depend on it.
# "proximity_free_v1": only the FIRMS `type` of the detections or external evidence can; distance to a volcano is a flag.
# FIRMS computes `type` with its own inventories, so this policy removes HUMO's proximity rule, not the provider's.
CLASSIFICATION_POLICIES = ("legacy_v1_3", "proximity_free_v1")


@dataclass
class ClassificationResult:
    evidence_tier: EvidenceTier
    thermal_persistence_tier: ThermalPersistenceTier
    external_confirmation_status: ExternalConfirmationStatus
    overpass_count: int
    frp_max_overpass_sum_mw: float
    uncertainty_flags: list[str]
    corroboration_flags: list[str]
    classification_rationale: dict


def tier_from_assessment(a: EvidenceAssessment) -> Optional[EvidenceTier]:
    """Tier imposed by external evidence, or None when the thermal tier must stand (unverified, satellite-only, conflicting)."""
    if a.status == "externally_confirmed":
        return "externally_confirmed_wildfire"
    if a.status == "externally_refuted":
        return "volcanic_or_persistent_source" if "volcanic" in a.unfavourable_labels else "other_thermal_anomaly"
    return None


def count_independent_overpasses(
    detections: Iterable[object],
    overpass_gap_minutes: float = 30.0,
) -> tuple[int, list[dict]]:
    """
    Group detections into satellite overpasses by (satellite, instrument) and continuous
    temporal proximity (gap <= overpass_gap_minutes). Avoids artificial 10-minute
    bucket splitting across :x9/:(x+1)0 or UTC midnight boundaries.
    """
    dets = list(detections)
    if not dets:
        return 0, []

    by_sat: dict[tuple[str, str], list[object]] = {}
    for d in dets:
        key = (str(d.satellite).strip().upper(), str(d.instrument).strip().upper())
        by_sat.setdefault(key, []).append(d)

    overpasses: list[dict] = []
    gap_sec = overpass_gap_minutes * 60.0

    for (sat, instr), grp in sorted(by_sat.items()):
        grp_sorted = sorted(grp, key=lambda x: x.acq_datetime_utc)
        cur = [grp_sorted[0]]
        for d in grp_sorted[1:]:
            if (d.acq_datetime_utc - cur[-1].acq_datetime_utc).total_seconds() <= gap_sec:
                cur.append(d)
            else:
                overpasses.append({
                    "satellite": sat,
                    "instrument": instr,
                    "start_utc": cur[0].acq_datetime_utc.isoformat(),
                    "end_utc": cur[-1].acq_datetime_utc.isoformat(),
                    "detection_count": len(cur),
                    "frp_sum_mw": round(sum(float(x.frp_mw) for x in cur if x.frp_mw is not None), 3),
                })
                cur = [d]
        overpasses.append({
            "satellite": sat,
            "instrument": instr,
            "start_utc": cur[0].acq_datetime_utc.isoformat(),
            "end_utc": cur[-1].acq_datetime_utc.isoformat(),
            "detection_count": len(cur),
            "frp_sum_mw": round(sum(float(x.frp_mw) for x in cur if x.frp_mw is not None), 3),
        })

    return len(overpasses), overpasses


def classify_event_evidence(
    detections: Iterable[object],
    external_evidence: Optional[list[ExternalEvidenceRecord]] = None,
    overpass_gap_minutes: float = 30.0,
    site_history: Optional[dict] = None,
    classification_policy: str = "legacy_v1_3",
) -> ClassificationResult:
    """
    Classify an event separating:
    1) Thermal persistence tier (sensor/overpass evidence only)
    2) Semantic phenomenon tier (requires external evidence for 'externally_confirmed_wildfire')
    3) Volcanic/persistent source detection via FIRMS type OR cataloged volcano edifice match
    `site_history` and known emission points only add flags and rationale: they never change a tier.
    `classification_policy`: see CLASSIFICATION_POLICIES. The default reproduces the published labels.
    """
    if classification_policy not in CLASSIFICATION_POLICIES:
        raise ValueError(f"unknown classification_policy: {classification_policy!r}")
    proximity_decides = classification_policy == "legacy_v1_3"
    dets = [d for d in detections if getattr(d, "superseded_by", None) is None]
    if not dets:
        dets = list(detections)

    n = len(dets)
    static_count = sum(1 for d in dets if d.source_class in {"active_volcano", "other_static"})
    volcano_type_count = sum(1 for d in dets if d.source_class == "active_volcano")
    water_count = sum(1 for d in dets if d.source_class == "offshore_water")
    nrt_unknown_count = sum(1 for d in dets if d.source_class == "unknown_nrt")

    nom_high = sum(1 for d in dets if d.confidence_tier in {"nominal", "high"})
    low_only = sum(1 for d in dets if d.confidence_tier == "low")
    frp_max = max((float(d.frp_mw) for d in dets if d.frp_mw is not None), default=0.0)

    n_overpasses, overpass_summaries = count_independent_overpasses(dets, overpass_gap_minutes=overpass_gap_minutes)
    frp_max_op_sum = max((o["frp_sum_mw"] for o in overpass_summaries), default=0.0)

    sensors = {d.sensor_family for d in dets}
    satellites = {d.satellite for d in dets}

    # Spatial spread & cataloged volcano check (consistent across SP and NRT)
    c_lat = float(np.mean([float(d.latitude) for d in dets]))
    c_lon = circular_mean_lon([float(d.longitude) for d in dets])
    max_radius_from_centroid_km = max(
        haversine_km(c_lat, c_lon, float(d.latitude), float(d.longitude)) for d in dets
    )
    volcano_match = match_reference_volcano(c_lat, c_lon)
    catalog_volcano_name = volcano_match[0].name if volcano_match else None
    catalog_volcano_dist_km = volcano_match[1] if volcano_match else None
    edifice_det_share = 0.0
    outside_edifice_non_volcanic = 0
    max_dist_to_volcano = 0.0
    if volcano_match is not None:
        volc = volcano_match[0]
        dists_to_volcano = [
            haversine_km(volc.latitude, volc.longitude, float(d.latitude), float(d.longitude)) for d in dets
        ]
        edifice_det_share = sum(1 for dist in dists_to_volcano if dist <= volc.edifice_radius_km) / n
        outside_edifice_non_volcanic = sum(
            1 for d, dist in zip(dets, dists_to_volcano)
            if dist > volc.edifice_radius_km and d.source_class != "active_volcano"
        )
        max_dist_to_volcano = max(dists_to_volcano)

    within_volcano_edifice = bool(
        volcano_match is not None
        and volcano_match[1] <= volcano_match[0].edifice_radius_km
        and edifice_det_share >= 0.8
        and max_radius_from_centroid_km <= volcano_match[0].caution_radius_km
    )
    is_mixed_volcanic_ambiguous = bool(
        volcano_match is not None
        and (volcano_type_count > 0 or edifice_det_share > 0.0)
        and outside_edifice_non_volcanic >= 2
        and (max_dist_to_volcano > volcano_match[0].caution_radius_km or static_count / n <= 0.5)
    )
    if not proximity_decides:
        # Mixed means the provider typed some detections as volcanic and at least two as something else, wherever they are.
        is_mixed_volcanic_ambiguous = volcano_type_count > 0 and static_count / n <= 0.5 and n - static_count >= 2

    # 1. Thermal persistence tier (strictly observational)
    if len(sensors) > 1:
        persistence_tier: ThermalPersistenceTier = "multi_sensor_corroborated"
    elif n == 1:
        persistence_tier = "single_detection"
    elif nom_high == 0 and low_only >= 2:
        persistence_tier = "low_confidence_cluster"
    elif n_overpasses >= 2:
        persistence_tier = "multi_overpass_persistent"
    else:
        persistence_tier = "single_overpass_cluster"

    # 2. External confirmation status
    ext_records = external_evidence or []
    event_window = (min(d.acq_datetime_utc for d in dets), max(d.acq_datetime_utc for d in dets))
    assessment = assess_external_evidence(
        ext_records,
        event_window=event_window,
        event_radius_km=max_radius_from_centroid_km,
    )
    ext_status: ExternalConfirmationStatus = assessment.status
    imposed_tier = tier_from_assessment(assessment)

    # 3. Semantic EvidenceTier (no 'confirmed_wildfire' without verifiable external evidence)
    static_share = static_count / n
    if imposed_tier is not None:
        tier: EvidenceTier = imposed_tier
        rule_id = {
            "externally_confirmed_wildfire": "R1_EXTERNAL_CONFIRMATION",
            "volcanic_or_persistent_source": "R2B_EXTERNALLY_CONFIRMED_VOLCANIC_SOURCE",
        }.get(tier, "R2_EXTERNALLY_REFUTED")
    elif is_mixed_volcanic_ambiguous:
        tier = "unclassified"
        rule_id = "R3B_MIXED_VOLCANIC_AND_NON_VOLCANIC_AMBIGUOUS"
    elif static_share > 0.5 or (proximity_decides and within_volcano_edifice):
        tier = "volcanic_or_persistent_source"
        rule_id = "R3_VOLCANIC_OR_STATIC_SOURCE"
    elif water_count > n / 2.0 or (nom_high == 0 and low_only >= 2):
        tier = "other_thermal_anomaly"
        rule_id = "R4_WATER_OR_LOW_CONF_ANOMALY"
    elif n == 1:
        tier = "thermal_detection"
        rule_id = "R5_SINGLE_THERMAL_DETECTION"
    elif (n_overpasses >= 2 and nom_high >= 2) or (nom_high >= 5 and frp_max >= 25.0):
        tier = "probable_wildfire"
        rule_id = "R6_PROBABLE_WILDFIRE_MULTI_OVERPASS_OR_HIGH_FRP"
    elif nom_high >= 2 or (n >= 3 and n_overpasses >= 2):
        tier = "suspected_wildfire"
        rule_id = "R7_SUSPECTED_WILDFIRE"
    else:
        tier = "unclassified"
        rule_id = "R8_UNCLASSIFIED_ANOMALY"

    # 4. Separate uncertainty flags from positive corroboration flags
    uncertainty_flags: list[str] = []
    if ext_status != "externally_confirmed":
        uncertainty_flags.append("no_external_wildfire_confirmation")
    # Sentinel-2: the "no validation" flag is only true when there is no usable observation.
    # Records without observation_status predate v1.3.1 (wrong radiometry) and cannot set any Sentinel-2 flag.
    s2_records = [e for e in ext_records if e.evidence_type == "sentinel2_dnbr" and e.observation_status and not e.superseded_by_record_id]
    counted = set(assessment.favourable)  # a record the policy rejects corroborates nothing
    s2_scar = any(e.record_id in counted and e.s2_scar_observed for e in s2_records)
    s2_no_scar = any(e.s2_scar_observed is False for e in s2_records)
    s2_unattributed = any(e.observation_status in {"burn_scar_ambiguous_attribution", "scar_signal_not_robust"} for e in s2_records)
    if not (s2_scar or s2_no_scar or s2_unattributed):
        uncertainty_flags.append("no_burned_area_sentinel2_validation")
    if s2_no_scar and not s2_scar:
        uncertainty_flags.append("sentinel2_observed_no_scar_above_threshold")
    if s2_unattributed and not s2_scar:
        uncertainty_flags.append("sentinel2_scar_signal_not_attributable")
    uncertainty_flags.append("no_meteorological_smoke_dispersion_data")
    if ext_status == "conflicting":
        uncertainty_flags.append("conflicting_external_evidence")
    if any(x["effective_stance"] == "unverified" for x in assessment.not_counted):
        uncertainty_flags.append("unverified_external_references_not_counted")
    if len(satellites) == 1:
        uncertainty_flags.append("single_satellite_only")
    if n_overpasses == 1:
        uncertainty_flags.append("single_overpass_only")
    if nrt_unknown_count > 0:
        uncertainty_flags.append("contains_nrt_without_static_source_type")
    if water_count > 0:
        uncertainty_flags.append("contains_type3_water_edge_detections")
    if low_only > 0 and low_only / n >= 0.3:
        uncertainty_flags.append("high_share_low_confidence_detections")
    if any(d.frp_mw is None for d in dets):
        uncertainty_flags.append("fire_power_not_reported")
    if any(d.confidence_tier == "unknown" for d in dets):
        uncertainty_flags.append("unknown_detection_confidence")
    if is_mixed_volcanic_ambiguous:
        uncertainty_flags.append("mixed_volcanic_and_vegetation_thermal_signal")
    any_det_near_volcano = volcano_match is not None or any(
        match_reference_volcano(float(d.latitude), float(d.longitude)) is not None for d in dets
    )
    if any_det_near_volcano and tier != "volcanic_or_persistent_source":
        uncertainty_flags.append("proximity_to_cataloged_volcano_requires_verification")
    if rule_id == "R3_VOLCANIC_OR_STATIC_SOURCE" and static_share <= 0.5:
        uncertainty_flags.append("source_label_by_proximity_only")
    emission_hits = [h for h in (match_emission_point(float(d.latitude), float(d.longitude)) for d in dets) if h]
    emission_point = min(emission_hits, key=lambda h: h[1]) if emission_hits else None
    if emission_point and tier != "volcanic_or_persistent_source":
        uncertainty_flags.append("proximity_to_known_emission_point_requires_verification")
    if site_history and site_history["status"] == "recurrent":
        uncertainty_flags.append("recurrent_heat_site_requires_verification")

    times = sorted(d.acq_datetime_utc for d in dets)
    if len(times) >= 2:
        max_gap_h = max((b - a).total_seconds() / 3600.0 for a, b in zip(times, times[1:]))
        if max_gap_h >= 48.0:
            uncertainty_flags.append("multi_day_observation_gap_possible_cloud_occlusion")

    # Sensor-specific off-nadir threshold (VIIRS >= 0.65 km, MODIS >= 1.75 km)
    off_nadir = any(
        d.scan_km is not None
        and (float(d.scan_km) >= (1.75 if d.sensor_family == "MODIS" else 0.65))
        for d in dets
    )
    if off_nadir:
        uncertainty_flags.append("high_off_nadir_scan_angle_pixel_growth")

    corroboration_flags: list[str] = []
    if len(satellites) > 1:
        corroboration_flags.append("multi_satellite_corroborated")
    if len(sensors) > 1:
        corroboration_flags.append("multi_sensor_corroborated")
    if n_overpasses >= 2:
        corroboration_flags.append("multi_overpass_corroborated")
    if catalog_volcano_name is not None:
        corroboration_flags.append("cataloged_volcano_proximity")
    if s2_scar:
        corroboration_flags.append("sentinel2_burned_surface_detected")
    if any(e.evidence_type == "modis_mcd64a1" and e.record_id in counted for e in ext_records):
        corroboration_flags.append("mcd64a1_burned_surface_detected")

    rationale = {
        "rule_id": rule_id,
        "detection_count_active": n,
        "overpass_count": n_overpasses,
        "nominal_high_count": nom_high,
        "low_conf_count": low_only,
        "static_share": round(static_share, 4),
        "volcano_type_count": volcano_type_count,
        "catalog_volcano_match": catalog_volcano_name,
        "catalog_volcano_dist_km": catalog_volcano_dist_km,
        "within_volcano_edifice": within_volcano_edifice,
        "edifice_det_share": round(edifice_det_share, 4),
        "outside_edifice_non_volcanic_count": outside_edifice_non_volcanic,
        "spatial_spread_radius_km": round(max_radius_from_centroid_km, 3),
        "frp_max_mw": round(frp_max, 3),
        "frp_max_overpass_sum_mw": round(frp_max_op_sum, 3),
        "external_confirmation_status": ext_status,
        "external_evidence_count": len(ext_records),
        "external_evidence_assessment": assessment.as_dict(),
    }
    if not proximity_decides:
        rationale["classification_policy"] = classification_policy
    if emission_point:
        rationale["known_emission_point"] = {"source_id": emission_point[0].source_id, "name": emission_point[0].name, "distance_km": emission_point[1], "effect": "annotation_only"}
    if site_history:
        rationale["site_history"] = site_history

    return ClassificationResult(
        evidence_tier=tier,
        thermal_persistence_tier=persistence_tier,
        external_confirmation_status=ext_status,
        overpass_count=n_overpasses,
        frp_max_overpass_sum_mw=round(frp_max_op_sum, 3),
        uncertainty_flags=uncertainty_flags,
        corroboration_flags=corroboration_flags,
        classification_rationale=rationale,
    )
