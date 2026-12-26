"""Sentinel-2 L2A radiometry: decide the BOA offset from the pixels and build a bounded NBR.

ESA products with processing baseline >= 04.00 store DN = 10000 * reflectance + 1000 (BOA_ADD_OFFSET = -1000).
The Earth Search v1 COGs already have those 1000 DN subtracted (floored at DN 1), yet their STAC items still
advertise ``raster:bands[].offset = -0.1`` and carry an ``earthsearch:boa_offset_applied`` flag that is wrong for
some scenes. Phase 1.3 trusted ``offset`` and subtracted it twice. Verified against the unmodified ESA products in
audit/phase_1_3_1/outputs/s2_boa_offset_empirical_check.json.
"""
from __future__ import annotations

from typing import Callable, Literal, Optional

import numpy as np

QUANTIFICATION = 1e-4
BOA_OFFSET = -0.1
OffsetState = Literal["already_applied", "not_applied", "unresolved"]

# DN below which an un-shifted product would hold reflectance < -0.01: essentially absent from real scenes,
# whereas shadow, water and dense vegetation put many SWIR pixels there once the offset has been removed.
_DN_PROBE = 900
_MIN_SHARE_APPLIED = 0.01
_MAX_SHARE_NOT_APPLIED = 0.0005


def infer_offset_state(swir_dn: np.ndarray) -> tuple[OffsetState, float]:
    """Decide from a scene-wide B12 sample whether the 1000 DN offset was already removed."""
    dn = np.asarray(swir_dn)
    dn = dn[dn > 0]
    if dn.size < 1000:
        return "unresolved", float("nan")
    share = float((dn < _DN_PROBE).mean())
    if share >= _MIN_SHARE_APPLIED:
        return "already_applied", share
    if share <= _MAX_SHARE_NOT_APPLIED:
        return "not_applied", share
    return "unresolved", share


def baseline_has_offset(baseline: Optional[str]) -> Optional[bool]:
    """ESA introduced the offset with processing baseline 04.00. None when the baseline is missing or unreadable."""
    try:
        return float(baseline) >= 4.0  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def resolve_offset_state(baseline: Optional[str], from_pixels: Callable[[], OffsetState | tuple[OffsetState, float]]) -> OffsetState:
    """Before 04.00 the stored DN never carried an offset, so there is nothing to subtract, however bright the scene is.

    From 04.00 on, metadata have proved wrong and the pixels decide.
    """
    if baseline_has_offset(baseline) is False:
        return "already_applied"
    r = from_pixels()
    return r[0] if isinstance(r, tuple) else r


def to_reflectance(dn: np.ndarray, state: OffsetState) -> np.ndarray:
    """Surface reflectance with NaN for no-data. Values are never clipped."""
    if state == "unresolved":
        raise ValueError("BOA offset state is unresolved; the scene must not be used.")
    dn = np.asarray(dn, dtype=np.float32)
    refl = dn * QUANTIFICATION + (0.0 if state == "already_applied" else BOA_OFFSET)
    return np.where(dn > 0, refl, np.nan)


def pixel_quality(nir_dn: np.ndarray, swir_dn: np.ndarray, state: OffsetState) -> dict[str, np.ndarray]:
    """Mutually exclusive radiometric masks. Invalid pixels are reported by cause, not repaired."""
    nir, swir = to_reflectance(nir_dn, state), to_reflectance(swir_dn, state)
    no_data = ~(np.isfinite(nir) & np.isfinite(swir))
    # DN 1 is the floor written when the original DN was <= 1001: the true reflectance is <= 0 and unknown.
    floor = (np.asarray(nir_dn) <= 1) | (np.asarray(swir_dn) <= 1) if state == "already_applied" else np.zeros_like(no_data)
    with np.errstate(invalid="ignore"):
        non_positive = ~no_data & (floor | (nir <= 0) | (swir <= 0))
        above_one = ~no_data & ~non_positive & ((nir > 1) | (swir > 1))
    return {"no_data": no_data, "non_positive": non_positive, "above_one": above_one, "ok": ~(no_data | non_positive | above_one)}


def nbr(nir_dn: np.ndarray, swir_dn: np.ndarray, state: OffsetState) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """NBR = (B8A - B12) / (B8A + B12). With both reflectances in (0, 1] it is bounded by (-1, 1)."""
    q = pixel_quality(nir_dn, swir_dn, state)
    nir, swir = to_reflectance(nir_dn, state), to_reflectance(swir_dn, state)
    out = np.full(q["ok"].shape, np.nan, dtype=np.float32)
    ok = q["ok"]
    out[ok] = (nir[ok] - swir[ok]) / (nir[ok] + swir[ok])
    return out, q
