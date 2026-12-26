"""Sample, date barrier, download budget and cache of the burn experiments (see PREREGISTRATION.md)."""
import hashlib, json, os, sys, tempfile, threading, time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "research" / "autonomous_engine_recovery")]
import geopandas as gpd, numpy as np, pandas as pd, rasterio, requests
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT
from rasterio.windows import from_bounds
from rasterio.warp import transform_bounds
from shapely.geometry import Point, box
from lab.data import AOI, DATA, SEED, firms, match, perimeters, wilson
from lab.guard import DEV_END, ReservedDataError, assert_dev
from humo_platform.burn.imagery import PC, BoxGrid, Landsat89, Sentinel2
from humo_platform.validation.s2_dnbr import SceneAccessError, infer_offset_state, search_items

CACHE = Path(os.environ.get("HUMO_BURN_CACHE", Path(tempfile.gettempdir()) / "humo_burn_cache"))
OUT = Path(__file__).parent / "results"
BUDGET_MB, HALF_M = 480, 3000
GDAL = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_TIMEOUT="30", GDAL_HTTP_MAX_RETRY="4",
            GDAL_HTTP_RETRY_DELAY="1", GDAL_CACHEMAX=32)
_lock = threading.Lock()


class BudgetExceeded(RuntimeError):
    pass


def spent_mb():
    f = CACHE / "ledger.csv"
    return sum(int(r.split(",")[1]) for r in f.read_text().splitlines()) / 1e6 if f.exists() else 0.0


