"""Isolate the radiometric error: Phase 1.3 code and scenes, changing ONLY how DN becomes reflectance.

  published     offset -0.1 on COGs that already carry it (exact Phase 1.3 code)
  audit_clip    same double offset plus the clip [0, 1] / >0 filter proposed by the independent audit
  corrected     offset not applied twice; DN <= 1 invalid; nothing else changed
"""
import json, subprocess, types, warnings
from concurrent.futures import ProcessPoolExecutor
from _catalog import events
warnings.filterwarnings("ignore")
SRC = subprocess.run(["git", "show", "0928894:humo_platform/validation/s2_dnbr.py"], capture_output=True, check=True).stdout.decode("utf-8")


def sub(s, a, b):
    assert s.count(a) == 1, a
    return s.replace(a, b)


def module(variant):
    s = SRC
    if variant == "corrected":
        s = sub(s, "nir = nir_raw * s_nir + o_nir", "nir = nir_raw * s_nir")
        s = sub(s, "swir = swir_raw * s_swir + o_swir", "swir = swir_raw * s_swir")
        s = sub(s, "& (nir_raw > 0) & (swir_raw > 0)", "& (nir_raw > 1) & (swir_raw > 1) & (nir <= 1) & (swir <= 1)")
    if variant == "audit_clip":
        s = sub(s, "nir = nir_raw * s_nir + o_nir", "nir = np.clip(nir_raw * s_nir + o_nir, 0, 1)")
        s = sub(s, "swir = swir_raw * s_swir + o_swir", "swir = np.clip(swir_raw * s_swir + o_swir, 0, 1)")
        s = sub(s, "& (nir_raw > 0) & (swir_raw > 0)", "& (nir_raw > 0) & (swir_raw > 0) & (nir > 0) & (swir > 0)")
    s = sub(s, '"env_opts"' if '"env_opts"' in s else '"GDAL_HTTP_TIMEOUT": "30",', '"GDAL_HTTP_TIMEOUT": "30", "CPL_VSIL_CURL_CACHE_SIZE": "268435456",')
    s = sub(s, '"dnbr_bg_median": round(dnbr_bg_med, 4),', '"dnbr_bg_median": round(dnbr_bg_med, 4), "eval_px": int(eval_valid.sum()), "dnbr_min": float(dnbr_in.min()), "dnbr_max": float(dnbr_in.max()), "dnbr_p50": float(np.median(dnbr_in)), "share_abs_dnbr_gt_2": float((np.abs(dnbr_in) > 2).mean()),')
    m = types.ModuleType(f"legacy_{variant}")
    exec(compile(s, m.__name__, "exec"), m.__dict__)
    return m


def work(row):
    warnings.filterwarnings("ignore")
    eid, g, la, lo, a, b = row
    return eid, {v: module(v).verify_event_s2_dnbr(eid, g, la, lo, a, b) for v in ("published", "corrected", "audit_clip")}


if __name__ == "__main__":
    old = {e["event_id"]: e for e in json.load(open("data/platform/validation/v1_3/s2_dnbr_evidence.json", encoding="utf-8"))}
    ev = events().set_index("event_id").loc[list(old)].sort_values("thermal_envelope_km2", ascending=False)
    rows = [(e, r.geometry, r.centroid_lat, r.centroid_lon, r.first_seen_utc.to_pydatetime(), r.last_seen_utc.to_pydatetime()) for e, r in ev.iterrows()]
    out = {}
    with ProcessPoolExecutor(8) as ex:
        for eid, res in ex.map(work, rows):
            o = old[eid]
            res["reproduces_phase_1_3"] = all(res["published"].get(k) == o.get(k) for k in ("status", "s2_pre_item_id", "s2_post_item_id", "s2_burned_area_ha", "dnbr_p90"))
            out[eid] = res
            print(eid, res["reproduces_phase_1_3"], [(res[v]["status"], res[v].get("s2_burned_area_ha"), round(res[v].get("share_abs_dnbr_gt_2", -1), 3)) for v in ("published", "audit_clip", "corrected")], flush=True)
    json.dump(out, open("audit/phase_1_3_1/outputs/s2_legacy_radiometry_isolation.json", "w"), indent=1)
