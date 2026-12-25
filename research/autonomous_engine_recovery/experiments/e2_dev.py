"""E2 step 1: parameter selection on DEV only. One family per process: python e2_dev.py A1_components"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from lab.cluster import GRID, bcubed
from lab.data import RESULTS
from lab.e2util import labelled

fam = sys.argv[1]
d, m = labelled(); m = m[m.split == "DEV"]
# clustering uses every detection up to the end of the DEV seasons; scoring uses referenced ones
end = np.searchsorted(d.t.dt.strftime("%Y-%m-%d"), "2016-10-01"); d = d.iloc[:end]; m = m[m.i < end]
x, y, day = d.x.to_numpy(), d.y.to_numpy(), d.day.to_numpy()
f, grid = GRID[fam]; out = []
for g in grid:
    t = time.time(); lab = f(x, y, day, **g); s = time.time() - t
    b = bcubed(lab[m.i], m.complex_id.to_numpy())
    out.append({"params": g, "f1": round(float(b["f1"].mean()), 4), "se": round(float(b["f1"].std(ddof=1) / len(b["f1"]) ** .5), 4), "p": round(float(b["p"].mean()), 4), "r": round(float(b["r"].mean()), 4),
                "events_per_complex": round(float(b["n_events"].mean()), 3), "merged": int(b["merged_with_other"].sum()), "n": len(b["f1"]), "sec": round(s, 2)})
out.sort(key=lambda r: -r["f1"])
(RESULTS / f"e2_dev_{fam}.json").write_text(json.dumps(out, indent=1))
print(fam, *[json.dumps(o) for o in out[:4]], sep="\n")
