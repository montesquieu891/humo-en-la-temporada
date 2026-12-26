"""Idempotent deduplication, provider update detection, and symmetric 1-to-1 NRT <-> SP reconciliation."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional

import numpy as np
from scipy.optimize import linear_sum_assignment

from humo_platform.engine.geo import haversine_km
from humo_platform.ingestion.normalizer import canonicalize_satellite
from humo_platform.models.domain import DetectionRecord
from humo_platform.time_utils import ensure_utc


@dataclass
class DeduplicationResult:
    unique_new: list[DetectionRecord]
    exact_duplicates_dropped: int
    nrt_superseded_pairs: list[tuple[str, str]]  # (nrt_uid, sp_uid)
    provider_updates: list[DetectionRecord] = field(default_factory=list)
    conflicting_duplicates: int = 0  # same detection, different values, inside one batch


def _attributes_differ(incoming: DetectionRecord, existing: object) -> bool:
    if canonicalize_satellite(incoming.satellite) != canonicalize_satellite(existing.satellite):
        return True
    for attr in ("frp_mw", "confidence_raw", "confidence_tier", "firms_type", "source_class", "version"):
        if getattr(incoming, attr) != getattr(existing, attr):
            return True
    for attr in ("brightness_primary_k", "brightness_secondary_k"):
        v_in = getattr(incoming, attr)
        v_ex = getattr(existing, attr)
        if (v_in is None) != (v_ex is None):
            return True
        if v_in is not None and abs(float(v_in) - float(v_ex)) > 1e-4:
            return True
    return False


def deduplicate_and_reconcile(
    incoming: list[DetectionRecord],
    existing_uids: set[str],
    active_nrt_existing: Iterable[object] = (),
    active_sp_existing: Iterable[object] = (),
    existing_records_by_uid: Optional[dict[str, object]] = None,
    time_tol_sec: float = 120.0,
    dist_tol_km: float = 0.45,
    modis_dist_tol_km: float = 1.2,
) -> DeduplicationResult:
    """
    1) Deduplicate exact detection_uid within incoming batch and against persistent store.
       If an existing UID arrives with updated scientific attributes (FRP/confidence/type),
       emit it in `provider_updates` instead of silently discarding the correction.
    2) Symmetric 1-to-1 optimal bipartite matching between active NRT and active SP detections
       from the SAME canonical (satellite, instrument):
       - Works identically whether NRT arrives before SP, SP before NRT, or together.
       - Never supersedes multiple NRT pixels from a single SP pixel.
       - Cross-satellite observations (e.g. SNPP + NOAA-20) are NEVER dropped.
    """
    existing_records_by_uid = existing_records_by_uid or {}
    unique_new: list[DetectionRecord] = []
    provider_updates: list[DetectionRecord] = []
    exact_dups = 0

    # One decision per detection. With several versions in a batch the last one read counts, always: reading the same files
    # again changes nothing, and a corrected file applies while the old one is still there.
    versions: dict[str, list[DetectionRecord]] = {}
    for rec in incoming:
        versions.setdefault(rec.detection_uid, []).append(rec)
    conflicting = 0
    for uid, recs in versions.items():
        exact_dups += len(recs) - 1
        conflicting += any(_attributes_differ(r, recs[0]) for r in recs[1:])
        ex = existing_records_by_uid.get(uid)
        if uid not in existing_uids:
            unique_new.append(recs[-1])
        elif ex is None or not _attributes_differ(recs[-1], ex):
            exact_dups += 1
        else:
            provider_updates.append(recs[-1])

    # Pool all active NRT and SP records (existing + incoming)
    nrt_by_uid: dict[str, object] = {}
    for r in active_nrt_existing:
        if getattr(r, "superseded_by", None) is None:
            nrt_by_uid[r.detection_uid] = r
    for r in unique_new:
        if r.processing_tier == "NRT" and r.superseded_by is None:
            nrt_by_uid[r.detection_uid] = r

    # A standard pixel that already replaced an NRT one is taken: it cannot replace another in a later batch.
    taken = {r.superseded_by for r in existing_records_by_uid.values() if getattr(r, "superseded_by", None)}
    sp_by_uid: dict[str, object] = {}
    for r in active_sp_existing:
        if r.detection_uid not in taken:
            sp_by_uid[r.detection_uid] = r
    for r in unique_new:
        if r.processing_tier == "SP":
            sp_by_uid[r.detection_uid] = r

    # Group by canonical (satellite, instrument)
    groups: dict[tuple[str, str], tuple[list[object], list[object]]] = {}
    for r in nrt_by_uid.values():
        key = (canonicalize_satellite(r.satellite), str(r.instrument).strip().upper())
        groups.setdefault(key, ([], []))[0].append(r)
    for r in sp_by_uid.values():
        key = (canonicalize_satellite(r.satellite), str(r.instrument).strip().upper())
        groups.setdefault(key, ([], []))[1].append(r)

    superseded_pairs: list[tuple[str, str]] = []
    BIG_COST = 1e9

    for (_, instr), (nrts, sps) in groups.items():
        if not nrts or not sps:
            continue
        tol_km = modis_dist_tol_km if instr == "MODIS" else dist_tol_km
        nrts_sorted = sorted(nrts, key=lambda x: x.detection_uid)
        sps_sorted = sorted(sps, key=lambda x: x.detection_uid)

        cost = np.full((len(nrts_sorted), len(sps_sorted)), BIG_COST, dtype=float)
        has_edge = False
        for i, nrt in enumerate(nrts_sorted):
            for j, sp in enumerate(sps_sorted):
                dt_sec = abs((ensure_utc(sp.acq_datetime_utc) - ensure_utc(nrt.acq_datetime_utc)).total_seconds())
                if dt_sec > time_tol_sec:
                    continue
                dist = haversine_km(sp.latitude, sp.longitude, nrt.latitude, nrt.longitude)
                if dist <= tol_km:
                    cost[i, j] = dist + 1e-6 * dt_sec
                    has_edge = True

        if not has_edge:
            continue

        row_ind, col_ind = linear_sum_assignment(cost)
        for i, j in zip(row_ind, col_ind):
            if cost[i, j] >= BIG_COST * 0.5:
                continue
            nrt = nrts_sorted[i]
            sp = sps_sorted[j]
            superseded_pairs.append((nrt.detection_uid, sp.detection_uid))
            if isinstance(nrt, DetectionRecord):
                nrt.superseded_by = sp.detection_uid

    return DeduplicationResult(
        unique_new=unique_new,
        exact_duplicates_dropped=exact_dups,
        nrt_superseded_pairs=superseded_pairs,
        provider_updates=provider_updates,
        conflicting_duplicates=conflicting,
    )
