"""Evidence governance (v1.3.1 / v1.3.3): what an external record may claim and how contradictory records are combined.

Rules
  P1  A record speaks about ONE hypothesis: vegetation_fire, burned_surface or non_wildfire_origin.
  P2  A documentary record only counts if it is a verified primary/secondary source with valid http(s) URL, valid
      64-hex archived SHA-256 checksum, and consistent temporal and spatial match with the event. Otherwise its
      effective stance is `unverified`, whatever it claims.
      Dates: the fire it describes must fall within 30 days of the event. The satellite can see a fire days after people
      do, so an earlier publication date is accepted within the same margin, never before the fire it reports. A document
      about a permanent source (volcano, landfill) may be older than the event: the source does not expire.
  P3  A satellite record only speaks about burned_surface. It never confirms a wildfire and never refutes one.
  P4  A document whose only basis is satellite detections is not independent of the event it would confirm.
  P5  Nothing favourable silences anything unfavourable. If both exist the event is `conflicting`, keeps its thermal
      tier, and both sides are listed. Conflicts are never resolved automatically: a reviewer must supersede a record
      with another usable record of the same event; the superseded one stays stored with the reason. In a chain of
      corrections only the last usable version counts.
  P6  Burned surface is a separate question. A document that only denies burned surface does not refute the fire, and a
      document that only reports it is documentary support, not a satellite observation.
"""
from __future__ import annotations

import calendar
import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Iterable, Literal, Optional
from urllib.parse import urlsplit

from humo_platform.models.domain import ExternalConfirmationStatus, ExternalEvidenceRecord, Stance
from humo_platform.time_utils import ensure_utc

VERIFIED = {"verified_primary_source", "verified_secondary_source"}
MAX_LOCALITY_OFFSET_KM = 15.0
MAX_STANDALONE_SPATIAL_KM = 25.0
_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
DATE_MARGIN = timedelta(days=30)
_PERMANENT_SOURCE_LABELS = frozenset({"volcanic", "landfill_urban"})
PolicyVersion = Literal["v1.3.1", "v1.3.3"]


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
    policy_version: str = "v1.3.3"

    def as_dict(self) -> dict:
        d = dict(self.__dict__)
        d["unfavourable_labels"] = sorted(self.unfavourable_labels)
        return d


def _valid_http_url(url: Optional[str]) -> bool:
    if not url or not isinstance(url, str):
        return False
    u = urlsplit(url.strip())
    return u.scheme.lower() in {"http", "https"} and bool(u.hostname)


def _parse_date_window(text: Optional[str]) -> Optional[tuple[date, date]]:
    """Parse 'YYYY', 'YYYY-MM', 'YYYY-MM-DD' or 'A/B' into (earliest, latest) without guessing."""
    if not text:
        return None
    if "/" in text:
        a, b = (_parse_date_window(p.strip()) for p in text.split("/", 1))
        return (a[0], b[1]) if a and b and a[0] <= b[1] else None
    m = re.fullmatch(r"(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?(?:T.*)?", text.strip())
    if not m:
        return None
    y, mo, d = (int(g) if g else None for g in m.groups())
    try:
        if d:
            dt = date(y, mo, d)
            return (dt, dt)
        if mo:
            return (date(y, mo, 1), date(y, mo, calendar.monthrange(y, mo)[1]))
        return (date(y, 1, 1), date(y, 12, 31))
    except ValueError:
        return None


def _check_temporal_consistency(
    rec: ExternalEvidenceRecord,
    event_window: Optional[tuple[datetime, datetime]],
) -> bool:
    ed = _parse_date_window(rec.event_date_reported)
    pd = _parse_date_window(rec.published_date)
    if any(raw and raw.strip() and win is None for raw, win in ((rec.event_date_reported, ed), (rec.published_date, pd))):
        return False  # a date that cannot be read cannot be checked
    if ed is not None and pd is not None and pd[1] < ed[0]:
        return False  # published before the fire it reports
    too_future = ensure_utc(rec.verified_at_utc, allow_naive_utc=True).date() + timedelta(days=1)
    if any(w is not None and (w[1] < date(2000, 1, 1) or w[0] > too_future) for w in (ed, pd)):
        return False

    permanent = rec.hypothesis == "non_wildfire_origin" and rec.phenomenon_label in _PERMANENT_SOURCE_LABELS
    if event_window is not None:
        ev_start = ensure_utc(event_window[0], allow_naive_utc=True).date()
        ev_end = ensure_utc(event_window[1], allow_naive_utc=True).date()
        if ed is not None and ed[0] > ev_end + DATE_MARGIN:
            return False
        if permanent:
            return True
        return not any(w is not None and w[1] < ev_start - DATE_MARGIN for w in (ed, pd))
    return True


