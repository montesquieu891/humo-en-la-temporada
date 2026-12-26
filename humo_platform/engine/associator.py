"""Deterministic spatiotemporal detection-to-event associator with persistent IDs, per-detection gating, and transitive merge lineage."""
from __future__ import annotations

import hashlib
import json
import math
import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable, Iterator, Optional

import numpy as np

from humo_platform.engine.classifier import classify_event_evidence
from humo_platform.engine.geo import (
    EARTH_RADIUS_KM,
    circular_mean_lon,
    compute_thermal_envelope,
    haversine_km,
    nearest_reference_locality,
)
from humo_platform.engine.reference_sources import match_reference_volcano
from humo_platform.engine.site_history import SiteHistory
from humo_platform.models.domain import (
    GEOMETRY_REPRESENTATION_UNION,
    GEOMETRY_SEMANTICS_ENVELOPE,
    EventDetectionLinkRecord,
    EventMergeRecord,
    ExternalEvidenceRecord,
    FireEventRecord,
    LifecycleStatus,
)
from humo_platform.models.evidence_family import HELD_KEY, annotate_inherited, annotate_split, family_of, merge_family_evidence
from humo_platform.time_utils import ensure_utc


class EventSplitCollisionError(ValueError):
    """Raised when the lineage of an event is inconsistent (a cycle). A split caused by corrected data is declared, not refused."""


@dataclass
class _MutableEvent:
    event_id: str
    event_uuid: str
    first_seen_utc: datetime
    last_seen_utc: datetime
    canonical_event_id: Optional[str] = None
    detections: list[object] = field(default_factory=list)
    members: list[int] = field(default_factory=list)  # chronological index of each entry of `detections`
    absorbed: list["_MutableEvent"] = field(default_factory=list)  # every event whose canonical is this one
    volcano_source_id: Optional[str] = None
    volcano_lat: Optional[float] = None
    volcano_lon: Optional[float] = None
    volcano_edifice_km: float = 0.0
    pre_merge_detection_count: Optional[int] = None
    pre_merge_frp_total_mw: Optional[float] = None
    merged_into_later_reconcil: bool = False
    fallback_centroid_lat: Optional[float] = None
    fallback_centroid_lon: Optional[float] = None
    founded_at: tuple[float, float] = (0.0, 0.0)  # (lat, lon) of its first detection


class _NeighbourSearch:
    """Earlier detections within reach of each detection: great-circle distance <= rad_km[i] and time >= cutoff[i].

    Input arrays are in chronological order. Detections are hashed into cubic cells of the Earth-centred sphere, so
    poles and the antimeridian need no special case (a chord is never longer than its arc). Inside each cell the time
    window is a binary search. Exact: distances are the same floating-point operations as geo.haversine_vec_km.
    """

    PAIRS_PER_CHUNK = 1_000_000

    def __init__(self, lats: np.ndarray, lons: np.ndarray, ts: np.ndarray, rad_km: np.ndarray, max_gap_sec: float) -> None:
        self.rad_km = rad_km
        self.pairs_evaluated = 0
        n = self.n = len(ts)
        # Query side with `math`, target side with numpy: the mix that haversine_vec_km does.
        self._qla = np.array([math.radians(v) for v in lats.tolist()], dtype=float)
        self._qlo = np.array([math.radians(v) for v in lons.tolist()], dtype=float)
        self._qcos = np.array([math.cos(v) for v in self._qla.tolist()], dtype=float)
        self._la, self._lo = np.radians(lats), np.radians(lons)
        self._cos = np.cos(self._la)

        cell_km = max(float(rad_km.max()), 0.1) * (1.0 + 1e-6)
        xyz = EARTH_RADIUS_KM * np.column_stack([self._cos * np.cos(self._lo), self._cos * np.sin(self._lo), np.sin(self._la)])
        cells, cell_of = np.unique(np.floor(xyz / cell_km).astype(np.int64), axis=0, return_inverse=True)
        self._cell_of = cell_of.reshape(-1)
        ids = {c: k for k, c in enumerate(map(tuple, cells.tolist()))}
        steps = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)]
        self._near = np.array([[ids.get((x + a, y + b, z + c), -1) for a, b, c in steps] for x, y, z in ids], dtype=np.int64)
        # (cell, chronological index) packed in one sorted key
        self._keys = np.sort(self._cell_of * n + np.arange(n))
        self._first = np.searchsorted(ts, ts - max_gap_sec, side="left")

    def __iter__(self) -> Iterator[tuple[np.ndarray, np.ndarray]]:
        """For each detection in order: (indices of earlier neighbours, distances in km)."""
        n, block = self.n, 4096
        for a in range(0, n, block):
            q = np.arange(a, min(a + block, n))
            near = self._near[self._cell_of[q]]
            lo = np.searchsorted(self._keys, near * n + self._first[q, None])
            cnt = np.where(near >= 0, np.searchsorted(self._keys, near * n + q[:, None]) - lo, 0)
            total = np.cumsum(cnt.sum(axis=1))
            s = 0
            while s < len(q):
                done = total[s - 1] if s else 0
                e = max(s + 1, int(np.searchsorted(total, done + self.PAIRS_PER_CHUNK, side="right")))
                yield from self._chunk(q[s:e], lo[s:e].ravel(), cnt[s:e])
                s = e

    def _chunk(self, q: np.ndarray, lo: np.ndarray, cnt: np.ndarray) -> Iterator[tuple[np.ndarray, np.ndarray]]:
        flat = cnt.ravel()
        end = np.cumsum(flat)
        i = np.repeat(q, cnt.sum(axis=1))
        j = self._keys[np.arange(len(i)) + np.repeat(lo - (end - flat), flat)] % self.n
        self.pairs_evaluated += len(i)
        h = np.sin((self._la[j] - self._qla[i]) / 2.0) ** 2 + self._qcos[i] * self._cos[j] * np.sin((self._lo[j] - self._qlo[i]) / 2.0) ** 2
        d = 2.0 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(np.clip(h, 0.0, 1.0)))
        k = d <= self.rad_km[i]
        i, j, d = i[k], j[k], d[k]
        cuts = np.searchsorted(i, np.append(q, q[-1] + 1)).tolist()
        for u, v in zip(cuts, cuts[1:]):
            yield j[u:v], d[u:v]