def charge(what, n):
    """Bytes of the compressed blocks touched plus 32 KB per opened file (header estimate)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    with _lock, open(CACHE / "ledger.csv", "a") as f:
        f.write(f"{what},{int(n)}\n")


def _get(url, tries=4, **kw):
    for k in range(tries):
        try:
            r = requests.request("POST" if "json" in kw else "GET", url, timeout=40, **kw); r.raise_for_status(); return r.json()
        except requests.RequestException:
            if k == tries - 1: raise
            time.sleep(2 * (k + 1))


def guarded(search, name):
    """STAC search with the barrier on the window AND on every returned item. Responses are cached: item lists stay reproducible."""
    def f(bbox, start, end):
        assert_dev([end], f"{name} window")
        key = hashlib.sha1(json.dumps([name, [round(b, 5) for b in bbox], str(start), str(end)]).encode()).hexdigest()[:16]
        p = CACHE / "stac" / f"{key}.json"
        if not p.exists():
            keep = [{"id": i["id"], "properties": {k: i["properties"].get(k) for k in ("datetime", "eo:cloud_cover", "s2:processing_baseline", "s2:generation_time", "proj:epsg", "platform")},
                     "assets": {a: {"href": i["assets"][a]["href"]} for a in ("nir08", "swir22", "scl", "qa_pixel") if a in i["assets"]}} for i in search(bbox, start, end)]
            p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(keep))
        items = json.loads(p.read_text()); assert_dev([i["properties"]["datetime"] for i in items], f"{name} items"); return items
    return f


def cached_reader(sign=None):
    def read(grid, items, asset):
        assert_dev([i["properties"]["datetime"] for i in items], "pixels")
        key = hashlib.sha1(json.dumps([[i["id"] for i in items], asset, list(grid.transform)[:6], grid.shape, str(grid.crs.to_epsg())]).encode()).hexdigest()[:20]
        p = CACHE / "px" / f"{key}.npy"
        if p.exists(): return np.load(p)
        if spent_mb() > BUDGET_MB: raise BudgetExceeded(f"{spent_mb():.0f} MB")
        out = np.zeros(grid.shape, np.uint16)
        for it in items:
            if (out > 0).all(): break
            href = (sign([it], asset)[0] if sign else it)["assets"][asset]["href"]
            try:
                with rasterio.Env(**GDAL), rasterio.open(href) as s:
                    b = transform_bounds(grid.crs, s.crs, *rasterio.transform.array_bounds(*grid.shape, grid.transform))
                    w = from_bounds(*b, s.transform); bh, bw = s.block_shapes[0]
                    r0, r1, c0, c1 = max(int(w.row_off // bh), 0), int((w.row_off + w.height) // bh), max(int(w.col_off // bw), 0), int((w.col_off + w.width) // bw)
                    n = 32_000
                    for i in range(r0, min(r1, (s.height - 1) // bh) + 1):
                        for j in range(c0, min(c1, (s.width - 1) // bw) + 1): n += s.block_size(1, i, j)
                    if n > 32_000:
                        with WarpedVRT(s, crs=grid.crs, transform=grid.transform, height=grid.shape[0], width=grid.shape[1], resampling=Resampling.nearest, nodata=0) as v:
                            arr = v.read(1)
                        out = np.where(out > 0, out, arr)
                    charge(it["id"] + "/" + asset, n)
            except rasterio.errors.RasterioError as e:
                raise SceneAccessError(f"{it['id']}/{asset}: {str(e).split('?')[0]}") from None
        p.parent.mkdir(parents=True, exist_ok=True); np.save(p, out); return out
    return read


def offset_state(item_id, href):
    p = CACHE / "offset" / f"{item_id}.json"
    if not p.exists():
        try:
            with rasterio.Env(**GDAL), rasterio.open(href) as s:
                st = infer_offset_state(s.read(1, out_shape=(s.height // 16, s.width // 16), resampling=Resampling.nearest)); charge(item_id + "/offset", 200_000)
        except rasterio.errors.RasterioError as e:
            raise SceneAccessError(f"{item_id}/overview: {str(e).split('?')[0]}") from None
        p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(st))
    return json.loads(p.read_text())[0]


def sources():
    s2 = Sentinel2(search=guarded(search_items, "s2"), reader=cached_reader(), offset=offset_state)
    l8 = Landsat89(); l8.search = guarded(l8._search, "l89"); l8.reader = cached_reader(l8.sign)
    return s2, l8


# ---------------------------------------------------------------- sample
def make_grid(lon, lat, res):
    g = BoxGrid.__new__(BoxGrid)
    from pyproj import CRS
    from rasterio.transform import from_origin
    from humo_platform.burn.imagery import utm_epsg
    g.res_m = float(res); g.crs = CRS.from_epsg(utm_epsg(lon, lat)); tr = Transformer.from_crs(4326, g.crs, always_xy=True); g.fwd = tr.transform
    x, y = tr.transform(lon, lat); n = int(2 * HALF_M / res); x0, y1 = round((x - HALF_M) / res) * res, round((y + HALF_M) / res) * res
    g.shape = (n, n); g.transform = from_origin(x0, y1, res, res); g.geom = box(x0, y1 - n * res, x0 + n * res, y1)
    g.bbox_wgs84 = transform_bounds(g.crs, 4326, *g.geom.bounds); return g


class Context:
    """Mean elevation and dominant land cover of a tile, from coarse overviews of Copernicus DEM 90 m and WorldCover 2020."""
    def __init__(self):
        self.sig = {}; self.arr = {}

    def _coarse(self, coll, asset, lon, lat, f):
        dlat, dlon = (3, 3) if coll == "esa-worldcover" else (1, 1)
        k = (coll, int(np.floor(lat / dlat)) * dlat, int(np.floor(lon / dlon)) * dlon)
        if k in self.arr: return self.arr[k]
        p = CACHE / "ctx" / f"{coll}_{k[1]}_{k[2]}.npz"
        if not p.exists():
            q = _get(f"{PC}/stac/v1/search", json={"collections": [coll], "bbox": [k[2] + .4, k[1] + .4, k[2] + .6, k[1] + .6], "limit": 5})["features"]
            it = next(i for i in q if coll != "esa-worldcover" or "2020" in i["id"])
            tok = _get(f"{PC}/sas/v1/token/{coll}")["token"]
            with rasterio.Env(**GDAL), rasterio.open(it["assets"][asset]["href"] + "?" + tok) as s:
                a = s.read(1, out_shape=(s.height // f, s.width // f), resampling=Resampling.nearest); T = s.transform * s.transform.scale(s.width / a.shape[1], s.height / a.shape[0])
            charge(it["id"], a.nbytes / 2); p.parent.mkdir(parents=True, exist_ok=True); np.savez(p, a=a, T=np.array(T)[:6])
        z = np.load(p); self.arr[k] = (z["a"], rasterio.Affine(*z["T"])); return self.arr[k]

    def at(self, lon, lat):
        dy, dx = HALF_M / 111_000, HALF_M / 82_000; out = []
        g = [(lon + u * dx, lat + v * dy) for u in np.linspace(-1, 1, 7) for v in np.linspace(-1, 1, 7)]
        for coll, asset, f in (("cop-dem-glo-90", "data", 4), ("esa-worldcover", "map", 32)):
            vals = []
            for a, b in g:
                arr, T = self._coarse(coll, asset, a, b, f); c, r = ~T * (a, b); vals.append(arr[min(int(r), arr.shape[0] - 1), min(int(c), arr.shape[1] - 1)])
            out.append(np.array(vals))
        lc = pd.Series(out[1][out[1] > 0]); return float(out[0].mean()), int(lc.mode()[0]) if len(lc) else 0


def sample(split):
    """DEV: 32 random fires + one control each. TEST: all 41 S2-era fires + controls for a random 27. Deterministic."""
    f = CACHE / f"sample_{split}.pkl"
    if f.exists(): return pd.read_pickle(f)
    p = perimeters(); rng = np.random.default_rng(SEED + (split == "TEST"))
    q = p[p.split.eq("DEV") & (p.t0 >= "2013-06-01")] if split == "DEV" else p[p.t0 >= "2018-12-15"]
    q = q.sort_values("fire_id")
    if split == "DEV": q = q.iloc[np.sort(rng.choice(len(q), 32, replace=False))]
    d = firms("viirs-snpp", AOI); hit = set(match(d, p)[1]); q = q.assign(hotspot=[i in hit for i in q.index])
    sa = gpd.read_file(DATA / "barbera" / "study_area.shp").to_crs(32719).union_all(); x0, y0, x1, y1 = sa.bounds
    inv = Transformer.from_crs(32719, 4326, always_xy=True).transform; ctx = Context(); rows = []
    for i, r in q.iterrows():
        c = r.geometry.representative_point(); x, y = c.x + rng.uniform(-1500, 1500), c.y + rng.uniform(-1500, 1500); lon, lat = inv(x, y); el, lc = ctx.at(lon, lat)
        rows.append(dict(id=f"F{i}", kind="fire", pair=i, lon=lon, lat=lat, t0=r.t0, t1=r.t1, area_ha=r.area_ha, hotspot=r.hotspot, complex_id=r.complex_id, fy=r.fy, elev=el, lc=lc))
    fires = pd.DataFrame(rows); ctl = fires if split == "DEV" else fires.iloc[rng.permutation(len(fires))[:27]]
    for _, r in ctl.iterrows():
        near = p[(p.t0 <= r.t1 + pd.Timedelta(days=61)) & (p.t1 >= r.t0 - pd.Timedelta(days=61))]; ok = False
        for k in range(20000):
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1); b = box(x - HALF_M, y - HALF_M, x + HALF_M, y + HALF_M)
            if not sa.contains(Point(x, y)) or near.intersects(b.buffer(500)).any() or b.intersection(sa).area < .9 * b.area: continue
            lon, lat = inv(x, y); el, lc = ctx.at(lon, lat)
            if lc == r.lc and abs(el - r.elev) <= 200: ok = True; break
        if not ok: print("no control for", r.id); continue
        rows.append(r.to_dict() | dict(id="C" + r.id[1:], kind="control", lon=lon, lat=lat, elev=el, lc=lc, tries=k + 1))
    s = pd.DataFrame(rows); assert_dev(s.t1 + pd.Timedelta(days=60), "sample windows"); f.parent.mkdir(parents=True, exist_ok=True); s.to_pickle(f); return s


def refs(grid, r, per):
    """Masks of mapped fires whose window overlaps the images: the target and any."""
    near = per[(per.t0 <= r.t1 + pd.Timedelta(days=61)) & (per.t1 >= r.t0 - pd.Timedelta(days=61))]
    g = gpd.GeoSeries(near.geometry, crs=32719).to_crs(grid.crs.to_epsg()); g = g[g.intersects(grid.geom)]
    anyf = np.zeros(grid.shape, bool)
    for s in g: anyf |= grid.mask(s)
    t = grid.mask(gpd.GeoSeries([per.geometry[r.pair]], crs=32719).to_crs(grid.crs.to_epsg()).iloc[0]) if r.kind == "fire" else np.zeros(grid.shape, bool)
    return t, anyf
