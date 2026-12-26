"""SYNTHETIC FIRMS-like detections with a fixed seed. For speed and equivalence only: no fire statistics may be read from it.

`archive`: about 2,000 detections a year, so more detections means more years (the way the real archive grows).
`burst`: everything inside one 60-day season, the worst case for density.
"""
from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
import pandas as pd

SEED = 20261225
END = datetime(2022, 12, 31)
PASSES = (4 * 60 + 30, 5 * 60 + 40, 17 * 60 + 50, 19 * 60)  # UTC minutes, roughly VIIRS over Patagonia
LANDFILLS = ((-41.17, -71.35), (-43.05, -71.40), (-40.40, -71.10))
VILLARRICA = (-39.420, -71.939)


def firms_frame(n: int, mode: str = "archive", seed: int = SEED) -> pd.DataFrame:
    """n unique rows: 70% growing fires, 15% permanent sources, 10% volcano, 5% isolated pixels."""
    rng = np.random.default_rng(seed)
    days = 60 if mode == "burst" else max(60, round(n / 2000 * 365))
    lat, lon, day, typ = [], [], [], []

    def put(la, lo, d, t):
        lat.append(la); lon.append(lo); day.append(d); typ.append(np.full(len(la), t))

    left = int(n * 0.70)
    while left > 0:
        size = min(left, int(rng.pareto(1.1) * 15) + 1, 4000)
        span = 1 + min(20.0, size ** 0.5 / 2)
        age = np.sort(rng.random(size)) * span
        reach = 0.3 + 0.9 * age ** 0.7 * min(1.0, size / 200) ** 0.5  # km from ignition
        a = rng.random(size) * 2 * np.pi
        c = (rng.uniform(-44, -40.8), rng.uniform(-71.9, -70.8))
        put(c[0] + reach * np.sin(a) / 111, c[1] + reach * np.cos(a) / 82, rng.uniform(0, days - 21) + age, 0)
        left -= size
    m = int(n * 0.15)
    s = np.array(LANDFILLS)[rng.integers(0, len(LANDFILLS), m)] + rng.normal(0, 0.002, (m, 2))
    put(s[:, 0], s[:, 1], rng.uniform(0, days, m), 0)
    m = int(n * 0.10)
    v = np.array(VILLARRICA) + rng.normal(0, 0.004, (m, 2))
    put(v[:, 0], v[:, 1], rng.uniform(0, days, m), 1)
    m = n - sum(map(len, lat))
    put(rng.uniform(-44, -40.8, m), rng.uniform(-71.9, -70.8, m), rng.uniform(0, days, m), 0)

    lat, lon, day, typ = (np.concatenate(x) for x in (lat, lon, day, typ))
    minute = np.array(PASSES)[rng.integers(0, len(PASSES), n)] + rng.integers(0, 3, n) * 6
    start = END - timedelta(days=days)
    df = pd.DataFrame({
        "latitude": lat.round(5), "longitude": lon.round(5), "bright_ti4": rng.uniform(300, 367, n).round(1),
        "scan": rng.uniform(0.32, 0.78, n).round(2), "track": rng.uniform(0.36, 0.78, n).round(2),
        "acq_date": [(start + timedelta(days=int(d))).strftime("%Y-%m-%d") for d in day],
        "acq_time": minute // 60 * 100 + minute % 60, "satellite": "N", "instrument": "VIIRS",
        "confidence": rng.choice(["l", "n", "h"], n, p=[0.1, 0.8, 0.1]), "version": "2",
        "bright_ti5": rng.uniform(270, 310, n).round(1), "frp": rng.gamma(1.0, 8.0, n).round(2),
        "daynight": np.where(minute < 12 * 60, "N", "D"), "type": typ.astype(int),
    })
    # A repeated position and time would be an exact duplicate: move it by 1e-5 degrees until unique.
    key = ["latitude", "longitude", "acq_date", "acq_time"]
    while (dup := df.duplicated(key)).any():
        df.loc[dup, "latitude"] = (df.loc[dup, "latitude"] + 1e-5).round(5)
    return df.sample(frac=1.0, random_state=seed).reset_index(drop=True)
