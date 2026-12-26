"""Causal event states at fixed times after the first detection, replaying the unmodified production associator.

An online event is the fragment as it existed at that moment: later merges are not used (the earlier post hoc study counted
detections of the FINAL event, which leaks future merges). Label: the final event containing the fragment matches a mapped fire."""
import numpy as np, pandas as pd

from common import CACHE, argentina, firms, AOI

HOURS = (6, 12, 24, 48, 72)


def replay():
    f, g = CACHE / "links.parquet", CACHE / "merges.parquet"
    if not (f.exists() and g.exists()):
        from humo_platform.engine.associator import associate_detections
        from humo_platform.ingestion.normalizer import normalize_firms_dataframe
        d = firms("viirs-snpp", AOI)
        r = normalize_firms_dataframe(d.drop(columns=["t", "x", "y", "day"]), "lab", "firms-archive", source_product="VIIRS_SNPP_SP")
        o = associate_detections(r, engine_version="1.3.2"); uid = {q.detection_uid: i for i, q in enumerate(r)}
        CACHE.mkdir(exist_ok=True)
        pd.DataFrame([(uid[l.detection_uid], l.initial_event_id, l.current_event_id) for l in o.links], columns=["i", "frag", "event"]).sort_values("i").to_parquet(f)
        pd.DataFrame([(m.merged_event_id, m.canonical_event_id, m.merged_at_utc) for m in o.merges], columns=["child", "parent", "at"]).to_parquet(g)
    return pd.read_parquet(f), pd.read_parquet(g)


def table():
    """One row per (fragment alive at t0+h, h) with only what was known then."""
    d = firms("viirs-snpp", AOI); L, M = replay(); ev = argentina()
    assert set(L.event) == set(ev.index), "replay differs from the frozen event table"
    day, frp, frag = d.day.to_numpy(), d.frp.to_numpy(), L.frag.to_numpy()
    rows_of = {k: v for k, v in pd.Series(np.arange(len(d))).groupby(frag).groups.items()}
    final = dict(zip(L.frag, L.event))
    M = M.assign(d=pd.to_datetime(M["at"], utc=True).astype("datetime64[ns, UTC]").astype("int64") / 86400e9)
    out = []
    for f, ix in rows_of.items():
        ix = np.asarray(ix); t0 = day[ix].min()
        for h in HOURS:
            T = t0 + h / 24 + 1e-9
            if ((M.child == f) & (M.d <= T)).any():
                continue  # already absorbed by an earlier event
            grp = {f}
            for m in M[M.d <= T].sort_values("d").itertuples():
                if m.parent in grp: grp.add(m.child)
            k = np.concatenate([np.asarray(rows_of[g]) for g in grp]); k = k[day[k] <= T]
            out.append((f, final[f], h, len(k), float(np.nanmax(frp[k])), len(np.unique(np.floor(day[k] * 48))), (T - day[k].max()) * 24))
    r = pd.DataFrame(out, columns=["frag", "event", "h", "n", "frp_max", "overpasses", "quiet_h"])
    return r.join(ev[["x", "y", "ref", "rec", "nonveg", "in_area", "split", "complex_id", "t0"]].rename(columns={"t0": "ev_t0"}), on="event").join(ev.n.rename("n_final"), on="event")
