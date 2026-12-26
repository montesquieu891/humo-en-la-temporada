"""Freeze parameters (fitted on DEV only) and replay the prototype on TEST. Thermal signal and site context only: no scar or document input."""
import hashlib, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from lab.data import RESULTS, wilson
from lab.engine import assess
from lab.events import argentina, design
a = argentina(); D = a[a.in_area & a.split.eq("DEV")]; T = a[a.in_area & a.split.eq("TEST")]
m = make_pipeline(StandardScaler(), LogisticRegression(C=1.0)).fit(design(D)[["log_n"]], D.ref.astype(int)); sc, lr = m[0], m[1]
cfg = {"version": "recovery-lab-0.1", "fitted_on": "fire years 2012-2016", "evaluated_on": "2016-07-01..2022-06-15",
       "grouping": {"algorithm": "st_components", "event": {"r_km": 3.5, "T_d": 5}, "front": {"r_km": 2, "T_d": 5}}, "recurrence": {"radius_km": 1, "window_months": 36, "lag_days": 30, "min_months": 3},
       "signal_model": {"intercept": round(float(lr.intercept_[0] - lr.coef_[0, 0] * sc.mean_[0] / sc.scale_[0]), 6), "coef_log10_n": round(float(lr.coef_[0, 0] / sc.scale_[0]), 6), "report_threshold": 0.5, "calibration_ref": "recovery-lab-0.1/e4_signal_meaning", "domain": "Barbera et al. 2025 study area (Argentine Andean Patagonia), VIIRS S-NPP SP"}}
cfg["sha256"] = hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest(); (RESULTS / "frozen_config.json").write_text(json.dumps(cfg, indent=1))
c = pd.Series([assess({"n": int(r.n), "rec": int(r.rec), "nonveg": float(r.nonveg), "in_domain": True}, cfg)["conclusion"] for r in T.itertuples()], index=T.index)
g = lambda k: {x: {"ref_fires": int(q.sum()), "n": len(q), "p": round(float(q.mean()), 3), "ci": wilson(int(q.sum()), len(q))} for x, q in T.ref.groupby(k)}
res = {"n_for_p_0.5": round(10 ** (-cfg["signal_model"]["intercept"] / cfg["signal_model"]["coef_log10_n"]), 1), "prototype_TEST": g(c), "current_TEST": g(T.evidence_tier), "crosstab": pd.crosstab(T.evidence_tier, c).to_dict()}
(RESULTS / "replay.json").write_text(json.dumps(res, indent=1)); print(json.dumps({"cfg": cfg, **res}))
