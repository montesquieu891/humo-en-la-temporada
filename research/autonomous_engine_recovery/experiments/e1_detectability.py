"""E1: share of independently mapped fires >= 10 ha with satellite detections, with time-shift null control."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from scipy.spatial import cKDTree
from lab.data import *

BINS = [10, 25, 100, 1000, 1e6]
LAB = ["10-25", "25-100", "100-1000", ">=1000"]


def table(hit, area):
    out = {}
    b = pd.cut(area, BINS, labels=LAB, right=False)
    for k in LAB + ["all"]:
        m = np.ones(len(hit), bool) if k == "all" else (b == k).to_numpy()
        out[k] = {"k": int(hit[m].sum()), "n": int(m.sum()), "p": round(float(hit[m].mean()), 3) if m.any() else None, "ci": wilson(int(hit[m].sum()), int(m.sum()))}
    return out


per = perimeters()
P = {k: firms(k, AOI) for k in ("viirs-snpp", "modis", "viirs-jpss1")}
res = {"n_fires": len(per), "n_complexes": int(per.complex_id.nunique()), "window_days_median": float((per.t1 - per.t0).dt.days.median())}
hits = {}
for name, d in P.items():
    h = np.zeros(len(per), bool); h[np.unique(match(d, per)[1])] = True; hits[name] = h
S = hits["viirs-snpp"]
res["argentina_snpp"] = table(S, per.area_ha)
res["argentina_snpp_by_split"] = {s: table(S[per.split == s], per.area_ha[per.split == s])["all"] for s in ("DEV", "TEST")}
for b in (375, 1500):
    h = np.zeros(len(per), bool); h[np.unique(match(P["viirs-snpp"], per, b)[1])] = True
    res[f"argentina_snpp_buffer_{b}"] = table(h, per.area_ha)
nul = []
for y in (-2, -1, 1, 2):
    h = np.zeros(len(per), bool); h[np.unique(match(P["viirs-snpp"], per, 750, y)[1])] = True
    ok = (per.t0 + pd.DateOffset(years=y) >= VIIRS_START) & (per.t1 + pd.DateOffset(years=y) < DEV_END)
    nul.append((int(h[ok].sum()), int(ok.sum())))
res["null_time_shift"] = {"k": sum(a for a, _ in nul), "n": sum(b for _, b in nul), "p": round(sum(a for a, _ in nul) / sum(b for _, b in nul), 4)}
res["argentina_modis"] = table(hits["modis"], per.area_ha)
res["argentina_snpp_or_modis"] = table(S | hits["modis"], per.area_ha)
res["modis_only_fires"] = int((hits["modis"] & ~S).sum())
m = (per.fy >= 2019).to_numpy()
res["fy2019_2022"] = {"snpp": table(S[m], per.area_ha[m])["all"], "snpp_or_noaa20": table((S | hits["viirs-jpss1"])[m], per.area_ha[m])["all"], "snpp_or_noaa20_or_modis": table((S | hits["viirs-jpss1"] | hits["modis"])[m], per.area_ha[m])["all"]}

# Chile
c = conaf()
f = {k: firms(k, (-74, -44.1, -70.3, -37.9)) for k in ("viirs-snpp", "modis")}


def chile_hit(d, shift=0):
    tr = cKDTree(d[["x", "y"]].to_numpy()); t = d.t.astype("int64").to_numpy()
    r = 1000 + np.sqrt(c.area_ha * 1e4 / np.pi).to_numpy()
    a = (c.t0 + pd.DateOffset(years=shift) - pd.Timedelta(days=1)).astype(d.t.dtype).astype("int64").to_numpy(); b = (c.t1 + pd.DateOffset(years=shift) + pd.Timedelta(days=3)).astype(d.t.dtype).astype("int64").to_numpy()
    return np.array([bool(((t[i] >= u) & (t[i] < v)).any()) if len(i) else False for i, u, v in zip(tr.query_ball_point(np.c_[c.geometry.x, c.geometry.y], r), a, b)])


hc = chile_hit(f["viirs-snpp"]); hm = chile_hit(f["modis"])
res["chile_snpp"], res["chile_modis"], res["chile_snpp_or_modis"] = table(hc, c.area_ha), table(hm, c.area_ha), table(hc | hm, c.area_ha)
ns = [chile_hit(f["viirs-snpp"], y) for y in (1, 2)]
res["chile_null_time_shift"] = round(float(np.mean(ns)), 4)
RESULTS.mkdir(exist_ok=True)
(RESULTS / "e1_detectability.json").write_text(json.dumps(res, indent=1))
per.assign(hit_snpp=S, hit_modis=hits["modis"], hit_noaa20=hits["viirs-jpss1"]).drop(columns="geometry").to_csv(RESULTS / "e1_fires.csv", index=False)
print(json.dumps(res, indent=1))
