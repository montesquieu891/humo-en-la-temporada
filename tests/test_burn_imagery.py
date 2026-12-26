"""Scene selection and masks of the burn engine. Offline: SYNTHETIC arrays behind a fake reader."""
from datetime import datetime, timezone

import numpy as np
import pytest
import requests
from shapely.geometry import Point, box

from humo_platform.burn.imagery import BoxGrid, Landsat89, Sentinel2, find_scenes, pair_valid, pre_post, utm_epsg
from humo_platform.validation.s2_dnbr import SceneAccessError

D = lambda s: datetime.fromisoformat(s).replace(tzinfo=timezone.utc)
AREA = Point(-71.5, -42.0).buffer(0.01)


def item(day, tile="19GBP", cloud=0, baseline="02.14"):
    return {"id": f"S2A_{tile}_{day}_0_L2A", "properties": {"datetime": f"{day}T14:30:00Z", "eo:cloud_cover": cloud, "s2:processing_baseline": baseline},
            "assets": {a: {"href": a} for a in ("nir08", "swir22", "scl")}}


def source(items, scl=lambda day, g: np.full(g.shape, 4), broken=()):
    def reader(g, its, asset):
        day = its[0]["properties"]["datetime"][:10]
        if (day, asset) in broken:
            raise SceneAccessError(f"{day}: HTTP 500 https://x/y.tif?sig=SECRET")
        return scl(day, g).astype(np.uint16) if asset == "scl" else np.full(g.shape, {"nir08": 3000, "swir22": 1000}[asset], np.uint16)
    return Sentinel2(search=lambda b, s, e: items, reader=reader, offset=lambda i, h: "already_applied")


def find(src, want=1):
    g = BoxGrid(AREA, 20)
    return find_scenes(src, g, D("2020-02-01"), D("2020-03-01"), D("2020-02-01"), want)


def test_closest_usable_scene_wins_and_the_rest_is_logged_by_cause():
    cloudy = lambda day, g: np.full(g.shape, 9 if day == "2020-02-03" else 4)
    s = find(source([item("2020-02-13"), item("2020-02-03"), item("2020-02-08", cloud=99)], cloudy))
    assert [x.day for x in s.scenes] == ["2020-02-13"]
    assert [e["result"] for e in s.log] == ["too_cloudy_or_masked", "scene_overcast", "usable"]


def test_an_unread_scene_is_a_failure_even_if_the_others_were_cloudy():
    cloudy = lambda day, g: np.full(g.shape, 9)
    items = [item("2020-02-03"), item("2020-02-08")]
    assert find(source(items, cloudy)).status == "insufficient"
    s = find(source(items, cloudy, broken={("2020-02-08", "scl")}))
    assert s.status == "failed" and "SECRET" not in str(s.log)
    assert find(source(items, broken={("2020-02-03", "swir22"), ("2020-02-08", "swir22")})).status == "failed"


def test_search_failure_is_not_an_empty_archive():
    def down(*a):
        raise requests.ConnectionError()
    assert find(Sentinel2(search=down)).status == "failed"
    assert find(source([])).status == "insufficient"


def test_fresh_char_classed_as_water_stays_but_a_lake_does_not():
    def scl(day, g):
        a = np.full(g.shape, 4)
        a[:20] = 6                      # lake on both dates
        if day > "2020-02-10":
            a[40:60] = 6                # char seen as water
            a[60:70] = 3                # shadow
        return a
    g = BoxGrid(AREA, 20)
    pre, post = pre_post(source([item("2020-02-05"), item("2020-02-20")], scl), g, D("2020-02-10"), D("2020-02-11"))
    # The fake archive returns both dates to both searches: pick by day.
    find_day = lambda s, d: next(x for x in s.scenes if x.day == d)
    a, b = find_day(pre, "2020-02-05"), find_day(post, "2020-02-20")
    v = pair_valid(a, b)
    assert not v[:20].any() and v[41:54].all() and not v[60:70].any()
    assert not v[56:60].any()           # within 100 m of a shadow


def test_nodata_is_not_observed():
    src = source([item("2020-02-05")])
    base = src.reader
    src.reader = lambda g, i, a: base(g, i, a) * (np.arange(g.shape[1]) > 30) if a != "scl" else base(g, i, a)
    s = find(src)
    assert not np.isfinite(s.scenes[0].nbr[:, :31]).any() and np.isfinite(s.scenes[0].nbr[:, 31:]).all()


@pytest.mark.parametrize("lon,zone", [(-72.01, 32718), (-71.99, 32719), (-66.01, 32719)])
def test_zone_edge(lon, zone):
    assert utm_epsg(lon, -42) == zone
    g = BoxGrid(box(lon - 0.02, -42.02, lon + 0.02, -41.98), 20)
    w, s, e, n = g.bbox_wgs84
    assert w <= lon - 0.02 and e >= lon + 0.02 and 4440 <= g.shape[0] * 20 <= 4700  # covers the box; the excess is meridian convergence


def test_landsat_quality_bits_and_scaling():
    qa = {(0, 0): 21824, (0, 1): 22280, (0, 2): 21952, (0, 3): 1, (0, 4): 23888, (0, 5): 30048}  # clear, cloud, water, fill, shadow, snow
    def reader(g, its, a):
        out = np.full(g.shape, 21824 if a == "qa_pixel" else 18182 if a == "nir08" else 10909, np.uint16)
        if a == "qa_pixel":
            for k, v in qa.items():
                out[k] = v
        return out
    src = Landsat89(search=lambda *a: [], reader=reader)
    g = BoxGrid(AREA, 30)
    m = src.mask(g, [])
    assert m["clear"][0, :6].tolist() == [True, False, False, False, False, False] and m["dark"][0, 2]
    v, _ = src.nbr(g, [])
    assert v[5, 5] == pytest.approx((0.3 - 0.1) / 0.4, abs=1e-3)