def effective_stance(
    rec: ExternalEvidenceRecord,
    *,
    event_window: Optional[tuple[datetime, datetime]] = None,
    event_radius_km: Optional[float] = None,
    policy_version: PolicyVersion = "v1.3.3",
) -> tuple[Stance, str]:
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

    if policy_version == "v1.3.3":
        if not _SHA256_RE.fullmatch(rec.archive_sha256 or ""):
            return "unverified", "invalid_archive_sha256"
        if not _valid_http_url(rec.source_url):
            return "unverified", "invalid_source_url"
        if rec.spatial_distance_km is not None:
            max_km = (
                event_radius_km + MAX_LOCALITY_OFFSET_KM
                if event_radius_km is not None
                else MAX_STANDALONE_SPATIAL_KM
            )
            if not math.isfinite(rec.spatial_distance_km) or rec.spatial_distance_km < 0 or rec.spatial_distance_km > max_km:
                return "unverified", "spatial_distance_exceeds_tolerance"
        if not _check_temporal_consistency(rec, event_window):
            return "unverified", "temporal_date_inconsistent"
        if rec.hypothesis == "vegetation_fire" and rec.stance == "supports" and rec.phenomenon_label != "wildfire":
            reason = (
                "controlled_burn_cannot_confirm_wildfire"
                if rec.phenomenon_label == "agricultural_or_controlled_burn"
                else "phenomenon_label_contradicts_wildfire_hypothesis"
            )
            return "unverified", reason
        if (
            rec.hypothesis == "non_wildfire_origin"
            and rec.stance == "supports"
            and rec.phenomenon_label in {"wildfire", "inconclusive", "unverifiable_cloud_occluded"}
        ):
            return "unverified", "phenomenon_label_contradicts_non_wildfire_hypothesis"

    return rec.stance, rec.verification_class


def _side(rec: ExternalEvidenceRecord, stance: str) -> str | None:
    if stance not in {"supports", "refutes"}:
        return None
    pro_fire = rec.hypothesis in {"vegetation_fire", "burned_surface"}
    return "favourable" if pro_fire == (stance == "supports") else "unfavourable"


def _superseded(recs: list[ExternalEvidenceRecord], usable: set[str]) -> set[int]:
    """Records replaced, directly or through a chain, by a usable one. Records that replace each other in a circle all stay."""
    nxt = {r.record_id: r.superseded_by_record_id for r in recs}
    out = set()
    for r in recs:
        seen, cur, hit = {r.record_id}, r.superseded_by_record_id, False
        while cur in nxt and cur not in seen:
            hit |= cur in usable
            seen.add(cur)
            cur = nxt[cur]
        if hit and cur != r.record_id:
            out.add(id(r))
    return out


def assess_external_evidence(
    records: Iterable[ExternalEvidenceRecord],
    *,
    event_window: Optional[tuple[datetime, datetime]] = None,
    event_radius_km: Optional[float] = None,
    policy_version: PolicyVersion = "v1.3.3",
) -> EvidenceAssessment:
    recs = list(records)
    stances: dict[str, set[str]] = {"vegetation_fire": set(), "burned_surface": set(), "non_wildfire_origin": set()}
    fav: list[ExternalEvidenceRecord] = []
    unf: list[ExternalEvidenceRecord] = []
    skipped: list[dict] = []
    own = {id(r): effective_stance(r, event_window=event_window, event_radius_km=event_radius_km, policy_version=policy_version) for r in recs}
    # A record can only be superseded by another one that is itself usable; otherwise it keeps counting.
    if policy_version == "v1.3.1":
        usable = {r.record_id for r in recs if own[id(r)][0] in {"supports", "refutes"} and not r.superseded_by_record_id}
        superseded = {id(r) for r in recs if r.superseded_by_record_id in usable}
    else:
        superseded = _superseded(recs, {r.record_id for r in recs if own[id(r)][0] in {"supports", "refutes"}})
    for r in recs:
        st, why = own[id(r)]
        if id(r) in superseded:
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
    surface_docs = [] if policy_version == "v1.3.1" else [r for r in fav if r.evidence_domain == "documentary" and r.hypothesis == "burned_surface"]
    if surface_docs and not documentary:
        level = "primary" if any(r.verification_class == "verified_primary_source" for r in surface_docs) else "secondary"
    only_surface_denied = policy_version != "v1.3.1" and bool(unf) and all(r.hypothesis == "burned_surface" for r in unf)
    if fav and unf:
        status, balance, rule = "conflicting", "contradictory", "E1_CONFLICT_UNRESOLVED"
    elif only_surface_denied:
        status, balance, rule = "unverified", "insufficient", "E5_BURNED_SURFACE_DENIED_ONLY"
    elif unf:
        status, balance, rule = "externally_refuted", "unfavourable", "E2_UNFAVOURABLE_ONLY"
    elif documentary:
        status, balance, rule = "externally_confirmed", "favourable", "E3_DOCUMENTED_FIRE"
    elif surface_docs:
        status, balance, rule = "burned_area_supported", "favourable", "E4B_DOCUMENTED_BURNED_SURFACE"
    elif fav:
        status, balance, rule = "burned_area_supported", "favourable", "E4_SATELLITE_BURNED_SURFACE_ONLY"
    else:
        status, balance, rule = "unverified", "insufficient", "E0_NO_EFFECTIVE_EVIDENCE"
    return EvidenceAssessment(
        status=status, balance=balance, hypotheses={h: summary(s) for h, s in stances.items()},
        favourable=[r.record_id for r in fav], unfavourable=[r.record_id for r in unf], not_counted=skipped,
        support_level=level, independent_sources=len({r.independence_group or r.source_agency.lower() for r in fav}),
        unfavourable_labels={r.phenomenon_label for r in unf}, rule_id=rule,
        policy_version=policy_version,
    )
