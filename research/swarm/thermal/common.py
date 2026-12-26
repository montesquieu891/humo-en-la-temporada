"""Shared helpers for the T02 experiments. Reads the pre-catalogue lab data (2012-01-20..2022-12-31) through its guard; writes only
to T02_CACHE (scratch) and to research/swarm/thermal/results (aggregates; no reference geometry, no per-fire rows)."""
import hashlib, json, os, tempfile
from pathlib import Path

import numpy as np, pandas as pd

from lab.data import AOI, DATA, SEED, firms, season
from lab.cluster import _cc
from lab.events import argentina, chile

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
CACHE = Path(os.environ.get("T02_CACHE") or Path(tempfile.gettempdir()) / "humo_thermal_cache")
FROZEN = json.loads((HERE.parents[1] / "autonomous_engine_recovery/results/frozen_config.json").read_text(encoding="utf-8"))
A, B = FROZEN["signal_model"]["intercept"], FROZEN["signal_model"]["coef_log10_n"]
expit = lambda z: 1 / (1 + np.exp(-z))
logit = lambda p: np.log(p / (1 - p))
p_frozen = lambda n: expit(A + B * np.log10(n))


def units(e, km=5):
    """Independent units: events within 5 km (any date) or sharing a fire complex."""
    from scipy.spatial import cKDTree
    p = cKDTree(e[["x", "y"]].to_numpy()).query_pairs(km * 1000, output_type="ndarray")
    i, j = list(p[:, 0]), list(p[:, 1])
    if "complex_id" in e:
        for _, k in pd.Series(np.arange(len(e))).groupby(e.complex_id.to_numpy()):
            i += [k.iloc[0]] * (len(k) - 1); j += list(k.iloc[1:])
    return _cc(len(e), np.array(i, int), np.array(j, int))


def boot_by(stat, unit, n=2000, seed=SEED, level=.95):
    """Percentile interval of stat(row indices) resampling whole units; None with fewer than 5 units."""
    u, inv = np.unique(unit, return_inverse=True)
    if len(u) < 5:
        return None
    idx = [np.flatnonzero(inv == k) for k in range(len(u))]
    rng = np.random.default_rng(seed)
    v = [stat(np.concatenate([idx[k] for k in rng.integers(0, len(u), len(u))])) for _ in range(n)]
    a = (1 - level) / 2 * 100
    return [round(float(q), 4) for q in np.nanpercentile(np.array(v, float), [a, 100 - a])]


def widest(stat, unit, year, **k):
    """Both bootstraps (unit, fire year) and the wider one, as T08 asks."""
    c = {"unit": boot_by(stat, unit, **k), "year": boot_by(stat, year, **k)}
    ok = {a: b for a, b in c.items() if b}
    c["used"] = max(ok, key=lambda a: ok[a][1] - ok[a][0]) if ok else None
    c["ci"] = ok[c["used"]] if ok else None
    return c


def irls(X, y, ridge=1e-6, offset=0.0):
    """Logistic regression by Newton; X without constant. Returns [intercept, coefs]."""
    Z = np.c_[np.ones(len(y)), X] if X is not None else np.ones((len(y), 1))
    b = np.zeros(Z.shape[1])
    for _ in range(60):
        p = expit(np.clip(Z @ b + offset, -30, 30)); W = p * (1 - p) + 1e-9
        s = np.linalg.solve(Z.T @ (Z * W[:, None]) + ridge * np.eye(Z.shape[1]), Z.T @ (y - p) - ridge * b)
        b += np.clip(s, -5, 5)
        if np.abs(s).max() < 1e-9:
            break
    return b


def save(name, obj):
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    print(json.dumps(obj, indent=1, ensure_ascii=False, default=float))


def input_hashes():
    f = {"firms": DATA / "cache" / ("viirs-snpp_" + "_".join(map(str, AOI)) + ".parquet"), "events": DATA / "cache" / "events_arg.parquet", "links": DATA / "cache" / "a0_links.parquet"}
    return {k: hashlib.sha256(v.read_bytes()).hexdigest()[:16] for k, v in f.items()}
