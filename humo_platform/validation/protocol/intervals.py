"""Intervals for proportions, means and paired differences when units are clustered (site, complex, fire year).

Two intervals are computed and the wider one is reported: percentile bootstrap of clusters, and a linearised t interval with
G-1 degrees of freedom (on the logit scale for proportions). The bootstrap alone under-covers with few clusters.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

import numpy as np
from scipy.stats import t as student_t

from humo_platform.validation.metrics import wilson_ci

SEED, REPS, MIN_CLUSTERS = 20261225, 2000, 5


def cluster_ci(y: Sequence[float], clusters: Sequence[Any], weights: Sequence[float] | None = None, *, proportion: bool = True,
               level: float = 0.95, reps: int = REPS, seed: int = SEED) -> dict[str, Any]:
    """Weighted mean of `y` with cluster intervals. Missing outcomes are refused: use `bounds`, never drop them silently."""
    y, c = np.asarray(y, float), np.asarray(clusters)
    w = np.ones(len(y)) if weights is None else np.asarray(weights, float)
    if not len(y) == len(c) == len(w):
        raise ValueError("y, clusters and weights must have the same length")
    if not np.isfinite(y).all():
        raise ValueError("missing outcomes: use bounds()")
    if len(w) and not (np.isfinite(w).all() and (w > 0).all()):
        raise ValueError("weights must be positive")
    if proportion and not ((y >= 0) & (y <= 1)).all():
        raise ValueError("a proportion needs outcomes in [0, 1]")
    if len(y) == 0:
        return {"n": 0, "clusters": 0, "estimate": None, "ci": None, "method": "empty denominator"}
    _, g = np.unique(c, return_inverse=True)
    G = int(g.max()) + 1
    num, den = np.bincount(g, w * y, G), np.bincount(g, w, G)
    est = float(num.sum() / den.sum())
    out: dict[str, Any] = {"n": len(y), "clusters": G, "estimate": est}
    if G < MIN_CLUSTERS:
        return out | {"ci": None, "method": f"not reported: fewer than {MIN_CLUSTERS} clusters"}
    if y.min() == y.max():
        if proportion and y[0] in (0.0, 1.0):
            return out | {"ci": list(wilson_ci(G if y[0] else 0, G)), "method": "wilson on number of clusters (no variation)"}
        return out | {"ci": None, "method": "not reported: no variation"}
    a = (1 - level) / 2
    pick = np.random.default_rng(seed).integers(0, G, (reps, G))
    boot = np.percentile(num[pick].sum(1) / den[pick].sum(1), [100 * a, 100 * (1 - a)])
    se = float(np.sqrt(G / (G - 1) * ((num - est * den) ** 2).sum()) / den.sum())
    q = float(student_t.ppf(1 - a, G - 1))
    if proportion:
        s, l = se / (est * (1 - est)), np.log(est / (1 - est))
        lin = 1 / (1 + np.exp(-np.array([l - q * s, l + q * s])))
    else:
        lin = np.array([est - q * se, est + q * se])
    return out | {"ci": [float(min(boot[0], lin[0])), float(max(boot[1], lin[1]))], "ci_bootstrap": boot.tolist(), "ci_linearised_t": lin.tolist(),
                  "method": f"wider of cluster bootstrap ({reps}, seed {seed}) and linearised t"}


def widest_ci(y: Sequence[float], by: Mapping[str, Sequence[Any]], weights: Sequence[float] | None = None, **kw: Any) -> dict[str, Any]:
    """`cluster_ci` for each way of clustering; `ci` is the envelope. If one way has too few clusters it is listed in `not_covered`."""
    each = {k: cluster_ci(y, c, weights, **kw) for k, c in by.items()}
    ok = [e["ci"] for e in each.values() if e["ci"]]
    first = next(iter(each.values()))
    return {"n": first["n"], "estimate": first["estimate"], "ci": [min(c[0] for c in ok), max(c[1] for c in ok)] if ok else None,
            "by": each, "not_covered": [k for k, e in each.items() if e["ci"] is None]}


def decide(ci: Sequence[float] | None, threshold: float, direction: str) -> str:
    """Three-way rule: `pass` or `fail` only if the whole interval is on one side; otherwise `inconclusive`, which is not a pass."""
    if direction not in {"ge", "le"}:
        raise ValueError("direction must be 'ge' or 'le'")
    if ci is None or not np.isfinite(ci).all():
        return "inconclusive"
    lo, hi = ci
    if direction == "ge":
        return "pass" if lo >= threshold else "fail" if hi < threshold else "inconclusive"
    return "pass" if hi <= threshold else "fail" if lo > threshold else "inconclusive"
