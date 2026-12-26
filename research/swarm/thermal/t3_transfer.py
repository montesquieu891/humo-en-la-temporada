"""T3. Why the Argentine signal model fails in Chile, and how many reference fires a new region needs.
Usage: python t3_transfer.py [--dry]  (--dry shuffles the Chilean labels)."""
import sys
import geopandas as gpd, shapely
from scipy.spatial import cKDTree
from sklearn.isotonic import IsotonicRegression
from common import *
from lab.data import conaf, perimeters
from lab.events import argentina, chile
from site_stats import chile_detections

DRY = "--dry" in sys.argv
rng = np.random.default_rng(SEED)
c, a = chile(), argentina(); c["fy"] = season(c.t0); a["fy"] = season(a.t0)
dc, lc = chile_detections(); C = conaf()
c["y"] = c.ref.astype(int)
if DRY:
    c["y"] = rng.permutation(c.y)
a = a[a.in_area & a.split.isin(["DEV", "TEST"])].copy(); a["y"] = a.ref.astype(int)
ll = lambda y, p: float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())
res = {"dry": DRY, "status": "already-inspected development data, not validation"}

# --- 1. decomposition of the excess log-loss
def decompose(n, y):
    x = logit(p_frozen(n)); b1 = irls(None, y, offset=x); b2 = irls(x[:, None], y)
    p1, p2 = expit(x + b1[0]), expit(b2[0] + b2[1] * x)
    iso = np.clip(IsotonicRegression(out_of_bounds="clip").fit(x, y).predict(x), 1e-4, 1 - 1e-4)
    L = [ll(y, expit(x)), ll(y, p1), ll(y, p2), ll(y, iso)]; ex = L[0] - L[3]
    return {"n": len(y), "ref": int(y.sum()), "observed": round(y.mean(), 4), "expected_frozen": round(expit(x).mean(), 4), "O/E": round(y.sum() / expit(x).sum(), 3), "logloss": dict(zip(("frozen", "intercept", "intercept_slope", "isotonic"), np.round(L, 4))),
            "share_removed_by_intercept": round((L[0] - L[1]) / ex, 3), "share_added_by_slope": round((L[1] - L[2]) / ex, 3), "intercept_shift": round(b1[0], 3), "slope": round(b2[1], 3)}
