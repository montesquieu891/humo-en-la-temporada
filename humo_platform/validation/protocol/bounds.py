"""Partial identification: what can be said when some outcomes are unknown. Unresolved units always stay in the denominator."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

import numpy as np

from .intervals import widest_ci


def bounds(y: Sequence[Any], by: Mapping[str, Sequence[Any]], weights: Sequence[float] | None = None, delta: float | None = None, **kw: Any) -> dict[str, Any]:
    """Worst/best-case bounds of a proportion. `y`: True, False or None (unresolved).

    Without `delta` nothing is assumed about unresolved units. With `delta`, their rate is assumed to differ from the resolved
    rate by at most `delta`: that is an assumption to argue for, not a result. `ci` covers sampling error of both ends.
    """
    if len(y) == 0:
        return {"n": 0, "resolved": 0, "bounds": None, "ci": None}
    miss = np.array([v is None or (isinstance(v, float) and np.isnan(v)) for v in y])
    v = np.array([0.0 if m else float(bool(x)) for x, m in zip(y, miss)])
    w = np.ones(len(v)) if weights is None else np.asarray(weights, float)
    lo, hi = widest_ci(np.where(miss, 0.0, v), by, w, **kw), widest_ci(np.where(miss, 1.0, v), by, w, **kw)
    out: dict[str, Any] = {
        "n": len(v), "resolved": int((~miss).sum()), "unresolved_share": float(w[miss].sum() / w.sum()),
        "bounds": [lo["estimate"], hi["estimate"]], "ci": [lo["ci"][0], hi["ci"][1]] if lo["ci"] and hi["ci"] else None,
        "resolved_only": float((w * v)[~miss].sum() / w[~miss].sum()) if (~miss).any() else None,
        "resolved_only_warning": "assumes unresolved units are like resolved ones" if miss.any() else None,
    }
    if delta is not None:
        if out["resolved_only"] is None:
            raise ValueError("delta needs at least one resolved unit")
        u, r = out["unresolved_share"], out["resolved_only"]
        out["delta"], out["bounds_delta"] = delta, [(1 - u) * r + u * max(0.0, r - delta), (1 - u) * r + u * min(1.0, r + delta)]
    return out


def rogan_gladen(observed: Sequence[float], sensitivity: Sequence[float], false_positive: Sequence[float]) -> list[float] | None:
    """Range of true prevalence compatible with intervals for the observed rate, sensitivity and false-positive rate of an imperfect test.

    Interval arithmetic over the box, hence conservative. None if the test may be uninformative inside the box, or nothing is compatible.
    """
    if min(sensitivity) <= max(false_positive):
        return None
    v = [(p - f) / (s - f) for p in observed for s in sensitivity for f in false_positive]
    lo, hi = min(v), max(v)
    return None if hi < 0 or lo > 1 else [float(max(0.0, lo)), float(min(1.0, hi))]
