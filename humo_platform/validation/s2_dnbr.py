"""Sentinel-2 L2A pre/post dNBR burn-scar evidence (HUMO v1.3.1).

Protocol: audit/phase_1_3_1/REMEDIATION_PLAN.md section 3. What this module can say:
  * ``burn_scar_detected`` supports the hypothesis "there is burned surface under the thermal envelope".
  * Nothing here refutes a fire: a missing scar may mean a small, low-severity, masked or quickly regrown burn.
  * It does not tell a wildfire from a controlled burn.
"""
from __future__ import annotations

import math
import re
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Any, Optional, Sequence

import numpy as np
import rasterio
import rasterio.features
import requests
from pyproj import CRS, Transformer
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from shapely.geometry import MultiPoint, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform as shp_transform

from humo_platform.validation.s2_radiometry import infer_offset_state, nbr, resolve_offset_state

EARTH_SEARCH_URL = "https://earth-search.aws.element84.com/v1/search"
GDAL_ENV = {
    "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
    "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
    "GDAL_HTTP_TIMEOUT": "30",
    "GDAL_HTTP_MAX_RETRY": "4",
    "GDAL_HTTP_RETRY_DELAY": "1",
}
RES_M = 20.0
PX_HA = RES_M * RES_M / 10_000.0
MARGIN_M = 6_000.0
WINDOW_DAYS = 45
MIN_VALID_ENVELOPE = 0.60
MIN_VALID_RING = 0.40
RING_M = (2_000.0, 4_000.0)
DETECTION_EXCLUSION_M = 1_000.0
OTHER_EVENT_M = 375.0
SCL_PRIMARY = (4, 5, 7)
SCL_VARIANTS = {"scl_4_5": (4, 5), "scl_4_5_7": SCL_PRIMARY, "scl_2_4_5_7": (2, 4, 5, 7)}
MIN_PLACEBOS = 19
MAX_PLACEBOS = 99


class SceneAccessError(RuntimeError):
    """A scene listed by the catalogue could not be read. Never to be reported as 'no scar'."""


# ---------------------------------------------------------------- decision rule (pure, unit tested)
def scar_masks(dnbr: np.ndarray, bg_median: float) -> tuple[np.ndarray, np.ndarray]:
    """Phase 1.3 thresholds, unchanged: (moderate-or-higher, low-or-higher)."""
    with np.errstate(invalid="ignore"):
        delta = dnbr - bg_median
        return (dnbr >= 0.27) & (delta >= 0.15), (dnbr >= 0.10) & (delta >= 0.12)


def decide(
    mod_ha: float, low_ha: float, p90: float, bg_median: float,
    frac_env: dict[str, float], frac_ring: dict[str, float],
    placebo_p: Optional[float], share_other_event: float,
) -> tuple[str, dict[str, Any]]:
    """Apply protocol 3.3. Extra conditions can only remove detections with respect to Phase 1.3."""
    if mod_ha >= 1.0:
        clause = "mod"
    elif low_ha >= 2.0 and p90 >= 0.20 and (p90 - bg_median) >= 0.15:
        clause = "low"
    else:
        return "no_scar_detected", {"clause": None}
    f_env, f_ring = frac_env[clause], frac_ring[clause]
    checks = {
        "clause": clause,
        "enriched_vs_ring": f_env >= 3.0 * f_ring,
        "placebo_ok": placebo_p <= 0.05 if placebo_p is not None else f_env >= 0.10,
        "placebo_available": placebo_p is not None,
        "attribution_unique": share_other_event < 0.5,
    }
    if not (checks["enriched_vs_ring"] and checks["placebo_ok"]):
        # Burn-like pixels exist but failed a robustness condition. Inconclusive, and not the same as "no scar".
        return "scar_signal_not_robust", checks
    if not checks["attribution_unique"]:
        return "burn_scar_ambiguous_attribution", checks
    return "burn_scar_detected", checks


