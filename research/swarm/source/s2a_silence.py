"""S2a (DEV only). How long is a natural silence in a complete archive? Sets the longest gap that still counts as covered."""
from common import *
from scipy.spatial import cKDTree
d = firms("viirs-snpp", AOI); d = d[d.t < DEV_CUT]
ev = pd.Series(stored_groups()[:len(d)]); sites = d.assign(ev=ev.to_numpy()).groupby("ev")[["x", "y"]].mean().to_numpy()
tr, day = cKDTree(d[["x", "y"]].to_numpy()), d.day.to_numpy(); end = day.max(); res = {}
for km in (50, 100, 200):
    m = np.array([np.diff(np.r_[np.sort(day[ix]), end]).max() for ix in tr.query_ball_point(sites, km * 1000)])
    res[km] = {"sites": len(m), "longest_silence_days_p50_p90_p95_p99_max": np.percentile(m, [50, 90, 95, 99, 100]).round(0).tolist()}
save("s2a_silence", res)
