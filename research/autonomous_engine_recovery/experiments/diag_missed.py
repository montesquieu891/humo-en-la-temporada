"""Post hoc diagnostics (not pre-registered): missed large fires, system-level recall by class, wildfire labels on non-vegetation sites."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R), str(R.parents[1])]
import numpy as np, pandas as pd, shapely
from humo_platform.engine.reference_sources import match_reference_volcano
from lab.data import *
from lab.data import buffered
from lab.events import argentina
per, d = perimeters(), firms("viirs-snpp", AOI); g = buffered(per.fire_id, per.geometry.values, 750); f = pd.read_csv(RESULTS / "e1_fires.csv"); res = {}
res["missed_ge100"] = []
for k in f.index[(~f.hit_snpp) & (f.area_ha >= 100)]:
    q = d[shapely.contains_xy(g[k], d.x, d.y)]; dt = (q.t - per.t0[k]).dt.days; near = q[(dt > -400) & (dt < 400)]
    res["missed_ge100"].append({"fire_id": per.fire_id[k], "area_ha": round(per.area_ha[k]), "window": [str(per.t0[k].date()), str(per.t1[k].date())], "detections_within_400d": near.groupby(near.t.dt.strftime("%Y-%m")).size().to_dict()})
e = argentina(); L = pd.read_parquet(DATA / "cache" / "a0_links.parquet").event_id.to_numpy()
a, b = match(d, per); m = pd.DataFrame({"fire": b, "tier": e.evidence_tier.reindex(L[a]).to_numpy()}); wf = m[m.tier.isin(["probable_wildfire", "suspected_wildfire"])].fire.unique(); pw = m[m.tier.eq("probable_wildfire")].fire.unique()
bins = pd.cut(per.area_ha, [10, 25, 100, 1e6], labels=["10-25", "25-100", ">=100"], right=False)
r = lambda s: {str(k): {"k": int(per.index[v].isin(s).sum()), "n": int(v.sum()), "ci": wilson(int(per.index[v].isin(s).sum()), int(v.sum()))} for k, v in [(l, bins == l) for l in bins.cat.categories] + [("all", bins.notna())]}
res["system_recall_probable_or_suspected"], res["system_recall_probable"] = r(wf), r(pw)
w = e.evidence_tier.isin(["probable_wildfire", "suspected_wildfire"]); near = lambda la, lo, km: np.hypot((e.lat - la) * 111.2, (e.lon - lo) * 111.2 * np.cos(np.radians(la))) <= km
for n, la, lo, km in (("bariloche_landfill_2km", -41.1711, -71.3522, 2), ("cordon_caulle_vent_4km", -40.5213, -72.1475, 4)):
    q = near(la, lo, km); res[n] = {"events": int(q.sum()), "labelled_probable_or_suspected": int((q & w).sum()), "flagged_recurrent_rec>=3": int((q & (e.rec >= 3)).sum()), "wildfire_label_and_recurrent": int((q & w & (e.rec >= 3)).sum()), "tiers": e.evidence_tier[q].value_counts().to_dict()}
v = match_reference_volcano(-40.5213, -72.1475); res["caulle_vent_in_volcano_catalogue"] = v is not None; res["caulle_distance_to_catalogue_point_km"] = round(float(np.hypot((-40.590 + 40.5213) * 111.2, (-72.117 + 72.1475) * 84.5)), 1)
s = e.in_area & w; res["wildfire_labels_in_area_at_recurrent_sites"] = {x: [int((s & e.split.eq(x) & (e.rec >= 3)).sum()), int((s & e.split.eq(x)).sum())] for x in ("DEV", "TEST")}
(RESULTS / "diag.json").write_text(json.dumps(res, indent=1)); print(json.dumps(res))
