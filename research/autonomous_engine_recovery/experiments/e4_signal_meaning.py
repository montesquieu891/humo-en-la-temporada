import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from lab.data import RESULTS, SEED, boot, wilson
from lab.events import argentina, chile, design, site
a = argentina(); a = a[a.in_area & a.split.isin(["DEV", "TEST"])].copy(); a["site"] = site(a)
tiers = ["probable_wildfire", "suspected_wildfire"]
X = design(a); T = pd.DataFrame({t: a.evidence_tier.eq(t).astype(float) for t in tiers}); y = a.ref.astype(int); D = a.split.eq("DEV"); S = a.split.eq("TEST")
lr = lambda: make_pipeline(StandardScaler(), LogisticRegression(C=1.0)); gb = lambda: HistGradientBoostingClassifier(max_depth=3, max_iter=80, learning_rate=0.05, min_samples_leaf=15, random_state=SEED)
M = {"M0_current_tier": (T, lr), "M1_log_n": (X[["log_n"]], lr), "M2_logistic": (X, lr), "M3_boosting": (X, gb)}
res = {"n": {"DEV": [int(D.sum()), int(y[D].sum())], "TEST": [int(S.sum()), int(y[S].sum())]}, "cv_dev": {}, "test": {}}; P = {}
for k, (Z, f) in M.items():
    L = []
    for tr, te in GroupKFold(5).split(Z[D], y[D], a.site[D]):
        p = f().fit(Z[D].iloc[tr], y[D].iloc[tr]).predict_proba(Z[D].iloc[te])[:, 1]; L += list(-(y[D].iloc[te] * np.log(p) + (1 - y[D].iloc[te]) * np.log(1 - p)))
    res["cv_dev"][k] = {"log_loss": round(float(np.mean(L)), 4), "se": round(float(np.std(L) / len(L) ** .5), 4)}
    P[k] = f().fit(Z[D], y[D]).predict_proba(Z[S])[:, 1]
b = min(res["cv_dev"], key=lambda k: res["cv_dev"][k]["log_loss"]); lim = res["cv_dev"][b]["log_loss"] + res["cv_dev"][b]["se"]; sel = next(k for k in M if res["cv_dev"][k]["log_loss"] <= lim); res["selected"] = sel
yt = y[S].to_numpy(); st = a.site[S].to_numpy(); us = np.unique(st); by = {s: np.flatnonzero(st == s) for s in us}
for k, p in P.items():
    df = (p - yt) ** 2 - (P["M0_current_tier"] - yt) ** 2
    lo = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))); cal = LogisticRegression(C=1e6).fit(lo[:, None], yt)
    res["test"][k] = {"auc": round(roc_auc_score(yt, p), 3), "ap": round(average_precision_score(yt, p), 3), "brier": round(brier_score_loss(yt, p), 4), "brier_diff_vs_M0_ci": boot(lambda s: df[np.concatenate([by[i] for i in s])].mean(), us, 1000), "mean_p": round(float(p.mean()), 3), "obs": round(float(yt.mean()), 3), "cal_slope": round(float(cal.coef_[0, 0]), 2)}
# direct frequency table: what a detection count means
bins = [1, 2, 5, 10, 25, 1e9]; lab = ["1", "2-4", "5-9", "10-24", ">=25"]
tab = lambda e: {l: {"k": int(q.ref.sum()), "n": len(q), "p": round(float(q.ref.mean()), 3), "ci": wilson(int(q.ref.sum()), len(q))} for l, q in e.groupby(pd.cut(e.n, bins, right=False, labels=lab), observed=True)}
res["freq_by_n"] = {"argentina_DEV": tab(a[D]), "argentina_TEST": tab(a[S])}
res["freq_by_tier_TEST"] = {t: {"k": int(q.ref.sum()), "n": len(q), "p": round(float(q.ref.mean()), 3), "ci": wilson(int(q.ref.sum()), len(q))} for t, q in a[S].groupby("evidence_tier")}
c = chile(); res["freq_by_n"]["chile"] = tab(c)
res["transfer_chile"] = {}
for k in ("M1_log_n", "M2_logistic", "M3_boosting"):
    Z, f = M[k]; p = f().fit(Z[D], y[D]).predict_proba(design(c)[Z.columns])[:, 1]; res["transfer_chile"][k] = {"auc": round(roc_auc_score(c.ref, p), 3), "ap": round(average_precision_score(c.ref, p), 3), "mean_p": round(float(p.mean()), 3), "obs": round(float(c.ref.mean()), 3), "brier": round(brier_score_loss(c.ref, p), 4), "brier_base_rate": round(float(c.ref.mean() * (1 - c.ref.mean())), 4)}
(RESULTS / "e4_signal_meaning.json").write_text(json.dumps(res, indent=1)); print(json.dumps(res))
