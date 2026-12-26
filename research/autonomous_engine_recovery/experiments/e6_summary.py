"""E6 summary: sensitivity on reference fires and false-scar rate on the same envelopes one year earlier."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from lab.data import DATA, RESULTS, wilson
d = pd.DataFrame([json.loads(f.read_text()) | {"ev": f.stem.split("__")[0]} for f in (DATA / "e6").glob("*.json")])
area = pd.read_csv(RESULTS / "e1_fires.csv").groupby("complex_id").area_ha.sum(); d["area_ref"] = d.complex_id.map(area); d["pos"] = d.status.eq("burn_scar_detected")
q = lambda s: {"k": int(s.sum()), "n": len(s), "p": round(float(s.mean()), 3) if len(s) else None, "ci": wilson(int(s.sum()), len(s)) if len(s) else None}
res = {"status": pd.crosstab(d.kind, d.status).to_dict("index")}
known = d[d.status.isin(["burn_scar_detected", "no_scar_detected"])]
for k, g in d.groupby("kind"):
    e = known[known.kind.eq(k)]; res[k] = {"scar_over_all": q(g.pos), "scar_over_evaluable": q(e.pos), "complexes": int(g.complex_id.nunique())}
f = known[known.kind.eq("fire")]; res["fire_by_detections"] = {n: q(g.pos) for n, g in f.groupby(pd.cut(f.n_det, [0, 4, 24, 1e9], labels=["1-4", "5-24", ">=25"]), observed=True)}
one = f[f.pos & f.groupby("complex_id").ev.transform("size").eq(1)]; r = one.s2_burned_area_ha.astype(float) / one.area_ref; res["s2_over_reference_area_p10_50_90"] = {"n": len(r), "v": r.quantile([.1, .5, .9]).round(2).tolist()}
def variants(v, key=None):
    S = v if isinstance(v, dict) else {}
    return [x["status"] == "burn_scar_detected" for k, x in S.items() if key is None or k == key]
d["all_variants"] = d.pos & d.sensitivity.map(lambda v: all(variants(v))); d["second_post"] = d.pos & d.sensitivity.map(lambda v: bool(variants(v, "second_post_scene")) and all(variants(v, "second_post_scene")))
res["exploratory_stricter_rules"] = {r: {k: q(g[r]) for k, g in d.groupby("kind")} for r in ("all_variants", "second_post")}
f0 = d[d.kind.eq("fire")]; res["fire_by_detections_over_all"] = {n: q(g.pos) for n, g in f0.groupby(pd.cut(f0.n_det, [0, 4, 24, 1e9], labels=["1-4", "5-24", ">=25"]), observed=True)}
import numpy as np; rng = np.random.default_rng(20261225)
for k, g in d.groupby("kind"):
    c = g.groupby("complex_id").pos.agg(["sum", "size"]).to_numpy(); ix = rng.integers(0, len(c), (2000, len(c))); b = c[ix, 0].sum(1) / c[ix, 1].sum(1); res[k]["ci_boot_by_complex"] = [round(float(v), 3) for v in np.quantile(b, [.025, .975])]; res[k]["complexes_with_any_scar"] = q(g.groupby("complex_id").pos.any())
(RESULTS / "e6_s2_specificity.json").write_text(json.dumps(res, indent=1, default=str)); print(json.dumps(res, default=str)); print(d[["ev", "kind", "status", "s2_burned_area_ha", "n_det", "area_ref"]].sort_values(["ev", "kind"]).to_string())
