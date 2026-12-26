"""Exact comparison of association outputs: every field of every event, link and merge, in order, except updated_at_utc."""
from __future__ import annotations

import hashlib
import json
from types import SimpleNamespace


def rows(out) -> dict[str, list[dict]]:
    return {
        "events": [e.model_dump(mode="json", exclude={"updated_at_utc"}) for e in out.events],
        "links": [l.model_dump(mode="json") for l in out.links],
        "merges": [m.model_dump(mode="json") for m in out.merges],
    }


def digest(out) -> str:
    return hashlib.sha256(json.dumps(rows(out)).encode("utf-8")).hexdigest()


def persisted_state(out, previous: dict | None = None) -> dict:
    """What the pipeline would read back from the database before the next run (same upsert rules as the repository)."""
    prev = previous or {"existing_links": {}, "existing_events_meta": {}, "existing_merges": []}
    links = {l.detection_uid: l for l in out.links}
    for uid, l in links.items():  # the upsert never rewrites initial_event_id
        if uid in prev["existing_links"]:
            l.initial_event_id = prev["existing_links"][uid].initial_event_id
    meta = dict(prev["existing_events_meta"])
    for e in out.events:
        meta[e.event_id] = {
            "event_uuid": e.event_uuid, "first_seen_utc": e.first_seen_utc, "last_seen_utc": e.last_seen_utc,
            "centroid_lat": e.centroid_lat, "centroid_lon": e.centroid_lon,
            "pre_merge_detection_count": e.pre_merge_detection_count or e.detection_count,
            "pre_merge_frp_total_mw": e.pre_merge_frp_total_mw if e.pre_merge_frp_total_mw is not None else e.frp_total_mw,
        }
    merges = {m.merge_id: m for m in prev["existing_merges"]}
    for m in out.merges:
        merges.setdefault(m.merge_id, m)
    return {"existing_links": {**prev["existing_links"], **links}, "existing_events_meta": meta,
            "existing_merges": sorted(merges.values(), key=lambda m: m.merged_at_utc)}


def light(records) -> list[SimpleNamespace]:
    """Mutable copies without validation cost."""
    return [SimpleNamespace(**r.model_dump()) for r in records]