cell = lambda e, s=10000: (e.x // s).astype(int).astype(str) + "_" + (e.y // s).astype(int).astype(str)
c["cell"], a["cell"] = cell(c), cell(a)
dom = (c.rec < 3) & (c.nonveg <= .5)
n, y = c.n.to_numpy(), c.y.to_numpy()
sl = lambda i: irls(logit(p_frozen(n[i]))[:, None], y[i])[1]
def share(i):
    q = decompose(n[i], y[i]); return q["share_removed_by_intercept"]
res["decomposition"] = {"chile_all": decompose(n, y), "chile_domain_of_use": decompose(c.n[dom].to_numpy(), c.y[dom].to_numpy()), "slope_ci": widest(sl, c.cell.to_numpy(), c.fy.to_numpy(), n=400), "intercept_share_ci": widest(share, c.cell.to_numpy(), c.fy.to_numpy(), n=400)}
pr = lambda q: q.y.mean() / (1 - q.y.mean()); res["base_rate_odds_ratio_ARG/CHILE"] = round(pr(a) / pr(c), 2)

# --- 2. matching rule
from lab.data import AOI, match
d = firms("viirs-snpp", AOI); L = pd.read_parquet(DATA / "cache" / "a0_links.parquet").event_id.to_numpy(); per = perimeters(margin_days=7); tr = cKDTree(d[["x", "y"]].to_numpy())
pt0, pt1 = per.t0 + pd.Timedelta(days=7 - 1), per.t1 - pd.Timedelta(days=8) + pd.Timedelta(days=3)
geoms = shapely.simplify(per.geometry.values, 30)
def point_in(g):
    x0, y0, x1, y1 = g.bounds
    while True:
        q = rng.uniform([x0, y0], [x1, y1], (64, 2)); k = shapely.contains_xy(g, q[:, 0], q[:, 1])
        if k.any(): return q[k][0]
rates = []
for _ in range(20):
    hit = set()
    for k in range(len(per)):
        ix = np.asarray(tr.query_ball_point(point_in(geoms[k]), 1000 + np.sqrt(per.area_ha.iloc[k] * 1e4 / np.pi)), int)
        if len(ix):
            t = d.t.iloc[ix]; hit |= set(L[ix[((t >= pt0.iloc[k]) & (t < pt1.iloc[k])).to_numpy()]])
    rates.append([a.index.isin(hit).mean(), a.index.isin(hit)[a.n >= 25].mean()])
rates = np.array(rates)
res["matching_rule"] = {"argentina_polygon_rule": {"base_rate": round(a.y.mean(), 4), "rate_n>=25": round(a.y[a.n >= 25].mean(), 3)}, "argentina_chile_rule": {"base_rate_mean": round(rates[:, 0].mean(), 4), "range": np.round([rates[:, 0].min(), rates[:, 0].max()], 4).tolist(), "rate_n>=25": round(rates[:, 1].mean(), 3)}}
tc = cKDTree(dc[["x", "y"]].to_numpy()); tt = dc.t.to_numpy()
def chile_match(extra_m, before, after, shift=0):
    hit = set(); r = 1000 + extra_m + np.sqrt(C.area_ha * 1e4 / np.pi).to_numpy(); off = pd.DateOffset(years=shift)
    for k, ix in enumerate(tc.query_ball_point(np.c_[C.geometry.x, C.geometry.y], r)):
        ix = np.asarray(ix, int)
        if len(ix):
            q = dc.t.iloc[ix]; hit |= set(lc[ix[((q >= C.t0[k] + off - pd.Timedelta(days=before)) & (q < C.t1[k] + off + pd.Timedelta(days=after))).to_numpy()]])
    m = c.index.isin(hit); return m
res["matching_rule"]["chile"] = {}
for nm, k in {"rule": (0, 1, 3), "+2km": (2000, 1, 3), "+5km": (5000, 1, 3), "+-7d": (0, 7, 7), "+2km_+-7d": (2000, 7, 7)}.items():
    m = chile_match(*k); s = [chile_match(*k, shift=j) for j in (-1, 1)]
    res["matching_rule"]["chile"][nm] = {"base_rate": round(m.mean(), 4), "rate_n>=25": round(m[c.n >= 25].mean(), 3), "chance_base_rate(+-1y)": round(np.mean([q.mean() for q in s]), 4), "chance_n>=25": round(np.mean([q[c.n >= 25].mean() for q in s]), 3)}

# --- 3. density and burning season
def density(e, years):
    t = cKDTree(e[["x", "y"]].to_numpy()); return (np.array([len(q) for q in t.query_ball_point(e[["x", "y"]].to_numpy(), 10000)]) - 1) / years
allarg = argentina(); allarg = allarg[allarg.split.ne("NONE")]
c["dens"] = density(c, 6.4); a["dens"] = pd.Series(density(allarg, 10.4), index=allarg.index).reindex(a.index)
oe = lambda q: {"n": len(q), "ref": int(q.y.sum()), "observed": round(q.y.mean(), 4), "expected_frozen": round(p_frozen(q.n.to_numpy()).mean(), 4), "O/E": round(q.y.sum() / p_frozen(q.n.to_numpy()).sum(), 3), "rate_n>=25": [int(q.y[q.n >= 25].sum()), int((q.n >= 25).sum())]}
lo, hi = a.dens.quantile([.05, .95]); burn = c.t0.dt.month.isin([3, 4, 5])
res["density"] = {"events_within_10km_per_year": {"argentina_p5_p50_p95": np.round(a.dens.quantile([.05, .5, .95]), 2).tolist(), "chile_p5_p50_p95": np.round(c.dens.quantile([.05, .5, .95]), 2).tolist()},
    "chile_by_quartile": {str(k): oe(q) for k, q in c.groupby(pd.qcut(c.dens, 4, labels=["Q1", "Q2", "Q3", "Q4"]), observed=True)}, "chile_in_argentine_density_range": oe(c[c.dens.between(lo, hi)]), "chile_Mar-May": oe(c[burn]), "chile_Jun-Feb": oe(c[~burn]), "chile_argentine_density_and_Jun-Feb": oe(c[c.dens.between(lo, hi) & ~burn]), "chile_domain_density_Jun-Feb": oe(c[c.dens.between(lo, hi) & ~burn & dom]), "argentina": oe(a), "argentina_Mar-May": oe(a[a.t0.dt.month.isin([3, 4, 5])])}
Z = np.c_[np.log10(c.dens + .1), burn.astype(float)]; X = logit(p_frozen(n)); full = irls(np.c_[X, Z], y); p = expit(full[0] + np.c_[X, Z] @ full[1:])
res["density"]["adding_density_and_season_to_intercept_slope"] = {"logloss": round(ll(y, p), 4), "coef_logit_n,log10_density,Mar-May": np.round(full[1:], 3).tolist(), "note": "in sample"}

# --- 4. reference fires needed in a new region
def need(e, ms, reps=400, n_ref=25):
    x, yy = logit(p_frozen(e.n.to_numpy())), e.y.to_numpy(); b = irls(x[:, None], yy); P0 = expit(b[0] + b[1] * x); q0 = logit(p_frozen(n_ref)); t = expit(b[0] + b[1] * q0)
    g = [np.asarray(v) for v in pd.Series(np.arange(len(e))).groupby(e.cell.to_numpy()).groups.values()]; out = {"truth_p_at_25": round(float(t), 3), "base_rate": round(yy.mean(), 4), "m": {}}
    for m in ms:
        R = {"intercept": [], "intercept_slope": []}; N = []
        for _ in range(reps):
            i, s = [], 0
            while s < m:
                k = g[rng.integers(len(g))]; i.append(k); s += yy[k].sum()
            i = np.concatenate(i); N.append(len(i)); b1 = irls(None, yy[i], offset=x[i]); b2 = irls(x[i][:, None], yy[i], ridge=1e-3)
            for nm, (u, v) in {"intercept": (b1[0], 1.0), "intercept_slope": (b2[0], b2[1])}.items():
                R[nm].append((yy.sum() / expit(u + v * x).sum(), expit(u + v * q0) - t))
        out["m"][m] = {"events_needed_median": int(np.median(N)), **{nm: {"P(O/E in 0.8-1.25)": round(np.mean([.8 <= q[0] <= 1.25 for q in v]), 2), "P(|error at 25|<=0.10)": round(np.mean([abs(q[1]) <= .1 for q in v]), 2), "P(both)": round(np.mean([.8 <= q[0] <= 1.25 and abs(q[1]) <= .1 for q in v]), 2)} for nm, v in R.items()}}
    for nm in ("intercept", "intercept_slope"):
        out["min_m_" + nm] = next((m for m in ms if out["m"][m][nm]["P(both)"] >= .9), None)
    return out
ms = (10, 20, 30, 50, 75, 100, 150, 200, 300)
res["reference_fires_needed"] = {"chile_as_population": need(c, ms), "argentina_as_population": need(a, ms)}
save("t3_dry.json" if DRY else "t3_transfer.json", res)
