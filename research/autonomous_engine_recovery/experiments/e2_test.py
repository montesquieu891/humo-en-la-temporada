"""E2 step 2: DEV-selected parameters of each family against the production associator on TEST. Also partition stability under arriving data."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R), str(R.parents[1])]
import numpy as np, pandas as pd
from humo_platform.engine.associator import associate_detections
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from lab.cluster import GRID, bcubed
from lab.data import DATA, RESULTS, SEED, boot
from lab.e2util import labelled

d, m = labelled()
x, y, day = d.x.to_numpy(), d.y.to_numpy(), d.day.to_numpy()
a0 = pd.factorize(pd.read_parquet(DATA / "cache" / "a0_links.parquet").event_id)[0]
algos = {"A0_production": (None, {})}
for k, (f, _) in GRID.items():
    algos[k] = (f, json.loads((RESULTS / f"e2_dev_{k}.json").read_text())[0]["params"])
algos["A1_same_params_as_A0"] = (GRID["A1_components"][0], dict(r_km=3.5, T_d=5))
labs = {k: a0 if f is None else f(x, y, day, **p) for k, (f, p) in algos.items()}
res = {"params": {k: p for k, (_, p) in algos.items()}}
for sp in ("DEV", "TEST"):
    q = m[m.split == sp]; tr = q.complex_id.to_numpy(); nd = q.groupby("complex_id").size()
    B = {k: bcubed(l[q.i], tr) for k, l in labs.items()}; big = (nd.reindex(B["A0_production"]["unit"]) >= 5).to_numpy()
    res[sp] = {}
    for k, b in B.items():
        df = b["f1"] - B["A0_production"]["f1"]; u = np.arange(len(df))
        res[sp][k] = {"n_complexes": len(u), "f1": round(float(b["f1"].mean()), 4), "f1_ci": boot(lambda s: b["f1"][s].mean(), u), "diff_vs_A0": round(float(df.mean()), 4), "diff_ci": boot(lambda s: df[s].mean(), u),
                      "precision": round(float(b["p"].mean()), 4), "recall": round(float(b["r"].mean()), 4), "events_per_complex": round(float(b["n_events"].mean()), 2), "median_events": float(np.median(b["n_events"])),
                      "complexes_merged_with_another": int(b["merged_with_other"].sum()), "f1_ge5_det": round(float(b["f1"][big].mean()), 4), "n_ge5": int(big.sum())}
print(pd.DataFrame(res["TEST"]).T.to_string()); print(pd.DataFrame(res["DEV"]).T[["f1", "diff_vs_A0", "diff_ci", "events_per_complex", "complexes_merged_with_another", "f1_ge5_det"]].to_string())

# stability: cluster the last 60 days at a cut and again with 5 more days; count pairs that were together and get separated
rng = np.random.default_rng(SEED); per_day = d.groupby(np.floor(d.day)).size(); busy = per_day[per_day >= 5].index.to_numpy()
cuts = np.sort(rng.choice(busy, 60, replace=False)) + 0.99; st = {k: [0, 0] for k in algos}
for c in cuts:
    w1 = np.flatnonzero((day >= c - 60) & (day <= c)); w2 = np.flatnonzero((day >= c - 60) & (day <= c + 5))
    for k, (f, p) in algos.items():
        L = []
        for w in (w1, w2):
            if f is None:
                r = normalize_firms_dataframe(d.iloc[w].drop(columns=["t", "x", "y", "day"]), "s", "s", source_product="VIIRS_SNPP_SP")
                u = {q.detection_uid: i for i, q in enumerate(r)}; o = np.empty(len(w), object)
                for l in associate_detections(r).links:
                    o[u[l.detection_uid]] = l.current_event_id
                L.append(pd.factorize(o)[0])
            else:
                L.append(f(x[w], y[w], day[w], **p) if len(w) > 5 else np.zeros(len(w), int))
        A, B2 = L[0], L[1][: len(w1)]; n = lambda z: (lambda c: (c * (c - 1) // 2).sum())(np.unique(z, return_counts=True)[1])
        both = n(A.astype(np.int64) * 10**6 + B2); st[k][0] += int(n(A) - both); st[k][1] += int(n(A))
res["stability_pairs_split"] = {k: {"split": a, "pairs": b, "share": round(a / max(b, 1), 5)} for k, (a, b) in st.items()}
print(json.dumps(res["stability_pairs_split"]))
(RESULTS / "e2_test.json").write_text(json.dumps(res, indent=1))
