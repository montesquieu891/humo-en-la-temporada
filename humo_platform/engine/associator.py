"""Deterministic spatiotemporal detection-to-event associator with persistent IDs, per-detection gating, and transitive merge lineage."""
from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable, Optional

import numpy as np

from humo_platform.engine.classifier import classify_event_evidence
from humo_platform.engine.geo import (
    circular_mean_lon,
    compute_thermal_envelope,
    haversine_km,
    nearest_reference_locality,
)
from humo_platform.models.domain import (
    GEOMETRY_REPRESENTATION_UNION,
    GEOMETRY_SEMANTICS_ENVELOPE,
    EventDetectionLinkRecord,
    EventMergeRecord,
    ExternalEvidenceRecord,
    FireEventRecord,
    LifecycleStatus,
)


@dataclass
class _MutableEvent:
    event_id: str
    event_uuid: str
    first_seen_utc: datetime
    last_seen_utc: datetime
    canonical_event_id: Optional[str] = None
    detections: list[object] = field(default_factory=list)
    lats: list[float] = field(default_factory=list)
    lons: list[float] = field(default_factory=list)
    det_times: list[datetime] = field(default_factory=list)
    pre_merge_detection_count: Optional[int] = None
    pre_merge_frp_total_mw: Optional[float] = None
    merged_into_later_reconcil: bool = False
    fallback_centroid_lat: Optional[float] = None
    fallback_centroid_lon: Optional[float] = None

    def add(self, det: object) -> None:
        self.detections.append(det)
        self.lats.append(float(det.latitude))
        self.lons.append(float(det.longitude))
        self.det_times.append(det.acq_datetime_utc)
        if det.acq_datetime_utc < self.first_seen_utc:
            self.first_seen_utc = det.acq_datetime_utc
        if det.acq_datetime_utc > self.last_seen_utc:
            self.last_seen_utc = det.acq_datetime_utc


@dataclass
class AssociationOutput:
    events: list[FireEventRecord]
    links: list[EventDetectionLinkRecord]
    merges: list[EventMergeRecord]


def make_stable_event_id(first_seen_utc: datetime, lat: float, lon: float, seed_uid: str) -> str:
    date_part = first_seen_utc.strftime("%Y%m%d")
    ns = "S" if lat < 0 else "N"
    ew = "W" if lon < 0 else "E"
    lat_s = f"{abs(lat):.2f}".replace(".", "")
    lon_s = f"{abs(lon):.2f}".replace(".", "")
    short_hash = hashlib.sha256(seed_uid.encode("utf-8")).hexdigest()[:8]
    return f"EVT-{date_part}-{lat_s}{ns}-{lon_s}{ew}-{short_hash}"


def make_event_uuid(event_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"humo.wildfire.{event_id}"))


def _lifecycle_status(
    event: _MutableEvent,
    reference_now_utc: datetime,
    cooling_hours: float,
    close_hours: float,
) -> LifecycleStatus:
    if event.canonical_event_id is not None:
        return "merged"
    active_dets = [d for d in event.detections if getattr(d, "superseded_by", None) is None]
    if len(active_dets) <= 1:
        age_h = (reference_now_utc - event.last_seen_utc).total_seconds() / 3600.0
        if age_h > close_hours:
            return "closed"
        return "candidate"
    age_h = (reference_now_utc - event.last_seen_utc).total_seconds() / 3600.0
    if age_h <= cooling_hours:
        return "active"
    if age_h <= close_hours:
        return "cooling"
    return "closed"


