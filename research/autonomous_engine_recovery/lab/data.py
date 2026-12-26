"""Loaders. Coordinates are projected to UTM 19S metres; every loader goes through the reserved-data guard."""
from functools import lru_cache
import os
from pathlib import Path
import geopandas as gpd, numpy as np, pandas as pd, shapely
from .guard import DEV_END, assert_dev

DATA = Path(os.environ.get("HUMO_LAB_DATA") or Path(__file__).resolve().parents[1] / "data")
RESULTS = Path(__file__).resolve().parents[1] / "results"
UTM = 32719
SEED = 20261225
VIIRS_START = pd.Timestamp("2012-01-20", tz="UTC")
AOI = (-72.4, -44.5, -70.4, -38.9)  # Barbera study area bounds + ~10 km; includes Villarrica


@lru_cache(None)
def firms(product="viirs-snpp", bbox=None):
    cache = DATA / "cache" / f"{product}_{'all' if bbox is None else '_'.join(map(str, bbox))}.parquet"
    if cache.exists():
        d = pd.read_parquet(cache)
        assert_dev(d.t, product)
        return d
    d = pd.concat([pd.read_parquet(f) for f in sorted((DATA / "firms").glob(f"{product}_*.parquet"))], ignore_index=True)
    d["t"] = pd.to_datetime(d.acq_date + d.acq_time.str.zfill(4), format="%Y-%m-%d%H%M", utc=True)
    d = d[d.t < DEV_END]
    if product == "viirs-snpp":
        d = d[d.t >= VIIRS_START]
    if bbox:
        d = d[d.longitude.between(bbox[0], bbox[2]) & d.latitude.between(bbox[1], bbox[3])]
    d = d.drop_duplicates(["latitude", "longitude", "t", "satellite"]).sort_values(["t", "latitude", "longitude"]).reset_index(drop=True)
    p = gpd.points_from_xy(d.longitude, d.latitude, crs=4326).to_crs(UTM)
    d["x"], d["y"], d["day"] = p.x, p.y, d.t.astype("int64") / (86400 * 10 ** (9 if d.t.dt.unit == "ns" else 6 if d.t.dt.unit == "us" else 0))
    assert_dev(d.t, product)
    cache.parent.mkdir(exist_ok=True)
    d.to_parquet(cache, index=False)
    return d


def season(t):
    """Fire year running July-June, labelled by its ending year (same convention as the reference)."""
    t = pd.DatetimeIndex(t)
    return t.year + (t.month >= 7)


@lru_cache(None)
def perimeters(margin_days=7):
    g = gpd.read_file(DATA / "barbera" / "patagonian_fires.shp").to_crs(UTM)
    dates = pd.concat([pd.to_datetime(g[c], errors="coerce", utc=True) for c in ("date", "date_l", "date_u", "date_lr", "date_ur")], axis=1)
    g["t0"], g["t1"] = dates.min(axis=1) - pd.Timedelta(days=margin_days), dates.max(axis=1) + pd.Timedelta(days=margin_days + 1)
    g["fy"] = g.year.astype(int)
    g = g[(g.t0 >= VIIRS_START)].sort_values(["t0", "fire_id"]).reset_index(drop=True)
    g["geometry"] = g.geometry.buffer(0)
    assert_dev(g.t1, "perimeters")
    # complexes: perimeters within 1 km with overlapping windows
    b = buffered(g.fire_id, g.geometry.values, 500)
    lab = np.arange(len(g))
    for i in range(len(g)):
        for j in range(i):
            if g.t0[i] <= g.t1[j] and g.t0[j] <= g.t1[i] and b[i].intersects(b[j]):
                lab[lab == lab[i]] = lab[j]
    g["complex_id"] = lab
    g["split"] = np.where(g.groupby("complex_id").fy.transform("min") <= 2016, "DEV", "TEST")
    return g[["fire_id", "fy", "area_ha", "t0", "t1", "complex_id", "split", "datesrc", "geometry"]]


