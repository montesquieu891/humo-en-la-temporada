"""Burn-like change between two dates: spectral index, seeded region growing and area with a sensitivity range.

A dNBR drop is not exclusive of fire: harvest, defoliation, flooding, drought or snow can produce it.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal, Optional, Sequence

import numpy as np
from scipy import ndimage

EIGHT = np.ones((3, 3), bool)


@dataclass(frozen=True)
class Params:
    index: Literal["dnbr", "rbr", "z"] = "dnbr"
    seed: float = 0.27
    grow: float = 0.15
    bg_cap: Optional[float] = 0.10          # a box can be mostly burned: a larger background is not trusted
    min_pre_nbr: Optional[float] = None     # vegetation before
    post_rule: Literal["first", "second", "both"] = "second"
    min_ha: float = 2.0

    @property
    def step(self) -> float:
        """Threshold shift used for the sensitivity range."""
        return {"dnbr": 0.05, "rbr": 0.035, "z": 1.0}[self.index]


@dataclass
class Region:
    mask: np.ndarray
    area_ha: float
    lower_ha: float
    upper_ha: float
    touches_edge: bool
    unobserved_inside_ha: float
    observed_share: float  # of the area searched. With 0 the areas are NaN: an image that shows nothing is not an image without a scar


def change_index(pre: np.ndarray, post: np.ndarray, valid: np.ndarray, p: Params) -> np.ndarray:
    """Index minus the box background. NaN where not observed: missing pixels are never 'unburned'."""
    x = np.where(valid, pre - post, np.nan)
    if p.index == "rbr":
        x = x / (pre + 1.001)
    if not valid.any():
        return x
    med = float(np.nanmedian(x))
    if p.index == "z":
        return (x - med) / max(1.4826 * float(np.nanmedian(np.abs(x - med))), 0.02)
    cap = p.bg_cap if p.index == "dnbr" or p.bg_cap is None else p.bg_cap * 0.7
    return x - (med if cap is None else min(med, cap))


def combine(images: Sequence[np.ndarray], rule: str) -> np.ndarray:
    """``images`` in time order. 'second' keeps the later date where seen (fires still growing, passing shadows);
    'both' asks for persistence where both dates are seen."""
    if len(images) == 1 or rule == "first":
        return images[0]
    a, b = images[:2]
    return np.where(np.isfinite(b), b, a) if rule == "second" else np.fmin(a, b)


def grow(img: np.ndarray, seed: float, low: float, min_px: float, zone: Optional[np.ndarray] = None,
         allowed: Optional[np.ndarray] = None) -> np.ndarray:
    """Connected pixels >= ``low`` that contain a pixel >= ``seed`` (inside ``zone`` if given), of at least ``min_px``."""
    with np.errstate(invalid="ignore"):
        lo, hi = img >= low, img >= max(seed, low)
    if allowed is not None:
        lo &= allowed
        hi &= allowed
    lab, n = ndimage.label(lo, EIGHT)
    if not n:
        return np.zeros(img.shape, bool)
    keep = np.bincount(lab.ravel(), minlength=n + 1) >= max(min_px, 1)
    seeded = np.zeros(n + 1, bool)
    seeded[np.unique(lab[hi & zone if zone is not None else hi])] = True
    keep &= seeded
    keep[0] = False
    return keep[lab]


def delineate(img: np.ndarray, p: Params, px_ha: float, zone: Optional[np.ndarray] = None,
              allowed: Optional[np.ndarray] = None) -> Region:
    """Region and its range over thresholds shifted by +-step; the upper end also counts unobserved pixels enclosed by it.

    The range is a sensitivity range, not a statistical interval. It does not cover errors shared by all thresholds.
    """
    n = p.min_ha / px_ha - 1e-6
    m = grow(img, p.seed, p.grow, n, zone, allowed)
    tight = grow(img, p.seed + p.step, p.grow + p.step, n, zone, allowed)
    loose = grow(img, p.seed - p.step, p.grow - p.step, n, zone, allowed) | m
    lim = np.ones(img.shape, bool) if allowed is None else allowed
    inner = ndimage.binary_erosion(lim, EIGHT, border_value=0)
    gaps = ndimage.binary_fill_holes(ndimage.binary_closing(np.pad(loose, 3), EIGHT, iterations=2))[3:-3, 3:-3] & ~np.isfinite(img) & lim
    observed = float(np.isfinite(img[lim]).mean()) if lim.any() else 0.0
    if not observed:
        return Region(m, float("nan"), float("nan"), float("nan"), False, float("nan"), 0.0)
    return Region(m, float(m.sum() * px_ha), float((tight & m).sum() * px_ha), float((loose | gaps).sum() * px_ha),
                  bool((m & ~inner).any()), float(gaps.sum() * px_ha), observed)


def with_index(p: Params, **kw) -> Params:
    return replace(p, **kw)
