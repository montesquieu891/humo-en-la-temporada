"""MODIS MCD64A1 v6.1 burned-area evidence via Microsoft Planetary Computer (HUMO v1.3.1).

Phase 1.3 appended a collection-level SAS token that the storage account rejects (HTTP 403), swallowed the error and
reported "not_detected". Here every asset is signed individually and every failure keeps its own status: a technical
failure can never read as absence of burned area.

MCD64A1 pixels cover 21.5 ha, so a missing detection says nothing about small fires: only ``burn_area_detected``
carries evidence.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Optional

import numpy as np
import rasterio
import rasterio.features
import requests
from pyproj import CRS, Transformer
from rasterio.windows import from_bounds
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform as shp_transform

PC_STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
PC_SIGN_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/sign"
COLLECTION = "modis-64A1-061"
PRODUCT_DOI = "10.5067/MODIS/MCD64A1.061"
DATE_TOLERANCE_DAYS = 8
BUFFER_M = 463.3127
MAX_MISSING_SHARE = 0.5
GDAL_ENV = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "GDAL_HTTP_TIMEOUT": "30", "GDAL_HTTP_MAX_RETRY": "3", "GDAL_HTTP_RETRY_DELAY": "1"}
STATUSES = (
    "no_items_found", "asset_access_denied", "network_error", "invalid_asset",
    "no_burned_area_detected", "burn_area_detected", "inconclusive",
)
_FAILURES = ("asset_access_denied", "network_error", "invalid_asset")


class AssetError(RuntimeError):
    def __init__(self, status: str, detail: str) -> None:
        super().__init__(detail)
        self.status = status


def classify_failure(exc: Exception) -> str:
    """Map an access exception to an explicit status."""
    if isinstance(exc, AssetError):
        return exc.status
    code: Optional[int] = None
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        code = exc.response.status_code
    elif m := re.search(r"(?:HTTP response code|response_code|HTTP error code)\D{0,4}(\d{3})", str(exc)):
        code = int(m.group(1))
    if code in (401, 403):
        return "asset_access_denied"
    if code == 404:
        return "invalid_asset"
    if code is not None or isinstance(exc, requests.RequestException):
        return "network_error"
    if re.search(r"curl|timed? ?out|resolve host|connection|network", str(exc), re.I):
        return "network_error"
    return "invalid_asset"


def sign_href(href: str) -> str:
    """Asset-level signature. The signed URL holds a temporary token: never store or log it."""
    r = requests.get(PC_SIGN_URL, params={"href": href}, timeout=30)
    r.raise_for_status()
    return r.json()["href"]


def tile_of(item_id: str) -> str:
    m = re.search(r"\.(h\d{2}v\d{2})\.", item_id)
    if not m:
        raise AssetError("invalid_asset", f"no MODIS tile in item id {item_id}")
    return m.group(1)


def search_items(bbox: list[float], start: datetime, end: datetime) -> list[dict[str, Any]]:
    r = requests.post(
        PC_STAC_URL, timeout=40,
        json={"collections": [COLLECTION], "bbox": bbox, "limit": 100, "datetime": f"{start:%Y-%m-%dT00:00:00Z}/{end:%Y-%m-%dT23:59:59Z}"},
    )
    r.raise_for_status()
    return r.json().get("features", [])


def read_item(item: dict[str, Any], geom_wgs84: BaseGeometry, signer: Callable[[str], str] = sign_href) -> dict[str, Any]:
    """Burn_Date values of the pixels touching the geometry, in the native sinusoidal grid (no resampling)."""
    asset = item.get("assets", {}).get("Burn_Date")
    if not asset:
        raise AssetError("invalid_asset", "item has no Burn_Date asset")
    with rasterio.Env(**GDAL_ENV), rasterio.open(signer(asset["href"])) as src:
        if src.crs is None or "sinusoidal" not in src.crs.to_wkt().lower() or abs(src.transform.a - 463.3127) > 0.01:
            raise AssetError("invalid_asset", "unexpected CRS or pixel size")
        to_src = Transformer.from_crs(4326, CRS.from_wkt(src.crs.to_wkt()), always_xy=True).transform
        g = shp_transform(to_src, geom_wgs84)
        x0, y0, x1, y1 = g.bounds
        b = src.bounds
        if x1 <= b.left or x0 >= b.right or y1 <= b.bottom or y0 >= b.top:
            return {"rows": np.array([], int), "cols": np.array([], int), "values": np.array([], int), "px_ha": 0.0}
        win = from_bounds(max(x0, b.left), max(y0, b.bottom), min(x1, b.right), min(y1, b.top), src.transform)
        r_a, r_b = int(np.floor(win.row_off)), int(np.ceil(win.row_off + win.height))
        c_a, c_b = int(np.floor(win.col_off)), int(np.ceil(win.col_off + win.width))
        win = rasterio.windows.Window(c_a, r_a, max(c_b - c_a, 1), max(r_b - r_a, 1))
        arr = src.read(1, window=win)
        inside = rasterio.features.rasterize([(g, 1)], out_shape=arr.shape, transform=src.window_transform(win), all_touched=True, dtype=np.uint8) > 0
        rr, cc = np.where(inside)
        return {"rows": rr + r_a, "cols": cc + c_a, "values": arr[rr, cc].astype(int), "px_ha": abs(src.transform.a * src.transform.e) / 1e4}


def summarise(
    reads: list[tuple[str, int, dict[str, Any]]], failures: list[str], n_items: int, first: date, last: date,
    months_read: Optional[set[tuple[int, int]]] = None, strict_negative: bool = True,
) -> dict[str, Any]:
    """Combine monthly reads. Pixels are keyed by (tile, row, col): two tiles can share local indices.

    The product is monthly and appears about two months late: a window can include a month that is not there yet.
    ``strict_negative`` (the default; False reproduces the published runs) refuses to say "no burned area" when a
    month is missing or when most pixels are water or unmapped.
    """
    burned: dict[tuple[str, int, int], str] = {}
    other_dates: set[tuple[str, int, int]] = set()
    n_px = n_missing = 0
    px_ha = 0.0
    lo, hi = first - timedelta(days=DATE_TOLERANCE_DAYS), last + timedelta(days=DATE_TOLERANCE_DAYS)
    for tile, year, r in reads:
        px_ha = r["px_ha"] or px_ha
        n_px += len(r["values"])
        n_missing += int((r["values"] == -1).sum())
        for row, col, v in zip(r["rows"], r["cols"], r["values"]):
            if v > 0:
                d = date(year, 1, 1) + timedelta(days=int(v) - 1)
                key = (tile, int(row), int(col))
                if lo <= d <= hi:
                    burned[key] = d.isoformat()
                else:
                    other_dates.add(key)
    months = {(y, m) for y in range(lo.year, hi.year + 1) for m in range(1, 13) if (lo.year, lo.month) <= (y, m) <= (hi.year, hi.month)}
    absent = sorted(months - months_read) if months_read is not None else []
    n_unusable = n_missing + sum(int((r["values"] == -2).sum()) for _, _, r in reads)
    if burned:
        status = "burn_area_detected"
    elif n_items == 0:
        status = "no_items_found"
    elif failures:
        status = next(s for s in _FAILURES if s in failures)
    elif n_px == 0 or n_missing / n_px > MAX_MISSING_SHARE:
        status = "inconclusive"
    elif strict_negative and (absent or n_unusable / n_px > MAX_MISSING_SHARE):
        status = "inconclusive"
    else:
        status = "no_burned_area_detected"
    dates = sorted(burned.values())
    return {
        "status": status, "stance": "supports" if status == "burn_area_detected" else "inconclusive",
        "burned_pixels": len(burned) if reads else None,
        "mcd64a1_burned_ha": round(len(burned) * px_ha, 2) if reads else None,
        "burn_dates": [dates[0], dates[-1]] if dates else None,
        "burned_pixels_outside_time_window": len(other_dates - burned.keys()),
        "pixel_months_read": n_px, "pixel_months_missing": n_missing, "partial_failures": sorted(set(failures)),
        "months_without_product": [f"{y}-{m:02d}" for y, m in absent],
    }


def verify_event_mcd64a1(
    event_id: str, event_geom_wgs84: BaseGeometry, centroid_lat: float, first_seen_utc: datetime, last_seen_utc: datetime,
    signer: Callable[[str], str] = sign_href, strict_negative: bool = True,
) -> dict[str, Any]:
    base: dict[str, Any] = {
        "event_id": event_id, "evidence_type": "modis_mcd64a1", "hypothesis": "burned_surface", "product_doi": PRODUCT_DOI, "collection": COLLECTION,
        "pixel_area_ha": 21.466, "queried_at_utc": datetime.now(timezone.utc).isoformat(), "stance": "inconclusive", "items": [],
        "burned_pixels": None, "mcd64a1_burned_ha": None,
    }
    if event_geom_wgs84.is_empty:
        return base | {"status": "inconclusive", "detail": "empty_event_geometry"}
    lon = event_geom_wgs84.centroid.x
    utm = CRS.from_epsg((32700 if centroid_lat < 0 else 32600) + int((lon + 180) // 6) + 1)
    fwd, inv = (Transformer.from_crs(a, b, always_xy=True).transform for a, b in ((4326, utm), (utm, 4326)))
    geom = shp_transform(inv, shp_transform(fwd, event_geom_wgs84).buffer(BUFFER_M))
    tol = timedelta(days=DATE_TOLERANCE_DAYS)
    try:
        items = search_items(list(geom.bounds), first_seen_utc - tol, last_seen_utc + tol)
    except Exception as exc:
        return base | {"status": classify_failure(exc), "detail": f"stac_search: {type(exc).__name__}"}

    reads, failures, log = [], [], []
    months: set[tuple[int, int]] = set()
    for it in sorted(items, key=lambda i: i["id"]):
        href = it.get("assets", {}).get("Burn_Date", {}).get("href")
        entry = {"item_id": it["id"], "asset": "Burn_Date", "source_url": href, "start": it["properties"].get("start_datetime"), "end": it["properties"].get("end_datetime")}
        try:
            r = read_item(it, geom, signer)
            tile = tile_of(it["id"])
            start = it["properties"]["start_datetime"]
            reads.append((tile, int(start[:4]), r))
            if len(r["values"]):
                months.add((int(start[:4]), int(start[5:7])))
            entry |= {"read": "ok", "tile": tile, "pixels": len(r["values"]), "burned_any_date": int((r["values"] > 0).sum())}
        except Exception as exc:
            failures.append(classify_failure(exc))
            entry |= {"read": failures[-1], "error": type(exc).__name__}
        log.append(entry)
    return base | summarise(reads, failures, len(items), first_seen_utc.date(), last_seen_utc.date(), months, strict_negative) | {"items": log}