def associate_detections(
    all_detections_ordered: Iterable[object],
    existing_links: Optional[dict[str, object]] = None,
    existing_events_meta: Optional[dict[str, dict | tuple]] = None,
    external_evidence_by_event: Optional[dict[str, list[ExternalEvidenceRecord]]] = None,
    base_assoc_km: float = 3.5,
    max_gap_hours: float = 120.0,
    overpass_gap_minutes: float = 30.0,
    cooling_hours: float = 24.0,
    close_hours: float = 168.0,
    engine_version: str = "1.1.0",
    reference_now_utc: Optional[datetime] = None,
) -> AssociationOutput:
    """
    Chronologically associate detections into persistent fire events:
    - Per-detection temporal gating: only compares against detections within max_gap_hours
      so new ignitions near burned-out pixels (>max_gap_hours old) are NOT absorbed.
    - Caps off-nadir footprint contribution in association radius to avoid cross-fire merging.
    - Enforces transitive closure on canonical_event_id when C->B then B->A merges occur.
    - Reconciles late-arriving detections by converting superseded earlier events into
      explicit 'merged' lineage records (zero zombie canonical rows, zero dangling FKs).
    - Materializes 'merged' rows with 0 active/total counts and MULTIPOLYGON EMPTY
      while preserving pre_merge_detection_count and pre_merge_frp_total_mw.
    """
    dets = sorted(
        list(all_detections_ordered),
        key=lambda d: (
            d.acq_datetime_utc,
            0 if d.processing_tier == "SP" else 1,
            d.detection_uid,
        ),
    )
    if not dets:
        return AssociationOutput(events=[], links=[], merges=[])

    ref_now = reference_now_utc or max(d.acq_datetime_utc for d in dets)
    existing_links = existing_links or {}
    existing_events_meta = existing_events_meta or {}
    external_evidence_by_event = external_evidence_by_event or {}

    events_by_id: dict[str, _MutableEvent] = {}
    links_by_uid: dict[str, EventDetectionLinkRecord] = {}
    merges: list[EventMergeRecord] = []
    seen_merges: set[tuple[str, str]] = set()
    active_ids: list[str] = []

    def _meta_uuid(eid: str) -> str:
        m = existing_events_meta.get(eid)
        if isinstance(m, dict):
            return str(m.get("event_uuid") or make_event_uuid(eid))
        if isinstance(m, tuple) and m:
            return str(m[0])
        return make_event_uuid(eid)

    for det in dets:
        dt_utc = det.acq_datetime_utc
        # Cap footprint radius contribution to 0.35 km so extreme off-nadir MODIS scans do not bridge distinct fires
        rad_km = base_assoc_km + min(float(det.footprint_radius_km), 0.35)

        candidates: list[tuple[str, float, float]] = []
        still_active: list[str] = []
        for eid in active_ids:
            ev = events_by_id[eid]
            if ev.canonical_event_id is not None:
                continue
            ev_gap_h = (dt_utc - ev.last_seen_utc).total_seconds() / 3600.0
            if ev_gap_h > max_gap_hours:
                continue
            still_active.append(eid)
            if ev_gap_h < 0:
                continue

            # Per-detection temporal gating: only match against detections still within max_gap_hours
            best_d = float("inf")
            best_pt_gap = float("inf")
            lat_in = float(det.latitude)
            lon_in = float(det.longitude)
            for la, lo, t_prev in zip(ev.lats, ev.lons, ev.det_times):
                pt_gap_h = (dt_utc - t_prev).total_seconds() / 3600.0
                if 0.0 <= pt_gap_h <= max_gap_hours:
                    d_km = haversine_km(lat_in, lon_in, la, lo)
                    if d_km < best_d:
                        best_d = d_km
                        best_pt_gap = pt_gap_h

            if best_d <= rad_km:
                candidates.append((eid, best_d, best_pt_gap))

        active_ids = still_active

        if not candidates:
            prev_link = existing_links.get(det.detection_uid)
            if prev_link is not None:
                eid = prev_link.initial_event_id
                euuid = _meta_uuid(eid)
            else:
                eid = make_stable_event_id(dt_utc, float(det.latitude), float(det.longitude), det.detection_uid)
                euuid = make_event_uuid(eid)

            ev = _MutableEvent(
                event_id=eid,
                event_uuid=euuid,
                first_seen_utc=dt_utc,
                last_seen_utc=dt_utc,
            )
            ev.add(det)
            events_by_id[eid] = ev
            active_ids.append(eid)

            links_by_uid[det.detection_uid] = EventDetectionLinkRecord(
                detection_uid=det.detection_uid,
                initial_event_id=prev_link.initial_event_id if prev_link else eid,
                current_event_id=eid,
                associated_at_utc=dt_utc,
                association_distance_km=0.0,
                time_since_prev_hours=0.0,
                association_reason="founding_detection",
            )
        else:
            candidates.sort(key=lambda c: (events_by_id[c[0]].first_seen_utc, c[1], c[0]))
            canon_id, best_dist, best_gap = candidates[0]
            canon_ev = events_by_id[canon_id]
            canon_ev.add(det)

            prev_link = existing_links.get(det.detection_uid)
            reason = "nrt_sp_reconciliation" if det.superseded_by else "spatiotemporal_front_match"
            links_by_uid[det.detection_uid] = EventDetectionLinkRecord(
                detection_uid=det.detection_uid,
                initial_event_id=prev_link.initial_event_id if prev_link else canon_id,
                current_event_id=canon_id,
                associated_at_utc=dt_utc,
                association_distance_km=round(best_dist, 4),
                time_since_prev_hours=round(best_gap, 3),
                association_reason=reason,
            )

            # Merge secondary converging fronts into canonical event (with transitive closure)
            for sec_id, sec_dist, _ in candidates[1:]:
                sec_ev = events_by_id[sec_id]
                if sec_ev.canonical_event_id is not None or sec_id == canon_id:
                    continue
                sec_active = [d for d in sec_ev.detections if getattr(d, "superseded_by", None) is None]
                sec_eval = sec_active if sec_active else sec_ev.detections
                sec_ev.pre_merge_detection_count = len(sec_ev.detections)
                sec_ev.pre_merge_frp_total_mw = round(sum(float(d.frp_mw) for d in sec_eval), 3)
                sec_ev.canonical_event_id = canon_id

                # Transitive closure: any event previously merged into sec_id now points to canon_id
                for other_ev in events_by_id.values():
                    if other_ev.canonical_event_id == sec_id:
                        other_ev.canonical_event_id = canon_id

                for child_det in sec_ev.detections:
                    canon_ev.add(child_det)
                    old_link = links_by_uid[child_det.detection_uid]
                    links_by_uid[child_det.detection_uid] = EventDetectionLinkRecord(
                        detection_uid=old_link.detection_uid,
                        initial_event_id=old_link.initial_event_id,
                        current_event_id=canon_id,
                        associated_at_utc=old_link.associated_at_utc,
                        association_distance_km=old_link.association_distance_km,
                        time_since_prev_hours=old_link.time_since_prev_hours,
                        association_reason="merged_into_canonical",
                    )
                if (sec_id, canon_id) not in seen_merges:
                    seen_merges.add((sec_id, canon_id))
                    merge_id = hashlib.sha256(f"{sec_id}->{canon_id}".encode("utf-8")).hexdigest()[:20]
                    merges.append(
                        EventMergeRecord(
                            merge_id=merge_id,
                            merged_event_id=sec_id,
                            canonical_event_id=canon_id,
                            merged_at_utc=dt_utc,
                            trigger_detection_uid=det.detection_uid,
                            merge_distance_km=round(sec_dist, 4),
                            reason="converging_fire_fronts_within_spatiotemporal_radius",
                        )
                    )

    # Late-arrival reconciliation: ensure any previously persisted event_id superseded by an earlier detection
    # is explicitly materialized as 'merged' into its current canonical root (zero zombie rows / dangling FKs).
    for old_eid, meta in existing_events_meta.items():
        if old_eid in events_by_id:
            continue
        linked_now = [l for l in links_by_uid.values() if l.initial_event_id == old_eid]
        if not linked_now:
            continue
        target_id = linked_now[0].current_event_id
        # Follow canonical chain if target_id itself merged
        while target_id in events_by_id and events_by_id[target_id].canonical_event_id is not None:
            target_id = events_by_id[target_id].canonical_event_id  # type: ignore[assignment]

        meta_dict = meta if isinstance(meta, dict) else {}
        first_dt = meta_dict.get("first_seen_utc") or min(l.associated_at_utc for l in linked_now)
        last_dt = meta_dict.get("last_seen_utc") or max(l.associated_at_utc for l in linked_now)
        c_lat = float(meta_dict.get("centroid_lat") or 0.0)
        c_lon = float(meta_dict.get("centroid_lon") or 0.0)
        pre_cnt = meta_dict.get("pre_merge_detection_count") or len(linked_now)
        pre_frp = meta_dict.get("pre_merge_frp_total_mw") or 0.0

        ev_reconciled = _MutableEvent(
            event_id=old_eid,
            event_uuid=_meta_uuid(old_eid),
            first_seen_utc=first_dt,
            last_seen_utc=last_dt,
            canonical_event_id=target_id,
            pre_merge_detection_count=int(pre_cnt),
            pre_merge_frp_total_mw=float(pre_frp),
            merged_into_later_reconcil=True,
            fallback_centroid_lat=c_lat,
            fallback_centroid_lon=c_lon,
        )
        events_by_id[old_eid] = ev_reconciled

        if (old_eid, target_id) not in seen_merges:
            seen_merges.add((old_eid, target_id))
            merge_id = hashlib.sha256(f"{old_eid}->{target_id}".encode("utf-8")).hexdigest()[:20]
            merges.append(
                EventMergeRecord(
                    merge_id=merge_id,
                    merged_event_id=old_eid,
                    canonical_event_id=target_id,
                    merged_at_utc=ref_now,
                    trigger_detection_uid=linked_now[0].detection_uid,
                    merge_distance_km=0.0,
                    reason="late_arrival_chronological_reconciliation",
                )
            )

    # Materialize FireEventRecords
    now_utc = datetime.now(timezone.utc)
    out_events: list[FireEventRecord] = []
    for eid, ev in sorted(events_by_id.items(), key=lambda kv: (kv[1].first_seen_utc, kv[0])):
        status = _lifecycle_status(ev, ref_now, cooling_hours, close_hours)

        if ev.canonical_event_id is not None:
            # Merged lineage record: zero owned counts/FRP/area to guarantee zero double counting
            c_lat = (
                ev.fallback_centroid_lat
                if ev.fallback_centroid_lat is not None
                else float(np.mean([float(d.latitude) for d in ev.detections]))
            )
            c_lon = (
                ev.fallback_centroid_lon
                if ev.fallback_centroid_lon is not None
                else circular_mean_lon([float(d.longitude) for d in ev.detections])
            )
            loc_name, loc_km = nearest_reference_locality(c_lat, c_lon)
            duration_h = max(0.0, (ev.last_seen_utc - ev.first_seen_utc).total_seconds() / 3600.0)
            out_events.append(
                FireEventRecord(
                    event_id=ev.event_id,
                    event_uuid=ev.event_uuid,
                    lifecycle_status="merged",
                    evidence_tier="unclassified",
                    thermal_persistence_tier="single_detection",
                    external_confirmation_status="unverified",
                    external_evidence_json="[]",
                    canonical_event_id=ev.canonical_event_id,
                    first_seen_utc=ev.first_seen_utc,
                    last_seen_utc=ev.last_seen_utc,
                    duration_hours=round(duration_h, 3),
                    detection_count=0,
                    active_detection_count=0,
                    pre_merge_detection_count=ev.pre_merge_detection_count,
                    pre_merge_frp_total_mw=ev.pre_merge_frp_total_mw,
                    overpass_count=0,
                    sensor_count=0,
                    sensors_json="[]",
                    nominal_high_count=0,
                    low_conf_count=0,
                    frp_total_mw=0.0,
                    frp_max_mw=0.0,
                    frp_mean_mw=0.0,
                    frp_max_overpass_sum_mw=0.0,
                    centroid_lat=round(c_lat, 6),
                    centroid_lon=round(c_lon, 6),
                    thermal_envelope_wkt="MULTIPOLYGON EMPTY",
                    thermal_envelope_km2=0.0,
                    area_projection_epsg=32719,
                    geometry_semantics=GEOMETRY_SEMANTICS_ENVELOPE,
                    geometry_representation="merged_into_canonical_see_canonical_event_id",
                    nearest_locality_name=loc_name,
                    nearest_locality_km=loc_km,
                    uncertainty_flags_json="[]",
                    corroboration_flags_json="[]",
                    classification_rationale_json=json.dumps({"rule_id": "MERGED_LINEAGE_RECORD", "canonical_event_id": ev.canonical_event_id}),
                    engine_version=engine_version,
                    updated_at_utc=now_utc,
                )
            )
            continue

        active_dets = [d for d in ev.detections if getattr(d, "superseded_by", None) is None]
        eval_dets = active_dets if active_dets else ev.detections

        ext_ev = external_evidence_by_event.get(ev.event_id, [])
        cls = classify_event_evidence(
            eval_dets,
            external_evidence=ext_ev,
            overpass_gap_minutes=overpass_gap_minutes,
        )

        c_lat = float(np.mean([float(d.latitude) for d in eval_dets]))
        c_lon = circular_mean_lon([float(d.longitude) for d in eval_dets])
        wkt_poly, area_km2, proj_epsg = compute_thermal_envelope(
            [(float(d.latitude), float(d.longitude), float(d.footprint_radius_km)) for d in eval_dets]
        )
        loc_name, loc_km = nearest_reference_locality(c_lat, c_lon)

        sensors = sorted({d.source_product for d in eval_dets})
        frps = [float(d.frp_mw) for d in eval_dets]
        duration_h = max(0.0, (ev.last_seen_utc - ev.first_seen_utc).total_seconds() / 3600.0)

        out_events.append(
            FireEventRecord(
                event_id=ev.event_id,
                event_uuid=ev.event_uuid,
                lifecycle_status=status,
                evidence_tier=cls.evidence_tier,
                thermal_persistence_tier=cls.thermal_persistence_tier,
                external_confirmation_status=cls.external_confirmation_status,
                external_evidence_json=json.dumps([e.model_dump(mode="json") for e in ext_ev]),
                canonical_event_id=None,
                first_seen_utc=ev.first_seen_utc,
                last_seen_utc=ev.last_seen_utc,
                duration_hours=round(duration_h, 3),
                detection_count=len(ev.detections),
                active_detection_count=len(active_dets),
                pre_merge_detection_count=None,
                pre_merge_frp_total_mw=None,
                overpass_count=cls.overpass_count,
                sensor_count=len(sensors),
                sensors_json=json.dumps(sensors),
                nominal_high_count=sum(1 for d in eval_dets if d.confidence_tier in {"nominal", "high"}),
                low_conf_count=sum(1 for d in eval_dets if d.confidence_tier == "low"),
                frp_total_mw=round(sum(frps), 3),
                frp_max_mw=round(max(frps), 3),
                frp_mean_mw=round(float(np.mean(frps)), 3),
                frp_max_overpass_sum_mw=cls.frp_max_overpass_sum_mw,
                centroid_lat=round(c_lat, 6),
                centroid_lon=round(c_lon, 6),
                thermal_envelope_wkt=wkt_poly,
                thermal_envelope_km2=area_km2,
                area_projection_epsg=proj_epsg,
                geometry_semantics=GEOMETRY_SEMANTICS_ENVELOPE,
                geometry_representation=GEOMETRY_REPRESENTATION_UNION,
                nearest_locality_name=loc_name,
                nearest_locality_km=loc_km,
                uncertainty_flags_json=json.dumps(cls.uncertainty_flags),
                corroboration_flags_json=json.dumps(cls.corroboration_flags),
                classification_rationale_json=json.dumps(cls.classification_rationale),
                engine_version=engine_version,
                updated_at_utc=now_utc,
            )
        )

    return AssociationOutput(
        events=out_events,
        links=list(links_by_uid.values()),
        merges=merges,
    )
