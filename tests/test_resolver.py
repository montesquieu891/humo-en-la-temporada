"""Resolver: fixed cases and properties over SYNTHETIC findings. They prove behaviour, not performance."""
import pytest
from hypothesis import given, settings, strategies as st
from pydantic import ValidationError

from humo_platform.epistemic.types import Subject
from humo_platform.intelligence.contracts import STANCES_BY_QUESTION, Finding
from humo_platform.intelligence.resolver import QUESTIONS, finding_id, resolve

EV = {"type": "event", "id": "EVT-SYNTHETIC"}
A, B = "a" * 64, "b" * 64
LEVEL = {"documentary_evidence": "external_confirmation"}
KIND = {"documentary_evidence": ("external_record", "external_confirmation"), "burned_surface": ("stac_item", "observation")}


def dset(sha=A):
    return {"kind": "detection_set", "ref": EV["id"], "epistemic_level": "detection", "content_sha256": sha}


def make(q, stance="neutral", status="value", rec=None, ref=None, sha=A, **kw):
    kind, lvl = KIND.get(q, (None, None))
    inputs = [dset(sha)] + ([{"kind": kind, "ref": ref or f"{q}-1", "epistemic_level": lvl}] if kind else [])
    d = dict(question=q, subject=EV, engine_id=q, engine_version="1", epistemic_level=LEVEL.get(q, "inference"), result_status=status,
             stance=stance, value={"synthetic": True} if status == "value" else None, inputs=inputs,
             uncertainty={"kind": "not_quantified", "reason": "synthetic"},
             coverage={"footprint_ref": "synthetic", "fraction": 1.0} if status == "verified_absence" else None,
             recurrent_or_static=bool(rec) if q == "site_context" and status == "value" else None)
    return Finding(**(d | kw))


FOR, AGAINST = make("documentary_evidence", "supports"), make("documentary_evidence", "contradicts", ref="other")
SCAR, NO_SCAR = make("burned_surface", "supports"), make("burned_surface")
SIGNAL, REC, CLEAN = make("thermal_signal", "supports"), make("site_context", rec=True), make("site_context", rec=False)
GROUP = make("event_grouping")
codes = lambda c: {x.code for x in c.contradictions}


@pytest.mark.parametrize("findings, conclusion, contradictions", [
    ([GROUP], "insufficient_information", set()),
    ([GROUP, CLEAN, SIGNAL], "signal_consistent_with_fire", set()),
    ([GROUP, REC, SIGNAL], "recurrent_source_to_verify", {"thermal_signal_at_recurrent_site"}),
    ([SCAR, REC], "burned_surface_observed", {"burned_surface_at_recurrent_site"}),
    ([FOR, REC], "documented_fire", {"document_reports_fire_at_recurrent_site"}),
    ([FOR, AGAINST], "contradictory_evidence", {"documents_disagree"}),
    ([SCAR, AGAINST], "contradictory_evidence", {"burned_surface_against_document"}),
    # The prototype dropped this one: it answered "documented other origin" without mentioning the signal.
    ([SIGNAL, AGAINST], "documented_other_origin", {"thermal_signal_against_document"}),
    ([make("documentary_evidence", "contested")], "contradictory_evidence", {"document_contested_internally"}),
    ([NO_SCAR, SIGNAL], "signal_consistent_with_fire", set()),
])
def test_rules(findings, conclusion, contradictions):
    c = resolve(findings)
    assert c.conclusion == conclusion and codes(c) == contradictions
    assert c.epistemic_level == "inference" and c.maturity in {"experimental", "not_verified"} and c.because


def test_abstains_and_lists_what_is_missing():
    c = resolve([], Subject(**EV))
    assert c.conclusion == "insufficient_information" and set(c.missing) == set(QUESTIONS) and "not absence" in c.because
    c = resolve([make("burned_surface", status="insufficient_data", limitations=["no_clear_scene"])])
    assert "no_clear_scene" in next(s for s in c.statements if s.question == "burned_surface").reasons


def test_repeated_evidence_is_not_more_evidence():
    assert resolve([SCAR, SCAR]) == resolve([SCAR])
    other = make("burned_surface", "supports", engine_id="another_method")  # same image, another method
    assert resolve([SCAR, other]).independent_support_lines == 1
    circular = make("documentary_evidence", "supports", inputs=[
        {"kind": "external_record", "ref": "report", "epistemic_level": "external_confirmation"},
        {"kind": "stac_item", "ref": "burned_surface-1", "epistemic_level": "observation"}])
    assert resolve([SCAR, circular]).independent_support_lines == 1
    assert resolve([SCAR, FOR, SIGNAL]).independent_support_lines == 3


def test_dependence_is_transitive():
    img = lambda *refs: make("burned_surface", "supports", engine_id="-".join(refs), inputs=[
        {"kind": "stac_item", "ref": r, "epistemic_level": "observation"} for r in refs])
    assert resolve([img("x"), img("y")]).independent_support_lines == 2
    assert resolve([img("x"), img("y"), img("x", "y")]).independent_support_lines == 1
    assert resolve([img(*pair) for pair in ("ab", "bc", "cd", "de", "ef")]).independent_support_lines == 1  # a chain


