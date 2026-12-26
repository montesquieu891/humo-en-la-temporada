"""Causal heat history of a site: distinct months with detections nearby BEFORE the event. It annotates; it never discards.

Rule and threshold: experiment E3 (research/autonomous_engine_recovery), selected on 2012-2016 and checked on 2016-2022,
where it flagged 0 of 30 reference-fire events (95% upper bound 11%). Calibrated with VIIRS S-NPP only.
"""
from __future__ import annotations

from typing import Iterable, Sequence

import numpy as np

from humo_platform.engine.geo import haversine_vec_km
from humo_platform.time_utils import ensure_utc

RULE_VERSION = "site-history-1"
RADIUS_KM = 1.0
WINDOW_DAYS = 36 * 30.44
LAG_DAYS = 30.0
MIN_MONTHS = 3
DAY = 86400.0


class SiteHistory:
    """Index of active detections. A short archive is reported as insufficient, never as a clean site."""

    def __init__(self, detections: Iterable[object]) -> None:
        dets = [d for d in detections if getattr(d, "superseded_by", None) is None]
        times = [ensure_utc(d.acq_datetime_utc) for d in dets]
        ts = np.array([t.timestamp() for t in times], dtype=float)
        order = np.argsort(ts, kind="stable")
        self._ts = ts[order]
        self._lat = np.array([float(d.latitude) for d in dets], dtype=float)[order]
        self._lon = np.array([float(d.longitude) for d in dets], dtype=float)[order]
        self._month = np.array([t.year * 12 + t.month for t in times], dtype=int)[order]

    def at(self, lat: float, lon: float, first_seen_utc) -> dict:
        t0 = ensure_utc(first_seen_utc).timestamp()
        end, start = t0 - LAG_DAYS * DAY, t0 - (LAG_DAYS + WINDOW_DAYS) * DAY
        i, j = np.searchsorted(self._ts, [start, end], side="left")
        months: Sequence[int] = ()
        if j > i:
            near = haversine_vec_km(lat, lon, self._lat[i:j], self._lon[i:j]) <= RADIUS_KM
            months = np.unique(self._month[i:j][near])
        covered = max(0.0, end - max(start, self._ts[0])) / DAY if len(self._ts) else 0.0
        status = "recurrent" if len(months) >= MIN_MONTHS else "not_recurrent" if covered >= WINDOW_DAYS - 1 else "insufficient_history"
        return {
            "rule_version": RULE_VERSION,
            "status": status,
            "distinct_months": int(len(months)),
            "min_months": MIN_MONTHS,
            "radius_km": RADIUS_KM,
            "window_months": 36,
            "archive_days_before_event": round(covered, 1),
            "basis": "ingested_detections_only",
        }
