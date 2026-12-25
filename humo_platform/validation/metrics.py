"""Validation metrics v1.3.1: explicit denominators, site dependence and no pass/fail thresholds.

Input rows (one per sampled event): event_id, evidence_tier (thermal, before evidence), detection_count, first_seen_utc,
site_2km/site_5km/site_10km, inclusion_probability (or absent), documentary_label (fire | non_fire | conflicting | unverified),
s2_status, mcd_status.
"""
from __future__ import annotations

import math
from typing import Any, Callable

import numpy as np

PREDICTED_FIRE = {"probable_wildfire", "suspected_wildfire"}
S2_USABLE = {"burn_scar_detected", "no_scar_detected", "burn_scar_ambiguous_attribution", "scar_signal_not_robust"}
MCD_USABLE = {"burn_area_detected", "no_burned_area_detected"}
NOT_CALCULABLE = {
    "sensitivity_recall": "No reference universe of fires: undetected fires are unknown.",
    "false_negative_rate": "Complement of sensitivity: same missing denominator.",
    "specificity": "No reference universe of non-fire places and times.",
    "false_positive_rate": "Needs all true negatives as denominator. (1 - precision) is the false discovery rate, not the FPR.",
    "f1": "Combines precision and sensitivity.",
}


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Compute 95% Wilson score confidence interval for proportion k / n."""
    if n <= 0:
        return 0.0, 0.0
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)


Row = dict[str, Any]


def _proportion(
    rows: list[Row], hit: Callable[[Row], bool], site_key: str, weighted: bool, reps: int = 2000, seed: int = 131
) -> dict[str, Any]:
    """Proportion of `hit` among `rows` (rows ARE the denominator), with event Wilson and site-cluster bootstrap intervals."""
    n = len(rows)
    if n == 0:
        return {"k": 0, "n": 0, "estimate": None, "note": "empty denominator"}
    y = np.array([bool(hit(r)) for r in rows], dtype=float)
    w = np.array([1.0 / float(r["inclusion_probability"]) if weighted else 1.0 for r in rows])
    sites = np.array([r[site_key] for r in rows])
    uniq = np.unique(sites)
    est = float((w * y).sum() / w.sum())
    out: dict[str, Any] = {
        "k": int(y.sum()), "n": n, "sites": int(len(uniq)), "estimate": round(est, 4), "weighted": weighted,
        "unweighted_share": round(float(y.mean()), 4), "wilson_95_events": list(wilson_ci(int(y.sum()), n)),
    }
    if y.min() == y.max():
        out["ci_95_site"] = list(wilson_ci(len(uniq) if y[0] else 0, len(uniq)))
        out["ci_method"] = "wilson_n_sites (bootstrap degenerate)"
    elif len(uniq) < 5:
        out["ci_95_site"] = None
        out["ci_method"] = "not reported: fewer than 5 sites"
    else:
        num = np.array([(w * y)[sites == s].sum() for s in uniq])
        den = np.array([w[sites == s].sum() for s in uniq])
        pick = np.random.default_rng(seed).integers(0, len(uniq), size=(reps, len(uniq)))
        boot = num[pick].sum(axis=1) / den[pick].sum(axis=1)
        out["ci_95_site"] = [round(float(q), 4) for q in np.percentile(boot, [2.5, 97.5])]
        out["ci_method"] = f"site cluster bootstrap ({reps} reps, seed {seed})"
    return out


def _s2(r: Row) -> bool:
    return r["s2_status"] == "burn_scar_detected"


def _mcd(r: Row) -> bool:
    return r["mcd_status"] == "burn_area_detected"


def _count(rows: list[Row], key: Callable[[Row], Any]) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in rows:
        out[str(key(r))] = out.get(str(key(r)), 0) + 1
    return dict(sorted(out.items()))


def documentary_precision(rows: list[Row], site_key: str = "site_5km", weighted: bool = False) -> dict[str, Any]:
    """fire / (fire + non_fire) among events predicted as fire. Conditional on a verified document existing."""
    pred = [r for r in rows if r["evidence_tier"] in PREDICTED_FIRE]
    known = [r for r in pred if r["documentary_label"] in {"fire", "non_fire"}]
    fire = sum(r["documentary_label"] == "fire" for r in pred)
    non = sum(r["documentary_label"] == "non_fire" for r in pred)
    res = _proportion(known, lambda r: r["documentary_label"] == "fire", site_key, weighted)
    res.update(
        predicted_events=len(pred), labels=_count(pred, lambda r: r["documentary_label"]), without_label=len(pred) - len(known),
        bounds_all_predicted=[round(fire / len(pred), 4), round((len(pred) - non) / len(pred), 4)] if pred else None,
        caveat="Events with a document are larger and better known: not an estimate for the whole catalogue.",
    )
    return res


def compute_validation_report(rows: list[Row], sample: str, weighted: bool = False, site_key: str = "site_5km") -> dict[str, Any]:
    if weighted and any(not r.get("inclusion_probability") for r in rows):
        raise ValueError("A weighted report needs inclusion_probability for every event.")

    def prop(sub: list[Row], hit: Callable[[Row], bool], key: str = site_key) -> dict[str, Any]:
        return _proportion(sub, hit, key, weighted)

    def usable(r: Row) -> bool:
        return r["s2_status"] in S2_USABLE or r["mcd_status"] in MCD_USABLE

    def corroborated(r: Row) -> bool:
        return _s2(r) or _mcd(r)

    def conclusive(r: Row) -> bool:
        return r["documentary_label"] in {"fire", "non_fire"} or corroborated(r)

    def block(sub: list[Row]) -> dict[str, Any]:
        return {
            "events": len(sub), "sites": len({r[site_key] for r in sub}),
            "satellite_corroboration": prop([r for r in sub if usable(r)], corroborated),
            "sentinel2_corroboration": prop([r for r in sub if r["s2_status"] in S2_USABLE], _s2),
            "documentary_labels": _count(sub, lambda r: r["documentary_label"]),
        }

    def by(key: Callable[[Row], Any]) -> dict[str, Any]:
        return {k: block([r for r in rows if str(key(r)) == k]) for k in sorted({str(key(r)) for r in rows})}

    def season(r: Row) -> str:
        y, m = int(str(r["first_seen_utc"])[:4]), int(str(r["first_seen_utc"])[5:7])
        return f"{y}-{(y + 1) % 100:02d}" if m >= 7 else f"{y - 1}-{y % 100:02d}"

    ge10 = [r for r in rows if r["evidence_tier"] == "probable_wildfire" and int(r["detection_count"]) >= 10]
    volcanic = [r for r in rows if r["evidence_tier"] == "volcanic_or_persistent_source"]
    small = [r for r in rows if int(r["detection_count"]) <= 2]
    agreement = [r for r in rows if r["s2_status"] in S2_USABLE and r["mcd_status"] in MCD_USABLE]
    return {
        "sample": sample, "weighted": weighted, "events": len(rows), "sites": {k: len({r[k] for r in rows}) for k in ("site_2km", "site_5km", "site_10km")},
        "coverage": {
            "conclusive_any": prop(rows, conclusive),
            "sentinel2_usable": prop(rows, lambda r: r["s2_status"] in S2_USABLE),
            "mcd64a1_readable": prop(rows, lambda r: r["mcd_status"] in MCD_USABLE),
            "verified_document": prop(rows, lambda r: r["documentary_label"] in {"fire", "non_fire", "conflicting"}),
        },
        "satellite_corroboration_overall": block(rows),
        "satellite_corroboration_site_sensitivity": {k: prop([r for r in rows if usable(r)], corroborated, k) for k in ("site_2km", "site_5km", "site_10km")},
        "by_thermal_class": by(lambda r: r["evidence_tier"]),
        "by_locality_distance": by(lambda r: "near_le_5km" if float(r["nearest_locality_km"]) <= 5 else "far_gt_5km"),
        "by_season": by(season),
        "documentary_precision_probable_plus_suspected": documentary_precision(rows, site_key, weighted),
        "status_counts": {"s2": _count(rows, lambda r: r["s2_status"]), "mcd64a1": _count(rows, lambda r: r["mcd_status"]), "documentary": _count(rows, lambda r: r["documentary_label"])},
        "s2_vs_mcd64a1": _count(agreement, lambda r: f"s2_{'yes' if _s2(r) else 'no'}|mcd_{'yes' if _mcd(r) else 'no'}"),
        "exploratory_hypotheses": {
            "note": "Descriptive only: no pass/fail. H1 and H2 were written before the results; the sample was not random and the 6 km cut of H3 was post hoc.",
            "H1_probable_ge10": block(ge10),
            "H2_volcanic_class": block(volcanic),
            "H3_le2_detections_no_distance_cut": block(small),
        },
        "not_calculable": NOT_CALCULABLE,
    }
