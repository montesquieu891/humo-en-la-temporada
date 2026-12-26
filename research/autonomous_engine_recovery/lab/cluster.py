"""Candidate detection-to-event algorithms. Input arrays: x, y in metres, day in days (sorted by time). Output: integer labels."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import shapely


def links(x, y, day, r_m, T_d):
    """Index pairs with planar distance <= r_m and |dt| <= T_d."""
    z = np.asarray(day) * (r_m / T_d)
    p = cKDTree(np.c_[x, y, z]).query_pairs(r_m * np.sqrt(2) + 1e-6, output_type="ndarray")
    i, j = p[:, 0], p[:, 1]
    k = (np.hypot(x[i] - x[j], y[i] - y[j]) <= r_m) & (np.abs(z[i] - z[j]) <= r_m + 1e-9)
    return i[k], j[k]


def _cc(n, i, j):
    return connected_components(coo_matrix((np.ones(len(i), bool), (i, j)), shape=(n, n)), directed=False)[1]


def st_components(x, y, day, r_km=3.5, T_d=5.0):
    """A1. Space-time connected components. Property: new data can join events, never split them; order-independent."""
    return _cc(len(x), *links(x, y, day, r_km * 1000, T_d))


def st_dbscan(x, y, day, r_km, T_d, min_samples):
    """A2. Core points need min_samples neighbours; border points go to the earliest core neighbour; noise = singletons."""
    n = len(x)
    i, j = links(x, y, day, r_km * 1000, T_d)
    core = np.bincount(np.r_[i, j], minlength=n) + 1 >= min_samples
    k = core[i] & core[j]
    lab = _cc(n, i[k], j[k])
    a, b = np.r_[i, j], np.r_[j, i]
    m = ~core[a] & core[b]
    a, b = a[m], b[m]
    o = np.lexsort((b, a)); a, b = a[o], b[o]
    f = np.r_[True, a[1:] != a[:-1]] if len(a) else np.array([], bool)
    lab[a[f]] = lab[b[f]]
    return lab


def hdbscan_st(x, y, day, km_per_day, min_cluster_size):
    """A3. HDBSCAN on (x, y, alpha t); noise = singletons."""
    from sklearn.cluster import HDBSCAN
    l = HDBSCAN(min_cluster_size=min_cluster_size, copy=True).fit_predict(np.c_[x / 1000, y / 1000, np.asarray(day) * km_per_day])
    l = l.copy(); m = l < 0
    l[m] = l.max() + 1 + np.arange(m.sum())
    return l


def object_tracker(x, y, day, r_km, T_d, step_d=0.5):
    """A4. FEDS-like: per 12 h step, cluster new pixels, attach to an active event whose hull (last T_d days) is within r_km; else new."""
    r = r_km * 1000
    n = len(x); lab = np.full(n, -1); step = np.floor(np.asarray(day) / step_d).astype(np.int64)
    parent, ev = [], {}  # ev: id -> list of (day, idx)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    bounds = np.flatnonzero(np.r_[True, step[1:] != step[:-1], True])
    for a, b in zip(bounds[:-1], bounds[1:]):
        now = day[a]
        act = {}
        for e in list(ev):
            ev[e] = [(d, ix) for d, ix in ev[e] if now - d <= T_d]
            if not ev[e]:
                del ev[e]
            else:
                ix = np.concatenate([q for _, q in ev[e]])
                act[e] = shapely.convex_hull(shapely.multipoints(np.c_[x[ix], y[ix]]))
        sub = np.arange(a, b)
        c = _cc(b - a, *links(x[sub], y[sub], np.zeros(b - a), r, 1.0)) if b - a > 1 else np.zeros(1, int)
        for k in range(c.max() + 1):
            ix = sub[c == k]
            pts = shapely.multipoints(np.c_[x[ix], y[ix]])
            hit = sorted({find(e) for e, h in act.items() if shapely.distance(h, pts) <= r})
            if hit:
                e = hit[0]
                for o in hit[1:]:
                    parent[o] = e; ev.setdefault(e, []).extend(ev.pop(o, [])); act.pop(o, None)
            else:
                e = len(parent); parent.append(e)
            ev.setdefault(e, []).append((now, ix)); lab[ix] = e
    return np.array([find(e) for e in lab])


def growing_radius(x, y, day, r0_km, v_km_d, rmax_km, T_d):
    """A5. Link radius grows with elapsed time: d <= min(r0 + v |dt|, rmax)."""
    i, j = links(x, y, day, rmax_km * 1000, T_d)
    d, dt = np.hypot(x[i] - x[j], y[i] - y[j]) / 1000, np.abs(day[i] - day[j])
    k = d <= np.minimum(r0_km + v_km_d * dt, rmax_km)
    return _cc(len(x), i[k], j[k])


GRID = {
    "A1_components": (st_components, [dict(r_km=r, T_d=T) for r in (1, 1.5, 2, 2.5, 3, 3.5, 5) for T in (2, 3, 5, 7, 10, 15, 20)]),
    "A2_stdbscan": (st_dbscan, [dict(r_km=r, T_d=T, min_samples=m) for r in (1.5, 2.5, 3.5, 5) for T in (3, 5, 10, 15) for m in (3, 5)]),
    "A3_hdbscan": (hdbscan_st, [dict(km_per_day=a, min_cluster_size=m) for a in (0.25, 0.5, 1, 2) for m in (2, 3, 5)]),
    "A4_tracker": (object_tracker, [dict(r_km=r, T_d=T) for r in (1, 2, 3.5) for T in (5, 10, 15)]),
    "A5_growing": (growing_radius, [dict(r0_km=a, v_km_d=v, rmax_km=m, T_d=T) for a in (1, 1.5) for v in (0.25, 0.5) for m in (3, 5) for T in (5, 10, 15)]),
}


# ---------------------------------------------------------------- evaluation
def bcubed(lab, truth):
    """Per-complex BCubed precision/recall/F1 and fragmentation, on referenced detections only."""
    u_l, l = np.unique(lab, return_inverse=True); u_t, t = np.unique(truth, return_inverse=True)
    C = np.zeros((len(u_l), len(u_t))); np.add.at(C, (l, t), 1)
    P = C / C.sum(1, keepdims=True); R = C / C.sum(0, keepdims=True); W = R  # weight inside a complex
    p, r = (P * W).sum(0), (R * W).sum(0)
    return {"unit": u_t, "p": p, "r": r, "f1": 2 * p * r / (p + r), "n_events": (C > 0).sum(0), "merged_with_other": ((C > 0) & ((C > 0).sum(1, keepdims=True) > 1)).any(0)}