def _nearest_per_event(j: np.ndarray, d: np.ndarray, event_of: np.ndarray, pos: np.ndarray) -> list[tuple[int, float, int]]:
    """(event index, smallest distance, detection at that distance). Ties: the one that entered the event first."""
    if len(j) == 0:
        return []
    lab = event_of[j]
    if len(j) == 1 or (lab == lab[0]).all():
        best = d.min()
        tie = j[d == best]
        return [(int(lab[0]), float(best), int(tie[0] if len(tie) == 1 else tie[np.argmin(pos[tie])]))]
    o = np.lexsort((pos[j], d, lab))
    lab = lab[o]
    o = o[np.concatenate(([True], lab[1:] != lab[:-1]))]
    return list(zip(event_of[j[o]].tolist(), d[o].tolist(), j[o].tolist()))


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


def _total_frp(dets: Iterable[object]) -> float:
    """Sum of the reported fire power. A detection without it adds nothing (see the flag `fire_power_not_reported`)."""
    return round(sum(float(d.frp_mw) for d in dets if d.frp_mw is not None), 3)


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


def _names_that_follow_the_largest_part(
    events: list[_MutableEvent],
    founder_uid: list[str],
    root_of_uid: dict[str, str],
    held_uids: dict[str, list[str]],
    was_live: set[str],
    has_history: set[str],
    replaced: set[str],
) -> dict[str, str]:
    """{identifier given while grouping: identifier to use}, only where they differ.

    While grouping, an event takes the identifier its first detection had. After corrected data that first detection may be a
    minority of the old event, and the documents attached to it would count for the wrong fire. So an identifier belongs to the
    event that has most of the detections it held before (on a tie, the earliest); any other event that took it is renamed.
    `replaced`: NRT copies that a standard detection replaced. They do not count twice.
    """
    by_id = {ev.event_id: ev for ev in events}
    owner: dict[str, str] = {}
    share: dict[str, int] = {}
    for old, uids in held_uids.items():
        count = Counter(root_of_uid[u] for u in [u for u in uids if u not in replaced] or uids)
        if count:
            owner[old] = min(count, key=lambda r: (-count[r], by_id[r].first_seen_utc, r))
            share[old] = count[owner[old]]

    def right(name: str, root: str) -> bool:
        return owner.get(name, root) == root

    kept = {ev.event_id for ev in events if right(ev.event_id, ev.canonical_event_id or ev.event_id)}
    heirs: dict[str, list[str]] = {}
    for old in sorted(was_live & owner.keys() - kept, key=lambda e: (-share[e], e)):
        heirs.setdefault(owner[old], []).append(old)
    names: dict[str, str] = {}
    used = kept | {h[0] for h in heirs.values()}
    for ev, uid in zip(events, founder_uid):
        name, root = ev.event_id, ev.canonical_event_id or ev.event_id
        made_up = name not in held_uids and uid in has_history  # a part of an older event, with an identifier made for it now
        if name in kept and not made_up:
            continue
        if ev.canonical_event_id is None and heirs.get(name):
            new = heirs[name][0]
        elif name in kept:
            continue
        else:
            seed = f"{uid}|split"
            while (new := make_stable_event_id(ev.first_seen_utc, *ev.founded_at, seed)) in used or not right(new, root):
                seed += "|split"
        used.add(new)
        names[name] = new
    return names


