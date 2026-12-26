"""Sample size by simulation of the actual decision rule, with clustering and unresolved units. Inputs are assumptions, not data."""
from __future__ import annotations

from typing import Any

import numpy as np

from .intervals import SEED, decide


def _ci(k: np.ndarray, m: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Linearised logit-t interval for many simulated samples at once; rows = samples, columns = clusters."""
    from scipy.stats import t
    G = k.shape[1]
    K, M = k.sum(1), m.sum(1)
    p = K / M
    se = np.sqrt(G / (G - 1) * ((k - p[:, None] * m) ** 2).sum(1)) / M
    q = np.clip(p, 1e-9, 1 - 1e-9)
    l, h = np.log(q / (1 - q)), t.ppf(.975, G - 1) * se / (q * (1 - q))
    lo, hi = 1 / (1 + np.exp(-(l - h))), 1 / (1 + np.exp(-(l + h)))
    z = 1.96 ** 2 / G
    flat = (K == 0) | (K == M)  # Wilson on clusters
    return np.where(flat, np.where(K == 0, 0, 1 / (1 + z)), lo), np.where(flat, np.where(K == 0, z / (1 + z), 1), hi)


def simulate_power(units: int, p: float, threshold: float, direction: str = "ge", *, cluster_size: float = 1.5, icc: float = 0.3, resolved: float = 1.0,
                   reps: int = 2000, seed: int = SEED) -> dict[str, Any]:
    """Probability of pass / fail / inconclusive when the true rate is `p`, `units` are sampled and a random share `resolved` gets an outcome.

    Beta-binomial clusters. Unresolved units enter through worst-case bounds, as in the protocol.
    """
    if not (0 < p < 1 and 0 <= icc < 1 and 0 < resolved <= 1 and cluster_size >= 1):
        raise ValueError("need 0<p<1, 0<=icc<1, 0<resolved<=1, cluster_size>=1")
    G = max(2, round(units / cluster_size))
    m = np.full(G, units // G); m[: units % G] += 1
    rng = np.random.default_rng(seed)
    r = np.full((reps, G), p) if icc == 0 else rng.beta(p * (1 - icc) / icc, (1 - p) * (1 - icc) / icc, (reps, G))
    M = np.broadcast_to(m, (reps, G))
    known = rng.binomial(M, resolved)
    k = rng.binomial(known, r)
    lo, hi = _ci(k, M)[0], _ci(k + M - known, M)[1]
    v = [decide(c, threshold, direction) for c in zip(lo, hi)] if G >= 5 else ["inconclusive"] * reps
    return {"units": units, "clusters": G, "median_width": float(np.median(hi - lo)), **{o: v.count(o) / reps for o in ("pass", "fail", "inconclusive")}}


def required_units(p: float, threshold: float, direction: str = "ge", power: float = 0.8, max_units: int = 2000, **kw: Any) -> int | None:
    """Smallest sample (grid of ~10 %) that passes with probability >= `power`. None: not reachable, e.g. too many unresolved units."""
    n = 10
    while n <= max_units:
        if simulate_power(n, p, threshold, direction, **kw)["pass"] >= power:
            return n
        n = max(n + 2, round(n * 1.1))
    return None
