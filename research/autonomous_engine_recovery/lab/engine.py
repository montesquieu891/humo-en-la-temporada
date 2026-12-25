"""Prototype resolver: one event -> separate statements per hypothesis + a conclusion that can be 'insufficient information'.

Levels are the seven of EPISTEMIC_CORE_SPEC. The resolver only emits `inference`; detections, observations and external
confirmations are passed through as inputs and never created here. Site context annotates; it never removes a hypothesis.
"""
import json, math
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / "results" / "frozen_config.json"
DOC = {"externally_confirmed": "supports", "externally_refuted": "refutes", "conflicting": "contested"}


def load_config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def p_mapped_fire(n_detections, cfg):
    a, b = cfg["signal_model"]["intercept"], cfg["signal_model"]["coef_log10_n"]
    return 1 / (1 + math.exp(-(a + b * math.log10(n_detections))))


def assess(ev, cfg, burned=None, document_status=None):
    """ev: dict(n, rec, nonveg, in_domain, fronts). burned: status of the scar test or None. document_status: evidence_policy status or None."""
    S = []
    add = lambda hyp, status, value, unc, basis, limits=(): S.append({"hypothesis": hyp, "epistemic_level": "inference", "result_status": status, "value": value, "uncertainty": unc, "basis": basis, "limitations": list(limits)})
    nq = lambda r: {"kind": "not_quantified", "reason": r}
    recurrent, typed = ev["rec"] >= cfg["recurrence"]["min_months"], ev["nonveg"] > 0.5
    add("event_grouping", "value", {"detections": ev["n"], "fronts_2km": ev.get("fronts")}, nq("grouping_error_not_event_specific"), ["firms_detections"])
    basis = [b for b, k in ((f"detections_in_{ev['rec']}_distinct_months_before", recurrent), ("firms_type_non_vegetation", typed)) if k]
    add("recurrent_or_static_source", "value", "candidate" if basis else "no_indication", nq("no_labelled_non_fire_reference"), basis or ["36_month_history"], ["does_not_exclude_fire"])
    if not ev["in_domain"]:
        add("mapped_fire_ge_10ha", "insufficient_data", None, nq("outside_calibration_domain"), ["detection_count"])
        p = None
    elif basis:
        add("mapped_fire_ge_10ha", "insufficient_data", None, nq("calibration_not_valid_at_recurrent_sites"), ["detection_count"])
        p = None
    else:
        p = p_mapped_fire(ev["n"], cfg)
        add("mapped_fire_ge_10ha", "value", round(p, 3), {"kind": "calibrated_probability", "p": round(p, 3), "calibration_ref": cfg["signal_model"]["calibration_ref"]}, ["detection_count"], ["complement_is_not_absence_of_fire", "final_detection_count"])
    b = {"burn_scar_detected": "supports", "burn_area_detected": "supports"}.get(burned)
    add("burned_surface", "value" if b else "insufficient_data", b, nq("not_supported_is_not_absence"), [burned or "not_evaluated"])
    d = DOC.get(document_status)
    add("vegetation_fire_documented", "value" if d else "insufficient_data", d, nq("documentary"), [document_status or "no_document"])
    contra = []
    if d == "contested": contra.append("documents_disagree")
    if d == "refutes" and b: contra.append("scar_vs_document")
    if basis and (b or d == "supports"): contra.append("fire_evidence_at_recurrent_site")
    if d == "contested" or "scar_vs_document" in contra: c = "contradictory_evidence"
    elif d == "supports": c = "documented_fire"
    elif d == "refutes": c = "documented_other_origin"
    elif b: c = "burned_surface_observed"
    elif basis: c = "recurrent_source_to_verify"
    elif p is not None and p >= cfg["signal_model"]["report_threshold"]: c = "signal_consistent_with_fire_ge_10ha"
    else: c = "thermal_anomaly_insufficient_information"
    return {"conclusion": c, "statements": S, "contradictions": contra, "missing": [s["hypothesis"] for s in S if s["result_status"] == "insufficient_data"]}
