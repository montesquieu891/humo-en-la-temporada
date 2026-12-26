"""Calibration of a probability for a well-defined, fully observed outcome (e.g. "matches a mapped fire >= 10 ha")."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

import numpy as np

from .intervals import SEED, widest_ci


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def recalibration(p: np.ndarray, y: np.ndarray, ridge: float = 1e-3) -> tuple[float, float] | None:
    """Intercept and slope of logit(y) on logit(p) (ideal: 0 and 1). A tiny ridge keeps separated samples finite. None if one class."""
    if y.min() == y.max():
        return None
    X, b0 = np.c_[np.ones(len(p)), _logit(p)], np.array([0.0, 1.0])

    def loss(b: np.ndarray) -> float:
        z = X @ b
        return float((np.logaddexp(0, z) - y * z).sum() + ridge / 2 * ((b - b0) ** 2).sum())

    b, L = b0, loss(b0)
    for _ in range(100):
        mu = 1 / (1 + np.exp(-np.clip(X @ b, -35, 35)))
        g = X.T @ (mu - y) + ridge * (b - b0)
        step = np.linalg.solve((X * (mu * (1 - mu))[:, None]).T @ X + ridge * np.eye(2), g)
        k = 1.0
        while loss(b - k * step) > L and k > 1e-8:  # plain Newton diverges when p is overconfident
            k /= 2
        b, new = b - k * step, loss(b - k * step)
        if L - new < 1e-10:
            break
        L = new
    return float(b[0]), float(b[1])


def calibration_report(p: Sequence[float], y: Sequence[float], by: Mapping[str, Sequence[Any]], reference: float | Sequence[float],
                       edges: Sequence[float] = (0, .05, .1, .25, .5, .75, 1), reps: int = 500, seed: int = SEED) -> dict[str, Any]:
    """Brier score, paired difference against `reference`, reliability table and recalibration, all with cluster intervals.

    `reference` is a base rate fixed BEFORE seeing `y` (e.g. from DEV) or another model's probabilities on the same rows.
    """
    p, y = np.asarray(p, float), np.asarray(y, float)
    if len(p) == 0 or not np.isin(y, (0, 1)).all() or not ((p >= 0) & (p <= 1)).all():
        raise ValueError("p in [0, 1] and fully observed binary y are required")
    d = (p - y) ** 2 - (np.asarray(reference, float) - y) ** 2
    b = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, len(edges) - 2)
    rel = []
    for k in range(len(edges) - 1):
        m = b == k
        if m.any():
            r = widest_ci(y[m], {n: np.asarray(c)[m] for n, c in by.items()})
            rel.append({"bin": [edges[k], edges[k + 1]], "n": int(m.sum()), "mean_p": float(p[m].mean()), "observed": r["estimate"], "ci": r["ci"]})
    fit, rec = recalibration(p, y), {}
    for name, c in by.items():
        _, g = np.unique(np.asarray(c), return_inverse=True)
        idx = [np.flatnonzero(g == k) for k in range(g.max() + 1)]
        rng, L = np.random.default_rng(seed), []
        for _ in range(reps if len(idx) >= 5 else 0):
            s = np.concatenate([idx[k] for k in rng.integers(0, len(idx), len(idx))])
            f = recalibration(p[s], y[s])
            L += [f] if f else []
        rec[name] = {n: np.percentile(np.array(L)[:, j], [2.5, 97.5]).tolist() for j, n in enumerate(("intercept", "slope"))} if len(L) > 100 else None
    return {"n": len(p), "events": int(y.sum()), "mean_p": float(p.mean()), "observed": float(y.mean()), "brier": float(((p - y) ** 2).mean()),
            "brier_diff_vs_reference": widest_ci(d, by, proportion=False), "reliability": rel,
            "recalibration": {"intercept": fit[0], "slope": fit[1]} if fit else None, "recalibration_ci": rec}
