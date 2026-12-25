"""Post hoc (NOT pre-registered). (a) How informative is the count available 24/72 h after the first detection?
(b) Sensitivity of E4 to the match distance. (c) Interval widths that an audit of 64 reserved events can reach."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from lab.data import DATA, RESULTS, SEED, wilson
from lab.e2util import labelled
from lab.events import argentina
a = argentina(); a = a[a.in_area & a.split.ne("NONE")].copy(); d, m = labelled()
ev = pd.read_parquet(DATA / "cache" / "a0_links.parquet").event_id.to_numpy(); day0 = pd.Series(ev).map(a.d0).to_numpy(); res = {"online": {}, "power": {}}
rng = np.random.default_rng(SEED)
for h in (12, 24, 72, None):
    k = d.day.to_numpy() - day0 <= (h / 24 if h else 1e9); n = pd.Series(ev[k]).value_counts().reindex(a.index).to_numpy(); x = np.log10(n)[:, None]; D, T = a.split.eq("DEV").to_numpy(), a.split.eq("TEST").to_numpy()
    p = LogisticRegression().fit(x[D], a.ref[D].astype(int)).predict_proba(x[T])[:, 1]; y = a.ref[T].astype(int).to_numpy(); hi = p >= .5; big = n[T] >= 10
    res["online"][f"{h}h" if h else "final"] = {"auc": round(roc_auc_score(y, p), 3), "ap": round(average_precision_score(y, p), 3), "brier": round(brier_score_loss(y, p), 4), "p>=0.5": {"k": int(y[hi].sum()), "n": int(hi.sum()), "ci": wilson(int(y[hi].sum()), int(hi.sum()))}, "ref_events_reached": f"{int(y[hi].sum())}/{int(y.sum())}"}
hw = lambda k, n: [round(v, 3) for v in wilson(k, n)]
res["power"] = {"precision_like_if_all_64_resolved": {str(q): hw(round(64 * q), 64) for q in (.5, .7, .9)}, "if_only_25pct_resolved_n16": {str(q): hw(round(16 * q), 16) for q in (.5, .7, .9)},
  "bounds_with_48_of_64_unresolved": "a proportion with 16 resolved (8 positive) is only known to lie in [8/64, 56/64] without assumptions",
  "recall_ge10ha": {str(n): hw(round(.6 * n), n) for n in (20, 40, 118)}, "n_for_halfwidth_0.10_at_p0.5": int(np.ceil(.25 * (1.96 / .1) ** 2)), "n_for_halfwidth_0.05_at_p0.9": int(np.ceil(.09 * (1.96 / .05) ** 2))}
fy = pd.read_csv(RESULTS / "e1_fires.csv").groupby("fy").size(); res["reference_fires_per_year"] = {"mean": round(float(fy.mean()), 1), "min": int(fy.min()), "max": int(fy.max())}
(RESULTS / "posthoc_online_power.json").write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=0))
