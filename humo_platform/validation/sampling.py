"""Probability sample and spatial independence units for external validation (HUMO v1.3.1)."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from humo_platform.engine.geo import haversine_km

SAMPLE_SEED = 20261225
SAMPLE_SIZE = 40
MIN_PER_STRATUM = 3
NEAR_LOCALITY_KM = 5.0
SITE_KM = 5.0


def assign_sites(lats: list[float], lons: list[float], max_km: float = SITE_KM) -> list[int]:
    """Connected components of centroids closer than ``max_km`` (single linkage). Same site = not independent."""
    n = len(lats)
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(n):
        for j in range(i + 1, n):
            if haversine_km(lats[i], lons[i], lats[j], lons[j]) <= max_km:
                parent[find(j)] = find(i)
    roots: dict[int, int] = {}
    return [roots.setdefault(find(i), len(roots)) for i in range(n)]


def stratum(tier: str, nearest_locality_km: float) -> str:
    t = tier if tier in {"probable_wildfire", "suspected_wildfire", "thermal_detection"} else "other"
    return f"{t}|{'near' if nearest_locality_km <= NEAR_LOCALITY_KM else 'far'}"


def allocate(sizes: dict[str, int], n: int = SAMPLE_SIZE, minimum: int = MIN_PER_STRATUM) -> dict[str, int]:
    """Minimum per stratum (or all of it), remainder proportional to what is left (largest remainders)."""
    alloc = {k: min(v, minimum) for k, v in sizes.items()}
    left = {k: sizes[k] - alloc[k] for k in sizes}
    rest = min(n - sum(alloc.values()), sum(left.values()))
    if rest <= 0:
        return alloc
    quota = {k: rest * v / sum(left.values()) for k, v in left.items()}
    for k in quota:
        alloc[k] += math.floor(quota[k])
    short = rest - sum(math.floor(q) for q in quota.values())
    for k in sorted(quota, key=lambda k: (-(quota[k] % 1), k))[:short]:
        alloc[k] += 1
    return alloc


def draw_prospective_sample(frame: pd.DataFrame, n: int = SAMPLE_SIZE, seed: int = SAMPLE_SEED) -> pd.DataFrame:
    """Stratified simple random sample without replacement, with inclusion probabilities. No substitutions."""
    f = frame.sort_values("event_id").reset_index(drop=True).copy()
    f["stratum"] = [stratum(t, k) for t, k in zip(f["evidence_tier"], f["nearest_locality_km"])]
    sizes = f["stratum"].value_counts().to_dict()
    alloc = allocate(sizes, n)
    rng = np.random.default_rng(seed)
    parts: list[Any] = []
    for s in sorted(sizes):
        g = f[f["stratum"] == s]
        pick = g.iloc[np.sort(rng.choice(len(g), alloc[s], replace=False))].copy()
        pick["inclusion_probability"] = alloc[s] / sizes[s]
        parts.append(pick)
    return pd.concat(parts).sort_values("event_id").reset_index(drop=True)
