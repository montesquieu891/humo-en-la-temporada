"""T4. Usage: python t4_site_anomaly.py [--dry]"""
import sys
from scipy.stats import rankdata
from common import *
from site_stats import table

DRY = "--dry" in sys.argv
s = table(); s = s[s.m >= 1].copy(); s["y"] = s.ref.astype(int)
if DRY:
    s["y"] = np.random.default_rng(1).permutation(s.y)
lg = np.log10
S = {"past_max_ratio": np.maximum(lg(s.n / s.n_past_max), lg((s.frp + 1) / (s.frp_past_max + 1))), "raw_count": lg(s.n), "beyond_km": s.beyond_km}
R = {"exceeds_past_max": (s.n > s.n_past_max) | (s.frp > s.frp_past_max), "beyond_1km": s.beyond_km > 1, "count_ge_10": s.n >= 10}
def auc(v, y):
    k = y.sum()
    return np.nan if k in (0, len(y)) else (rankdata(v)[y == 1].sum() - k * (k + 1) / 2) / (k * (len(y) - k))
res = {"dry": DRY, "status": "already-inspected development data, not validation", "groups": {}}
G = {"CHILE_DEV_to_2016": (s.region == "CHILE") & (s.fy <= 2016), "CHILE_2017_2018": (s.region == "CHILE") & (s.fy >= 2017), "ARG_DEV_to_2016": (s.region == "ARG_AOI") & (s.fy <= 2016), "ARG_2017_2022": (s.region == "ARG_AOI") & s.fy.between(2017, 2022)}
G["ARG_2017_2022_not_FIRMS_static"] = G["ARG_2017_2022"] & (s.nonveg <= .5); G["ARG_2017_2022_study_area"] = G["ARG_2017_2022"] & s.in_area
for g, k in G.items():
    q = s[k]; y, u, fy = q.y.to_numpy(), q.unit.to_numpy(), q.fy.to_numpy(); o = {"events": len(q), "reference": int(y.sum()), "units": int(q.unit.nunique()), "units_with_reference": int(q[q.y == 1].unit.nunique()), "rules": {}}
    for n, r in R.items():
        z = r[k].to_numpy(); al = lambda i, z=z: z[i][y[i] == 0].mean(); hit = lambda i, z=z: z[i][y[i] == 1].mean() if y[i].sum() else np.nan
        o["rules"][n] = {"alarm": [int(z[y == 0].sum()), int((y == 0).sum()), round(al(np.arange(len(q))), 3)], "alarm_ci": widest(al, u, fy, n=1000)["ci"], "hit": [int(z[y == 1].sum()), int(y.sum())], "hit_ci": widest(hit, u, fy, n=1000)["ci"] if y.sum() >= 5 else None}
    if y.sum() >= 5:
        V = {n: v[k].to_numpy() for n, v in S.items()}; o["auc"] = {n: round(auc(v, y), 3) for n, v in V.items()}
        o["auc_diff_beyond_minus"] = {n: {"value": round(auc(V["beyond_km"], y) - auc(V[n], y), 3), **widest(lambda i, n=n: auc(V["beyond_km"][i], y[i]) - auc(V[n][i], y[i]), u, fy, n=1000)} for n in ("past_max_ratio", "raw_count")}
    res["groups"][g] = o
c, r = res["groups"]["CHILE_2017_2018"], res["groups"]["ARG_2017_2022"]; ci = c.get("auc_diff_beyond_minus", {}).get("past_max_ratio", {}).get("ci")
res["ADOPT"] = bool(ci and ci[0] > 0 and c["rules"]["beyond_1km"]["alarm"][2] <= .10 and r["rules"]["beyond_1km"]["alarm"][2] <= .10)
save("t4_dry.json" if DRY else "t4_site_anomaly.json", res)
