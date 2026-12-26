"""E8 summary, plus replay of the prototype WITH the scar test (fires from E6 and the unreferenced random sample)."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from lab.data import DATA, RESULTS, wilson
from lab.engine import assess, load_config
from lab.events import argentina
cfg = load_config(); q = lambda s: {"k": int(s.sum()), "n": len(s), "ci": wilson(int(s.sum()), len(s))}
d = pd.DataFrame([json.loads(f.read_text()) | {"ev": f.stem} for f in (DATA / "e8").glob("*.json")]).set_index("ev"); d["scar"] = d.status.eq("burn_scar_detected"); d["recurrent"] = d.rec.ge(3) | d.nonveg.gt(.5)
e = argentina(); f = pd.DataFrame([json.loads(p.read_text()) | {"ev": p.stem.split("__")[0]} for p in (DATA / "e6").glob("*__fire.json")]).set_index("ev"); f["rec"], f["nonveg"] = e.rec, e.nonveg
C = lambda t, s2: t.apply(lambda r: assess({"n": int(r.n_det), "rec": int(r.rec), "nonveg": float(r.nonveg), "in_domain": True}, cfg, burned=r.status if s2 else None)["conclusion"], axis=1).value_counts().to_dict()
res = {"population": int(d.population.iloc[0]), "sample": len(d), "status": d.status.value_counts().to_dict(), "scar": q(d.scar), "scar_at_recurrent": q(d.scar[d.recurrent]), "scar_not_recurrent": q(d.scar[~d.recurrent]), "scar_by_tier": {k: q(g.scar) for k, g in d.groupby("tier")}, "scar_area_ha": sorted(d.s2_burned_area_ha[d.scar].astype(float).round(1)),
       "prototype": {"reference_fires_signal_only": C(f, False), "reference_fires_with_s2": C(f, True), "unreferenced_signal_only": C(d, False), "unreferenced_with_s2": C(d, True)}}
(RESULTS / "e8_unreferenced.json").write_text(json.dumps(res, indent=1)); print(json.dumps(res)); print(d.loc[d.scar, ["n_det", "rec", "tier", "s2_burned_area_ha", "lat", "lon"] if "lat" in d else ["n_det", "rec", "tier", "s2_burned_area_ha"]])
