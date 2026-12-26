# Burn Intelligence Report (Track 03)

## 1. Legacy Burn Validation Fixes (`humo_platform/validation/`)

Commit `8e6322a` fixed four defects in the legacy validation modules. No published file was changed, but item 2 changes what a new run would give
for scenes with an old processing baseline: 1 of the 97 lab events. The independent verification (2026-12-26) added two fixes: a
scene that could not be read is reported as a failure even when the others were cloudy, and `delineate` returns NaN, not 0 ha, for an
image in which nothing was observed.

1. **STAC pagination (`s2_dnbr.py`)**: `search_items` now follows `rel="next"` pagination links (`POST` with pagination body/token) instead of truncating at the first page.
2. **Processing baseline radiometric offset (`s2_radiometry.py`)**: `resolve_offset_state` enforces that pre-04.00 baselines (e.g., `02.14`) return `"already_applied"` regardless of bright scene pixel tests (clouds/snow), preventing spurious `-0.1` reflectance shifts on old scenes.
3. **Access errors vs. clouds (`s2_dnbr.py`)**: `SceneAccessError` during band reads (`nir08`, `swir22`) is reported as `status="access_error"` rather than being misclassified as cloud cover; non-hexadecimal `event_id` suffixes no longer crash.
4. **Missing MCD64A1 months & water masking (`mcd64a1.py`)**: `summarise` declares `months_without_product` and, with `strict_negative=True` (the default since 2026-12-26; `False` reproduces the published runs), returns `"inconclusive"` instead of `"no_burned_area_detected"` if a month lacks product or only water pixels (`-2`) were observed.

## 2. New Burn Package (`humo_platform/burn/`)

### `humo_platform/burn/delineate.py`
- **Spectral change (`change_index`)**: Supports `dnbr`, `rbr`, and robust `z`-score (`MAD`-scaled) relative to the box median background (capped by `bg_cap`, default `0.10` for dNBR / `0.07` for RBR). Unobserved pixels remain `NaN` so missing data is never treated as unburned.
- **Multi-date combination (`combine`)**: Supports `"first"`, `"second"` (later date where finite, falling back to first), and `"both"` (`np.fmin` persistence).
- **Seeded hysteresis region growing (`grow`, `delineate`)**: Connects 8-neighbor pixels `>= grow` containing at least one seed `>= seed` (optionally restricted to `zone` / `allowed`) and meeting `min_ha`. Computes a threshold-shift sensitivity range (`lower_ha`, `upper_ha` via `+-step`), `touches_edge`, and `unobserved_inside_ha` (enclosed gaps inside morphological closing).

### `humo_platform/burn/imagery.py`
- **UTM grid (`BoxGrid`)**: Builds a local UTM `Grid` around a WGS84 geometry with optional margin.
- **Multi-sensor sources (`Sentinel2`, `Landsat89`)**:
  - `Sentinel2`: Earth Search L2A (`nir08`, `swir22`, `scl`), buffering cloud/shadow/cirrus classes `(3, 8, 9, 10)` by `CLOUD_BUFFER_M = 100.0` m, and resolving baseline offsets per item.
  - `Landsat89`: Planetary Computer `landsat-c2-l2` (`nir08`, `swir22`, `qa_pixel`) Tier 1 (`T1`), with in-memory SAS token signing and Collection 2 scaling (`2.75e-5 * DN - 0.2`).
- **Dark-char preservation (`pair_valid`, `find_scenes`)**: Fresh char is frequently classified as water/dark surface (`SCL` classes `2, 6` or Landsat water bit). `pair_valid` retains `(pre.land & post.dark)` so fresh burn scars are not discarded, while persistent water/terrain shadow (dark on both dates) stays excluded.
- **Honest failure accounting (`SceneSet`)**: Distinguishes `"ok"`, `"failed"` (when `search_error` or `unreadable > 0` could have changed the outcome), and `"insufficient"` (when all available scenes were read and none were usable).

## 3. Verification Status

| Component / Scope | Status | Evidence |
|---|---|---|
| Legacy burn fixes (`tests/test_burn_legacy_fixes.py`) | **VERIFIED** (offline synthetic/mocked) | Passed in `pytest` (part of 23 burn tests) |
| Delineation (`tests/test_burn_delineate.py`) | **VERIFIED** (unit/synthetic) | Passed in `pytest` (part of 23 burn tests) |
| Imagery & Landsat fallback (`tests/test_burn_imagery.py`) | **VERIFIED** (offline mocked STAC/readers) | Passed in `pytest` (part of 23 burn tests) |
| Full test suite (`python -m pytest -q --tb=short`) | **VERIFIED** (offline) | At the time of this track: `182 passed, 31 skipped` (PostGIS, GeoParquet, and `HUMO_RESERVED_AUDIT=1` tests skipped) |
| Live STAC / `PREREGISTRATION.md` experiments (B1–B4) | **NOT VERIFIED / EXPERIMENTAL** | Live Earth Search / Planetary Computer runs and Barbera et al. perimeter evaluations were not executed: only the library and `common.py` exist, the experiment scripts were not written |
