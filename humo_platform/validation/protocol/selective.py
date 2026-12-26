"""Metrics for engines that may abstain. A hit rate is never reported without its coverage."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

import numpy as np

from .bounds import bounds
from .intervals import widest_ci


def selective_report(answered: Sequence[bool], correct: Sequence[Any], by: Mapping[str, Sequence[Any]], strata: Sequence[Any] | None = None, **kw: Any) -> dict[str, Any]:
    """Coverage and error among answered units. `correct` may be None (truth unknown): then the error is a range, not a number."""
    a = np.asarray(answered, bool)
    if not len(a) == len(correct):
        raise ValueError("answered and correct must have the same length")

    def one(m: np.ndarray) -> dict[str, Any]:
        k = np.flatnonzero(m & a)
        err = [None if correct[i] is None or correct[i] != correct[i] else not bool(correct[i]) for i in k]
        return {"units": int(m.sum()), "coverage": widest_ci(a[m].astype(float), {n: np.asarray(c)[m] for n, c in by.items()}, **kw),
                "error_among_answered": bounds(err, {n: np.asarray(c)[k] for n, c in by.items()}, **kw)}

    out = one(np.ones(len(a), bool))
    if strata is not None:
        s = np.asarray([str(x) for x in strata])
        out["by_stratum"] = {x: one(s == x) for x in sorted(set(s))}
    return out


def risk_coverage(score: Sequence[float], y: Sequence[Any]) -> dict[str, Any]:
    """Risk-coverage curve for "answer positive when score >= t" (risk = share of answers that are not positive in the reference).

    Ties are answered together. Unknown `y` counts as wrong in `risk_max` and as right in `risk_min`. `aurc_*` is the mean over
    units: lower is better; compare only on the same units.
    """
    s = np.asarray(score, float)
    if len(s) == 0 or len(s) != len(y) or not np.isfinite(s).all():
        raise ValueError("finite scores and one outcome per score are required")
    unk = np.array([v is None or v != v for v in y])
    bad = np.array([False if u else not bool(v) for v, u in zip(y, unk)])
    o = np.argsort(-s, kind="stable")
    n = np.arange(1, len(s) + 1)
    last = np.r_[s[o][1:] != s[o][:-1], True]
    lo, hi = np.cumsum(bad[o]) / n, np.cumsum(bad[o] | unk[o]) / n
    pos = np.searchsorted(np.flatnonzero(last), np.arange(len(s)))
    lo, hi = lo[last], hi[last]
    return {"threshold": s[o][last].tolist(), "coverage": (n[last] / len(s)).tolist(), "risk_min": lo.tolist(), "risk_max": hi.tolist(),
            "aurc_min": float(lo[pos].mean()), "aurc_max": float(hi[pos].mean())}
