"""Evidence governance (v1.3.1): what an external record may claim and how contradictory records are combined.

Rules
  P1  A record speaks about ONE hypothesis: vegetation_fire, burned_surface or non_wildfire_origin.
  P2  A documentary record only counts if it is a verified primary/secondary source with URL, archived checksum, and
      temporal and spatial match with the event. Otherwise its effective stance is `unverified`, whatever it claims.
  P3  A satellite record only speaks about burned_surface. It never confirms a wildfire and never refutes one.
  P4  A document whose only basis is satellite detections is not independent of the event it would confirm.
  P5  Nothing favourable silences anything unfavourable. If both exist the event is `conflicting`, keeps its thermal
      tier, and both sides are listed. Conflicts are never resolved automatically: a reviewer must supersede a record
      with another usable record of the same event; the superseded one stays stored with the reason.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from humo_platform.models.domain import ExternalConfirmationStatus, ExternalEvidenceRecord, Stance

VERIFIED = {"verified_primary_source", "verified_secondary_source"}


@dataclass
class EvidenceAssessment:
    status: ExternalConfirmationStatus
    balance: str  # favourable | unfavourable | contradictory | insufficient
    hypotheses: dict[str, str]
    favourable: list[str] = field(default_factory=list)
    unfavourable: list[str] = field(default_factory=list)
    not_counted: list[dict] = field(default_factory=list)
    support_level: str = "none"  # none | satellite | secondary | primary
    independent_sources: int = 0
    unfavourable_labels: set[str] = field(default_factory=set)
    rule_id: str = "E0_NO_EFFECTIVE_EVIDENCE"

    def as_dict(self) -> dict:
        d = dict(self.__dict__)
        d["unfavourable_labels"] = sorted(self.unfavourable_labels)
        return d


def effective_stance(rec: ExternalEvidenceRecord) -> tuple[Stance, str]:
    """Return the stance that may be used for decisions and the reason."""
    if rec.stance in {"inconclusive", "unverified"}:
        return rec.stance, "declared_by_record"
    if rec.evidence_domain == "satellite":
        if rec.hypothesis != "burned_surface" or rec.stance == "refutes":
            return "unverified", "satellite_cannot_claim_this"
        if rec.observation_status not in {"burn_scar_detected", "burn_area_detected"}:
            return "unverified", "satellite_record_without_v1_3_1_observation_status"
        if not (rec.s2_pre_item_id and rec.s2_post_item_id) and not rec.source_url:
            return "unverified", "missing_satellite_item_id"
        return rec.stance, "satellite_observation"
    if any(v is not None for v in (rec.s2_scar_observed, rec.s2_pre_item_id, rec.s2_post_item_id, rec.s2_dnbr_p90, rec.s2_burned_area_ha)):
        return "unverified", "documentary_record_carries_satellite_fields"
    if rec.verification_class not in VERIFIED:
        return "unverified", rec.verification_class
    missing = [n for n, ok in (
        ("source_url", rec.source_url), ("archive_sha256", rec.archive_sha256), ("temporal_match", rec.temporal_match), ("spatial_match", rec.spatial_match),
    ) if not ok]
    if missing:
        return "unverified", "missing_or_failed:" + ",".join(missing)
    if rec.derived_from_satellite_only:
        return "unverified", "circular_satellite_source"
    return rec.stance, rec.verification_class


def _side(rec: ExternalEvidenceRecord, stance: str) -> str | None:
    if stance not in {"supports", "refutes"}:
        return None
    pro_fire = rec.hypothesis in {"vegetation_fire", "burned_surface"}
    return "favourable" if pro_fire == (stance == "supports") else "unfavourable"


def assess_external_evidence(records: Iterable[ExternalEvidenceRecord]) -> EvidenceAssessment:
    recs = list(records)
    stances: dict[str, set[str]] = {"vegetation_fire": set(), "burned_surface": set(), "non_wildfire_origin": set()}
    fav: list[ExternalEvidenceRecord] = []
    unf: list[ExternalEvidenceRecord] = []
    skipped: list[dict] = []
    own = {id(r): effective_stance(r) for r in recs}
    # A record can only be superseded by another one that is itself usable; otherwise it keeps counting.
    usable = {r.record_id for r in recs if own[id(r)][0] in {"supports", "refutes"} and not r.superseded_by_record_id}
    for r in recs:
        st, why = own[id(r)]
        if r.superseded_by_record_id in usable:
            st, why = "unverified", f"superseded_by:{r.superseded_by_record_id}"
        stances[r.hypothesis].add(st)
        side = _side(r, st)
        if side == "favourable":
            fav.append(r)
        elif side == "unfavourable":
            unf.append(r)
        else:
            skipped.append({"record_id": r.record_id, "effective_stance": st, "reason": why})

    def summary(s: set[str]) -> str:
        if {"supports", "refutes"} <= s:
            return "conflicting"
        for k in ("supports", "refutes", "inconclusive", "unverified"):
            if k in s:
                return k
        return "no_evidence"

    documentary = [r for r in fav if r.evidence_domain == "documentary" and r.hypothesis == "vegetation_fire"]
    level = ("primary" if any(r.verification_class == "verified_primary_source" for r in documentary)
             else "secondary" if documentary else "satellite" if fav else "none")
    if fav and unf:
        status, balance, rule = "conflicting", "contradictory", "E1_CONFLICT_UNRESOLVED"
    elif unf:
        status, balance, rule = "externally_refuted", "unfavourable", "E2_UNFAVOURABLE_ONLY"
    elif documentary:
        status, balance, rule = "externally_confirmed", "favourable", "E3_DOCUMENTED_FIRE"
    elif fav:
        status, balance, rule = "burned_area_supported", "favourable", "E4_SATELLITE_BURNED_SURFACE_ONLY"
    else:
        status, balance, rule = "unverified", "insufficient", "E0_NO_EFFECTIVE_EVIDENCE"
    return EvidenceAssessment(
        status=status, balance=balance, hypotheses={h: summary(s) for h, s in stances.items()},
        favourable=[r.record_id for r in fav], unfavourable=[r.record_id for r in unf], not_counted=skipped,
        support_level=level, independent_sources=len({r.independence_group or r.source_agency.lower() for r in fav}),
        unfavourable_labels={r.phenomenon_label for r in unf}, rule_id=rule,
    )
