"""Documentary evidence engine conforming to `humo_platform.intelligence.contracts`."""
from __future__ import annotations

from typing import Any, Collection, Optional, Sequence
from urllib.parse import urlsplit

from humo_platform.engine.evidence_policy import MAX_STANDALONE_SPATIAL_KM
from humo_platform.epistemic.types import Categorical, InputRef, NotQuantified, Subject
from humo_platform.evidence.model import EvidenceItem, valid_sha256
from humo_platform.evidence.provenance import Provenance, independent_lines, trace
from humo_platform.evidence.registry import SourceRegistry, load_registry
from humo_platform.intelligence.contracts import Finding, Stance


def _is_countable(item: EvidenceItem, prov: Provenance, accepted: Collection[str], held: Collection[str]) -> tuple[bool, Optional[str]]:
    """Return whether a documentary EvidenceItem may count, and the limitation code if excluded."""
    if item.subject_event_id not in accepted:
        return False, "other_event_excluded"
    if item.revision and (item.side != "contradicting" or item.revision.replaced_by in held):
        return False, "replaced_item_excluded"  # without its replacement at hand, a contradiction is never dropped
    if item.verification != "verified":
        return False, "unverified_items_excluded"
    if not valid_sha256(item.content_sha256):
        return False, "missing_valid_sha256"
    if not item.source_url:
        return False, "missing_source_url"
    url = urlsplit(item.source_url.strip())
    if url.scheme.lower() not in {"http", "https"} or not url.hostname:
        return False, "invalid_source_url"
    if item.location.distance_km is not None and not item.location.distance_km <= MAX_STANDALONE_SPATIAL_KM:
        return False, "too_far_excluded"
    if prov.satellite:
        return False, "satellite_only_excluded"
    if prov.inconsistent:
        return False, "inconsistent_provenance_excluded"
    if item.side is None:
        return False, "non_decisive_hypothesis_or_stance"
    return True, None


class DocumentaryEvidenceEngine:
    """Assess documentary EvidenceItems using the provenance graph and source registry.

    Experimental: the default pipeline does not use it. `merged_event_ids` are the events that ended up inside the subject.
    """

    engine_id: str = "documentary_evidence"
    engine_version: str = "1.0.0"

    def assess(
        self,
        subject: Subject,
        *,
        items: Sequence[EvidenceItem] = (),
        registry: Optional[SourceRegistry] = None,
        merged_event_ids: Collection[str] = (),
        **_: Any,
    ) -> Finding:
        item_list = list(items)
        if not item_list:
            return Finding(
                question="documentary_evidence",
                subject=subject,
                engine_id=self.engine_id,
                engine_version=self.engine_version,
                epistemic_level="external_confirmation",
                result_status="insufficient_data",
                stance="neutral",
                value=None,
                uncertainty=NotQuantified(kind="not_quantified", reason="no_documentary_items"),
                basis=("provenance_graph", "source_registry"),
                limitations=("no_items",),
                inputs=(InputRef(kind="external_record", ref=f"subject:{subject.id}", epistemic_level="external_confirmation"),),
                maturity="experimental",
            )

        reg = registry or load_registry()
        provs = trace(item_list, reg)

        counted: list[tuple[EvidenceItem, Provenance]] = []
        limitations: set[str] = set()
        accepted, held = {subject.id, *merged_event_ids}, {it.item_id for it in item_list}
        for it, prov in zip(item_list, provs):
            ok, reason = _is_countable(it, prov, accepted, held)
            if ok:
                counted.append((it, prov))
                if it.location.distance_km is None:
                    limitations.add("distance_to_event_unknown")
                if it.subject_event_id != subject.id:
                    limitations.add("external_evidence_inherited_from_merged_event")
                if not prov.determined:
                    limitations.add("undetermined_origin")
            elif reason:
                limitations.add(reason)

        inputs = tuple(
            InputRef(
                kind="external_record",
                ref=it.item_id,
                epistemic_level="external_confirmation",
                content_sha256=it.content_sha256 if valid_sha256(it.content_sha256) else None,
            )
            for it in item_list
        )

        if not counted:
            return Finding(
                question="documentary_evidence",
                subject=subject,
                engine_id=self.engine_id,
                engine_version=self.engine_version,
                epistemic_level="external_confirmation",
                result_status="insufficient_data",
                stance="neutral",
                value=None,
                uncertainty=NotQuantified(kind="not_quantified", reason="no_countable_documentary_items"),
                basis=("provenance_graph", "source_registry"),
                limitations=tuple(sorted(limitations)),
                inputs=inputs,
                maturity="experimental",
            )

        supporting = [(it, p) for it, p in counted if it.side == "supporting"]
        contradicting = [(it, p) for it, p in counted if it.side == "contradicting"]

        if supporting and contradicting:
            stance: Stance = "contested"
            status = "conflicting"
        elif supporting:
            stance = "supports"
            status = "externally_confirmed"
        else:
            stance = "contradicts"
            status = "externally_refuted"

        n_indep = independent_lines([p for _, p in counted])
        origins = sorted(set().union(*(p.origins for _, p in counted)))
        levels = sorted({p.level for _, p in counted})

        return Finding(
            question="documentary_evidence",
            subject=subject,
            engine_id=self.engine_id,
            engine_version=self.engine_version,
            epistemic_level="external_confirmation",
            result_status="value",
            stance=stance,
            value={
                "status": status,
                "supporting_count": len(supporting),
                "contradicting_count": len(contradicting),
                "excluded_count": len(item_list) - len(counted),
                "independent_lines": n_indep,
                "levels": levels,
                "origins": origins,
            },
            uncertainty=Categorical(kind="categorical", category=stance, scale="documentary_stance"),
            basis=("provenance_graph", "source_registry"),
            limitations=tuple(sorted(limitations)),
            inputs=inputs,
            maturity="experimental",
        )
