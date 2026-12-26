"""Usable pre/post scenes for a box, from Sentinel-2 or Landsat 8/9.

Every outcome keeps its cause: a scene that could not be read is a failure, not a cloud, and never an absence of scar.
"""
from __future__ import annotations

import math
import re
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Callable, Optional, Sequence

import numpy as np
import requests
from pyproj import CRS, Transformer
from rasterio.transform import from_origin
from scipy import ndimage
from shapely.geometry import box
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform as shp_transform

from humo_platform.validation import s2_dnbr
from humo_platform.validation.s2_dnbr import Grid, SceneAccessError
from humo_platform.validation.s2_radiometry import nbr as s2_nbr, resolve_offset_state

PC = "https://planetarycomputer.microsoft.com/api"
MIN_CLEAR = 0.60
CLOUD_BUFFER_M = 100.0
MAX_SCENE_CLOUD = 95.0
Item = dict[str, Any]
Reader = Callable[[Grid, list[Item], str], np.ndarray]


def utm_epsg(lon: float, lat: float) -> int:
    return (32700 if lat < 0 else 32600) + int((lon + 180) // 6) + 1


class BoxGrid(Grid):
    """Pixel grid over the bounds of a geometry plus a margin, in the UTM zone of its centroid."""

    def __init__(self, geom_wgs84: BaseGeometry, res_m: float, margin_m: float = 0.0) -> None:
        c = geom_wgs84.centroid
        self.res_m = float(res_m)
        self.crs = CRS.from_epsg(utm_epsg(c.x, c.y))
        self.fwd = Transformer.from_crs(4326, self.crs, always_xy=True).transform
        self.geom = shp_transform(self.fwd, geom_wgs84)
        x0, y0, x1, y1 = self.geom.buffer(margin_m).bounds if margin_m else self.geom.bounds
        x0, y1 = math.floor(x0 / res_m) * res_m, math.ceil(y1 / res_m) * res_m
        self.shape = (int(math.ceil((y1 - y0) / res_m)), int(math.ceil((x1 - x0) / res_m)))
        self.transform = from_origin(x0, y1, res_m, res_m)
        inv = Transformer.from_crs(self.crs, 4326, always_xy=True).transform
        self.bbox_wgs84 = shp_transform(inv, box(x0, y1 - self.shape[0] * res_m, x0 + self.shape[1] * res_m, y1)).bounds

    @property
    def px_ha(self) -> float:
        return self.res_m ** 2 / 1e4


@dataclass
class Scene:
    """``clear``: observed surface. ``land``: seen as vegetation or bare soil. ``dark``: classed as water or dark surface."""
    sensor: str
    day: str
    items: list[str]
    nbr: np.ndarray
    clear: np.ndarray
    land: np.ndarray
    dark: np.ndarray
    classes: Optional[np.ndarray] = None


@dataclass
class SceneSet:
    scenes: list[Scene] = field(default_factory=list)
    log: list[dict[str, Any]] = field(default_factory=list)
    search_error: Optional[str] = None

    @property
    def unreadable(self) -> int:
        return sum(e["result"] == "access_error" for e in self.log)

    @property
    def status(self) -> str:
        """``failed`` when an unread scene could have changed the answer; ``insufficient`` only if everything was read."""
        if self.scenes:
            return "ok"
        return "failed" if self.search_error or self.unreadable else "insufficient"


def pair_valid(pre: Scene, post: Scene) -> np.ndarray:
    """Pixels where both dates see the ground. Fresh char is often classed as water or dark surface: it stays when the
    pixel was land before. Persistent water and terrain shadow are dark on both dates and stay out."""
    ok = (pre.clear & post.clear) | (pre.land & post.dark)
    return ok & np.isfinite(pre.nbr) & np.isfinite(post.nbr)


def _buffered(mask: np.ndarray, res_m: float) -> np.ndarray:
    n = int(round(CLOUD_BUFFER_M / res_m))
    return ndimage.binary_dilation(mask, iterations=n) if n and mask.any() else mask


# ---------------------------------------------------------------- sources
class Sentinel2:
    """Sentinel-2 L2A through Earth Search. Offset decided from pixels, except where the baseline settles it."""
    name = "sentinel-2-l2a"
    assets = ("nir08", "swir22", "scl")

    def __init__(self, search=s2_dnbr.search_items, reader: Optional[Reader] = None, offset=s2_dnbr._offset_state) -> None:
        self.search, self.reader, self.offset = search, reader or (lambda g, i, a: g.read(i, a)), offset

    def order(self, items: list[Item], grid: Grid) -> list[Item]:
        zone = grid.crs.to_authority()[1][-2:]
        items = sorted(items, key=lambda i: i["properties"].get("s2:generation_time") or "", reverse=True)
        return sorted(items, key=lambda i: i["id"].split("_")[1][:2] != zone)

    def mask(self, grid: BoxGrid, items: list[Item]) -> dict[str, np.ndarray]:
        scl = self.reader(grid, items, "scl")
        near_cloud = _buffered(np.isin(scl, (3, 8, 9, 10)), grid.res_m)
        return {"clear": np.isin(scl, (4, 5, 7)) & ~near_cloud, "land": np.isin(scl, (4, 5)) & ~near_cloud,
                "dark": np.isin(scl, (2, 6)) & ~near_cloud, "classes": scl}

    def nbr(self, grid: BoxGrid, items: list[Item]) -> tuple[Optional[np.ndarray], list[str]]:
        groups: dict[str, list[Item]] = defaultdict(list)
        for it in items:
            state = resolve_offset_state(it["properties"].get("s2:processing_baseline"), lambda: self.offset(it["id"], it["assets"]["swir22"]["href"]))
            groups[state].append(it)
        groups.pop("unresolved", None)
        out = np.full(grid.shape, np.nan, np.float32)
        used = []
        for state, its in groups.items():
            if np.isfinite(out).all():
                break
            v, _ = s2_nbr(self.reader(grid, its, "nir08"), self.reader(grid, its, "swir22"), state)  # type: ignore[arg-type]
            out = np.where(np.isfinite(out), out, v)
            used += [i["id"] for i in its]
        return (out if used else None), used


class Landsat89:
    """Landsat 8/9 Collection 2 Level 2 (Tier 1) through Planetary Computer. Hrefs are signed in memory only."""
    name = "landsat-c2-l2"
    assets = ("nir08", "swir22", "qa_pixel")
    platforms = ("landsat-8", "landsat-9")
    _FILL, _DILATED, _CIRRUS, _CLOUD, _SHADOW, _SNOW, _WATER = 1, 2, 4, 8, 16, 32, 128

    def __init__(self, search=None, reader: Optional[Reader] = None) -> None:
        self.search, self._token = search or self._search, (0.0, "")
        self.reader = reader or (lambda g, i, a: g.read(self.sign(i, a), a))

    def _search(self, bbox: Sequence[float], start: datetime, end: datetime) -> list[Item]:
        r = requests.post(f"{PC}/stac/v1/search", timeout=40, json={
            "collections": [self.name], "bbox": list(bbox), "limit": 200, "datetime": f"{start:%Y-%m-%dT00:00:00Z}/{end:%Y-%m-%dT23:59:59Z}",
            "query": {"platform": {"in": list(self.platforms)}, "landsat:collection_category": {"eq": "T1"}}})
        r.raise_for_status()
        return r.json().get("features", [])

    def sign(self, items: list[Item], asset: str) -> list[Item]:
        if time.time() - self._token[0] > 1200:
            try:
                r = requests.get(f"{PC}/sas/v1/token/{self.name}", timeout=30)
                r.raise_for_status()
            except requests.RequestException as exc:
                raise SceneAccessError(f"token: {type(exc).__name__}") from None
            self._token = (time.time(), r.json()["token"])
        return [{"id": i["id"], "assets": {asset: {"href": f"{i['assets'][asset]['href']}?{self._token[1]}"}}} for i in items]

    def order(self, items: list[Item], grid: Grid) -> list[Item]:
        zone = int(grid.crs.to_authority()[1][-2:])
        return sorted(items, key=lambda i: (i["properties"].get("proj:epsg") or 0) % 100 != zone)

    def mask(self, grid: BoxGrid, items: list[Item]) -> dict[str, np.ndarray]:
        qa = self.reader(grid, items, "qa_pixel").astype(np.uint16)
        bad = (qa == 0) | (qa & (self._FILL | self._DILATED | self._CIRRUS | self._CLOUD | self._SHADOW | self._SNOW) > 0)
        water = qa & self._WATER > 0
        return {"clear": ~bad & ~water, "land": ~bad & ~water, "dark": ~bad & water, "classes": qa}

    def nbr(self, grid: BoxGrid, items: list[Item]) -> tuple[Optional[np.ndarray], list[str]]:
        nir, swir = (self.reader(grid, items, a).astype(np.float32) for a in ("nir08", "swir22"))
        ok = (nir > 0) & (swir > 0)
        nir, swir = nir * 2.75e-5 - 0.2, swir * 2.75e-5 - 0.2
        ok &= (nir > 0) & (nir <= 1) & (swir > 0) & (swir <= 1)
        out = np.full(grid.shape, np.nan, np.float32)
        out[ok] = (nir[ok] - swir[ok]) / (nir[ok] + swir[ok])
        return out, [i["id"] for i in items]


# ---------------------------------------------------------------- selection
def find_scenes(source: Any, grid: BoxGrid, start: datetime, end: datetime, near: datetime, want: int = 1,
                region: Optional[np.ndarray] = None, min_clear: float = MIN_CLEAR, load: bool = True) -> SceneSet:
    """The ``want`` usable scenes closest to ``near`` inside [start, end]. ``region``: pixels that must be visible."""
    out = SceneSet()
    region = np.ones(grid.shape, bool) if region is None else region
    try:
        items = source.search(grid.bbox_wgs84, start, end)
    except requests.RequestException as exc:
        out.search_error = type(exc).__name__
        return out
    days: dict[str, list[Item]] = defaultdict(list)
    for it in items:
        if all(a in it["assets"] for a in source.assets):
            days[it["properties"]["datetime"][:10]].append(it)
    for day, its in sorted(days.items(), key=lambda kv: abs((datetime.fromisoformat(kv[0]).date() - near.date()).days)):
        if len(out.scenes) >= want:
            break
        entry: dict[str, Any] = {"day": day}
        out.log.append(entry)
        if min(i["properties"].get("eo:cloud_cover") or 0 for i in its) >= MAX_SCENE_CLOUD:
            entry["result"] = "scene_overcast"
            continue
        its = source.order(its, grid)
        try:
            m = source.mask(grid, its)
            # Dark pixels count as seen: a box full of fresh char must not be thrown away as cloudy.
            entry["clear"] = round(float((m["clear"] | m["dark"])[region].mean()), 3)
            if entry["clear"] < min_clear:
                entry["result"] = "too_cloudy_or_masked"
                continue
            values, used = source.nbr(grid, its) if load else (np.zeros(grid.shape, np.float32), [i["id"] for i in its])
        except SceneAccessError as exc:
            entry |= {"result": "access_error", "error": re.sub(r"\?\S+", "?...", str(exc))[:160]}
            continue
        if values is None:
            entry["result"] = "radiometry_unresolved"
            continue
        if (np.isfinite(values) & (m["clear"] | m["dark"]))[region].mean() < min_clear:
            entry["result"] = "too_many_invalid_reflectances"
            continue
        entry["result"] = "usable"
        out.scenes.append(Scene(source.name, day, used, values, m["clear"], m["land"], m["dark"], m["classes"]))
    return out


def pre_post(source: Any, grid: BoxGrid, first: datetime, last: datetime, window_days: int = 60, want_post: int = 2,
             region: Optional[np.ndarray] = None) -> tuple[SceneSet, SceneSet]:
    d = timedelta(days=1)
    return (find_scenes(source, grid, first - window_days * d, first - d, first, 1, region),
            find_scenes(source, grid, last + d, last + window_days * d, last, want_post, region))
