"""Defects found in the Sentinel-2 and MCD64A1 checks. Offline: synthetic rasters and fake responses."""
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd
import pytest
from shapely.geometry import Point

from humo_platform.validation import mcd64a1, s2_dnbr
from humo_platform.validation.s2_radiometry import resolve_offset_state

T0, T1 = datetime(2020, 2, 10, 15, tzinfo=timezone.utc), datetime(2020, 2, 12, 15, tzinfo=timezone.utc)


class _Resp:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


def test_stac_search_follows_the_next_page(monkeypatch):
    pages = [{"features": [{"id": "a"}], "links": [{"rel": "next", "href": "http://x/next", "method": "POST", "body": {"token": "t"}}]},
             {"features": [{"id": "b"}], "links": []}]
    seen = []
    monkeypatch.setattr(s2_dnbr.requests, "post", lambda url, json, timeout: (seen.append((url, json)), _Resp(pages[len(seen) - 1]))[1])
    assert [i["id"] for i in s2_dnbr.search_items([0, 0, 1, 1], T0, T1)] == ["a", "b"]
    assert seen[1][1]["token"] == "t"


def test_old_baselines_never_had_an_offset_however_bright_the_scene():
    bright = lambda: ("not_applied", 0.0)  # what the pixel test says for a snow or cloud scene
    assert resolve_offset_state("02.14", bright) == "already_applied"
    assert resolve_offset_state("05.00", bright) == "not_applied"
    assert resolve_offset_state(None, bright) == "not_applied"


def _item(day, baseline="02.14"):
    return {"id": f"S2A_19GBP_{day}_0_L2A", "properties": {"datetime": f"{day}T14:30:00Z", "s2:processing_baseline": baseline},
            "assets": {a: {"href": a} for a in ("nir08", "swir22", "scl")}}


def _verify(monkeypatch, read, event_id="EVT-1"):
    monkeypatch.setattr(s2_dnbr, "search_items", lambda b, start, end: [_item("2020-02-05" if start < T0 and end < T1 else "2020-02-20")])
    monkeypatch.setattr(s2_dnbr, "_offset_state", lambda i, h: ("already_applied", 0.1))
    monkeypatch.setattr(s2_dnbr.Grid, "read", read)
    det = pd.DataFrame({"longitude": [-71.5], "latitude": [-42.0], "acq_datetime_utc": [pd.Timestamp(T0)], "event_id": [event_id]})
    return s2_dnbr.verify_event_s2_dnbr(event_id, Point(-71.5, -42.0).buffer(0.004), -42.0, -71.5, T0, T1, det)


def test_bands_that_cannot_be_read_are_an_access_error_not_clouds(monkeypatch):
    def read(self, items, asset):
        if asset == "scl":
            return np.full(self.shape, 4, np.uint16)
        raise s2_dnbr.SceneAccessError("timeout")
    assert _verify(monkeypatch, read)["status"] == "access_error"


def test_event_id_without_hexadecimal_suffix_does_not_crash(monkeypatch):
    def read(self, items, asset):
        return np.full(self.shape, {"scl": 4, "nir08": 3000, "swir22": 1000}[asset], np.uint16)
    assert _verify(monkeypatch, read, "EVT-zzzzzzzz")["status"] == "no_scar_detected"


# ---------------------------------------------------------------- MCD64A1
def _read(values, tile="h12v13"):
    return (tile, 2020, {"rows": np.arange(len(values)), "cols": np.zeros(len(values), int), "values": np.array(values), "px_ha": 21.466})


def test_a_month_without_product_is_declared_and_optionally_blocks_the_negative():
    args = ([_read([0, 0])], [], 1, date(2020, 11, 28), date(2020, 12, 4))
    kw = {"months_read": {(2020, 11)}}
    r = mcd64a1.summarise(*args, **kw, strict_negative=False)  # published runs
    assert r["status"] == "no_burned_area_detected" and r["months_without_product"] == ["2020-12"]
    assert mcd64a1.summarise(*args, **kw)["status"] == "inconclusive"


@pytest.mark.parametrize("values,strict", [([-2, -2, -2], "inconclusive"), ([0, 0, -2], "no_burned_area_detected")])
def test_water_only_is_not_an_unburned_observation(values, strict):
    kw = {"months_read": {(2020, 2)}}
    args = ([_read(values)], [], 1, date(2020, 2, 10), date(2020, 2, 12))
    assert mcd64a1.summarise(*args, **kw, strict_negative=False)["status"] == "no_burned_area_detected"
    assert mcd64a1.summarise(*args, **kw)["status"] == strict
