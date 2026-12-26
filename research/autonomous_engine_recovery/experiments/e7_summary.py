"""E7 summary: MCD64A1 detection by fire size, area ratio, and overlap with thermal detection (E1)."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from lab.data import DATA, RESULTS, wilson
rows = [json.loads(f.read_text()) | {"fire_id": f.stem} for f in (DATA / "e7").glob("*.json")]; d = pd.DataFrame(rows)
print(d.status.value_counts().to_dict(), [c for c in d.columns])
ok = d[d.status.isin(["burn_area_detected", "no_burned_area_detected"])].copy(); ok["hit"] = ok.status.eq("burn_area_detected")
ok["size"] = pd.cut(ok.area_ha, [0, 25, 100, 1000, 1e9], right=False, labels=["10-25", "25-100", "100-1000", ">=1000"])
q = lambda s: {"hit": int(s.sum()), "n": len(s), "p": round(float(s.mean()), 3), "ci": wilson(int(s.sum()), len(s))}
ok["ratio"] = ok.mcd64a1_burned_ha / ok.area_ha; h = ok[ok.hit]
res = {"status": d.status.value_counts().to_dict(), "by_size": {k: q(g.hit) for k, g in ok.groupby("size", observed=True)}, "all": q(ok.hit),
       "ge_100": q(ok[ok.area_ha >= 100].hit), "ratio_when_detected_p10_50_90": h.ratio.quantile([.1, .5, .9]).round(2).tolist(),
       "ratio_ge_100ha": h[h.area_ha >= 100].ratio.quantile([.1, .5, .9]).round(2).tolist(),
       "area_captured_total": round(float(ok.mcd64a1_burned_ha.fillna(0).sum() / ok.area_ha.sum()), 3)}
f = pd.read_csv(RESULTS / "e1_fires.csv"); print(f.columns.tolist())
f["fire_id"] = f.fire_id.astype(str); m = ok.merge(f, on="fire_id", suffixes=("", "_e1")); col = next(c for c in ("viirs-snpp_375", "snpp", "viirs-snpp", "hit_snpp") if c in f.columns) if any(c in f.columns for c in ("viirs-snpp_375", "snpp", "viirs-snpp", "hit_snpp")) else None
if col: res["thermal_x_mcd"] = pd.crosstab(m[col] > 0, m.hit).to_dict()
(RESULTS / "e7_mcd64a1.json").write_text(json.dumps(res, indent=1, default=str)); print(json.dumps(res, default=str))
