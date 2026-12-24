"""Sentinel-2 L2A pre/post dNBR verification via Earth Search AWS STAC COGs."""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import numpy as np
import rasterio
import rasterio.features
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.warp import transform_bounds
from rasterio.windows import from_bounds
import requests
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform as shapely_ops_transform

EARTH_SEARCH_URL = "https://earth-search.aws.element84.com/v1/search"


def _search_s2_items(
    bbox_wgs84: tuple[float, float, float, float],
    start_dt: datetime,
    end_dt: datetime,
    max_cloud: float = 50.0,
    limit: int = 10,
) -> list[dict[str, Any]]:
    dt_range = f"{start_dt.strftime('%Y-%m-%dT00:00:00Z')}/{end_dt.strftime('%Y-%m-%dT23:59:59Z')}"
    payload = {
        "collections": ["sentinel-2-l2a"],
        "bbox": list(bbox_wgs84),
        "datetime": dt_range,
        "limit": limit,
        "query": {"eo:cloud_cover": {"lt": max_cloud}},
    }
    resp = requests.post(EARTH_SEARCH_URL, json=payload, timeout=25)
    resp.raise_for_status()
    feats = resp.json().get("features", [])
    feats.sort(key=lambda f: float(f.get("properties", {}).get("eo:cloud_cover", 100.0)))
    return feats


def _scale_offset(item: dict[str, Any], asset_key: str) -> tuple[float, float]:
    asset = item.get("assets", {}).get(asset_key, {})
    rb = asset.get("raster:bands")
    if isinstance(rb, list) and rb:
        scale = float(rb[0].get("scale", 0.0001))
        offset = float(rb[0].get("offset", 0.0))
        return scale, offset
    return 0.0001, 0.0


def _read_s2_chip(
    item: dict[str, Any],
    bbox_wgs84: tuple[float, float, float, float],
    max_dim: int = 768,
) -> Optional[dict[str, Any]]:
    assets = item.get("assets", {})
    if not all(k in assets for k in ("nir08", "swir22", "scl")):
        return None
    nir_href = assets["nir08"]["href"]
    swir_href = assets["swir22"]["href"]
    scl_href = assets["scl"]["href"]
    s_nir, o_nir = _scale_offset(item, "nir08")
    s_swir, o_swir = _scale_offset(item, "swir22")

    env_opts = {
        "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
        "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
        "GDAL_HTTP_TIMEOUT": "30",
        "GDAL_HTTP_MAX_RETRY": "2",
    }
    with rasterio.Env(**env_opts):
        with rasterio.open(nir_href) as src_nir:
            left, bottom, right, top = transform_bounds("EPSG:4326", src_nir.crs, *bbox_wgs84)
            # Clamp to dataset bounds
            left = max(left, src_nir.bounds.left)
            bottom = max(bottom, src_nir.bounds.bottom)
            right = min(right, src_nir.bounds.right)
            top = min(top, src_nir.bounds.top)
            if left >= right or bottom >= top:
                return None

            win = from_bounds(left, bottom, right, top, transform=src_nir.transform).round_offsets().round_lengths()
            if win.width < 4 or win.height < 4:
                return None

            scale_factor = max(win.width / max_dim, win.height / max_dim, 1.0)
            out_w = max(4, int(round(win.width / scale_factor)))
            out_h = max(4, int(round(win.height / scale_factor)))

            nir_raw = src_nir.read(1, window=win, out_shape=(out_h, out_w), resampling=Resampling.bilinear).astype(np.float32)
            out_transform = src_nir.window_transform(win) * rasterio.Affine.scale(win.width / out_w, win.height / out_h)
            crs = src_nir.crs

        with rasterio.open(swir_href) as src_swir:
            win_s = from_bounds(left, bottom, right, top, transform=src_swir.transform)
            swir_raw = src_swir.read(1, window=win_s, out_shape=(out_h, out_w), resampling=Resampling.bilinear).astype(np.float32)

        with rasterio.open(scl_href) as src_scl:
            win_c = from_bounds(left, bottom, right, top, transform=src_scl.transform)
            scl = src_scl.read(1, window=win_c, out_shape=(out_h, out_w), resampling=Resampling.nearest)

    nir = nir_raw * s_nir + o_nir
    swir = swir_raw * s_swir + o_swir
    # SCL 4=vegetation, 5=not_vegetated, 7=unclassified (excluding cloud/shadow/water/snow)
    valid = np.isin(scl, [4, 5, 7]) & (nir_raw > 0) & (swir_raw > 0) & ((nir + swir) > 1e-4)
    nbr = np.where(valid, (nir - swir) / np.where((nir + swir) > 1e-4, nir + swir, 1.0), np.nan)
    return {
        "item_id": item["id"],
        "datetime": item["properties"]["datetime"],
        "scene_cloud_pct": round(float(item["properties"].get("eo:cloud_cover", 0.0)), 2),
        "nbr": nbr,
        "valid": valid,
        "valid_frac": float(valid.mean()),
        "transform": out_transform,
        "crs": crs,
        "shape": (out_h, out_w),
    }


