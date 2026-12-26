"""Event tables with thermal features, causal site recurrence and the reference outcome."""
import numpy as np, pandas as pd, geopandas as gpd
from scipy.spatial import cKDTree
from .data import AOI, DATA, UTM, conaf, firms
from .e2util import labelled
from .cluster import st_components

REC_KM, REC_MONTHS, REC_LAG_D = 1.0, 36, 30


def recurrence(d, ex, ey, et):
    """Distinct calendar months with detections within REC_KM in the 36 months ending 30 days before the event (causal)."""
    tr = cKDTree(d[["x", "y"]].to_numpy()); day = d.day.to_numpy(); mon = (d.t.dt.year * 12 + d.t.dt.month).to_numpy()
    out = np.zeros(len(ex), int)
    for k, ix in enumerate(tr.query_ball_point(np.c_[ex, ey], REC_KM * 1000)):
        ix = np.asarray(ix, int); q = ix[(day[ix] < et[k] - REC_LAG_D) & (day[ix] >= et[k] - REC_LAG_D - REC_MONTHS * 30.44)] if len(ix) else ix
        out[k] = len(np.unique(mon[q]))
    return out


def features(d, lab):
    g = d.assign(ev=lab, night=d.daynight.eq("N"), nonveg=d.type.fillna(0).ne(0), vol=d.type.eq(1), hi=d.confidence.isin(["n", "h"]), op=np.floor(d.day * 48)).groupby("ev")
    e = g.agg(n=("x", "size"), x=("x", "mean"), y=("y", "mean"), lat=("latitude", "mean"), lon=("longitude", "mean"), t0=("t", "min"), t1=("t", "max"), d0=("day", "min"), d1=("day", "max"), frp_max=("frp", "max"), night=("night", "mean"), nonveg=("nonveg", "mean"), vol=("vol", "mean"), hi=("hi", "mean"), overpasses=("op", "nunique"))
    e["rec"] = recurrence(d, e.x.to_numpy(), e.y.to_numpy(), e.d0.to_numpy())
    return e


FEATS = ["log_n", "log_op", "log_frp", "log_dur", "log_rec", "night", "hi"]


def design(e):
    return pd.DataFrame({"log_n": np.log10(e.n), "log_op": np.log10(e.overpasses), "log_frp": np.log10(e.frp_max.clip(0) + 1), "log_dur": np.log10((e.d1 - e.d0) * 24 + 1), "log_rec": np.log10(e.rec + 1), "night": e.night, "hi": e.hi}, index=e.index)[FEATS]


def site(e, km=5):
    from .cluster import _cc
    p = cKDTree(e[["x", "y"]].to_numpy()).query_pairs(km * 1000, output_type="ndarray")
    return _cc(len(e), p[:, 0], p[:, 1])


def argentina():
    f = DATA / "cache" / "events_arg.parquet"
    if f.exists():
        return pd.read_parquet(f)
    d, m = labelled(); L = pd.read_parquet(DATA / "cache" / "a0_links.parquet"); E = pd.read_parquet(DATA / "cache" / "a0_events.parquet").set_index("event_id")
    e = features(d, L.event_id.to_numpy())
    e = e.join(E[["evidence_tier", "thermal_envelope_km2"]])
    mm = m.assign(ev=L.event_id.to_numpy()[m.i])
    e["ref"] = e.index.isin(mm.ev); e["complex_id"] = mm.groupby("ev").complex_id.agg(lambda s: s.mode()[0]).reindex(e.index)
    sa = gpd.read_file(DATA / "barbera" / "study_area.shp").to_crs(UTM).union_all()
    e["in_area"] = gpd.GeoSeries(gpd.points_from_xy(e.x, e.y)).within(sa).to_numpy()
    e["split"] = np.where(e.t0 < pd.Timestamp("2016-07-01", tz="UTC"), "DEV", np.where(e.t0 < pd.Timestamp("2022-06-15", tz="UTC"), "TEST", "NONE"))
    e.to_parquet(f); return e


def chile():
    f = DATA / "cache" / "events_chile.parquet"
    if f.exists():
        return pd.read_parquet(f)
    d = firms("viirs-snpp", (-74, -44.1, -70.3, -37.9)); d = d[(d.country == "Chile") & (d.t < pd.Timestamp("2018-06-15", tz="UTC"))].reset_index(drop=True)
    lab = st_components(d.x.to_numpy(), d.y.to_numpy(), d.day.to_numpy()); e = features(d, lab)
    c = conaf(); tr = cKDTree(d[["x", "y"]].to_numpy()); hit = set()
    r = 1000 + np.sqrt(c.area_ha * 1e4 / np.pi).to_numpy()
    for k, ix in enumerate(tr.query_ball_point(np.c_[c.geometry.x, c.geometry.y], r)):
        ix = np.asarray(ix, int)
        if len(ix):
            ok = (d.t.iloc[ix] >= c.t0[k] - pd.Timedelta(days=1)) & (d.t.iloc[ix] < c.t1[k] + pd.Timedelta(days=3)); hit |= set(lab[ix[ok.to_numpy()]])
    e["ref"] = e.index.isin(hit); e.to_parquet(f); return e
