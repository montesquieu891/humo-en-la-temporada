"""Combines the findings of independent engines about ONE subject. EXPERIMENTAL: off the default pipeline.

The conclusion depends on which evidence exists, never on how many findings repeat it: findings are not votes. Rules, in order:
  R1  documents disagree, or a document denies the fire and an image shows a scar -> contradictory_evidence
  R2  a document reports the fire                                                 -> documented_fire
  R3  a document gives another origin                                             -> documented_other_origin
  R4  an image shows burned surface                                               -> burned_surface_observed
  R5  the site emits heat regularly                                               -> recurrent_source_to_verify
  R6  the thermal signal is compatible with a fire                                -> signal_consistent_with_fire
  R7  anything else                                                               -> insufficient_information
Only R3 speaks against fire, and only a document triggers it. R5 is a request to verify, not an exclusion.
Every disagreement below the conclusion is listed in `contradictions`; every finding that was not used, in `set_aside`.

The order R1-R7 is a policy, not a measured result. R5 before R6 rests on E3/E4: at recurrent sites the calibration does
not hold: 0 of 52 flagged events matched a mapped fire (15 in DEV, 37 in the already-inspected TEST). There is no ground
truth that those sites were not burning, hence "to verify". Without site history the calibration still applies as an
average, because it was fitted on all events, so R6 stands with the caveat `site_history_unknown`.
"""
from __future__ import annotations

from typing import Literal, Optional, Sequence, get_args

from pydantic import Field

from humo_platform.epistemic.identity import canonical_json, sha256_hex
from humo_platform.epistemic.types import InputRef, NotQuantified, ResultStatus, Subject, _Frozen
from humo_platform.intelligence.contracts import Code, Finding, Question, Stance

RESOLVER_VERSION = "0.1"
QUESTIONS: tuple[str, ...] = get_args(Question)

ConclusionCode = Literal["contradictory_evidence", "documented_fire", "documented_other_origin", "burned_surface_observed",
                         "recurrent_source_to_verify", "signal_consistent_with_fire", "insufficient_information"]
RULES: dict[str, tuple[str, str]] = {
    "contradictory_evidence": ("R1", "usable evidence points in opposite directions; a person must review it"),
    "documented_fire": ("R2", "a traceable document reports the fire"),
    "documented_other_origin": ("R3", "a traceable document gives another origin and nothing at that level disputes it"),
    "burned_surface_observed": ("R4", "an image shows burned surface; it does not say what caused it"),
    "recurrent_source_to_verify": ("R5", "the site emits heat regularly; this neither confirms nor excludes a fire"),
    "signal_consistent_with_fire": ("R6", "only the thermal signal supports a fire"),
    "insufficient_information": ("R7", "no usable finding supports a statement; this is not absence of fire"),
}
ANSWERED = frozenset({"value", "verified_absence"})
# Result is a function of the detections alone, so a new version of the event makes the old answer obsolete. A scar or a
# document stays valid when the event grows: those are only flagged.
RECOMPUTE_ON_NEW_DETECTIONS = frozenset({"thermal_signal"})


class Statement(_Frozen):
    """What is known about one question. `insufficient_data` and friends come with their reason."""
    question: Question
    result_status: ResultStatus
    stance: Stance
    finding_ids: tuple[str, ...] = ()
    reasons: tuple[Code, ...] = ()


class Contradiction(_Frozen):
    code: Code
    finding_ids: tuple[str, ...] = Field(min_length=1)  # one, when a single finding already holds both sides


class SetAside(_Frozen):
    finding_id: str
    reason: Code


class Conclusion(_Frozen):
    subject: Subject
    conclusion: ConclusionCode
    rule_id: str
    because: str
    epistemic_level: Literal["inference"] = "inference"
    maturity: Literal["experimental", "not_verified"] = "experimental"
    uncertainty: NotQuantified = NotQuantified(reason="resolution_rules_not_validated")
    resolver_version: str = RESOLVER_VERSION
    decisive: tuple[str, ...] = ()
    statements: tuple[Statement, ...]
    contradictions: tuple[Contradiction, ...] = ()
    set_aside: tuple[SetAside, ...] = ()
    missing: tuple[Question, ...] = ()
    caveats: tuple[Code, ...] = ()
    limitations: tuple[Code, ...] = ()  # those of the decisive findings
    independent_support_lines: int = Field(ge=0)
    inputs: tuple[InputRef, ...] = ()


