"""Empirical test of the BOA offset: Earth Search COG DN vs. the unmodified ESA product (Planetary Computer).

For every Sentinel-2 scene used in Phase 1.3, read the same 20 m window of B8A and B12 from both archives.
If DN_pc - DN_es == 1000 the Earth Search COG already carries BOA_ADD_OFFSET and must NOT be shifted again.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import rasterio
import requests
from rasterio.windows import Window

ES = "https://earth-search.aws.element84.com/v1/search"
PC = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
SIGN = "https://planetarycomputer.microsoft.com/api/sas/v1/sign"
ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="30", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="1")
NEW = len(sys.argv) > 1 and sys.argv[1] == "v1_3_1"  # scenes selected by the corrected pipeline instead of Phase 1.3
if NEW:
    ids = set()
    for f in Path("data/platform/validation/v1_3_1/satellite").glob("*.json"):
        s2 = json.loads(f.read_text(encoding="utf-8"))["s2"]
        ids |= set(s2.get("s2_pre_item_ids") or []) | set(s2.get("s2_post_item_ids") or [])
    ids = sorted(ids)
else:
    ev = json.load(open("data/platform/validation/v1_3/s2_dnbr_evidence.json", encoding="utf-8"))
    ids = sorted({e[k] for e in ev for k in ("s2_pre_item_id", "s2_post_item_id") if e.get(k)})


def read(href, col, row, n=256):
    with rasterio.Env(**ENV), rasterio.open(href) as d:
        return d.read(1, window=Window(col, row, n, n)).astype(int)


def check(f):
    p, a = f["properties"], f["assets"]
    out = {"item_id": f["id"], "product_uri": p["s2:product_uri"], "processing_baseline": p["s2:processing_baseline"],
           "boa_offset_applied_flag": p.get("earthsearch:boa_offset_applied"), "stac_raster_offset": a["nir08"]["raster:bands"][0]["offset"]}
    try:
        # Same sensing datatake + tile; PC may host another reprocessing, so the exact product is recorded.
        sensing, tile = p["s2:product_uri"].split("_")[2], p["s2:product_uri"].split("_")[5]
        day = p["datetime"][:10]
        r = requests.post(PC, json={"collections": ["sentinel-2-l2a"], "bbox": f["bbox"], "datetime": f"{day}T00:00:00Z/{day}T23:59:59Z", "limit": 100}, timeout=60)
        r.raise_for_status()
        cand = [c for c in r.json()["features"] if tile in c["id"] and sensing in c["id"]]
        if not cand:
            return out | {"result": "not_in_planetary_computer"}
        stem = p["s2:product_uri"].replace(".SAFE", "")
        c = sorted(cand, key=lambda c: c["properties"].get("s2:product_uri", "") != p["s2:product_uri"])[0]
        out |= {"pc_product_uri": c["properties"].get("s2:product_uri"), "same_product": c["properties"].get("s2:product_uri") == p["s2:product_uri"],
                "pc_baseline": c["properties"].get("s2:processing_baseline")}
        for es_b, pc_b in (("nir08", "B8A"), ("swir22", "B12")):
            href = requests.get(SIGN, params={"href": c["assets"][pc_b]["href"]}, timeout=30).json()["href"]
            for col, row in ((2600, 2600), (1200, 2600), (3900, 2600), (2600, 1200), (2600, 3900)):
                x, y = read(a[es_b]["href"], col, row), read(href, col, row)
                ok = (x > 0) & (y > 0)
                if ok.sum() > 5000:
                    break
            d = (y - x)[ok]
            out[es_b] = {"n_px": int(ok.sum()), "dn_diff_median": float(np.median(d)) if d.size else None,
                         "share_exact_1000": round(float((d == 1000).mean()), 4) if d.size else None, "share_exact_0": round(float((d == 0).mean()), 4) if d.size else None,
                         "es_dn_min": int(x[ok].min()) if d.size else None, "pc_dn_min": int(y[ok].min()) if d.size else None}
        m = {out[b]["dn_diff_median"] for b in ("nir08", "swir22")}
        out["result"] = "offset_already_in_cog" if m == {1000.0} else "offset_not_in_cog" if m == {0.0} else "indeterminate"
    except Exception as e:
        out["result"] = f"error: {type(e).__name__}: {str(e)[:150]}"
    return out


fe = []
for i in range(0, len(ids), 80):
    fe += requests.post(ES, json={"ids": ids[i:i + 80], "collections": ["sentinel-2-l2a"], "limit": 100}, timeout=60).json()["features"]
with ThreadPoolExecutor(12) as ex:
    res = list(ex.map(check, sorted(fe, key=lambda f: f["id"])))
from collections import Counter
summary = Counter(f"flag={r['boa_offset_applied_flag']} same_product={r.get('same_product')} -> {r['result'][:60]}" for r in res)
Path(f"audit/phase_1_3_1/outputs/s2_boa_offset_empirical_check{'_v1_3_1' if NEW else ''}.json").write_text(json.dumps({"summary": summary, "scenes": res}, indent=1), encoding="utf-8")
print(json.dumps(summary, indent=1))
for r in res:
    if r["boa_offset_applied_flag"] is False or r["result"] not in ("offset_already_in_cog",):
        print(json.dumps(r))
