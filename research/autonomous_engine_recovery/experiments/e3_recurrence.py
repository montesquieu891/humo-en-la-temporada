import json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R), str(R.parents[1])]
import numpy as np, pandas as pd
from scipy.spatial import cKDTree
from humo_platform.engine.reference_sources import match_reference_volcano
from lab.data import AOI, RESULTS, firms, wilson
from lab.events import argentina
e = argentina(); w = lambda m, k: {"k": int((m & k).sum()), "n": int(m.sum()), "p": round(float(k[m].mean()), 4) if m.any() else None, "ci": wilson(int((m & k).sum()), int(m.sum()))}
fire = e.in_area & e.ref; res = {"sweep_dev": {K: w(fire & e.split.eq("DEV"), e.rec >= K) for K in (3, 4, 6, 9)}}
K = min([k for k, v in res["sweep_dev"].items() if v["p"] <= 0.02], default=None); res["selected_K"] = K
k = e.rec >= (K or 9)
res["test_reference_fires_flagged"] = w(fire & e.split.eq("TEST"), k); res["other_events_flagged"] = {s: w(e.in_area & ~e.ref & e.split.eq(s), k) for s in ("DEV", "TEST")}
ty = e.nonveg > 0.5; res["firms_type_static_or_volcano"] = {"reference_fires": w(fire, ty), "all_events": w(e.n > 0, ty), "recurrent_events_with_type": w(k, ty), "typed_events_that_are_recurrent": w(ty, k)}
v = pd.Series([match_reference_volcano(a, b) is not None for a, b in zip(e.lat, e.lon)], index=e.index); res["volcano_catalogue_vs_recurrent"] = w(k, v)
# list of recurrent places: 1 km cells with most distinct months over the whole history (audit list, not a discard list)
d = firms("viirs-snpp", AOI); c = d.assign(cx=(d.x // 1000), cy=(d.y // 1000), mon=d.t.dt.year * 12 + d.t.dt.month).groupby(["cx", "cy"]).agg(months=("mon", "nunique"), years=("t", lambda s: s.dt.year.nunique()), n=("x", "size"), lat=("latitude", "mean"), lon=("longitude", "mean"), type_nonveg=("type", lambda s: round(float((s != 0).mean()), 2)), frp_med=("frp", "median")).reset_index()
c = c.sort_values("months", ascending=False); keep = []
for r in c[c.months >= 6].itertuples():
    if all(np.hypot(r.cx - q.cx, r.cy - q.cy) > 3 for q in keep): keep.append(r)
res["recurrent_places"] = [{"lat": round(q.lat, 4), "lon": round(q.lon, 4), "months": int(q.months), "years": int(q.years), "n": int(q.n), "firms_nonveg_share": q.type_nonveg, "frp_median": round(q.frp_med, 1), "volcano": (lambda z: z[0].name if z else None)(match_reference_volcano(q.lat, q.lon))} for q in keep]
(RESULTS / "e3_recurrence.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8"); print(json.dumps(res, ensure_ascii=False))
