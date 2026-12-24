"""Reproducible statistical validation metrics (conditioned on verifiable events + Wilson 95% CI)."""
from __future__ import annotations

import math
from typing import Any


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Compute 95% Wilson score confidence interval for proportion k / n."""
    if n <= 0:
        return 0.0, 0.0
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)


def compute_validation_metrics(consolidated_events: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Compute stratum confusion matrix, verifiability rate, conditional precision/FPR,
    H1/H2/H3 hypothesis checks, and envelope-to-burned-area ratios.
    """
    total = len(consolidated_events)
    verifiable = [
        e for e in consolidated_events
        if e["final_phenomenon_label"] not in {"unverifiable_cloud_occluded", "inconclusive"}
    ]
    unverifiable = [
        e for e in consolidated_events
        if e["final_phenomenon_label"] in {"unverifiable_cloud_occluded", "inconclusive"}
    ]

    by_stratum: dict[str, dict[str, Any]] = {}
    for e in consolidated_events:
        st = str(e["stratum"])
        slot = by_stratum.setdefault(
            st,
            {"total": 0, "verifiable": 0, "unverifiable": 0, "labels": {}},
        )
        slot["total"] += 1
        lbl = str(e["final_phenomenon_label"])
        slot["labels"][lbl] = slot["labels"].get(lbl, 0) + 1
        if lbl in {"unverifiable_cloud_occluded", "inconclusive"}:
            slot["unverifiable"] += 1
        else:
            slot["verifiable"] += 1

    # Hypothesis checks
    # H1: >= 85% of verifiable probable_wildfire >= 10 detections are confirmed wildfires
    h1_pool = [e for e in consolidated_events if e["pre_evidence_tier"] == "probable_wildfire" and e["detection_count"] >= 10]
    h1_ver = [e for e in h1_pool if e["final_phenomenon_label"] not in {"unverifiable_cloud_occluded", "inconclusive"}]
    h1_conf = [e for e in h1_ver if e["final_phenomenon_label"] == "wildfire"]
    h1_rate = (len(h1_conf) / len(h1_ver)) if h1_ver else 0.0

    # H2: 100% of volcanic_or_persistent_source (Villarrica) match volcanic activity
    h2_pool = [e for e in consolidated_events if e["pre_evidence_tier"] == "volcanic_or_persistent_source"]
    h2_volc = [e for e in h2_pool if e["final_phenomenon_label"] == "volcanic"]
    h2_rate = (len(h2_volc) / len(h2_pool)) if h2_pool else 0.0

    # H3: 1-2 detection events near localities have significant non-wildfire / false-positive rate
    h3_pool = [
        e for e in consolidated_events
        if e["detection_count"] <= 2 and float(e.get("nearest_locality_km", 999.0)) <= 6.0
    ]
    h3_ver = [e for e in h3_pool if e["final_phenomenon_label"] not in {"unverifiable_cloud_occluded", "inconclusive"}]
    h3_non_wf = [e for e in h3_ver if e["final_phenomenon_label"] != "wildfire"]
    h3_rate = (len(h3_non_wf) / len(h3_ver)) if h3_ver else 0.0

    # Overall wildfire precision on wildfire-predicted strata (probable + suspected)
    pred_wf = [
        e for e in verifiable
        if e["pre_evidence_tier"] in {"probable_wildfire", "suspected_wildfire"}
    ]
    true_wf = [e for e in pred_wf if e["final_phenomenon_label"] == "wildfire"]
    prec_wf = (len(true_wf) / len(pred_wf)) if pred_wf else 0.0

    # Area ratio: thermal_envelope_ha / s2_burned_area_ha and / reported_burned_ha
    s2_ratios = []
    rep_ratios = []
    for e in consolidated_events:
        env_ha = float(e["thermal_envelope_km2"]) * 100.0
        s2_ha = e.get("s2_burned_area_ha")
        rep_ha = e.get("reported_burned_ha")
        if s2_ha and float(s2_ha) > 0:
            s2_ratios.append({"event_id": e["event_id"], "env_ha": round(env_ha, 2), "s2_ha": float(s2_ha), "ratio_env_to_s2": round(env_ha / float(s2_ha), 3)})
        if rep_ha and float(rep_ha) > 0:
            rep_ratios.append({"event_id": e["event_id"], "env_ha": round(env_ha, 2), "reported_ha": float(rep_ha), "ratio_env_to_reported": round(env_ha / float(rep_ha), 3)})

    return {
        "total_sample_events": total,
        "verifiable_events": len(verifiable),
        "unverifiable_events": len(unverifiable),
        "verifiability_rate": round(len(verifiable) / total, 4) if total else 0.0,
        "stratum_breakdown": by_stratum,
        "conditional_wildfire_precision_probable_plus_suspected": {
            "true_wildfires": len(true_wf),
            "verifiable_predicted": len(pred_wf),
            "precision": round(prec_wf, 4),
            "wilson_95_ci": list(wilson_ci(len(true_wf), len(pred_wf))),
        },
        "hypotheses": {
            "H1_probable_ge10_confirmed_rate": {
                "confirmed": len(h1_conf),
                "verifiable": len(h1_ver),
                "total": len(h1_pool),
                "rate": round(h1_rate, 4),
                "wilson_95_ci": list(wilson_ci(len(h1_conf), len(h1_ver))),
                "passed": h1_rate >= 0.85,
            },
            "H2_villarrica_volcanic_rate": {
                "volcanic": len(h2_volc),
                "total": len(h2_pool),
                "rate": round(h2_rate, 4),
                "passed": h2_rate == 1.0,
            },
            "H3_small_periurban_non_wildfire_rate": {
                "non_wildfire": len(h3_non_wf),
                "verifiable": len(h3_ver),
                "total": len(h3_pool),
                "rate": round(h3_rate, 4),
                "wilson_95_ci": list(wilson_ci(len(h3_non_wf), len(h3_ver))),
            },
        },
        "envelope_vs_s2_area_ratios": s2_ratios,
        "envelope_vs_reported_area_ratios": rep_ratios,
    }