def test_signal_of_a_previous_version_of_the_event_is_set_aside_and_a_scar_is_kept():
    now = make("event_grouping", sha=B)
    c = resolve([now, SIGNAL])
    assert c.conclusion == "insufficient_information" and "thermal_signal" in c.missing
    assert [(x.finding_id, x.reason) for x in c.set_aside] == [(finding_id(SIGNAL), "computed_on_previous_detections")]
    c = resolve([now, SCAR])
    assert c.conclusion == "burned_surface_observed" and "burned_surface_computed_on_previous_detections" in c.caveats
    assert resolve([now, SIGNAL, make("thermal_signal", "supports", sha=B)]).conclusion == "signal_consistent_with_fire"


def test_different_answers_to_one_question_are_reported():
    assert "burned_surface_findings_differ" in resolve([SCAR, NO_SCAR]).caveats
    assert "burned_surface_findings_differ" in resolve([SCAR, make("burned_surface", status="verified_absence")]).caveats
    assert "event_grouping_versions_differ" in resolve([GROUP, make("event_grouping", sha=B)]).caveats


def test_no_scar_and_unknown_site_carry_their_caveat():
    c = resolve([make("burned_surface", status="verified_absence"), SIGNAL])
    assert {"no_scar_is_not_absence_of_fire", "site_history_unknown"} <= set(c.caveats) and c.conclusion == "signal_consistent_with_fire"


def test_caller_errors_raise():
    with pytest.raises(ValueError):
        resolve([])
    with pytest.raises(ValueError):
        resolve([SCAR, make("burned_surface", subject={"type": "event", "id": "OTHER"})])
    with pytest.raises(ValidationError):
        resolve([SCAR.model_copy(update={"question": "smoke_transport"})])
    with pytest.raises(ValidationError):
        resolve([NO_SCAR.model_copy(update={"stance": "contradicts"})])


def test_limitations_and_maturity_of_what_decides_reach_the_conclusion():
    c = resolve([make("burned_surface", "supports", limitations=["small_scar"], maturity="not_verified"), SIGNAL])
    assert c.limitations == ("small_scar",) and c.maturity == "not_verified"


# --- properties
@st.composite
def finding(draw, statuses=("value", "verified_absence", "insufficient_data", "failed", "not_evaluated")):
    q, status = draw(st.sampled_from(QUESTIONS)), draw(st.sampled_from(statuses))
    stance = draw(st.sampled_from(sorted(STANCES_BY_QUESTION[q]))) if status == "value" else "neutral"
    return make(q, stance, status, rec=draw(st.booleans()), ref=draw(st.sampled_from(["r1", "r2"])), sha=draw(st.sampled_from([A, B])),
                engine_version=draw(st.sampled_from(["1", "2"])))


FINDINGS = st.lists(finding(), min_size=1, max_size=7)
PROFILE = settings(max_examples=300, deadline=None)


@PROFILE
@given(FINDINGS, st.randoms(use_true_random=False))
def test_order_and_repetition_do_not_matter(fs, rnd):
    other = fs + [rnd.choice(fs)]
    rnd.shuffle(other)
    assert resolve(other) == resolve(fs)


@PROFILE
@given(FINDINGS, finding(statuses=("insufficient_data", "failed", "not_evaluated", "verified_absence")))
def test_a_finding_without_a_value_never_changes_the_conclusion(fs, empty):
    a, b = resolve(fs), resolve(fs + [empty])
    assert (a.conclusion, a.contradictions, a.decisive) == (b.conclusion, b.contradictions, b.decisive)


@PROFILE
@given(FINDINGS)
def test_only_a_document_can_speak_against_fire(fs):
    denied = any(f.question == "documentary_evidence" and f.stance == "contradicts" for f in fs)
    assert resolve(fs).conclusion != "documented_other_origin" or denied


@PROFILE
@given(FINDINGS)
def test_site_context_never_excludes_fire(fs):
    """Adding a recurrent site may ask for verification instead of trusting the signal; stronger conclusions stay."""
    a, b = resolve(fs), resolve(fs + [REC])
    if a.conclusion in {"signal_consistent_with_fire", "insufficient_information"}:
        assert b.conclusion == "recurrent_source_to_verify"
    else:
        assert b.conclusion == a.conclusion
    if a.conclusion == "signal_consistent_with_fire":
        assert "thermal_signal_at_recurrent_site" in codes(b)


@PROFILE
@given(FINDINGS)
def test_opposite_evidence_is_never_silent(fs):
    c = resolve(fs)
    aside = {x.finding_id for x in c.set_aside}
    live = [f for f in fs if finding_id(f) not in aside]
    if any(f.stance == "contested" for f in live) or {"supports", "contradicts"} <= {f.stance for f in live}:
        assert c.contradictions
    # Everything handed in is accounted for: used in a statement or set aside with a reason.
    assert {finding_id(f) for f in fs} == {i for s in c.statements for i in s.finding_ids} | aside