# ---------------------------------------------------------------- catalogue and pixel access
def search_items(bbox: Sequence[float], start: datetime, end: datetime) -> list[dict[str, Any]]:
    payload: dict[str, Any] = {
        "collections": ["sentinel-2-l2a"], "bbox": list(bbox), "limit": 200,
        "datetime": f"{start:%Y-%m-%dT00:00:00Z}/{end:%Y-%m-%dT23:59:59Z}",
    }
    out: list[dict[str, Any]] = []
    url = EARTH_SEARCH_URL
    while url:
        for attempt in range(4):
            try:
                r = requests.post(url, json=payload, timeout=40)
                r.raise_for_status()
                page = r.json()
                break
            except requests.RequestException:
                if attempt == 3:
                    raise
                time.sleep(1.5 * (attempt + 1))
        out += page.get("features", [])
        # A truncated list would silently drop scenes, so follow the next page.
        link = next((k for k in page.get("links", []) if k.get("rel") == "next" and page.get("features")), None)
        url, payload = (link["href"], payload | (link.get("body") or {})) if link else ("", payload)
    return out


class Grid:
    """20 m UTM grid snapped to the MGRS pixel lattice, so same-zone scenes are read without resampling."""

    def __init__(self, geom_wgs84: BaseGeometry, lon: float, lat: float) -> None:
        self.crs = CRS.from_epsg((32700 if lat < 0 else 32600) + int((lon + 180) // 6) + 1)
        self.fwd = Transformer.from_crs(4326, self.crs, always_xy=True).transform
        self.geom = shp_transform(self.fwd, geom_wgs84)
        x0, y0, x1, y1 = self.geom.buffer(MARGIN_M).bounds
        x0, y1 = math.floor(x0 / RES_M) * RES_M, math.ceil(y1 / RES_M) * RES_M
        self.shape = (int(math.ceil((y1 - y0) / RES_M)), int(math.ceil((x1 - x0) / RES_M)))
        self.transform = from_origin(x0, y1, RES_M, RES_M)
        inv = Transformer.from_crs(self.crs, 4326, always_xy=True).transform
        self.bbox_wgs84 = shp_transform(inv, box(x0, y1 - self.shape[0] * RES_M, x0 + self.shape[1] * RES_M, y1)).bounds

    def mask(self, geom: BaseGeometry) -> np.ndarray:
        if geom.is_empty:
            return np.zeros(self.shape, dtype=bool)
        return rasterio.features.rasterize([(geom, 1)], out_shape=self.shape, transform=self.transform, dtype=np.uint8).astype(bool)

    def points_buffer(self, lons: Sequence[float], lats: Sequence[float], radius: float) -> np.ndarray:
        if len(lons) == 0:
            return np.zeros(self.shape, dtype=bool)
        xs, ys = self.fwd(np.asarray(lons), np.asarray(lats))
        return self.mask(MultiPoint(list(zip(np.atleast_1d(xs), np.atleast_1d(ys)))).buffer(radius))

    def read(self, items: list[dict[str, Any]], asset: str) -> np.ndarray:
        """Mosaic one asset of same-day tiles onto the grid (nearest neighbour; first tile with data wins)."""
        out = np.zeros(self.shape, dtype=np.uint16)
        with rasterio.Env(**GDAL_ENV):
            for it in items:
                if (out > 0).all():
                    break
                try:
                    with rasterio.open(it["assets"][asset]["href"]) as src, WarpedVRT(
                        src, crs=self.crs, transform=self.transform, height=self.shape[0], width=self.shape[1],
                        resampling=Resampling.nearest, nodata=0,
                    ) as vrt:
                        arr = vrt.read(1)
                except rasterio.errors.RasterioError as exc:
                    raise SceneAccessError(f"{it['id']}/{asset}: {exc}") from exc
                out = np.where(out > 0, out, arr)
        return out


def _same_day_groups(items: list[dict[str, Any]], grid: Grid, ref: datetime) -> list[tuple[str, list[dict[str, Any]]]]:
    zone = grid.crs.to_authority()[1][-2:]
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for it in items:
        if all(k in it["assets"] for k in ("nir08", "swir22", "scl")):
            groups[it["properties"]["datetime"][:10]].append(it)
    for g in groups.values():  # native UTM zone first; newest processing first
        g.sort(key=lambda i: i["properties"].get("s2:generation_time") or "", reverse=True)
        g.sort(key=lambda i: i["id"].split("_")[1][:2] != zone)
    return sorted(groups.items(), key=lambda kv: abs((datetime.fromisoformat(kv[0]).replace(tzinfo=ref.tzinfo) - ref).total_seconds()))


@lru_cache(maxsize=512)
def _offset_state(item_id: str, href: str) -> tuple[str, float]:
    with rasterio.Env(**GDAL_ENV):
        try:
            with rasterio.open(href) as src:
                return infer_offset_state(src.read(1, out_shape=(src.height // 16, src.width // 16), resampling=Resampling.nearest))
        except rasterio.errors.RasterioError as exc:
            raise SceneAccessError(f"{item_id}/swir22 overview: {exc}") from exc


def _load_scene(day: str, items: list[dict[str, Any]], scl: np.ndarray, grid: Grid) -> dict[str, Any]:
    used, states = [], {}
    for it in items:
        inferred, share = _offset_state(it["id"], it["assets"]["swir22"]["href"])
        state = resolve_offset_state(it["properties"].get("s2:processing_baseline"), lambda: inferred)
        states[it["id"]] = {
            "state": state, "share_b12_dn_lt_900": round(share, 5) if share == share else None,
            "stac_flag": it["properties"].get("earthsearch:boa_offset_applied"),
            "stac_raster_offset": (it["assets"]["swir22"].get("raster:bands") or [{}])[0].get("offset"),
            "processing_baseline": it["properties"].get("s2:processing_baseline"),
        }
        if state != "unresolved":
            used.append((it, state))
    kinds = {s for _, s in used}
    if len(kinds) != 1:  # none resolved, or tiles of one day disagree
        return {"day": day, "radiometry_unresolved": True, "radiometry": states}
    state = kinds.pop()
    its = [i for i, _ in used]
    with ThreadPoolExecutor(2) as pool:
        nir_dn, swir_dn = pool.map(lambda a: grid.read(its, a), ("nir08", "swir22"))
    values, q = nbr(nir_dn, swir_dn, state)  # type: ignore[arg-type]
    return {
        "day": day, "items": [i["id"] for i in its], "nbr": values, "quality": q, "scl": scl, "radiometry": states,
        "sun_elevation": its[0]["properties"].get("view:sun_elevation"),
    }


def _select_scenes(
    items: list[dict[str, Any]], grid: Grid, ref: datetime, env: np.ndarray, ring: np.ndarray, want: int, log: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Closest-in-time scenes with enough clear pixels over the envelope and the ring."""
    out: list[dict[str, Any]] = []
    for day, its in _same_day_groups(items, grid, ref):
        if len(out) >= want:
            break
        entry: dict[str, Any] = {"day": day}
        log.append(entry)
        try:
            scl = grid.read(its, "scl")
            clear = np.isin(scl, SCL_PRIMARY)
            v_env, v_ring = float(clear[env].mean()), float(clear[ring].mean()) if ring.any() else 0.0
            entry |= {"clear_env": round(v_env, 3), "clear_ring": round(v_ring, 3)}
            if v_env < MIN_VALID_ENVELOPE or v_ring < MIN_VALID_RING:
                entry["result"] = "too_cloudy_or_masked"
                continue
            scene = _load_scene(day, its, scl, grid)
        except SceneAccessError as exc:
            entry |= {"result": "access_error", "error": str(exc)[:200]}
            continue
        if scene.get("radiometry_unresolved"):
            entry["result"] = "radiometry_unresolved"
            continue
        ok = scene["quality"]["ok"]
        if (clear & ok)[env].mean() < MIN_VALID_ENVELOPE or (clear & ok)[ring].mean() < MIN_VALID_RING:
            entry["result"] = "too_many_invalid_reflectances"
            continue
        entry["result"] = "usable"
        out.append(scene)
    return out


# ---------------------------------------------------------------- measurement
def _placebo_fractions(env: np.ndarray, blocked: np.ndarray, valid: np.ndarray, scar: np.ndarray, seed: int) -> list[float]:
    """Scar fraction of the envelope shape translated to detection-free places on a non-overlapping lattice."""
    rows, cols = np.where(env)
    r0, r1, c0, c1 = rows.min(), rows.max() + 1, cols.min(), cols.max() + 1
    h, w = r1 - r0, c1 - c0
    shape = env[r0:r1, c0:c1]
    tops = [(r, c) for r in range(0, env.shape[0] - h + 1, h) for c in range(0, env.shape[1] - w + 1, w)]
    np.random.default_rng(seed).shuffle(tops)
    out: list[float] = []
    for r, c in tops:
        s = (slice(r, r + h), slice(c, c + w))
        v = shape & valid[s]
        if (blocked[s] & shape).any() or v.sum() < MIN_VALID_ENVELOPE * shape.sum():
            continue
        out.append(float(scar[s][v].mean()))
        if len(out) >= MAX_PLACEBOS:
            break
    return out


def _measure(
    pre: dict[str, Any], post: dict[str, Any], env: np.ndarray, ring: np.ndarray, blocked: np.ndarray, other: np.ndarray,
    scl_classes: Sequence[int], seed: int,
) -> dict[str, Any]:
    dnbr = pre["nbr"] - post["nbr"]
    valid = np.isin(pre["scl"], scl_classes) & np.isin(post["scl"], scl_classes) & np.isfinite(dnbr)
    ev, rv = env & valid, ring & valid
    cover = float(ev.sum() / max(env.sum(), 1))
    if cover < MIN_VALID_ENVELOPE * 0.75 or rv.sum() < 200:
        return {"status": "insufficient_clear_observations", "valid_share_envelope": round(cover, 3), "ring_valid_px": int(rv.sum())}
    x = dnbr[ev]
    bg = float(np.median(dnbr[rv]))
    mod, low = scar_masks(dnbr, bg)
    p90 = float(np.percentile(x, 90))
    mod_ha, low_ha = float((mod & ev).sum() * PX_HA), float((low & ev).sum() * PX_HA)
    f_env = {"mod": float(mod[ev].mean()), "low": float(low[ev].mean())}
    f_ring = {"mod": float(mod[rv].mean()), "low": float(low[rv].mean())}
    clause = "mod" if mod_ha >= 1.0 else "low"
    scar = mod if clause == "mod" else low
    pl = _placebo_fractions(env, blocked, valid, scar, seed)
    p = (1 + sum(f >= f_env[clause] for f in pl)) / (1 + len(pl)) if len(pl) >= MIN_PLACEBOS else None
    hit = scar & ev
    share_other = float((hit & other).sum() / hit.sum()) if hit.any() else 0.0
    status, checks = decide(mod_ha, low_ha, p90, bg, f_env, f_ring, p, share_other)
    return {
        "status": status, "checks": checks,
        "valid_share_envelope": round(cover, 3), "valid_px_envelope": int(ev.sum()), "ring_valid_px": int(rv.sum()),
        "dnbr_min": round(float(x.min()), 4), "dnbr_p50": round(float(np.median(x)), 4), "dnbr_p90": round(p90, 4),
        "dnbr_p95": round(float(np.percentile(x, 95)), 4), "dnbr_max": round(float(x.max()), 4),
        "dnbr_bg_median": round(bg, 4), "dnbr_delta_vs_bg": round(p90 - bg, 4),
        "share_abs_dnbr_gt_2": float((np.abs(x) > 2).mean()),
        "s2_burned_area_ha": round(mod_ha, 2), "s2_scar_ha_low_plus": round(low_ha, 2),
        "scar_fraction_envelope": {k: round(v, 5) for k, v in f_env.items()},
        "scar_fraction_ring": {k: round(v, 5) for k, v in f_ring.items()},
        "placebo_n": len(pl), "placebo_p": round(p, 4) if p is not None else None,
        "placebo_false_alarm_rate_1ha": round(float(np.mean([f * env.sum() * PX_HA >= 1.0 for f in pl])), 4) if pl else None,
        "scar_share_near_other_events": round(share_other, 3),
    }


def verify_event_s2_dnbr(
    event_id: str,
    event_geom_wgs84: BaseGeometry,
    centroid_lat: float,
    centroid_lon: float,
    first_seen_utc: datetime,
    last_seen_utc: datetime,
    detections: Any,
    window_days: int = WINDOW_DAYS,
) -> dict[str, Any]:
    """
    ``detections``: DataFrame with ``longitude, latitude, acq_datetime_utc, event_id`` for the whole catalogue. It is
    needed to keep other fires out of the control ring and to test whether a scar belongs to a neighbouring event.
    """
    base: dict[str, Any] = {"event_id": event_id, "evidence_type": "sentinel2_dnbr", "hypothesis": "burned_surface", "stance": "inconclusive"}
    if event_geom_wgs84.is_empty:
        return base | {"status": "insufficient_clear_observations", "reason": "empty_event_geometry"}
    grid = Grid(event_geom_wgs84, centroid_lon, centroid_lat)
    env = grid.mask(grid.geom)
    ring = grid.mask(grid.geom.buffer(RING_M[1]).difference(grid.geom.buffer(RING_M[0])))
    x0, y0, x1, y1 = grid.bbox_wgs84
    d = detections[detections.longitude.between(x0, x1) & detections.latitude.between(y0, y1)]

    try:
        pre_items = search_items(grid.bbox_wgs84, first_seen_utc - timedelta(days=window_days), first_seen_utc - timedelta(days=1))
        post_items = search_items(grid.bbox_wgs84, last_seen_utc + timedelta(days=1), last_seen_utc + timedelta(days=window_days))
    except requests.RequestException as exc:
        return base | {"status": "access_error", "reason": f"stac_search: {type(exc).__name__}"}

    log: dict[str, list[dict[str, Any]]] = {"pre": [], "post": []}
    pres = _select_scenes(pre_items, grid, first_seen_utc, env, ring, 2, log["pre"])
    posts = _select_scenes(post_items, grid, last_seen_utc, env, ring, 2, log["post"])
    if not pres or not posts:
        reasons = Counter(e.get("result") for side, got in (("pre", pres), ("post", posts)) if not got for e in log[side])
        # One scene that could not be read may have been the clear one: that is a failure, not cloud cover.
        status = next((s for s in ("access_error", "radiometry_unresolved") if reasons[s]), "insufficient_clear_observations")
        return base | {
            "status": status,
            "missing_side": [s for s, got in (("pre", pres), ("post", posts)) if not got], "scene_log": log,
            "unreadable_scenes": reasons["access_error"],
        }

    def run(pre: dict[str, Any], post: dict[str, Any], scl: Sequence[int] = SCL_PRIMARY, e: np.ndarray = env) -> dict[str, Any]:
        a, b = (datetime.fromisoformat(s["day"]).replace(tzinfo=first_seen_utc.tzinfo) for s in (pre, post))
        between = d[(d.acq_datetime_utc >= a) & (d.acq_datetime_utc <= b + timedelta(days=1))]
        blocked = grid.points_buffer(between.longitude, between.latitude, DETECTION_EXCLUSION_M) | e
        o = between[between.event_id != event_id]
        other = grid.points_buffer(o.longitude, o.latitude, OTHER_EVENT_M)
        tail = event_id.split("-")[-1]
        seed = int(tail, 16) if re.fullmatch(r"[0-9a-fA-F]{8}", tail) else 131
        return _measure(pre, post, e, ring & ~blocked, blocked, other, scl, seed)

    pre, post = pres[0], posts[0]
    main = run(pre, post)
    q = {side: {k: int((v & env).sum()) for k, v in s["quality"].items()} for side, s in (("pre", pre), ("post", post))}
    keep = ("status", "s2_burned_area_ha", "dnbr_p90", "valid_share_envelope", "placebo_p")
    sens = {name: {k: r.get(k) for k in keep} for name, r in ((n, run(pre, post, c)) for n, c in SCL_VARIANTS.items() if c != SCL_PRIMARY)}
    if len(pres) > 1:
        sens["second_pre_scene"] = {k: run(pres[1], post).get(k) for k in keep} | {"day": pres[1]["day"]}
    if len(posts) > 1:
        sens["second_post_scene"] = {k: run(pre, posts[1]).get(k) for k in keep} | {"day": posts[1]["day"]}
    buffered = grid.mask(grid.geom.buffer(500.0))
    sens["envelope_plus_500m"] = {k: run(pre, post, SCL_PRIMARY, buffered).get(k) for k in keep}

    flags = []
    if min(pre["sun_elevation"] or 90, post["sun_elevation"] or 90) < 25:
        flags.append("low_sun_elevation_lt_25")
    if float(np.isin(pre["scl"], (4,))[env].mean()) < 0.2:
        flags.append("mostly_non_vegetated_before_event")
    if len({v["status"] for v in sens.values()} | {main["status"]}) > 1:
        flags.append("status_sensitive_to_scene_or_mask")
    return base | main | {
        "stance": "supports" if main["status"] == "burn_scar_detected" else "inconclusive",
        "s2_pre_item_ids": pre["items"], "s2_post_item_ids": post["items"], "s2_pre_date": pre["day"], "s2_post_date": post["day"],
        "days_pre": (first_seen_utc.date() - datetime.fromisoformat(pre["day"]).date()).days,
        "days_post": (datetime.fromisoformat(post["day"]).date() - last_seen_utc.date()).days,
        "sun_elevation": [pre["sun_elevation"], post["sun_elevation"]],
        "envelope_px": int(env.sum()), "envelope_ha": round(float(env.sum() * PX_HA), 2),
        "pixel_quality_envelope": q, "radiometry": pre["radiometry"] | post["radiometry"],
        "flags": flags, "sensitivity": sens, "scene_log": log,
    }
