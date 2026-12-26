"""External evidence of a merged family: one rule shared by the associator (full runs) and the repository (attachments).

A record stays stored under the event it was attached to. The surviving (canonical) event is assessed with the union of
the records of every event merged into it, so a merge can neither erase a confirmation nor a refutation.
"""
from __future__ import annotations

import hashlib
from typing import Iterable, Mapping, Optional

from humo_platform.models.domain import ExternalEvidenceRecord

INHERITED_EVIDENCE_FLAG = "external_evidence_inherited_from_merged_event"
INHERITED_EVIDENCE_KEY = "inherited_external_evidence"


def compute_evidence_id(event_id: str, source_agency: str, record_id: str, evidence_type: str) -> str:
    key = f"{event_id.strip()}|{source_agency.strip()}|{record_id.strip()}|{evidence_type.strip()}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]


def family_of(event_id: str, canonical_by_event: Mapping[str, Optional[str]]) -> tuple[str, list[str]]:
    """(surviving event, every other event merged into it). Follows chains of any length; a cycle is an error."""
    def root(e: str) -> str:
        seen = {e}
        while nxt := canonical_by_event.get(e):
            if nxt in seen:
                raise ValueError(f"Cycle in canonical_event_id at {nxt}")
            seen.add(nxt)
            e = nxt
        return e

    top = root(event_id)
    return top, sorted(e for e, c in canonical_by_event.items() if c and e != top and root(e) == top)


def merge_family_evidence(
    canonical_id: str,
    merged_ids: Iterable[str],
    evidence_by_event: Mapping[str, list[ExternalEvidenceRecord]],
) -> tuple[list[ExternalEvidenceRecord], list[dict]]:
    """Union of the family's records, and [{event_id, evidence_ids}] for those that come from a merged event.

    The same document attached to several members counts once (latest verification wins, the canonical's own on a tie).
    If its versions disagree on stance or hypothesis, all are kept: a merge never settles a contradiction.
    With nothing to inherit the canonical's own list is returned untouched, in its original order.
    """
    own = list(evidence_by_event.get(canonical_id, ()))
    pool = [(canonical_id, r) for r in own] + [(e, r) for e in sorted(set(merged_ids) - {canonical_id}) for r in evidence_by_event.get(e, ())]
    if len(pool) == len(own):
        return own, []
    verified_classes = {"verified_primary_source", "verified_secondary_source"}
    best: dict[tuple, tuple[str, ExternalEvidenceRecord]] = {}
    for eid, r in pool:
        k = (r.source_agency, r.record_id, r.evidence_type, r.stance, r.hypothesis, r.phenomenon_label)
        cur_rank = (r.verification_class in verified_classes, r.verified_at_utc)
        if k not in best or cur_rank > (best[k][1].verification_class in verified_classes, best[k][1].verified_at_utc):
            best[k] = (eid, r)
    chosen = sorted(best.values(), key=lambda x: (x[1].verified_at_utc, compute_evidence_id(x[0], x[1].source_agency, x[1].record_id, x[1].evidence_type)))
    inherited: dict[str, list[str]] = {}
    for eid, r in chosen:
        if eid != canonical_id:
            inherited.setdefault(eid, []).append(compute_evidence_id(eid, r.source_agency, r.record_id, r.evidence_type))
    return [r for _, r in chosen], [{"event_id": e, "evidence_ids": sorted(v)} for e, v in sorted(inherited.items())]


def annotate_inherited(flags: list[str], rationale: dict, inherited: list[dict]) -> tuple[list[str], dict]:
    """Add the flag and the source ids. No-op without inheritance, so other events keep identical output."""
    if not inherited:
        return flags, rationale
    return [*flags, *([] if INHERITED_EVIDENCE_FLAG in flags else [INHERITED_EVIDENCE_FLAG])], {**rationale, INHERITED_EVIDENCE_KEY: inherited}


SPLIT_FLAG = "event_split_after_data_change"
SPLIT_KEY = "identity_split_from"
HELD_KEY = "detections_held_when_merged"


def annotate_split(flags: list[str], rationale: dict, split_from) -> tuple[list[str], dict]:
    """Say that an event holds only part of what used to be one event: evidence attached to it may belong to another part."""
    if not split_from:
        return flags, rationale
    return [*(f for f in flags if f != SPLIT_FLAG), SPLIT_FLAG], {**rationale, SPLIT_KEY: sorted(split_from)}
