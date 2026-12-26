"""T1 + D3. Usage: python t1_elapsed.py [--dry]  (--dry shuffles the TEST labels by event: checks the code without looking)."""
import sys
from common import *
from landmarks import HOURS, table

DRY = "--dry" in sys.argv
f = CACHE / "landmarks.parquet"
r = pd.read_parquet(f) if f.exists() else table()
r.to_parquet(f)
a = argentina(); a["u"] = units(a); a["y"] = a.ref.astype(int); a["fy"] = season(a.t0)
if DRY:
    k = a.split.eq("TEST"); a.loc[k, "y"] = np.random.default_rng(1).permutation(a.y[k])
use = a.in_area & (a.rec < 3) & (a.nonveg <= .5)
r = r[r.event.isin(a.index[use]) & r.split.isin(["DEV", "TEST"])].copy()
r["y"], r["u"], r["fy"] = r.event.map(a.y), r.event.map(a.u), r.event.map(a.fy)
D, T = r[r.split.eq("DEV")], r[r.split.eq("TEST")].reset_index(drop=True)
off = {h: float(irls(None, g.y.to_numpy(), offset=logit(p_frozen(g.n.to_numpy())))[0]) for h, g in D.groupby("h")}
base = {h: float(g.y.mean()) for h, g in D.groupby("h")}
P = {"frozen_partial_count": p_frozen(T.n.to_numpy()), "shift_per_horizon": expit(logit(p_frozen(T.n.to_numpy())) + T.h.map(off).to_numpy()), "constant_rate": T.h.map(base).to_numpy()}
y, u, fy = T.y.to_numpy(), T.u.to_numpy(), T.fy.to_numpy(); w = 1 / T.h.map(T.h.value_counts()).to_numpy() / len(HOURS)
wm = lambda v: lambda i: (w[i] * v[i]).sum() / w[i].sum()
al = np.arange(len(T)); res = {"dry": DRY, "inputs": input_hashes(), "status": "already-inspected development data, not validation", "shift_logit_DEV": {k: round(v, 3) for k, v in off.items()},
    "n": {s: {"events": int(q.event.nunique()), "reference_events": int(q[q.y == 1].event.nunique()), "units": int(q.u.nunique())} for s, q in (("DEV", D), ("TEST", T))}, "by_horizon": {}, "primary": {}}
for h in HOURS:
    m = (T.h == h).to_numpy(); hi = lambda p: p[m] >= .5
    res["by_horizon"][h] = {"n": int(m.sum()), "observed": round(y[m].mean(), 3), **{k: {"mean_p": round(p[m].mean(), 3), "brier": round(((p - y) ** 2)[m].mean(), 4), "p>=0.5": [int(y[m][hi(p)].sum()), int(hi(p).sum())]} for k, p in P.items()}}
c = P["shift_per_horizon"]
for k in ("frozen_partial_count", "constant_rate"):
    d = (c - y) ** 2 - (P[k] - y) ** 2
    res["primary"][f"brier_diff_vs_{k}"] = {"value": round(wm(d)(al), 4), **widest(wm(d), u, fy)}
gap = {k: round(abs(wm(y - p)(al)), 4) for k, p in P.items()}; res["primary"]["abs_calibration_gap"] = gap
q = res["primary"]; ok = lambda k: q[k]["ci"] is not None and q[k]["ci"][1] < 0
res["primary"]["ADOPT"] = bool(ok("brier_diff_vs_frozen_partial_count") and ok("brier_diff_vs_constant_rate") and gap["shift_per_horizon"] < gap["frozen_partial_count"])
# D3: final count, domain of use
res["D3_final_count_in_domain"] = {}
for s in ("DEV", "TEST"):
    e = a[use & a.split.eq(s)]; p, z = p_frozen(e.n.to_numpy()), e.y.to_numpy()
    res["D3_final_count_in_domain"][s] = {"n": len(e), "ref": int(z.sum()), "mean_p": round(p.mean(), 3), "observed": round(z.mean(), 3), "observed_minus_p": widest(lambda i: (z[i] - p[i]).mean(), e.u.to_numpy(), e.fy.to_numpy()), "brier": round(((p - z) ** 2).mean(), 4),
        "p>=0.5": [int(z[p >= .5].sum()), int((p >= .5).sum())], "max_n": int(e.n.max())}
save("t1_dry.json" if DRY else "t1_elapsed.json", res)
