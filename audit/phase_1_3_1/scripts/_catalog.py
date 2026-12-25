"""Shared read-only access to the frozen v1.1.1 catalogue."""
from pathlib import Path
import geopandas as gpd, pandas as pd

ROOT = Path("data/platform")
OUT = ROOT / "validation/v1_3_1"


def events():
    g = gpd.read_parquet(ROOT / "derived/v1.1.1/fire_events.parquet")
    g = g[g.lifecycle_status != "merged"].copy()
    for c in ("first_seen_utc", "last_seen_utc"):
        g[c] = pd.to_datetime(g[c], utc=True)
    return g


def detections():
    d = pd.read_parquet(ROOT / "derived/v1.1.1/detections.parquet", columns=["detection_uid", "longitude", "latitude", "acq_datetime_utc"])
    l = pd.read_parquet(ROOT / "derived/v1.1.1/event_detection_links.parquet", columns=["detection_uid", "current_event_id"])
    d = d.merge(l, on="detection_uid").rename(columns={"current_event_id": "event_id"})
    d["acq_datetime_utc"] = pd.to_datetime(d.acq_datetime_utc, utc=True)
    return d
