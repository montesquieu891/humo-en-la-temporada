"""SYNTHETIC. Coverage of 95 % intervals for a proportion with clustered units: which one may the protocol trust?

Clusters: beta-binomial with intraclass correlation `icc`. Coverage must be near 0.95. Runs in about a minute.
"""
import json
from pathlib import Path

import numpy as np

from humo_platform.validation.metrics import wilson_ci
from humo_platform.validation.protocol import cluster_ci

rng, out = np.random.default_rng(20261225), []
for G in (6, 10, 20, 40):
    for m in (1, 5, 20):
        for p in (0.5, 0.85):
            for icc in (0.1, 0.4):
                hit, w, N = np.zeros(4), np.zeros(4), 400
                for _ in range(N):
                    # unequal clusters, like fire years: sizes from 1 to about 3m
                    n = 1 + rng.poisson(m - 1, G) * rng.integers(1, 3, G) if m > 1 else np.ones(G, int)
                    r = rng.beta(p * (1 - icc) / icc, (1 - p) * (1 - icc) / icc, G)
                    y = (rng.random(n.sum()) < np.repeat(r, n)).astype(float); c = np.repeat(np.arange(G), n)
                    e = cluster_ci(y, c, reps=300)
                    L = [wilson_ci(int(y.sum()), len(y)), e.get("ci_bootstrap", e["ci"]), e.get("ci_linearised_t", e["ci"]), e["ci"]]
                    for j, (a, b) in enumerate(L):
                        hit[j] += a <= p <= b; w[j] += b - a
                out.append({"clusters": G, "mean_size": m, "p": p, "icc": icc, **{k: round(float(h / N), 3) for k, h in zip(("wilson_events", "bootstrap", "linearised_t", "reported"), hit)}, "reported_width": round(float(w[3] / N), 2)})
Path(__file__).with_name("sim_intervals.json").write_text(json.dumps(out, indent=0))
import pandas as pd
d = pd.DataFrame(out); print(d.to_string()); print(d.groupby("clusters")[["wilson_events", "bootstrap", "linearised_t", "reported"]].agg(["mean", "min"]).round(3).to_string())