@lru_cache(None)
def conaf():
    cache = DATA / "cache" / "conaf_raw.parquet"
    if not cache.exists():
        cache.parent.mkdir(exist_ok=True)
        pd.read_excel(DATA / "conaf_summary.xlsx").iloc[:, :11].astype(str).to_parquet(cache)
    x = pd.read_parquet(cache)
    x.columns = [c.encode("ascii", "ignore").decode().replace(" []", "") for c in x.columns]
    x = x.rename(columns={"Area_CONAF [ha]": "area_ha", "Latitude": "lat", "Longitude": "lon"})
    for c in ("area_ha", "lat", "lon", "FireSeason", "FireScar"):
        x[c] = pd.to_numeric(x[c], errors="coerce")
    x["t0"] = pd.to_datetime(x.IgnitionDate_CONAF, errors="coerce", utc=True)
    x["t1"] = pd.to_datetime(x.ControlDate_CONAF, errors="coerce", utc=True)
    x = x[(x.lat < -38) & (x.lat > -44) & (x.t0 >= VIIRS_START + pd.Timedelta(days=2)) & x.area_ha.ge(10)]
    x["t1"] = x.t1.where(x.t1 >= x.t0, x.t0)
    p = gpd.points_from_xy(x.lon, x.lat, crs=4326).to_crs(UTM)
    return gpd.GeoDataFrame(x[["FireID", "FireSeason", "area_ha", "t0", "t1", "FireScar", "lat", "lon"]], geometry=p).reset_index(drop=True)


_BUF = {}


def buffered(fire_ids, geoms, m):
    """Perimeters buffered by m metres, cached on disk. Outlines simplified to 10 m first (Landsat pixel = 30 m)."""
    if m not in _BUF:
        f = DATA / "cache" / f"buffer_{m}.parquet"
        if not f.exists():
            f.parent.mkdir(exist_ok=True)
            g = shapely.buffer(shapely.simplify(np.asarray(geoms), 10), m, quad_segs=4)
            pd.DataFrame({"fire_id": list(fire_ids), "wkb": shapely.to_wkb(g)}).to_parquet(f)
        d = pd.read_parquet(f)
        g = shapely.from_wkb(d.wkb.to_numpy())
        shapely.prepare(g)
        _BUF[m] = dict(zip(d.fire_id, g))
    return [_BUF[m][i] for i in fire_ids]


def match(det, per, buffer_m=750, shift_years=0):
    """Pairs (detection index, perimeter index) inside buffer and time window. det must be sorted by t."""
    off = pd.DateOffset(years=shift_years)
    geo = buffered(per.fire_id, per.geometry.values, buffer_m)
    t, x, y, idx = det.t, det.x.to_numpy(), det.y.to_numpy(), det.index.to_numpy()
    di, pi = [], []
    for k in range(len(per)):
        a, b = t.searchsorted(per.t0.iloc[k] + off), t.searchsorted(per.t1.iloc[k] + off)
        x0, y0, x1, y1 = geo[k].bounds
        c = a + np.flatnonzero((x[a:b] >= x0) & (x[a:b] <= x1) & (y[a:b] >= y0) & (y[a:b] <= y1))
        c = c[shapely.contains_xy(geo[k], x[c], y[c])] if len(c) else c
        di.append(idx[c]); pi.append(np.full(len(c), per.index[k]))
    return np.concatenate(di), np.concatenate(pi)


def boot(stat, units, n=2000, seed=SEED):
    """Percentile CI of stat(indices) resampling units."""
    rng = np.random.default_rng(seed)
    u = np.asarray(units)
    v = [stat(rng.choice(u, len(u))) for _ in range(n)]
    v = np.array(v, float)
    return [round(float(q), 4) for q in np.nanpercentile(v, [2.5, 97.5])]


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n
    c, h = (p + z * z / 2 / n) / (1 + z * z / n), z * np.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / (1 + z * z / n)
    return [round(max(0, c - h), 4), round(min(1, c + h), 4)]
