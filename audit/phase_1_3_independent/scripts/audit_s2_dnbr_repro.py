"""
Independent Audit Step 2: Sentinel-2 L2A dNBR Reproduction & Physical Validity Audit
Strictly read-only against production data; writes only to audit/phase_1_3_independent/outputs/.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import rasterio
import rasterio.features
import requests
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.warp import reproject, transform_bounds
from rasterio.windows import from_bounds
from shapely.ops import transform as shapely_ops_transform

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = Path(__file__).resolve().parents[1] / "outputs"
OUT_DIR.mkdir(parents=True, exist_ok=True)

EARTH_SEARCH_URL = "https://earth-search.aws.element84.com/v1/search"


def fetch_item_by_id(item_id: str) -> dict[str, Any]:
    resp = requests.post(
        EARTH_SEARCH_URL,
        json={"collections": ["sentinel-2-l2a"], "ids": [item_id]},
        timeout=25,
    )
    resp.raise_for_status()
    feats = resp.json().get("features", [])
    if not feats:
        raise RuntimeError(f"Item not found: {item_id}")
    return feats[0]


def search_items(bbox, start_dt: datetime, end_dt: datetime, max_cloud: float = 50.0, limit: int = 20):
    dt_range = f"{start_dt.strftime('%Y-%m-%dT00:00:00Z')}/{end_dt.strftime('%Y-%m-%dT23:59:59Z')}"
    resp = requests.post(
        EARTH_SEARCH_URL,
        json={
            "collections": ["sentinel-2-l2a"],
            "bbox": list(bbox),
            "datetime": dt_range,
            "limit": limit,
            "query": {"eo:cloud_cover": {"lt": max_cloud}},
        },
        timeout=25,
    )
    resp.raise_for_status()
    return resp.json().get("features", [])


def read_chip_raw(item: dict[str, Any], bbox_wgs84, max_dim: int = 768) -> dict[str, Any]:
    assets = item["assets"]
    rb_n = assets["nir08"].get("raster:bands", [{}])[0]
    rb_s = assets["swir22"].get("raster:bands", [{}])[0]
    s_nir, o_nir = float(rb_n.get("scale", 0.0001)), float(rb_n.get("offset", 0.0))
    s_swir, o_swir = float(rb_s.get("scale", 0.0001)), float(rb_s.get("offset", 0.0))

    env_opts = {
        "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
        "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
        "GDAL_HTTP_TIMEOUT": "30",
        "GDAL_HTTP_MAX_RETRY": "2",
    }
    with rasterio.Env(**env_opts):
        with rasterio.open(assets["nir08"]["href"]) as src_nir:
            left, bottom, right, top = transform_bounds("EPSG:4326", src_nir.crs, *bbox_wgs84)
            req_bounds = (left, bottom, right, top)
            left = max(left, src_nir.bounds.left)
            bottom = max(bottom, src_nir.bounds.bottom)
            right = min(right, src_nir.bounds.right)
            top = min(top, src_nir.bounds.top)
            win = from_bounds(left, bottom, right, top, transform=src_nir.transform).round_offsets().round_lengths()
            sf = max(win.width / max_dim, win.height / max_dim, 1.0)
            out_w = max(4, int(round(win.width / sf)))
            out_h = max(4, int(round(win.height / sf)))
            nir_raw = src_nir.read(1, window=win, out_shape=(out_h, out_w), resampling=Resampling.bilinear).astype(np.float32)
            out_tfm = src_nir.window_transform(win) * rasterio.Affine.scale(win.width / out_w, win.height / out_h)
            crs = src_nir.crs
            src_bounds = tuple(src_nir.bounds)

        with rasterio.open(assets["swir22"]["href"]) as src_swir:
            win_s = from_bounds(left, bottom, right, top, transform=src_swir.transform)
            swir_raw = src_swir.read(1, window=win_s, out_shape=(out_h, out_w), resampling=Resampling.bilinear).astype(np.float32)

        with rasterio.open(assets["scl"]["href"]) as src_scl:
            win_c = from_bounds(left, bottom, right, top, transform=src_scl.transform)
            scl = src_scl.read(1, window=win_c, out_shape=(out_h, out_w), resampling=Resampling.nearest)

    nir = nir_raw * s_nir + o_nir
    swir = swir_raw * s_swir + o_swir
    return {
        "item_id": item["id"],
        "datetime": item["properties"]["datetime"],
        "cloud_cover": float(item["properties"].get("eo:cloud_cover", -1.0)),
        "scale_offset_nir": [s_nir, o_nir],
        "scale_offset_swir": [s_swir, o_swir],
        "nir_raw": nir_raw,
        "swir_raw": swir_raw,
        "nir": nir,
        "swir": swir,
        "scl": scl,
        "transform": out_tfm,
        "crs": crs,
        "shape": (out_h, out_w),
        "req_bounds": req_bounds,
        "clamped_bounds": (left, bottom, right, top),
        "src_bounds": src_bounds,
    }


def analyze_case(row, pre_id: str, post_id: str) -> dict[str, Any]:
    geom = row.geometry
    clat, clon = float(row.centroid_lat), float(row.centroid_lon)
    minx, miny, maxx, maxy = geom.bounds
    dlat = 4.5 / 111.195
    dlon = 4.5 / (111.320 * max(0.2, math.cos(math.radians(clat))))
    bbox = (minx - dlon, miny - dlat, maxx + dlon, maxy + dlat)

    pre_item = fetch_item_by_id(pre_id)
    post_item = fetch_item_by_id(post_id)
    pre = read_chip_raw(pre_item, bbox)
    post = read_chip_raw(post_item, bbox)

    # 1. Exact s2_dnbr.py unclipped logic
    def s2_dnbr_valid_nbr(c):
        v = np.isin(c["scl"], [4, 5, 7]) & (c["nir_raw"] > 0) & (c["swir_raw"] > 0) & ((c["nir"] + c["swir"]) > 1e-4)
        nbr = np.where(v, (c["nir"] - c["swir"]) / np.where((c["nir"] + c["swir"]) > 1e-4, c["nir"] + c["swir"], 1.0), np.nan)
        return v, nbr

    # 2. Physically valid clipped reflectance logic: clip [0, 1], require nir > 0 and swir > 0
    def clipped_valid_nbr(c):
        nir_c = np.clip(c["nir"], 0.0, 1.0)
        swir_c = np.clip(c["swir"], 0.0, 1.0)
        v = np.isin(c["scl"], [4, 5, 7]) & (c["nir_raw"] > 0) & (c["swir_raw"] > 0) & (nir_c > 0.0) & (swir_c > 0.0) & ((nir_c + swir_c) > 1e-4)
        nbr = np.where(v, (nir_c - swir_c) / np.where((nir_c + swir_c) > 1e-4, nir_c + swir_c, 1.0), np.nan)
        return v, nbr

    pre_v_raw, pre_nbr_raw = s2_dnbr_valid_nbr(pre)
    post_v_raw, post_nbr_raw = s2_dnbr_valid_nbr(post)
    pre_v_clp, pre_nbr_clp = clipped_valid_nbr(pre)
    post_v_clp, post_nbr_clp = clipped_valid_nbr(post)

    # Align post to pre if needed
    def align(post_nbr, post_v):
        if pre["crs"] != post["crs"] or pre["shape"] != post["shape"]:
            p_nbr_al = np.full(pre["shape"], np.nan, dtype=np.float32)
            p_v_al = np.zeros(pre["shape"], dtype=np.uint8)
            reproject(
                source=post_nbr, destination=p_nbr_al,
                src_transform=post["transform"], src_crs=post["crs"],
                dst_transform=pre["transform"], dst_crs=pre["crs"],
                resampling=Resampling.bilinear, src_nodata=np.nan, dst_nodata=np.nan,
            )
            reproject(
                source=post_v.astype(np.uint8), destination=p_v_al,
                src_transform=post["transform"], src_crs=post["crs"],
                dst_transform=pre["transform"], dst_crs=pre["crs"],
                resampling=Resampling.nearest,
            )
            return p_nbr_al, (p_v_al > 0) & np.isfinite(p_nbr_al)
        return post_nbr, post_v

    post_nbr_raw_al, post_v_raw_al = align(post_nbr_raw, post_v_raw)
    post_nbr_clp_al, post_v_clp_al = align(post_nbr_clp, post_v_clp)

    to_chip = Transformer.from_crs("EPSG:4326", pre["crs"], always_xy=True)
    geom_proj = shapely_ops_transform(lambda x, y: to_chip.transform(x, y), geom)
    shape, tfm = pre["shape"], pre["transform"]
    px_ha = abs(tfm.a * tfm.e) / 10000.0

    env_mask_orig = rasterio.features.rasterize([(geom_proj, 1)], out_shape=shape, transform=tfm, fill=0, dtype=np.uint8) > 0
    both_raw = pre_v_raw & post_v_raw_al
    both_clp = pre_v_clp & post_v_clp_al

    env_mask_raw = env_mask_orig.copy()
    used_500m_buffer = False
    if (env_mask_raw & both_raw).sum() < 15:
        geom_eval = geom_proj.buffer(500.0)
        env_mask_raw = rasterio.features.rasterize([(geom_eval, 1)], out_shape=shape, transform=tfm, fill=0, dtype=np.uint8) > 0
        used_500m_buffer = True

    ring_geom = geom_proj.buffer(4000.0).difference(geom_proj.buffer(2000.0))
    bg_mask = rasterio.features.rasterize([(ring_geom, 1)], out_shape=shape, transform=tfm, fill=0, dtype=np.uint8) > 0

    def compute_stats(pre_nbr, post_nbr, both_v, env_m):
        dnbr = pre_nbr - post_nbr
        ev = env_m & both_v
        bg = bg_mask & both_v
        dnbr_in = dnbr[ev]
        bg_med = float(np.median(dnbr[bg])) if bg.sum() >= 20 else 0.0
        p90 = float(np.percentile(dnbr_in, 90))
        p95 = float(np.percentile(dnbr_in, 95))
        ha_low = float(((dnbr_in >= 0.10) & ((dnbr_in - bg_med) >= 0.12)).sum() * px_ha)
        ha_mod = float(((dnbr_in >= 0.27) & ((dnbr_in - bg_med) >= 0.15)).sum() * px_ha)
        return {
            "eval_pixels": int(ev.sum()),
            "bg_pixels": int(bg.sum()),
            "dnbr_bg_median": round(bg_med, 4),
            "dnbr_min": round(float(np.min(dnbr_in)), 4),
            "dnbr_median": round(float(np.median(dnbr_in)), 4),
            "dnbr_p90": round(p90, 4),
            "dnbr_p95": round(p95, 4),
            "dnbr_max": round(float(np.max(dnbr_in)), 4),
            "frac_abs_dnbr_gt_2": round(float((np.abs(dnbr_in) > 2.0).mean()), 4),
            "s2_scar_ha_low_plus": round(ha_low, 2),
            "s2_burned_area_ha": round(ha_mod, 2),
        }

    # Diagnostic pixel counts on raw reflectance
    pre_neg_nir = int((pre_v_raw & (pre["nir"] < 0)).sum())
    pre_neg_swir = int((pre_v_raw & (pre["swir"] < 0)).sum())
    post_neg_nir = int((post_v_raw & (post["nir"] < 0)).sum())
    post_neg_swir = int((post_v_raw & (post["swir"] < 0)).sum())

    # Check alternative post-fire candidates
    first_dt = datetime.fromisoformat(str(row.first_seen_utc).replace("Z", "+00:00"))
    last_dt = datetime.fromisoformat(str(row.last_seen_utc).replace("Z", "+00:00"))
    post_cands = search_items(bbox, last_dt + timedelta(days=1), last_dt + timedelta(days=45), max_cloud=50.0, limit=15)
    post_cands_summary = [
        {
            "id": it["id"],
            "datetime": it["properties"]["datetime"],
            "cloud_cover": round(float(it["properties"].get("eo:cloud_cover", -1.0)), 2),
            "days_after_last_seen": round((datetime.fromisoformat(it["properties"]["datetime"].replace("Z", "+00:00")) - last_dt).total_seconds() / 86400.0, 1),
        }
        for it in sorted(post_cands, key=lambda x: x["properties"]["datetime"])
    ]

    # Envelope coverage by pre/post MGRS tiles
    env_px_total = int(env_mask_orig.sum())
    env_px_valid_raw = int((env_mask_orig & both_raw).sum())

    return {
        "event_id": row.event_id,
        "pre_item_id": pre_id,
        "pre_datetime": pre["datetime"],
        "post_item_id": post_id,
        "post_datetime": post["datetime"],
        "pixel_size_m": [round(abs(tfm.a), 2), round(abs(tfm.e), 2)],
        "pixel_ha": round(px_ha, 4),
        "used_500m_buffer": used_500m_buffer,
        "envelope_pixels_total": env_px_total,
        "envelope_pixels_both_valid_raw": env_px_valid_raw,
        "envelope_valid_coverage_pct": round(100.0 * env_px_valid_raw / env_px_total, 2) if env_px_total else 0.0,
        "scale_offset_pre_nir": pre["scale_offset_nir"],
        "scale_offset_post_nir": post["scale_offset_nir"],
        "negative_reflectance_pixels_in_chip": {
            "pre_nir_lt_0": pre_neg_nir,
            "pre_swir_lt_0": pre_neg_swir,
            "post_nir_lt_0": post_neg_nir,
            "post_swir_lt_0": post_neg_swir,
            "pre_abs_nbr_gt_1": int((pre_v_raw & (np.abs(pre_nbr_raw) > 1.0)).sum()),
            "post_abs_nbr_gt_1": int((post_v_raw & (np.abs(post_nbr_raw) > 1.0)).sum()),
        },
        "reproduced_unclipped_s2_dnbr": compute_stats(pre_nbr_raw, post_nbr_raw_al, both_raw, env_mask_raw),
        "recomputed_clipped_0_1": compute_stats(pre_nbr_clp, post_nbr_clp_al, both_clp, env_mask_raw),
        "post_candidates_sorted_by_date": post_cands_summary[:8],
    }


def main() -> None:
    with open(ROOT / "data/platform/validation/v1_3/s2_dnbr_evidence.json", encoding="utf-8") as f:
        s2_list = json.load(f)

    # 1. Scan all 38 records in s2_dnbr_evidence.json
    anomalies = {
        "total_records": len(s2_list),
        "abs_dnbr_p95_gt_2": [],
        "abs_dnbr_p90_gt_2": [],
        "dnbr_bg_median_lt_minus_0_15": [],
        "confirmed_with_nonpositive_p90": [],
        "status_counts": {},
    }
    for r in s2_list:
        st = r.get("status")
        anomalies["status_counts"][st] = anomalies["status_counts"].get(st, 0) + 1
        p90 = r.get("dnbr_p90")
        p95 = r.get("dnbr_p95")
        bg = r.get("dnbr_bg_median")
        if p95 is not None and abs(p95) > 2.0:
            anomalies["abs_dnbr_p95_gt_2"].append({"event_id": r["event_id"], "dnbr_p95": p95, "dnbr_p90": p90, "dnbr_bg_median": bg})
        if p90 is not None and abs(p90) > 2.0:
            anomalies["abs_dnbr_p90_gt_2"].append({"event_id": r["event_id"], "dnbr_p90": p90})
        if bg is not None and bg < -0.15:
            anomalies["dnbr_bg_median_lt_minus_0_15"].append({"event_id": r["event_id"], "dnbr_bg_median": bg, "dnbr_p90": p90})
        if st == "confirmed" and p90 is not None and p90 <= 0.0:
            anomalies["confirmed_with_nonpositive_p90"].append({
                "event_id": r["event_id"], "dnbr_p90": p90, "dnbr_p95": p95, "dnbr_bg_median": bg, "s2_burned_area_ha": r.get("s2_burned_area_ha")
            })

    # 2. Live reproduction of 3 diagnostic cases
    gdf = gpd.read_parquet(ROOT / "data/platform/derived/v1.1.1/fire_events.parquet")
    s2_map = {r["event_id"]: r for r in s2_list}
    target_ids = [
        "EVT-20260220-4317S-7166W-e9bdebdb",  # Esquel/Trevelin (30.92 ha)
        "EVT-20240225-4183S-7122W-51052303",  # Negative p90 confirmed (1.36 ha)
        "EVT-20240126-4280S-7162W-cef0c04d",  # Arroyo Centinela (5971 ha official vs 176.92 ha S2)
    ]
    reproductions = {}
    for eid in target_ids:
        row = gdf[gdf["event_id"] == eid].iloc[0]
        rec = s2_map[eid]
        reproductions[eid] = analyze_case(row, rec["s2_pre_item_id"], rec["s2_post_item_id"])

    out = {"s2_evidence_scan": anomalies, "live_reproductions": reproductions}
    out_path = OUT_DIR / "s2_dnbr_audit.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"Wrote {out_path}")
    print("S2 Anomaly Scan:", json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in anomalies.items()}, indent=2))
    for eid, rep in reproductions.items():
        print(f"\n=== {eid} ===")
        print("Unclipped:", rep["reproduced_unclipped_s2_dnbr"])
        print("Clipped [0,1]:", rep["recomputed_clipped_0_1"])
        print("Neg refl pixels:", rep["negative_reflectance_pixels_in_chip"])
        print("Env valid coverage %:", rep["envelope_valid_coverage_pct"])


if __name__ == "__main__":
    main()