def associate_detections(
    all_detections_ordered: Iterable[object],
    existing_links: Optional[dict[str, object]] = None,
    existing_events_meta: Optional[dict[str, dict | tuple]] = None,
    external_evidence_by_event: Optional[dict[str, list[ExternalEvidenceRecord]]] = None,
    existing_merges: Optional[Iterable[object]] = None,
    base_assoc_km: float = 3.5,
    max_gap_hours: float = 120.0,
    overpass_gap_minutes: float = 30.0,
    cooling_hours: float = 24.0,
    close_hours: float = 168.0,
    engine_version: str = "1.3.2",
    reference_now_utc: Optional[datetime] = None,
    stats: Optional[dict] = None,
) -> AssociationOutput:
    """
    Chronologically associate detections into persistent fire events:
    - Per-detection temporal gating: only compares against detections within max_gap_hours
      so new ignitions near burned-out pixels (>max_gap_hours old) are NOT absorbed.
    - Caps off-nadir footprint contribution in association radius to avoid cross-fire merging.
    - Enforces transitive closure on canonical_event_id when C->B then B->A merges occur.
    - Data corrections that separate an event give each part its own identity and declare it (`event_split_after_data_change`).
    - Reconciles late-arriving detections by converting superseded earlier events into
      explicit 'merged' lineage records (zero zombie canonical rows, zero dangling FKs).
    - Materializes 'merged' rows with 0 active/total counts and MULTIPOLYGON EMPTY
      while preserving pre_merge_detection_count and pre_merge_frp_total_mw.

    Every run recomputes the whole archive: `existing_*` only keep identifiers and lineage stable.
    `stats`, when given, receives operation counters (no effect on the result).
    """
    dets = sorted(
        list(all_detections_ordered),
        key=lambda d: (
            ensure_utc(d.acq_datetime_utc),
            0 if d.processing_tier == "SP" else 1,
            d.detection_uid,
        ),
    )
    if not dets:
        return AssociationOutput(events=[], links=[], merges=[])

    # Without an explicit clock: the end of the archive, never later than now (one wrong date would close every fire).
    ref_now = ensure_utc(reference_now_utc) if reference_now_utc else min(datetime.now(timezone.utc), max(ensure_utc(d.acq_datetime_utc) for d in dets))
    existing_links = existing_links or {}
    existing_events_meta = existing_events_meta or {}
    external_evidence_by_event = external_evidence_by_event or {}
    prev_merges_by_merged: dict[str, list[object]] = {}
    for m in existing_merges or ():
        prev_merges_by_merged.setdefault(m.merged_event_id, []).append(m)
    max_gap_sec = max_gap_hours * 3600.0

    n = len(dets)
    times = [ensure_utc(d.acq_datetime_utc) for d in dets]
    ts = np.array([t.timestamp() for t in times], dtype=float)
    lats = np.array([float(d.latitude) for d in dets], dtype=float)
    lons = np.array([float(d.longitude) for d in dets], dtype=float)
    # Cap footprint radius contribution to 0.35 km so extreme off-nadir MODIS scans do not bridge distinct fires
    rad_km = np.array([base_assoc_km + min(float(d.footprint_radius_km), 0.35) for d in dets], dtype=float)
    search = _NeighbourSearch(lats, lons, ts, rad_km, max_gap_sec)

    events: list[_MutableEvent] = []
    events_by_id: dict[str, _MutableEvent] = {}
    event_of = np.full(n, -1, dtype=np.int64)  # detection -> index in `events` of its current canonical event
    pos = np.zeros(n, dtype=np.int64)  # detection -> position inside that event
    slot_of_uid: dict[str, int] = {}
    slots: list[int] = []  # detection -> link slot (one slot per detection_uid)
    link_rows: list[list] = []  # [uid, initial_event_id, current_event_id, associated_at, distance, gap, reason]
    merges: list[EventMergeRecord] = []
    seen_merges: set[tuple[str, str]] = set()
    founder_uid: list[str] = []  # event -> its first detection
    moved = 0

    def _meta_uuid(eid: str) -> str:
        m = existing_events_meta.get(eid)
        if isinstance(m, dict):
            return str(m.get("event_uuid") or make_event_uuid(eid))
        if isinstance(m, tuple) and m:
            return str(m[0])
        return make_event_uuid(eid)

    def _add(k: int, i: int) -> None:
        ev = events[k]
        event_of[i], pos[i] = k, len(ev.detections)
        ev.detections.append(dets[i])
        ev.members.append(i)
        ev.first_seen_utc = min(ev.first_seen_utc, times[i])
        ev.last_seen_utc = max(ev.last_seen_utc, times[i])

    for i, (near, dist) in enumerate(search):
        det, dt_utc, lat_in, lon_in = dets[i], times[i], float(lats[i]), float(lons[i])
        is_volcanic = getattr(det, "source_class", None) == "active_volcano"
        prev_link = existing_links.get(det.detection_uid)

        candidates: list[tuple[int, float, float]] = []
        for k, best_d, j in _nearest_per_event(near, dist, event_of, pos):
            ev = events[k]
            if (dt_utc - ev.last_seen_utc).total_seconds() / 3600.0 > max_gap_hours:
                continue
            if ev.volcano_source_id is not None and not is_volcanic:
                if haversine_km(lat_in, lon_in, float(ev.volcano_lat), float(ev.volcano_lon)) > ev.volcano_edifice_km:
                    continue
            candidates.append((k, best_d, max(0.0, (float(ts[i]) - float(ts[j])) / 3600.0)))

        if not candidates:
            if prev_link is not None:
                eid = prev_link.initial_event_id
                if eid in events_by_id:
                    # Corrected data or parameters separate detections that used to be one event. The earliest part keeps the
                    # identifier; this one gets its own, the same in every run. Refusing would block every later ingestion.
                    seed = f"{det.detection_uid}|split"
                    while (eid := make_stable_event_id(dt_utc, lat_in, lon_in, seed)) in events_by_id:
                        seed += "|split"  # a detection that joined an event of that name may have founded it again
                euuid = _meta_uuid(eid)
            else:
                eid = make_stable_event_id(dt_utc, lat_in, lon_in, det.detection_uid)
                euuid = make_event_uuid(eid)

            v_match = match_reference_volcano(lat_in, lon_in)
            is_volc_anchor = bool(
                v_match is not None
                and v_match[1] <= v_match[0].edifice_radius_km
                and (is_volcanic or v_match[1] <= 2.0)
            )
            ev = _MutableEvent(
                event_id=eid,
                event_uuid=euuid,
                first_seen_utc=dt_utc,
                last_seen_utc=dt_utc,
                volcano_source_id=v_match[0].source_id if is_volc_anchor else None,
                volcano_lat=v_match[0].latitude if is_volc_anchor else None,
                volcano_lon=v_match[0].longitude if is_volc_anchor else None,
                volcano_edifice_km=v_match[0].edifice_radius_km if is_volc_anchor else 0.0,
            )
            ev.founded_at = (lat_in, lon_in)
            events.append(ev)
            events_by_id[eid] = ev
            founder_uid.append(det.detection_uid)
            _add(len(events) - 1, i)
            row = [det.detection_uid, prev_link.initial_event_id if prev_link else eid, eid, dt_utc, 0.0, 0.0, "founding_detection"]
        else:
            if not is_volcanic:
                non_volc_cands = [c for c in candidates if events[c[0]].volcano_source_id is None]
                if non_volc_cands:
                    v_det = match_reference_volcano(lat_in, lon_in)
                    if v_det is None or v_det[1] > 2.0:
                        candidates = non_volc_cands

            candidates.sort(key=lambda c: (events[c[0]].first_seen_utc, c[1], events[c[0]].event_id))
            canon, best_dist, best_gap = candidates[0]
            canon_ev = events[canon]
            canon_id = canon_ev.event_id
            _add(canon, i)
            reason = "nrt_sp_reconciliation" if det.superseded_by else "spatiotemporal_front_match"
            row = [det.detection_uid, prev_link.initial_event_id if prev_link else canon_id, canon_id, dt_utc,
                   round(best_dist, 4), round(best_gap, 3), reason]

        slot = slot_of_uid.setdefault(det.detection_uid, len(link_rows))
        slots.append(slot)
        if slot == len(link_rows):
            link_rows.append(row)
        else:
            link_rows[slot] = row

        # Merge secondary converging fronts into canonical event (with transitive closure)
        for sec, sec_dist, _ in candidates[1:]:
            sec_ev = events[sec]
            sec_id = sec_ev.event_id
            if (sec_ev.volcano_source_id is not None) != (canon_ev.volcano_source_id is not None):
                continue
            sec_active = [d for d in sec_ev.detections if getattr(d, "superseded_by", None) is None]
            sec_eval = sec_active if sec_active else sec_ev.detections
            sec_ev.pre_merge_detection_count = len(sec_ev.detections)
            sec_ev.pre_merge_frp_total_mw = _total_frp(sec_eval)

            # Transitive closure: any event previously merged into sec_id now points to canon_id
            for other_ev in (sec_ev, *sec_ev.absorbed):
                other_ev.canonical_event_id = canon_id
                canon_ev.absorbed.append(other_ev)
            sec_ev.absorbed = []

            for m in sec_ev.members:
                _add(canon, m)
                link = link_rows[slots[m]]
                link[2], link[6] = canon_id, "merged_into_canonical"
            moved += len(sec_ev.members)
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

    # What each stored event held when it was last separate: its detections in the previous run or, if it was already merged then,
    # the list saved with it. An event and the evidence attached to it follow these detections, never the identifier alone.
    held_uids: dict[str, list[str]] = {}
    began_in: dict[str, list[str]] = {}
    for uid, link in existing_links.items():
        if uid in slot_of_uid:
            held_uids.setdefault(getattr(link, "current_event_id", None), []).append(uid)
            began_in.setdefault(link.initial_event_id, []).append(uid)
    held_uids = {eid: sorted(uids) for eid, uids in held_uids.items() if eid in existing_events_meta}
    was_live = set(held_uids)
    for eid, meta in existing_events_meta.items():
        saved = [u for u in (meta.get("held_detections") or () if isinstance(meta, dict) else ()) if u in slot_of_uid]
        if saved and eid not in held_uids:
            held_uids[eid] = saved

    replaced = {d.detection_uid for d in dets if getattr(d, "superseded_by", None)}
    root_of_uid = {row[0]: events_by_id[row[2]].canonical_event_id or row[2] for row in link_rows}
    known = {**{eid: uids for eid, uids in began_in.items() if eid in existing_events_meta}, **held_uids}
    names = _names_that_follow_the_largest_part(events, founder_uid, root_of_uid, known, was_live, set(existing_links), replaced)
    if names:
        for ev in events:
            if ev.event_id in names:
                ev.event_id = names[ev.event_id]
                ev.event_uuid = _meta_uuid(ev.event_id)
            ev.canonical_event_id = names.get(ev.canonical_event_id, ev.canonical_event_id)
        events_by_id = {ev.event_id: ev for ev in events}
        for row in link_rows:
            if row[0] not in existing_links:
                row[1] = names.get(row[1], row[1])
            row[2] = names.get(row[2], row[2])
        for m in merges:
            m.merged_event_id = names.get(m.merged_event_id, m.merged_event_id)
            m.canonical_event_id = names.get(m.canonical_event_id, m.canonical_event_id)
            m.merge_id = hashlib.sha256(f"{m.merged_event_id}->{m.canonical_event_id}".encode("utf-8")).hexdigest()[:20]
        seen_merges = {(m.merged_event_id, m.canonical_event_id) for m in merges}

    links = [
        EventDetectionLinkRecord(
            detection_uid=uid,
            initial_event_id=initial,
            current_event_id=current,
            associated_at_utc=at,
            association_distance_km=km,
            time_since_prev_hours=gap,
            association_reason=reason,
        )
        for uid, initial, current, at, km, gap, reason in link_rows
    ]
    links_by_initial: dict[str, list[EventDetectionLinkRecord]] = {}
    links_by_previous: dict[str, list[EventDetectionLinkRecord]] = {}
    for l in links:
        links_by_initial.setdefault(l.initial_event_id, []).append(l)
        if previous := getattr(existing_links.get(l.detection_uid), "current_event_id", None):
            links_by_previous.setdefault(previous, []).append(l)

    def _canon_root(eid: str) -> str:
        cur, seen = eid, {eid}
        while cur in events_by_id and (nxt := events_by_id[cur].canonical_event_id) is not None:
            if nxt in seen:
                raise EventSplitCollisionError(f"Cycle in canonical_event_id chain at {nxt}")
            seen.add(nxt)
            cur = nxt
        return cur

    if stats is not None:
        stats.update(detections=n, events=len(events), merges=len(merges), neighbour_pairs_evaluated=search.pairs_evaluated, detections_moved_by_merges=moved)

    # Late-arrival reconciliation: ensure any previously persisted event_id superseded by an earlier detection
    # is explicitly materialized as 'merged' into its current canonical root (zero zombie rows / dangling FKs).
    reconciled_pairs: list[tuple[str, str, list[EventDetectionLinkRecord]]] = []
    link_of = {l.detection_uid: l for l in links}
    held = {eid: [link_of[u] for u in held_uids.get(eid, ())] or links_by_initial.get(eid, []) for eid in existing_events_meta}
    # Rows of older versions may have neither: they follow the event they were merged into, once that one is settled.
    pending = [e for e in existing_events_meta if e not in events_by_id]
    pending.sort(key=lambda e: not held[e])
    stalled = 0
    while pending and stalled < len(pending):
        old_eid = pending.pop(0)
        meta = existing_events_meta[old_eid]
        linked_now = held[old_eid]
        into = [meta.get("canonical_event_id")] if isinstance(meta, dict) else []
        into = [c for c in [*into, *(m.canonical_event_id for m in reversed(prev_merges_by_merged.get(old_eid, [])))] if c in events_by_id]
        if linked_now:
            share: dict[str, int] = {}
            for l in [l for l in linked_now if l.detection_uid not in replaced] or linked_now:
                r = _canon_root(l.current_event_id)
                share[r] = share.get(r, 0) + 1
            # If its detections went to several events, its identity follows the largest part (then the earliest).
            target_id = min(share, key=lambda r: (-share[r], events_by_id[r].first_seen_utc, r))
        elif into:
            target_id = _canon_root(into[0])
        else:
            pending.append(old_eid)
            stalled += 1
            continue
        stalled = 0

        meta_dict = meta if isinstance(meta, dict) else {}
        if not linked_now and not (meta_dict.get("first_seen_utc") and meta_dict.get("last_seen_utc")):
            continue
        first_dt = ensure_utc(meta_dict["first_seen_utc"]) if meta_dict.get("first_seen_utc") else min(l.associated_at_utc for l in linked_now)
        last_dt = ensure_utc(meta_dict["last_seen_utc"]) if meta_dict.get("last_seen_utc") else max(l.associated_at_utc for l in linked_now)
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
        reconciled_pairs.append((old_eid, target_id, linked_now))

    for old_eid, target_id, linked_now in reconciled_pairs:
        # A stored merge stays valid only while it leads to the event that holds the detections now.
        previous_merges = prev_merges_by_merged.get(old_eid, [])
        prev_m = next((m for m in previous_merges if m.canonical_event_id in events_by_id and _canon_root(m.canonical_event_id) == target_id), None)
        if prev_m is not None:
            pair = (prev_m.merged_event_id, prev_m.canonical_event_id)
            if pair not in seen_merges:
                seen_merges.add(pair)
                merges.append(
                    EventMergeRecord(
                        merge_id=prev_m.merge_id,
                        merged_event_id=prev_m.merged_event_id,
                        canonical_event_id=prev_m.canonical_event_id,
                        merged_at_utc=ensure_utc(prev_m.merged_at_utc),
                        trigger_detection_uid=prev_m.trigger_detection_uid,
                        merge_distance_km=float(prev_m.merge_distance_km),
                        reason=prev_m.reason,
                    )
                )
        elif linked_now and (old_eid, target_id) not in seen_merges:
            seen_merges.add((old_eid, target_id))
            linked_sorted = sorted(linked_now, key=lambda l: (ensure_utc(l.associated_at_utc), l.detection_uid))
            earliest = linked_sorted[0]
            merge_id = hashlib.sha256(f"{old_eid}->{target_id}".encode("utf-8")).hexdigest()[:20]
            merges.append(
                EventMergeRecord(
                    merge_id=merge_id,
                    merged_event_id=old_eid,
                    canonical_event_id=target_id,
                    merged_at_utc=ensure_utc(earliest.associated_at_utc),
                    trigger_detection_uid=earliest.detection_uid,
                    merge_distance_km=round(float(earliest.association_distance_km), 4),
                    reason="late_arrival_chronological_reconciliation",
                )
            )

    # Events that now hold only part of what used to be one event: declared on every part. "One event" is where the detections
    # began, where they were in the previous run, and what earlier runs declared (kept until the parts are together again).
    parts_of: dict[str, set[str]] = {}
    for former, ls in [*links_by_initial.items(), *links_by_previous.items()]:
        parts_of.setdefault(former, set()).update(_canon_root(l.current_event_id) for l in ls)
        if former in events_by_id:
            parts_of[former].add(_canon_root(former))
    for eid, meta in existing_events_meta.items():
        if eid in events_by_id and isinstance(meta, dict):
            for former in meta.get("split_from") or ():
                parts_of.setdefault(former, set()).add(_canon_root(eid))
    split_from: dict[str, list[str]] = {}
    for former, roots in parts_of.items():
        if len(roots) > 1:
            for r in roots:
                split_from.setdefault(r, []).append(former)

    # Materialize FireEventRecords
    canonical_by_event = {k: v.canonical_event_id for k, v in events_by_id.items()}
    merged_into_canon: dict[str, list[str]] = {}
    for eid in events_by_id:
        canon_root, _ = family_of(eid, canonical_by_event)
        if eid != canon_root:
            merged_into_canon.setdefault(canon_root, []).append(eid)

    now_utc = datetime.now(timezone.utc)
    out_events: list[FireEventRecord] = []
    history = SiteHistory(dets)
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
                    classification_rationale_json=json.dumps(
                        {
                            "rule_id": "MERGED_LINEAGE_RECORD",
                            "canonical_event_id": ev.canonical_event_id,
                            **({HELD_KEY: held_uids[eid]} if eid in held_uids else {}),
                        }
                    ),
                    engine_version=engine_version,
                    updated_at_utc=now_utc,
                )
            )
            continue

        active_dets = [d for d in ev.detections if getattr(d, "superseded_by", None) is None]
        eval_dets = active_dets if active_dets else ev.detections

        ext_ev, inherited = merge_family_evidence(
            ev.event_id,
            merged_into_canon.get(ev.event_id, ()),
            external_evidence_by_event,
        )
        c_lat = float(np.mean([float(d.latitude) for d in eval_dets]))
        c_lon = circular_mean_lon([float(d.longitude) for d in eval_dets])
        cls = classify_event_evidence(
            eval_dets,
            external_evidence=ext_ev,
            overpass_gap_minutes=overpass_gap_minutes,
            site_history=history.at(c_lat, c_lon, ev.first_seen_utc),
        )
        flags, rationale = annotate_inherited(cls.uncertainty_flags, cls.classification_rationale, inherited)
        flags, rationale = annotate_split(flags, rationale, split_from.get(ev.event_id, ()))

        wkt_poly, area_km2, proj_epsg = compute_thermal_envelope(
            [(float(d.latitude), float(d.longitude), float(d.footprint_radius_km)) for d in eval_dets]
        )
        loc_name, loc_km = nearest_reference_locality(c_lat, c_lon)

        sensors = sorted({d.source_product for d in eval_dets})
        frps = [float(d.frp_mw) for d in eval_dets if d.frp_mw is not None] or [0.0]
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
                uncertainty_flags_json=json.dumps(flags),
                corroboration_flags_json=json.dumps(cls.corroboration_flags),
                classification_rationale_json=json.dumps(rationale),
                engine_version=engine_version,
                updated_at_utc=now_utc,
            )
        )

    return AssociationOutput(
        events=out_events,
        links=links,
        merges=merges,
    )
