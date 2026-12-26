"""Causal statistics of an event at a recurrent heat site against the site's own past (36 months before the event starts)."""
import numpy as np, pandas as pd
from scipy.spatial import cKDTree

from common import CACHE, AOI, argentina, chile, firms, season, units

WINDOW_D = 36 * 30.44


def chile_detections():
    from lab.cluster import st_components
    d = firms("viirs-snpp", (-74, -44.1, -70.3, -37.9))
    d = d[(d.country == "Chile") & (d.t < pd.Timestamp("2018-06-15", tz="UTC"))].reset_index(drop=True)
    return d, st_components(d.x.to_numpy(), d.y.to_numpy(), d.day.to_numpy())


def stats(e, d, lab, site_km=2.0, min_months=3):
    """For events with >= min_months distinct months of past heat: exceedances over the site's past.
    Past events: started within the window and ENDED before this event started; centroid within site_km.
    beyond: detections of the event farther than 1 km from every detection of the window that precedes the event."""
    xy, day = d[["x", "y"]].to_numpy(), d.day.to_numpy()
    ids = e.index.to_numpy(); rows = {k: np.asarray(v) for k, v in pd.Series(np.arange(len(d))).groupby(np.asarray(lab)).groups.items()}
    E = e[["x", "y"]].to_numpy(); d0, d1 = e.d0.to_numpy(), e.d1.to_numpy(); n, frp = e.n.to_numpy(), e.frp_max.to_numpy()
    te = cKDTree(E); out = []
    for k in np.flatnonzero(e.rec.to_numpy() >= min_months):
        q = np.array(te.query_ball_point(E[k], site_km * 1000)); q = q[(d1[q] < d0[k]) & (d0[q] >= d0[k] - WINDOW_D)]
        a, b = np.searchsorted(day, [d0[k] - WINDOW_D, d0[k]])
        ix = rows[ids[k]]; past = cKDTree(xy[a:b]); dist = past.query(xy[ix])[0] / 1000
        out.append((ids[k], len(q), n[k], n[q].max() if len(q) else np.nan, (n[q] >= n[k]).sum(), frp[k], frp[q].max() if len(q) else np.nan, (frp[q] >= frp[k]).sum(), (dist > 1).sum(), dist.max()))
    c = ["id", "m", "n", "n_past_max", "n_ge", "frp", "frp_past_max", "frp_ge", "n_beyond", "beyond_km"]
    return pd.DataFrame(out, columns=c).set_index("id").join(e[["rec", "nonveg", "ref", "t0", "lat", "lon", "x", "y"]])


def table():
    f = CACHE / "site_stats.parquet"
    if not f.exists():
        a = argentina(); L = pd.read_parquet(CACHE / "links.parquet"); d = firms("viirs-snpp", AOI)
        r = stats(a, d, L.event.to_numpy()).assign(region="ARG_AOI", in_area=lambda q: a.in_area.reindex(q.index))
        c = chile(); dc, lc = chile_detections(); s = stats(c, dc, lc).assign(region="CHILE", in_area=False); s.index = "CL" + s.index.astype(str)
        z = pd.concat([r, s]); z["fy"] = season(z.t0); z["unit"] = units(z, 5); z.to_parquet(f)
    return pd.read_parquet(f)
