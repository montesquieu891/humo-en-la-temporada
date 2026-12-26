import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from lab.data import RESULTS, perimeters
from lab.events import argentina
e = argentina(); e = e[e.in_area & e.ref].sort_values("n", ascending=False).drop_duplicates("complex_id")  # dominant event of each complex
per = perimeters(); ar = per.groupby("complex_id").area_ha.sum(); sp = per.groupby("complex_id").split.first()
e["area"], e["sp"] = ar.reindex(e.complex_id).to_numpy(), sp.reindex(e.complex_id).to_numpy(); e["env_ha"] = e.thermal_envelope_km2 * 100
Y = np.log10(e.area); C = {"n": np.log10(e[["n"]]), "envelope": np.log10(e[["env_ha"]]), "n+envelope": np.log10(e[["n", "env_ha"]])}; D, S = (e.sp == "DEV").to_numpy(), (e.sp == "TEST").to_numpy()
fit = lambda Z, y: np.linalg.lstsq(np.c_[np.ones(len(Z)), Z], y, rcond=None)[0]; pr = lambda b, Z: np.c_[np.ones(len(Z)), Z] @ b
res = {"n": {"DEV": int(D.sum()), "TEST": int(S.sum())}, "envelope_over_area": {s: {q: round(float(np.quantile((e.env_ha / e.area)[m], v)), 2) for q, v in (("p10", .1), ("p50", .5), ("p90", .9))} for s, m in (("DEV", D), ("TEST", S))}, "models": {}}
f = lambda r: round(float(10 ** np.median(np.abs(r))), 2)
for k, Z in C.items():
    Z = Z.to_numpy(); y = Y.to_numpy(); ZD, yD = Z[D], y[D]
    loo = np.array([yD[i] - pr(fit(np.delete(ZD, i, 0), np.delete(yD, i)), ZD[i:i + 1])[0] for i in range(len(yD))])
    q = np.sort(np.abs(loo))[min(len(loo) - 1, int(np.ceil(0.9 * (len(loo) + 1))) - 1)]; b = fit(ZD, yD); r = y[S] - pr(b, Z[S])
    res["models"][k] = {"coef": [round(float(v), 3) for v in b], "loo_rmse_log10": round(float((loo ** 2).mean() ** .5), 3), "test_rmse_log10": round(float((r ** 2).mean() ** .5), 3), "test_median_factor": f(r), "interval90_factor": round(float(10 ** q), 2), "test_coverage90": [int((np.abs(r) <= q).sum()), len(r)]}
r = Y.to_numpy() - np.log10(e.env_ha.to_numpy()); res["models"]["envelope_as_area (current)"] = {"test_rmse_log10": round(float((r[S] ** 2).mean() ** .5), 3), "test_median_factor": f(r[S])}
res["selected"] = min((k for k in C), key=lambda k: res["models"][k]["loo_rmse_log10"])
(RESULTS / "e5_area.json").write_text(json.dumps(res, indent=1)); e.drop(columns=["t0", "t1"]).to_csv(RESULTS / "e5_pairs.csv"); print(json.dumps(res))