def verify_event_s2_dnbr(
    event_id: str,
    event_geom_wgs84: BaseGeometry,
    centroid_lat: float,
    centroid_lon: float,
    first_seen_utc: datetime,
    last_seen_utc: datetime,
    window_days: int = 45,
    min_valid_frac: float = 0.40,
) -> dict[str, Any]:
    """
    Fetch real pre/post Sentinel-2 L2A scenes from Earth Search AWS and compute dNBR
    within the event thermal envelope (plus 2-4 km background control ring).
    """
    if event_geom_wgs84.is_empty:
        return {
            "event_id": event_id,
            "status": "inconclusive",
            "phenomenon_label": "inconclusive",
            "s2_scar_observed": None,
            "reason": "empty_event_geometry",
        }

    # Bounding box covering envelope + 4.5 km margin for background control ring
    minx, miny, maxx, maxy = event_geom_wgs84.bounds
    dlat = 4.5 / 111.195
    dlon = 4.5 / (111.320 * max(0.2, math.cos(math.radians(centroid_lat))))
    bbox = (minx - dlon, miny - dlat, maxx + dlon, maxy + dlat)

    try:
        pre_items = _search_s2_items(bbox, first_seen_utc - timedelta(days=window_days), first_seen_utc - timedelta(days=1))
        post_items = _search_s2_items(bbox, last_seen_utc + timedelta(days=1), last_seen_utc + timedelta(days=window_days))
    except Exception as exc:
        return {
            "event_id": event_id,
            "status": "inconclusive",
            "phenomenon_label": "inconclusive",
            "s2_scar_observed": None,
            "reason": f"stac_search_error: {exc}",
        }

    best_pre = None
    best_pre_vf = 0.0
    for it in pre_items[:5]:
        try:
            chip = _read_s2_chip(it, bbox)
        except Exception:
            chip = None
        if chip is None:
            continue
        best_pre_vf = max(best_pre_vf, chip["valid_frac"])
        if chip["valid_frac"] >= min_valid_frac:
            best_pre = chip
            break

    best_post = None
    best_post_vf = 0.0
    for it in post_items[:5]:
        try:
            chip = _read_s2_chip(it, bbox)
        except Exception:
            chip = None
        if chip is None:
            continue
        best_post_vf = max(best_post_vf, chip["valid_frac"])
        if chip["valid_frac"] >= min_valid_frac:
            best_post = chip
            break

    if best_pre is None or best_post is None:
        return {
            "event_id": event_id,
            "status": "inconclusive",
            "phenomenon_label": "unverifiable_cloud_occluded",
            "s2_scar_observed": None,
            "s2_pre_item_id": best_pre["item_id"] if best_pre else (pre_items[0]["id"] if pre_items else None),
            "s2_post_item_id": best_post["item_id"] if best_post else (post_items[0]["id"] if post_items else None),
            "pre_candidates_found": len(pre_items),
            "post_candidates_found": len(post_items),
            "best_pre_valid_frac": round(best_pre_vf, 3),
            "best_post_valid_frac": round(best_post_vf, 3),
            "reason": "insufficient_cloud_free_pre_or_post_scene",
        }

    if best_pre["crs"] != best_post["crs"] or best_pre["shape"] != best_post["shape"]:
        # Reproject post NBR/valid to pre grid if needed (cross-MGRS tile edge)
        from rasterio.warp import reproject

        post_nbr_aligned = np.full(best_pre["shape"], np.nan, dtype=np.float32)
        post_val_aligned = np.zeros(best_pre["shape"], dtype=np.uint8)
        reproject(
            source=best_post["nbr"],
            destination=post_nbr_aligned,
            src_transform=best_post["transform"],
            src_crs=best_post["crs"],
            dst_transform=best_pre["transform"],
            dst_crs=best_pre["crs"],
            resampling=Resampling.bilinear,
            src_nodata=np.nan,
            dst_nodata=np.nan,
        )
        reproject(
            source=best_post["valid"].astype(np.uint8),
            destination=post_val_aligned,
            src_transform=best_post["transform"],
            src_crs=best_post["crs"],
            dst_transform=best_pre["transform"],
            dst_crs=best_pre["crs"],
            resampling=Resampling.nearest,
        )
        post_nbr = post_nbr_aligned
        post_valid = (post_val_aligned > 0) & np.isfinite(post_nbr)
    else:
        post_nbr = best_post["nbr"]
        post_valid = best_post["valid"]

    both_valid = best_pre["valid"] & post_valid
    dnbr = best_pre["nbr"] - post_nbr

    # Rasterize event thermal envelope and 2-4 km control ring in chip CRS
    to_chip = Transformer.from_crs("EPSG:4326", best_pre["crs"], always_xy=True)
    geom_proj = shapely_ops_transform(lambda x, y: to_chip.transform(x, y), event_geom_wgs84)
    shape = best_pre["shape"]
    tfm = best_pre["transform"]

    env_mask = rasterio.features.rasterize([(geom_proj, 1)], out_shape=shape, transform=tfm, fill=0, dtype=np.uint8) > 0
    # For small 1-2 pixel detections, ensure at least 500 m evaluation radius around centroid
    if (env_mask & both_valid).sum() < 15:
        geom_eval = geom_proj.buffer(500.0)
        env_mask = rasterio.features.rasterize([(geom_eval, 1)], out_shape=shape, transform=tfm, fill=0, dtype=np.uint8) > 0

    ring_geom = geom_proj.buffer(4000.0).difference(geom_proj.buffer(2000.0))
    bg_mask = rasterio.features.rasterize([(ring_geom, 1)], out_shape=shape, transform=tfm, fill=0, dtype=np.uint8) > 0

    eval_valid = env_mask & both_valid
    if eval_valid.sum() < 10:
        return {
            "event_id": event_id,
            "status": "inconclusive",
            "phenomenon_label": "unverifiable_cloud_occluded",
            "s2_scar_observed": None,
            "s2_pre_item_id": best_pre["item_id"],
            "s2_post_item_id": best_post["item_id"],
            "reason": "too_few_valid_pixels_inside_envelope",
        }

    px_ha = abs(tfm.a * tfm.e) / 10000.0
    dnbr_in = dnbr[eval_valid]
    bg_valid = bg_mask & both_valid
    dnbr_bg_med = float(np.median(dnbr[bg_valid])) if bg_valid.sum() >= 20 else 0.0

    dnbr_p90 = float(np.percentile(dnbr_in, 90))
    dnbr_p95 = float(np.percentile(dnbr_in, 95))
    dnbr_delta_vs_bg = dnbr_p90 - dnbr_bg_med
    scar_ha_low_plus = float(((dnbr_in >= 0.10) & ((dnbr_in - dnbr_bg_med) >= 0.12)).sum() * px_ha)
    scar_ha_mod_high = float(((dnbr_in >= 0.27) & ((dnbr_in - dnbr_bg_med) >= 0.15)).sum() * px_ha)

    if scar_ha_mod_high >= 1.0 or (scar_ha_low_plus >= 2.0 and dnbr_p90 >= 0.20 and dnbr_delta_vs_bg >= 0.15):
        s2_obs = True
        status = "confirmed"
        label = "wildfire"
    elif scar_ha_mod_high < 0.5 and dnbr_p90 < 0.12 and dnbr_delta_vs_bg < 0.10:
        s2_obs = False
        status = "refuted"
        label = "false_positive"
    else:
        s2_obs = None
        status = "inconclusive"
        label = "inconclusive"

    return {
        "event_id": event_id,
        "status": status,
        "phenomenon_label": label,
        "s2_scar_observed": s2_obs,
        "s2_pre_item_id": best_pre["item_id"],
        "s2_pre_datetime": best_pre["datetime"],
        "s2_post_item_id": best_post["item_id"],
        "s2_post_datetime": best_post["datetime"],
        "pre_valid_frac": round(best_pre["valid_frac"], 3),
        "post_valid_frac": round(best_post["valid_frac"], 3),
        "dnbr_bg_median": round(dnbr_bg_med, 4),
        "dnbr_p90": round(dnbr_p90, 4),
        "dnbr_p95": round(dnbr_p95, 4),
        "dnbr_delta_vs_bg": round(dnbr_delta_vs_bg, 4),
        "s2_scar_ha_low_plus": round(scar_ha_low_plus, 2),
        "s2_burned_area_ha": round(scar_ha_mod_high, 2),
    }
