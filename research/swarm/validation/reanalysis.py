"""Adversarial re-analysis R1-R12 (plan: REANALYSIS.md). Data 2012-2022, already inspected. Writes aggregates only.

Run: HUMO_LAB_DATA=<lab data> PYTHONPATH=<worktree> python research/swarm/validation/reanalysis.py
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "research" / "autonomous_engine_recovery"), str(ROOT)]
import numpy as np, pandas as pd
from scipy.spatial import cKDTree
from scipy.stats import fisher_exact
from sklearn.linear_model import LogisticRegression

from humo_platform.validation.protocol import bounds, calibration_report, cluster_ci, risk_coverage, rogan_gladen, widest_ci
from lab.cluster import bcubed, st_components
from lab.data import AOI, DATA, DEV_END, SEED, VIIRS_START, firms, match, perimeters, season
from lab.e2util import labelled
from lab.events import argentina, chile, site

R = {}
r3 = lambda o: {k: r3(v) for k, v in o.items()} if isinstance(o, dict) else [r3(v) for v in o] if isinstance(o, (list, tuple)) else round(float(o), 3) if isinstance(o, (float, np.floating)) else int(o) if isinstance(o, np.integer) else o


def ci(y, by, **kw):
    w = widest_ci(np.asarray(y, float), by, **kw)
    return {"k": float(np.sum(y)), "n": w["n"], "p": w["estimate"], "widest": w["ci"], **{k: [v["clusters"], v["ci"]] for k, v in w["by"].items()}}


# ------------------------------------------------------------ R1 detection of mapped fires
per, d = perimeters(), firms("viirs-snpp", AOI)
size = pd.cut(per.area_ha, [10, 25, 100, 1000, 1e6], labels=["10-25", "25-100", "100-1000", ">=1000"], right=False).astype(str)
hot, big = per.datesrc.str.contains("hotspot"), per.area_ha >= 100


def hits(margin=7, years=0):
    q = per.copy(); q["t0"] += pd.Timedelta(days=7 - margin); q["t1"] -= pd.Timedelta(days=7 - margin)
    h = np.zeros(len(per)); h[np.unique(match(d, q, 750, years)[1])] = 1
    ok = (q.t0 + pd.DateOffset(years=years) >= VIIRS_START) & (q.t1 + pd.DateOffset(years=years) < DEV_END)
    return np.where(ok, h, np.nan)


H = {m: hits(m) for m in (0, 7, 30, 60)}
N = {m: np.nanmean([hits(m, y) for y in (-2, -1, 1, 2)], axis=0) for m in H}
by = {"complex": per.complex_id, "year": per.fy}
sub = lambda m, y: ci(y[m], {k: v[m] for k, v in by.items()})
G = {**{k: size == k for k in ("10-25", "25-100", "100-1000", ">=1000")}, ">=100": big, "all": size != ""}
corr = lambda p, c: (p - c) / (1 - c)
R["R1"] = {"by_size": {k: sub(m, H[7]) | {"chance": np.nanmean(N[7][m]), "corrected": corr(H[7][m].mean(), np.nanmean(N[7][m]))} for k, m in G.items()},
           "by_date_source": {f"{k}|{'hotspot' if h else 'other'}": sub(m & (hot == h), H[7]) for k, m in G.items() for h in (True, False)},
           "by_margin_days": {m: {k: [int(H[m][g].sum()), int(g.sum()), float(np.nanmean(N[m][g])), float(corr(H[m][g].mean(), np.nanmean(N[m][g])))] for k, g in (("all", G["all"]), ("<100", ~big), (">=100", big))} for m in H},
           "window_days": {"hotspot": float((per.t1 - per.t0)[hot].dt.days.median()), "other": float((per.t1 - per.t0)[~hot].dt.days.median())},
           "by_window_tercile": {str(k): [int(v.sum()), len(v)] for k, v in pd.Series(H[7]).groupby(pd.qcut((per.t1 - per.t0).dt.days.to_numpy(), 3))},
           "share_of_test_fires_in_2021": float((per.fy[per.fy >= 2017] == 2021).mean()), "test_by_year": {int(y): [int(H[7][per.fy == y].sum()), int((per.fy == y).sum())] for y in range(2017, 2023)}}

# ------------------------------------------------------------ events
e = argentina(); e = e[e.in_area & e.split.isin(["DEV", "TEST"])].copy()
e["site"], e["fy"] = site(e), season(e.t0)
T, D = e.split.eq("TEST"), e.split.eq("DEV")
E8 = pd.DataFrame([json.loads(f.read_text()) | {"ev": f.stem} for f in (DATA / "e8").glob("*.json")]).set_index("ev")
E6 = pd.DataFrame([json.loads(f.read_text()) | {"ev": f.stem.split("__")[0], "kind": f.stem.split("__")[1]} for f in (DATA / "e6").glob("*.json")])
E8["scar"], E6["scar"] = E8.status.eq("burn_scar_detected"), E6.status.eq("burn_scar_detected")
B = lambda q: {"site": q.site, "year": q.fy}

# ------------------------------------------------------------ R2 "probable wildfire"
pw = e[T & e.evidence_tier.eq("probable_wildfire")]
res = {"mapped_ge10ha": ci(pw.ref, B(pw)), "is_vegetation_fire_no_assumptions": bounds([True if r else None for r in pw.ref], B(pw))}
late = pw[pw.t0 >= pd.Timestamp("2018-12-15", tz="UTC")]
s8 = E8[E8.tier.eq("probable_wildfire")]; un = int((~late.ref).sum()); f8 = [int(s8.scar.sum()), len(s8)]
lohi = cluster_ci(s8.scar.astype(float), e.site.reindex(s8.index))["ci"]
res["since_2018_12_15"] = {"events": len(late), "mapped": int(late.ref.sum()), "unreferenced": un, "unreferenced_sampled_with_scar": f8,
                           "mapped_or_scar_estimate": (late.ref.sum() + un * f8[0] / f8[1]) / len(late), "mapped_or_scar_sampling_range": [(late.ref.sum() + un * x) / len(late) for x in lohi]}
L, ev = labelled()[1], pd.read_parquet(DATA / "cache" / "a0_links.parquet").event_id.to_numpy()
mm = {}
for m in (0, 7, 30, 60):
    q = per.copy(); q["t0"] += pd.Timedelta(days=7 - m); q["t1"] -= pd.Timedelta(days=7 - m)
    mm[m] = [int(pw.index.isin(ev[match(d, q)[0]]).sum()), len(pw)]
res["mapped_by_time_margin"] = mm; R["R2"] = res

# ------------------------------------------------------------ R3 signal model, honest folds
X = np.log10(e[["n"]]).to_numpy(); tier = np.c_[e.evidence_tier.eq("probable_wildfire"), e.evidence_tier.eq("suspected_wildfire")].astype(float); y = e.ref.astype(int).to_numpy()
sl = e.groupby("site").lat.mean(); block = e.site.map(pd.qcut(sl, 5, labels=False)).to_numpy()


def fold(Z, g):
    p = np.full(len(y), np.nan)
    for k in np.unique(g):
        te = g == k
        p[te] = LogisticRegression(C=1.0).fit(Z[~te], y[~te]).predict_proba(Z[te])[:, 1]
    return p


R["R3"] = {}
for name, g in (("leave_year_out", e.fy.to_numpy()), ("leave_latitude_block_out", block), ("dev_to_test", None)):
    q, sel = e, np.ones(len(e), bool)
    if g is None:
        sel = T.to_numpy(); q = e[T]; fit = lambda Z: LogisticRegression(C=1.0).fit(Z[~sel], y[~sel]).predict_proba(Z[sel])[:, 1]
        P1, P0, base = fit(X), fit(tier), np.full(sel.sum(), y[~sel].mean())
    else:
        P1, P0, base = fold(X, g), fold(tier, g), np.array([y[g != k].mean() for k in g])
    a, b = calibration_report(P1, y[sel], B(q), P0), calibration_report(P1, y[sel], B(q), base)
    R["R3"][name] = {"brier": a["brier"], "brier_tier": float(((P0 - y[sel]) ** 2).mean()), "brier_base": float(((base - y[sel]) ** 2).mean()), "diff_vs_tier": [a["brier_diff_vs_reference"]["estimate"], a["brier_diff_vs_reference"]["ci"], {k: v["ci"] for k, v in a["brier_diff_vs_reference"]["by"].items()}],
                     "diff_vs_base": [b["brier_diff_vs_reference"]["estimate"], b["brier_diff_vs_reference"]["ci"]], "recalibration": a["recalibration"], "recalibration_ci": a["recalibration_ci"], "reliability": a["reliability"],
                     "aurc_signal_vs_tier": [risk_coverage(P1, y[sel])["aurc_max"], risk_coverage(P0, y[sel])["aurc_max"]]}
    if name == "leave_year_out":
        R["R3"][name]["per_year"] = {int(k): {"n": int((e.fy == k).sum()), "ref": int(y[e.fy == k].sum()), "sum_p": P1[e.fy == k].sum(), "brier_diff": float((((P1 - y) ** 2) - ((P0 - y) ** 2))[e.fy == k].mean())} for k in sorted(e.fy.unique())}
        resid = P1 - y
    if name == "leave_latitude_block_out":
        R["R3"][name]["per_block"] = {int(k): {"n": int((block == k).sum()), "ref": int(y[block == k].sum()), "sum_p": P1[block == k].sum()} for k in range(5)}

# ------------------------------------------------------------ R4 prototype statement
q = e[T]; pq = LogisticRegression(C=1.0).fit(X[~T], y[~T]).predict_proba(X[T])[:, 1]; q = q.assign(p=pq); k = q[(q.p >= .5) & (q.rec < 3) & (q.nonveg <= .5)]
R["R4"] = ci(k.ref, B(k)) | {"complexes_among_hits": int(k.complex_id.nunique()), "by_year": k.groupby("fy").ref.agg(["sum", "size"]).astype(int).T.to_dict("list"),
                              "threshold_sweep": {str(t): [int(q.ref[(q.p >= t) & (q.rec < 3)].sum()), int(((q.p >= t) & (q.rec < 3)).sum())] for t in (.3, .4, .5, .6, .7)}}

# ------------------------------------------------------------ R5 independence of TEST
xy = e[["x", "y"]].to_numpy(); near = cKDTree(xy[D]).query(xy[T])[0] / 1000; t = e[T].assign(near=near)
f = lambda m: {"n": int(m.sum()), "ref": int(t.ref[m].sum())}
pt = pq; df = (pt - t.ref) ** 2 - (LogisticRegression(C=1.0).fit(tier[~T], y[~T]).predict_proba(tier[T])[:, 1] - t.ref) ** 2
new = t.near > 5
pc = np.array([[g.centroid.x, g.centroid.y] for g in per.geometry]) / 1000; te = (per.split == "TEST").to_numpy()
nn = cKDTree(pc[~te]).query(pc[te])[0]


def icc(v, g):
    z = pd.DataFrame({"v": v, "g": g}); a = z.groupby("g").v.agg(["size", "mean", "var"]); k_, n_ = len(a), len(z)
    msb = (a["size"] * (a["mean"] - z.v.mean()) ** 2).sum() / (k_ - 1); msw = ((a["size"] - 1) * a["var"].fillna(0)).sum() / (n_ - k_); m0 = (n_ - (a["size"] ** 2).sum() / n_) / (k_ - 1)
    return float((msb - msw) / (msb + (m0 - 1) * msw))


rng = np.random.default_rng(SEED); pairs = cKDTree(xy).query_pairs(50000, output_type="ndarray"); dist = np.hypot(*(xy[pairs[:, 0]] - xy[pairs[:, 1]]).T) / 1000; z = (resid - resid.mean()) / resid.std(); bands = ((0, 1), (1, 5), (5, 20), (20, 50))
cor = {}
for a, b in bands:
    m = (dist > a if a else dist >= 0) & (dist <= b); i, j = pairs[m].T; obs = float((z[i] * z[j]).mean()); null = [(lambda w: (w[i] * w[j]).mean())(rng.permutation(z)) for _ in range(500)]
    cor[f"{a}-{b} km"] = {"pairs": int(m.sum()), "r": obs, "p_perm": float((1 + np.sum(np.abs(null) >= abs(obs))) / 501)}
R["R5"] = {"test_events": f(t.near >= 0), "test_events_within_5km_of_a_DEV_event": f(~new), "test_events_new_places": f(new), "within_1km": f(t.near <= 1), "sites": int(t.site.nunique()), "sites_shared_with_dev": int(len(set(t.site) & set(e.site[D]))), "largest_site_events": int(t.site.value_counts().iloc[0]), "recurrent_test_events_total_and_at_largest_site": [int(((t.rec >= 3) | (t.nonveg > .5)).sum()), int((((t.rec >= 3) | (t.nonveg > .5)) & (t.site == t.site.value_counts().index[0])).sum())],
           "brier_diff_new_places": ci(df[new], B(t[new]), proportion=False) | {"k": None}, "test_perimeters_within_5km_of_dev_perimeter_centroid": [int((nn <= 5).sum()), int(te.sum())],
           "icc_residual_site": icc(resid, e.site), "icc_residual_year": icc(resid, e.fy), "icc_outcome_site": icc(y, e.site), "icc_outcome_year": icc(y, e.fy), "residual_correlation_by_distance": cor}

# ------------------------------------------------------------ R6 recurrence and truncated history
full = e.t0 >= VIIRS_START + pd.Timedelta(days=30 + 36 * 30.44); rk = e.rec >= 3
R["R6"] = {"full_history_from": str((VIIRS_START + pd.Timedelta(days=30 + 36 * 30.44)).date()), "dev_events_with_full_history": [int((D & full).sum()), int(D.sum())], "dev_reference_events_with_full_history": [int((D & full & e.ref).sum()), int((D & e.ref).sum())],
           "other_events_flagged": {k: ci(rk[m], B(e[m])) for k, m in (("DEV_truncated", D & ~full & ~e.ref), ("DEV_full", D & full & ~e.ref), ("TEST", T & ~e.ref))},
           "reference_events_flagged": {k: [int(rk[m].sum()), int(m.sum()), int(e.complex_id[m].nunique())] for k, m in (("DEV_full", D & full & e.ref), ("TEST", T & e.ref))},
           "all_reference_full_history_upper": cluster_ci(rk[full & e.ref].astype(float), e.complex_id[full & e.ref])["ci"], "dev_sweep_full_history": {K: int((e.rec[D & full & e.ref] >= K).sum()) for K in (1, 2, 3, 4)}}

# ------------------------------------------------------------ R7 scar test, conditional and unconditional
z6 = E6.assign(fy=e.fy.reindex(E6.ev).to_numpy(), site=e.site.reindex(E6.ev).to_numpy()); R["R7"] = {}
for k, g in z6.groupby("kind"):
    R["R7"][k] = ci(g.scar, {"complex": g.complex_id, "year": g.fy})
late_c = per[per.t1 >= pd.Timestamp("2018-12-15", tz="UTC")].groupby("complex_id").agg(area=("area_ha", "sum"), fy=("fy", "min")); sc = z6[z6.kind.eq("fire")].groupby("complex_id").scar.any(); dt = pd.Series(H[7], per.index).groupby(per.complex_id).max()
late_c["det"], late_c["scar"] = dt.reindex(late_c.index), sc.reindex(late_c.index).fillna(False)
R["R7"]["chain_by_complex"] = {k: {"detected": [int(g.det.sum()), len(g)], "scar_found": ci(g.scar.astype(float), {"complex": g.index, "year": g.fy})} for k, g in (("all", late_c), ("<100 ha", late_c[late_c.area < 100]), (">=100 ha", late_c[late_c.area >= 100]))}

# ------------------------------------------------------------ R8 events without a perimeter
E8["site"], E8["fy"] = e.site.reindex(E8.index), e.fy.reindex(E8.index); usable = E8.status.isin(["burn_scar_detected", "no_scar_detected"]); yy = [bool(s) if u else None for s, u in zip(E8.scar, usable)]
b8 = bounds(yy, B(E8)); sens, fpr = R["R7"]["fire"]["widest"], R["R7"]["control_minus_1y"]["widest"]; rec = E8.rec.ge(3) | E8.nonveg.gt(.5); tab = [[int((E8.scar & rec).sum()), int((~E8.scar & rec).sum())], [int((E8.scar & ~rec).sum()), int((~E8.scar & ~rec).sum())]]
nr = E8[~rec]
R["R8"] = {"bounds": b8, "true_scar_share_given_test_errors": rogan_gladen(b8["ci"], sens, fpr), "point_corrected": (12 / 40 - 1 / 28) / (24 / 29 - 1 / 28), "expected_false_scars_in_40": [40 * v for v in (fpr[0], 1 / 28, fpr[1])],
           "recurrent_vs_not": tab, "fisher_two_sided_p": float(fisher_exact(tab)[1]), "recurrent_sites": int(E8.site[rec].nunique()), "detections_recurrent_vs_not_median": [float(E8.n_det[rec].median()), float(nr.n_det.median())],
           "scars_ge_2ha": int((E8.s2_burned_area_ha[E8.scar].astype(float) >= 2).sum()), "recurrent_max_spread_km": float(max(np.hypot(*(e.loc[i, ["x", "y"]].astype(float) - e.loc[j, ["x", "y"]].astype(float))) for i in E8.index[rec] for j in E8.index[rec]) / 1000), "at_recurrent": cluster_ci(E8.scar[rec].astype(float), E8.site[rec]), "not_recurrent": ci(nr.scar, B(nr))}

# ------------------------------------------------------------ R9 clustering
D2, M = labelled(); x_, y_, dy = D2.x.to_numpy(), D2.y.to_numpy(), D2.day.to_numpy(); A0 = pd.factorize(ev)[0]; A1 = st_components(x_, y_, dy, 2, 5); R["R9"] = {}; cfy = per.groupby("complex_id").fy.min()
for sp in ("DEV", "TEST"):
    q = M[M.split == sp]; tr = q.complex_id.to_numpy(); b0, b1 = bcubed(A0[q.i], tr), bcubed(A1[q.i], tr); df_ = b1["f1"] - b0["f1"]; yr = cfy.reindex(b0["unit"]).to_numpy()
    R["R9"][sp] = {"diff_2km_minus_production": ci(df_, {"complex": b0["unit"], "year": yr}, proportion=False) | {"k": None}, "complexes": len(df_), "complexes_that_differ": int((np.abs(df_) > 1e-9).sum()), "min_detectable_diff_80pct": 2.8 * float(df_.std(ddof=1) / len(df_) ** .5), "perfect_in_production": int((b0["f1"] > .999).sum()), "production_f1": ci(b0["f1"], {"complex": b0["unit"], "year": yr})}

# ------------------------------------------------------------ R10 area interval
q = argentina(); q = q[q.in_area & q.ref].sort_values("n", ascending=False).drop_duplicates("complex_id"); ar = np.log10(per.groupby("complex_id").area_ha.sum().reindex(q.complex_id).to_numpy()); sp = per.groupby("complex_id").split.first().reindex(q.complex_id).to_numpy(); Z = np.c_[np.ones(len(q)), np.log10(q.thermal_envelope_km2 * 100)]; dv = sp == "DEV"
fit = lambda A, b: np.linalg.lstsq(A, b, rcond=None)[0]; loo = np.array([ar[dv][i] - Z[dv][i] @ fit(np.delete(Z[dv], i, 0), np.delete(ar[dv], i)) for i in range(dv.sum())]); w = np.sort(np.abs(loo))[int(np.ceil(.9 * (len(loo) + 1))) - 1]; cov = np.abs(ar[~dv] - Z[~dv] @ fit(Z[dv], ar[dv])) <= w
R["R10"] = ci(cov, {"complex": q.complex_id[~dv], "year": cfy.reindex(q.complex_id[~dv])})

# ------------------------------------------------------------ R11 Chile
c = chile(); bins = [1, 2, 5, 10, 25, 1e9]; lab = ["1", "2-4", "5-9", "10-24", ">=25"]
R["R11"] = {"ref_rate_by_n": {l: {"argentina": float(a), "chile": float(b)} for l, a, b in zip(lab, e.groupby(pd.cut(e.n, bins, right=False, labels=lab), observed=True).ref.mean(), c.groupby(pd.cut(c.n, bins, right=False, labels=lab), observed=True).ref.mean())},
            "chile_recurrent_share": float((c.rec >= 3).mean()), "chile_ge25_not_recurrent": [int(c.ref[(c.n >= 25) & (c.rec < 3)].sum()), int(((c.n >= 25) & (c.rec < 3)).sum())], "chile_in_fire_season_nov_mar_ge25": [int(c.ref[(c.n >= 25) & c.t0.dt.month.isin([11, 12, 1, 2, 3])].sum()), int(((c.n >= 25) & c.t0.dt.month.isin([11, 12, 1, 2, 3])).sum())]}

# ------------------------------------------------------------ R12 MCD64A1
m7 = pd.DataFrame([json.loads(f.read_text()) | {"fire_id": f.stem} for f in (DATA / "e7").glob("*.json")]); m7 = m7[m7.status.isin(["burn_area_detected", "no_burned_area_detected"])].merge(per[["fire_id", "fy"]], on="fire_id"); m7["hit"] = m7.status.eq("burn_area_detected")
R["R12"] = {k: ci(g.hit, {"complex": g.complex_id, "year": g.fy}) for k, g in m7.groupby(np.where(m7.area_ha >= 100, ">=100", "<100"))}

out = Path(__file__).with_name("reanalysis.json"); out.write_text(json.dumps(r3(R), indent=1), encoding="utf-8"); print(json.dumps(r3(R)))