def finding_id(f: Finding) -> str:
    """Same content, same id, whatever the order in which the engine listed its inputs."""
    d = f.model_dump()
    d.pop("contract_version")
    for k in ("inputs", "basis", "limitations"):
        d[k] = sorted(d[k], key=canonical_json)
    return "FND-" + sha256_hex(canonical_json(d))[:24]


def _evidence_keys(f: Finding) -> set[tuple]:
    """What the finding rests on. The event's own detections are where everybody looks, so they only count if nothing else does."""
    own = [i for i in f.inputs if i.kind != "detection_set"] or list(f.inputs)
    return {k for i in own for k in ([(i.kind, i.ref)] + ([("sha256", i.content_sha256)] if i.content_sha256 else []))}


def _independent_lines(findings: Sequence[Finding]) -> int:
    groups: list[set[tuple]] = []
    for f in findings:
        keys = _evidence_keys(f)
        touching = [g for g in groups if g & keys]
        groups = [g for g in groups if not (g & keys)] + [keys.union(*touching)]
    return len(groups)


def _versions(f: Finding) -> dict[str, str]:
    return {i.ref: i.content_sha256 for i in f.inputs if i.kind == "detection_set" and i.content_sha256}


def resolve(findings: Sequence[Finding], subject: Optional[Subject] = None) -> Conclusion:
    """Resolve the findings about one subject. The order of `findings` and exact repetitions do not matter.

    Raises on an invalid finding, on findings about different subjects, and when there is neither finding nor subject:
    those are caller errors, not lack of evidence. The caller passes every live finding; the resolver never chooses the
    newest of two answers by itself.
    """
    # model_construct and model_copy skip validation, so everything is validated again here.
    by_id = {finding_id(f): f for f in (Finding.model_validate(f.model_dump()) for f in findings)}
    by_id = dict(sorted(by_id.items()))
    subjects = {f.subject for f in by_id.values()} | ({subject} if subject else set())
    if len(subjects) != 1:
        raise ValueError(f"resolve() needs exactly one subject, got {len(subjects)}")

    set_aside: dict[str, str] = {}
    caveats: set[str] = set()

    # 1. Versions: the grouping says which detections make up the event now.
    current: dict[str, set[str]] = {}
    for f in by_id.values():
        if f.question == "event_grouping" and f.result_status == "value":
            for ref, sha in _versions(f).items():
                current.setdefault(ref, set()).add(sha)
    if any(len(v) > 1 for v in current.values()):
        caveats.add("event_grouping_versions_differ")
    for fid, f in by_id.items():
        if f.question == "event_grouping" or f.result_status not in ANSWERED:
            continue
        if any(ref in current and sha not in current[ref] for ref, sha in _versions(f).items()):
            if f.question in RECOMPUTE_ON_NEW_DETECTIONS:
                set_aside[fid] = "computed_on_previous_detections"
            else:
                caveats.add(f"{f.question}_computed_on_previous_detections")

    def usable(question: str) -> dict[str, Finding]:
        return {i: f for i, f in by_id.items() if f.question == question and f.result_status == "value" and i not in set_aside}

    def ids(question: str, *stances: str) -> tuple[str, ...]:
        return tuple(i for i, f in usable(question).items() if f.stance in stances)

    # 2. Evidence by side. Recurrence at any usable site finding is enough to ask for verification.
    recurrent = tuple(i for i, f in usable("site_context").items() if f.recurrent_or_static)
    signal = ids("thermal_signal", "supports")
    scar = ids("burned_surface", "supports")
    doc_for, doc_against = ids("documentary_evidence", "supports"), ids("documentary_evidence", "contradicts")
    doc_contested = ids("documentary_evidence", "contested")
    documents_disagree = bool(doc_contested or (doc_for and doc_against))

    # 3. Conclusion.
    code: ConclusionCode
    if documents_disagree or (doc_against and scar):
        code, decisive = "contradictory_evidence", doc_for + doc_against + doc_contested + (scar if doc_against else ())
    elif doc_for:
        code, decisive = "documented_fire", doc_for
    elif doc_against:
        code, decisive = "documented_other_origin", doc_against
    elif scar:
        code, decisive = "burned_surface_observed", scar
    elif recurrent:
        code, decisive = "recurrent_source_to_verify", recurrent
    elif signal:
        code, decisive = "signal_consistent_with_fire", signal
    else:
        code, decisive = "insufficient_information", ()

    # 4. Every disagreement, also the ones the conclusion overrides.
    pairs = [
        ("documents_disagree", doc_for, doc_against),
        ("burned_surface_against_document", scar, doc_against),
        ("thermal_signal_against_document", signal, doc_against),
        ("document_reports_fire_at_recurrent_site", doc_for, recurrent),
        ("burned_surface_at_recurrent_site", scar, recurrent),
        ("thermal_signal_at_recurrent_site", signal, recurrent),
    ]
    contradictions = [Contradiction(code=c, finding_ids=tuple(sorted(a + b))) for c, a, b in pairs if a and b]
    contradictions += [Contradiction(code="document_contested_internally", finding_ids=(i,)) for i in doc_contested]
    # Not contradictions (an image without a scar denies nothing), but the reader must know that answers differ.
    for q, yes in (("thermal_signal", signal), ("burned_surface", scar)):
        if yes and any(f.question == q and f.result_status in ANSWERED and f.stance == "neutral" and i not in set_aside for i, f in by_id.items()):
            caveats.add(f"{q}_findings_differ")

    # 5. Per question: what is known and what is missing.
    statements, missing = [], []
    for q in QUESTIONS:
        mine = {i: f for i, f in by_id.items() if f.question == q}
        answered = {i: f for i, f in mine.items() if f.result_status in ANSWERED and i not in set_aside}
        if answered:
            stances = {f.stance for f in answered.values()} - {"neutral"}
            statements.append(Statement(
                question=q, result_status="value" if any(f.result_status == "value" for f in answered.values()) else "verified_absence",
                stance="neutral" if not stances else next(iter(stances)) if len(stances) == 1 else "contested", finding_ids=tuple(answered)))
            continue
        missing.append(q)
        failed = {f.result_status for f in mine.values()} - ANSWERED
        obsolete = {set_aside[i] for i in mine if i in set_aside}
        status = "failed" if "failed" in failed else "insufficient_data" if obsolete or "insufficient_data" in failed else "not_evaluated"
        reasons = obsolete | failed | {x for f in mine.values() for x in f.limitations}
        statements.append(Statement(question=q, result_status=status, stance="neutral", finding_ids=tuple(mine),
                                    reasons=tuple(sorted(reasons)) or ("not_evaluated",)))
    for i, f in by_id.items():
        if f.result_status not in ANSWERED:
            set_aside[i] = f"result_{f.result_status}"
    if "site_context" in missing and signal:
        caveats.add("site_history_unknown")
    if "burned_surface" not in missing and not scar:
        caveats.add("no_scar_is_not_absence_of_fire")

    used = [f for i, f in by_id.items() if i not in set_aside]
    rule_id, because = RULES[code]
    return Conclusion(
        subject=next(iter(subjects)), conclusion=code, rule_id=rule_id, because=because, decisive=tuple(sorted(set(decisive))),
        maturity="not_verified" if any(by_id[i].maturity == "not_verified" for i in decisive) else "experimental",
        statements=tuple(statements), contradictions=tuple(contradictions),
        set_aside=tuple(SetAside(finding_id=i, reason=r) for i, r in sorted(set_aside.items())),
        missing=tuple(missing), caveats=tuple(sorted(caveats)),
        limitations=tuple(sorted({x for i in decisive for x in by_id[i].limitations})),
        independent_support_lines=_independent_lines([f for f in used if f.stance == "supports"]),
        inputs=tuple(InputRef(kind="assertion", ref=i, epistemic_level=f.epistemic_level) for i, f in by_id.items() if i not in set_aside),
    )
