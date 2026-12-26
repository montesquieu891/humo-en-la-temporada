# Front D — Geospatial Audit (`D_GEOSPATIAL_AUDIT`)

**Worktree:** `.claude/worktrees/swarm-release-readiness`  
**Audit Scope:** `humo_platform/engine/geo.py`, `humo_platform/storage/geoparquet.py`, `humo_platform/models/orm.py`, `migrations/001..004`, `humo_platform/territory/`  
**Test Suite:** `tests/test_geospatial_audit.py` — **21 passed** with `HUMO_TERRITORY_DATA` set (`8 passed, 13 skipped` when unset).

---

## Executive Summary & Explicit Statuses

| Area | Status | Notes |
|---|---|---|
| **H3 Spatial Indexing** | **NOT IMPLEMENTED** | Zero references or imports of `h3` in `humo_platform/`. `associator.py` (`_NeighbourSearch`) uses 3D Earth-centered cubic cells (`xyz / cell_km`) on a 6371.0 km sphere. |
| **PostGIS Local Execution** | **BLOCKED** | Docker Desktop daemon is stopped locally (`docker info` exited with code 1). ORM (`PointGeom`, `MultiPolygonGeom`, SRID 4326, GiST) and SQL migrations (`001..004`) were audited statically; runtime DB uses SQLite WKT fallback. |
| **Phase 4.1 Real Control Points** | **VERIFIED** | 13 of 16 `LAYERS` in `sources.py` define `controls`; **40 / 40 control points passed** against real `territorial` and `territorial_odbl` GeoParquets (`EPSG:4326`, 100% `is_valid`). 3 layers (`ign_vial_terciaria`, `energia_at_lineas_b`, `ign_lineas_energia`) have `controls=()`. |
| **CRS, Envelopes & GeoParquet** | **VERIFIED** | Haversine max relative error vs WGS84 geodesic in Patagonia (`-44` to `-39`, `0.5–100 km`) measured at **0.2734%** (`<= 0.6%`). `compute_thermal_envelope` & `compute_footprint_envelope` produce valid `MultiPolygon`s in `[-180,180] x [-90,90]` including antimeridian & multi-cluster cases. GeoParquet round-trip preserves `EPSG:4326`, covering `bbox`, and deterministic `content_sha256`. |

---

## Phase 4.1 Real Control-Point Results (`humo_platform.territory.checks.run_controls`)

Executed against `data/platform` (`territorial` and `territorial_odbl` only):

| Layer Key | Schema | Rows | CRS | Controls | Passed | Failed |
|---|---|---:|---|---:|---:|---:|
| `ambiente_areas_protegidas` | `territorial` | 5 | EPSG:4326 | 4 | 4 | 0 |
| `ign_area_protegida` | `territorial` | 23 | EPSG:4326 | 3 | 3 | 0 |
| `indec_departamentos` | `territorial` | 13 | EPSG:4326 | 5 | 5 | 0 |
| `indec_gobiernos_locales` | `territorial` | 33 | EPSG:4326 | 4 | 4 | 0 |
| `ign_provincia` | `territorial` | 3 | EPSG:4326 | 4 | 4 | 0 |
| `ign_departamento` | `territorial` | 13 | EPSG:4326 | 5 | 5 | 0 |
| `ign_municipio` | `territorial` | 26 | EPSG:4326 | 4 | 4 | 0 |
| `indec_localidades` | `territorial` | 58 | EPSG:4326 | 4 | 4 | 0 |
| `ign_localidad_bahra` | `territorial` | 46 | EPSG:4326 | 2 | 2 | 0 |
| `ign_vial_nacional` | `territorial` | 113 | EPSG:4326 | 2 | 2 | 0 |
| `ign_vial_provincial` | `territorial` | 245 | EPSG:4326 | 1 | 1 | 0 |
| `osm_rutas` | `territorial_odbl` | 38,127 | EPSG:4326 | 1 | 1 | 0 |
| `energia_at_lineas` | `territorial` | 9 | EPSG:4326 | 1 | 1 | 0 |
| **Total (13 layers with controls)** | — | **38,714** | **EPSG:4326** | **40** | **40** | **0** |

Layers in `LAYERS` without defined controls (`controls=()`): `ign_vial_terciaria`, `energia_at_lineas_b`, `ign_lineas_energia`. Derived layer not in `LAYERS`: `cobertura_argentina`.

---

## Findings (`RR-D01..RR-D05`)

### `RR-D01` — Haversine vs WGS84 Geodesic Distance Error Within Tolerance
- **ID:** `RR-D01`
- **Severity:** Info
- **Status:** VERIFIED
- **Component / File(s):** `humo_platform/engine/geo.py` (`haversine_km`, `haversine_vec_km`), `humo_platform/engine/associator.py` (`_NeighbourSearch`)
- **Observed Behavior:** Spherical haversine with `EARTH_RADIUS_KM = 6371.0` produces a maximum relative error of **0.2734%** against `pyproj.Geod(ellps="WGS84")` across Patagonian latitudes (`-44.0` to `-39.0`) and distances (`0.5–100 km`).
- **Expected / Release Standard:** Documented upper bound of `<= 0.6%` relative error vs WGS84 geodesic.
- **Evidence / Reproduction:** `tests/test_geospatial_audit.py::test_haversine_vs_wgs84_geodesic_patagonia` (passed).
- **Recommendation:** No code change required; keep documented `0.6%` tolerance note.

