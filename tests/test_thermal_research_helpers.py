"""Offline unit tests for thermal research causal-history helpers (no reserved data)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "research" / "swarm" / "thermal", ROOT / "research" / "autonomous_engine_recovery"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import landmarks  # noqa: E402
import site_stats  # noqa: E402


def test_site_stats_excludes_future_and_active_events_and_detections():
    """Past event stats and beyond_km must use only events ended before d0[k] and detections in [d0-WINDOW_D, d0)."""
    # Target event ev_target starts at day=200.0 (rec=3) at (0, 0)
    # Past event ev_past: ended at day=152 < 200, within 2 km and within WINDOW_D
    # Too-old event ev_old: started before 200 - WINDOW_D
    # Active-overlapping event ev_active: started at 190, ended at 205 (>= 200) -> must NOT count
    # Future event ev_future: started at 210 (> 200), huge n/frp and detections at (0, 0) -> must NOT leak
    events = pd.DataFrame(
        {
            "x": [0.0, 500.0, 200.0, 100.0, 0.0],
            "y": [0.0, 0.0, 0.0, 0.0, 0.0],
            "d0": [200.0, 150.0, 200.0 - site_stats.WINDOW_D - 10.0, 190.0, 210.0],
            "d1": [202.0, 152.0, 200.0 - site_stats.WINDOW_D - 8.0, 205.0, 212.0],
            "n": [5, 3, 50, 99, 999],
            "frp_max": [20.0, 12.0, 500.0, 800.0, 9999.0],
            "rec": [3, 0, 0, 0, 0],
            "nonveg": [0.0, 0.0, 0.0, 0.0, 0.0],
            "ref": [False, False, False, False, False],
            "t0": pd.to_datetime(["2020-07-19", "2020-05-30", "2017-01-01", "2020-07-09", "2020-07-29"], utc=True),
            "lat": [-39.0] * 5,
            "lon": [-71.0] * 5,
        },
        index=["ev_target", "ev_past", "ev_old", "ev_active", "ev_future"],
    )

    # Detections sorted by day (as required by np.searchsorted in site_stats.stats)
    # ev_past detections are at x=3000 (3 km from ev_target at x=0) so beyond_km must be 3.0 km
    # ev_future detection is at x=0 (0 km from ev_target) -> if leaked, beyond_km would drop to 0!
    det = pd.DataFrame(
        {
            "x": [3000.0, 3000.0, 0.0, 0.0, 0.0],
            "y": [0.0, 0.0, 0.0, 0.0, 0.0],
            "day": [200.0 - site_stats.WINDOW_D - 9.0, 150.0, 200.0, 201.0, 210.0],
        }
    )
    lab = np.array(["ev_old", "ev_past", "ev_target", "ev_target", "ev_future"])

    out = site_stats.stats(events, det, lab, site_km=2.0, min_months=3)
    assert list(out.index) == ["ev_target"]
    row = out.loc["ev_target"]
    assert row["m"] == 1
    assert row["n_past_max"] == 3
    assert row["frp_past_max"] == 12.0
    assert row["n_beyond"] == 2
    assert np.isclose(row["beyond_km"], 3.0)


def test_landmarks_table_is_causal_across_horizons(monkeypatch):
    """landmarks.table() must not leak future detections or future merges before T = t0 + h/24."""
    # Fragment f1 starts at day=10.0; f2 starts at 10.1 (merges into f1 at +12h = 10.5)
    # f3 starts at 10.2 (merges into f1 at +48h = 12.0, with detection at +60h = 12.5)
    det = pd.DataFrame(
        {
            "day": [10.0, 10.1, 10.2, 11.5, 12.5],
            "frp": [5.0, 10.0, 15.0, 99.0, 500.0],
        }
    )
    links = pd.DataFrame(
        {
            "i": [0, 1, 2, 3, 4],
            "frag": ["f1", "f2", "f3", "f2", "f3"],
            "event": ["e1", "e1", "e1", "e1", "e1"],
        }
    )
    merges = pd.DataFrame(
        {
            "child": ["f2", "f3"],
            "parent": ["f1", "f1"],
            "at": pd.Timestamp("2020-01-11T12:00:00Z") + pd.to_timedelta([0, 36], unit="h"),
        }
    )
    # Align merge timestamps to day=10.5 and day=12.0
    merges["at"] = pd.to_datetime([10.5 * 86400e9, 12.0 * 86400e9], unit="ns", utc=True)

    ev = pd.DataFrame(
        {
            "x": [0.0],
            "y": [0.0],
            "ref": [False],
            "rec": [0],
            "nonveg": [0.0],
            "in_area": [True],
            "split": ["DEV"],
            "complex_id": ["c1"],
            "t0": [pd.Timestamp("2020-01-01T00:00:00Z")],
            "n": [5],
        },
        index=["e1"],
    )

    monkeypatch.setattr(landmarks, "firms", lambda *a, **kw: det)
    monkeypatch.setattr(landmarks, "replay", lambda: (links, merges))
    monkeypatch.setattr(landmarks, "argentina", lambda: ev)

    tbl = landmarks.table()
    f1 = tbl[tbl["frag"] == "f1"].set_index("h")
    # At h=6 (T=10.25): f2 not merged yet -> n=1, frp_max=5.0
    assert (f1.loc[6, "n"], f1.loc[6, "frp_max"]) == (1, 5.0)
    # At h=12 (T=10.50): f2 merged, its day=11.5 det not yet seen -> n=2, frp_max=10.0
    assert (f1.loc[12, "n"], f1.loc[12, "frp_max"]) == (2, 10.0)
    # At h=24 (T=11.00): still n=2, frp_max=10.0
    assert (f1.loc[24, "n"], f1.loc[24, "frp_max"]) == (2, 10.0)
    # At h=48 (T=12.00): f2's 11.5 det seen, f3 merged at 12.0, f3's 12.5 det not yet seen -> n=4, frp_max=99.0
    assert (f1.loc[48, "n"], f1.loc[48, "frp_max"]) == (4, 99.0)
    # At h=72 (T=13.00): all 5 detections seen -> n=5, frp_max=500.0
    assert (f1.loc[72, "n"], f1.loc[72, "frp_max"]) == (5, 500.0)

    # Absorbed fragments must not appear after their merge time
    f2_horizons = set(tbl[tbl["frag"] == "f2"]["h"])
    assert 6 in f2_horizons and 12 not in f2_horizons
