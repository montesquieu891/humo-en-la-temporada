"""MODIS MCD64A1 v6.1 Burned Area cross-check via Microsoft Planetary Computer STAC."""
from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import Any

import numpy as np
import rasterio
from rasterio.warp import transform_bounds
from rasterio.windows import from_bounds
import requests
from shapely.geometry.base import BaseGeometry

PC_STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
PC_SAS_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token/modis-64A1-061"


def verify_event_mcd64a1(
    event_id: str,
    event_geom_wgs84: BaseGeometry,
    centroid_lat: float,
    first_seen_utc: datetime,
    last_seen_utc: datetime,
) -> dict[str, Any]:
    """Check MODIS MCD64A1 Burn_Date (>0) within 1 km of the event thermal envelope."""
    if event_geom_wgs84.is_empty:
        return {"event_id": event_id, "status": "empty_geometry", "mcd64a1_burned_ha": 0.0, "burned_pixels": 0}

    minx, miny, maxx, maxy = event_geom_wgs84.bounds
    dlat = 1.5 / 111.195
    dlon = 1.5 / (111.320 * max(0.2, math.cos(math.radians(centroid_lat))))
    bbox = [minx - dlon, miny - dlat, maxx + dlon, maxy + dlat]

    start_m = first_seen_utc.replace(day=1)
    end_m = last_seen_utc + timedelta(days=32)
    dt_range = f"{start_m.strftime('%Y-%m-%dT00:00:00Z')}/{end_m.strftime('%Y-%m-%dT23:59:59Z')}"

    try:
        r_sas = requests.get(PC_SAS_URL, timeout=15)
        r_sas.raise_for_status()
        sas_token = r_sas.json()["token"]

        r_stac = requests.post(
            PC_STAC_URL,
            json={"collections": ["modis-64A1-061"], "bbox": bbox, "datetime": dt_range, "limit": 6},
            timeout=20,
        )
        r_stac.raise_for_status()
        items = r_stac.json().get("features", [])
    except Exception as exc:
        return {"event_id": event_id, "status": "fetch_error", "error": str(exc), "mcd64a1_burned_ha": 0.0, "burned_pixels": 0}

    if not items:
        return {"event_id": event_id, "status": "no_items", "mcd64a1_burned_ha": 0.0, "burned_pixels": 0}

    burned_coords_seen: set[tuple[int, int]] = set()
    px_ha = 21.4659  # nominal MODIS 463.31m sinusoidal pixel area in ha
    items_checked: list[str] = []
    env_opts = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "GDAL_HTTP_TIMEOUT": "25"}

    with rasterio.Env(**env_opts):
        for it in items:
            asset = it.get("assets", {}).get("Burn_Date")
            if not asset:
                continue
            href = asset["href"]
            sep = "&" if "?" in href else "?"
            signed_href = f"{href}{sep}{sas_token}"
            try:
                with rasterio.open(signed_href) as src:
                    l, b, r, t = transform_bounds("EPSG:4326", src.crs, *bbox)
                    l = max(l, src.bounds.left)
                    b = max(b, src.bounds.bottom)
                    r = min(r, src.bounds.right)
                    t = min(t, src.bounds.top)
                    if l >= r or b >= t:
                        continue
                    win = from_bounds(l, b, r, t, transform=src.transform).round_offsets().round_lengths()
                    if win.width < 1 or win.height < 1:
                        continue
                    arr = src.read(1, window=win)
                    px_ha = abs(src.transform.a * src.transform.e) / 10000.0
                    ys, xs = np.where(arr > 0)
                    for yy, xx in zip(ys, xs):
                        burned_coords_seen.add((int(win.row_off + yy), int(win.col_off + xx)))
                    items_checked.append(it["id"])
            except Exception:
                continue

    n_px = len(burned_coords_seen)
    return {
        "event_id": event_id,
        "status": "detected" if n_px > 0 else "not_detected",
        "items_checked": items_checked,
        "burned_pixels": n_px,
        "mcd64a1_burned_ha": round(n_px * px_ha, 2),
    }