### `RR-D02` — H3 Spatial Indexing Not Implemented
- **ID:** `RR-D02`
- **Severity:** Info
- **Status:** NOT IMPLEMENTED
- **Component / File(s):** `humo_platform/engine/associator.py` (`_NeighbourSearch`), codebase-wide
- **Observed Behavior:** No `h3` dependency, import, or hexagon indexing exists anywhere in `humo_platform/`. Spatial neighbour search uses 3D Earth-centered cubic cells (`xyz / cell_km`) on the 6371 km sphere.
- **Expected / Release Standard:** Explicit release-readiness disclosure of whether H3 indexing is active or replaced by another spatial index.
- **Evidence / Reproduction:** `Select-String -Path humo_platform\**\*.py -Pattern "h3|H3"` returned zero H3 matches.
- **Recommendation:** Document `H3: NOT IMPLEMENTED` in release notes; retain `_NeighbourSearch` 3D cubic cell indexing unless hexagonal aggregation is explicitly required later.

### `RR-D03` — PostGIS Local Execution Blocked (Stopped Docker Desktop)
- **ID:** `RR-D03`
- **Severity:** Medium
- **Status:** BLOCKED (locally)
- **Component / File(s):** `humo_platform/models/orm.py` (`PointGeom`, `MultiPolygonGeom`), `migrations/001_init_postgis.sql`, `migrations/002_v1_1_0_hardening.sql`, `migrations/003_external_evidence.sql`, `migrations/004_v1_3_1_evidence_governance.sql`, `humo_platform/storage/repository.py`
- **Observed Behavior:** Static audit confirms `orm.py` uses `Text().with_variant(Geometry(..., srid=4326, spatial_index=True), "postgresql")`, `001` enables `postgis` and creates GiST indexes, and `002` upgrades `fire_events.thermal_envelope_geom` from `Polygon` to `MultiPolygon` via `ST_Multi`. `repository.py` does not issue PostGIS `ST_*` spatial queries (spatial work runs in Shapely/NumPy). Locally, `docker info` exited with code 1 because Docker Desktop is stopped, preventing live PostGIS migration/GiST verification.
- **Expected / Release Standard:** Migrations `001..004` and `orm.py` GiST/SRID=4326 definitions must be verified against a live PostgreSQL+PostGIS instance before production deployment.
- **Evidence / Reproduction:** `docker info` returned exit code 1 (daemon not running).
- **Recommendation:** Start Docker Desktop (or run against CI/staging PostGIS) and execute `001..004` + ORM round-trip tests before production release.

### `RR-D04` — Phase 4.1 Control-Point Coverage Gap on 3 Layers & Fixed UTM 32719 in Checks
- **ID:** `RR-D04`
- **Severity:** Low
- **Status:** OPEN
- **Component / File(s):** `humo_platform/territory/sources.py`, `humo_platform/territory/checks.py` (`UTM = 32719`)
- **Observed Behavior:** 13/16 configured layers have `controls` and all 40/40 control points pass. However, 3 layers (`ign_vial_terciaria`, `energia_at_lineas_b`, `ign_lineas_energia`) have `controls=()`. Additionally, `checks.py` hardcodes `UTM = 32719` for `run_controls` and `length_near`, even though `AOI_BUFFERED` (`-72.55` to `-70.25`) extends slightly into UTM Zone 18S (`32718`, west of `-72°`).
- **Expected / Release Standard:** Every base/contrast territorial layer should have at least one positive or negative control point, and `checks.py` documentation/projection should note or handle the `-72°` zone boundary.
- **Evidence / Reproduction:** `humo_platform/territory/sources.py` lines 152–183; `humo_platform/territory/checks.py` line 16.
- **Recommendation:** Add at least one control point per remaining layer in `sources.py` in a future territorial update.

### `RR-D05` — GeoParquet Export Relies on Upstream Geometry Validity
- **ID:** `RR-D05`
- **Severity:** Low
- **Status:** OPEN
- **Component / File(s):** `humo_platform/storage/geoparquet.py` (`export_versioned_geoparquet`)
- **Observed Behavior:** `export_versioned_geoparquet` loads `thermal_envelope_wkt` via `shapely_wkt.loads` and writes `EPSG:4326` GeoParquet with `write_covering_bbox=True` and deterministic `content_sha256` (verified in round-trip tests), but does not explicitly assert `geom.is_valid` or `isinstance(geom, MultiPolygon)` before writing.
- **Expected / Release Standard:** Explicit defensive validation of geometry validity and type at storage boundary.
- **Evidence / Reproduction:** `humo_platform/storage/geoparquet.py` lines 74–82; round-trip verified in `tests/test_geospatial_audit.py::test_geoparquet_roundtrip_crs_bbox_and_deterministic_hash`.
- **Recommendation:** Add an explicit `is_valid` / `MultiPolygon` check in `export_versioned_geoparquet` if untrusted WKT sources are ever introduced.
