# Thermal Envelope Error & Territorial Layer Audit

## 1. Circular vs. Scan × Track Rectangular Footprint Model

`humo_platform/engine/geo.py` implements two envelope models:

1. **`compute_thermal_envelope(points_with_radius)` (default engine model)**:
   - Projects detections into local UTM (`choose_local_utm_epsg`) or local Azimuthal Equidistant (`+proj=aeqd`) when crossing the antimeridian.
   - Buffers each detection as a 64-sided circle (`quad_segs=16`) with radius `max(r, MIN_RADIUS_KM)` (`MIN_RADIUS_KM = 0.05` km), where `r = sqrt(scan * track / pi)` in typical FIRMS usage.
   - Unions buffers via `shapely.ops.unary_union` and returns `(multipolygon_wkt, area_km2, projection_epsg)`.
   - **Known limitations**: Circular buffers do not tile along the sensor scan direction; adjacent off-nadir pixels overlap and leave interior holes (`test_adjacent_footprints_tile_where_circles_leave_holes_and_bulge` demonstrates 25 interior holes on a 6×6 grid of 375 m pixels, whereas rectangles produce 1 part with 0 holes).

2. **`compute_footprint_envelope(footprints)` (opt-in `scan_track_rectangle_v1`)**:
   - Uses `Footprint(lat, lon, scan_km, track_km, scan_azimuth_deg)` and `scan_azimuth_deg(lat, ascending, inclination_deg=98.7, period_min=101.4)` for sun-synchronous orbits.
   - Projects into a half-degree-cached Lambert Azimuthal Equal Area (`_laea_transformers`, `+proj=laea`) CRS so planar area equals WGS84 geodesic area.
   - Constructs oriented `scan × track` rectangles aligned with local true north/east and `scan_azimuth_deg`, unions them, and computes an interior `representative_point()` (guaranteed inside the envelope even when the arithmetic centroid falls outside a ring).
   - Remains a thermal detection extent, **not** burned area.

### Empirical Error Script (`research/swarm/geo/envelope_error.py`)
- **Status**: **NOT EXECUTED** in this environment because `HUMO_LAB_DATA` and `HUMO_TERRITORY_DATA` environment variables are not set (and reserved audit data is off-limits).
- `envelope_error.py` is designed to measure on S-NPP 2012–2022 lab data: projection/64-gon area budget, scan-direction alignment vs. `scan_azimuth_deg`, circle vs. rectangle area/symdiff/holes/parts ratios, haversine vs. WGS84 geodesic association-radius flips at 3.71 km, and `PATAGONIA_REFERENCE_LOCALITIES` distances vs. INDEC census polygons.

## 2. Antimeridian & Coordinate/Radius Validation

Verified in `tests/test_geo_envelope.py` (21 passed):
- **Geodesic vs. reported area**: Across 150 Hypothesis examples (`[-60, 60]` lat, `[-180, 180]` lon), `compute_thermal_envelope` produces valid `MultiPolygon` WKT whose WGS84 geodesic area matches `area_km2` within `rel=2.5e-3`.
- **Antimeridian handling**: `_to_wgs84` detects `bounds[2] - bounds[0] > 180.0`, unwraps longitudes around `center_lon`, and splits geometries cleanly across `[-180, 180]` into valid `MultiPolygon` parts (verified for `[179.999]`, `[-179.9999]`, `[179.99, -179.99]`).
- **UTM zone boundary**: Crossing `-72.0` (`EPSG:32719` vs `EPSG:32718`) produces `< 0.1%` geodesic area difference.
- **Input validation (`_check`)**: Rejects non-finite coordinates/sizes (`NaN`, `Inf`), out-of-range latitudes (`|lat| > 90`) or longitudes (`|lon| > 180`), non-positive sizes (`<= 0`), and near-polar footprints (`|lat| + max_size_km / 111.0 >= 90`) with `ValueError`.
- **Haversine vs. WGS84 ellipsoid**: Tested across 200 Hypothesis examples (`0.01–50 km`), confirming spherical distance (`EARTH_RADIUS_KM = 6371.0`) stays within ~0.6% of WGS84 geodesic distance.

## 3. Territorial Layer Tessellation & License Audit (`audit_layers.json`)

From `research/swarm/geo/audit_layers.json` (17 layers audited; all 17 pass `rows_match`, `file_hash_ok`, `content_hash_ok`, `manifest_same_as_repo`, `all_valid`, and `crs: 4326`):

### Tessellation Quality (6 polygonal administrative layers)
| Layer | Overlap pairs | Overlap (km²) | Internal gaps | Gap (km²) | Outside coverage (km²) | Coverage not filled (km²) |
|---|---:|---:|---:|---:|---:|---:|
| `indec_departamentos` | 15 | 0.8358 | 0 | 0 | 0.0 | 0.0 |
| `ign_departamento` | 16 | 1.3425 | 39 | 0.0316 | 17.09 | 9.54 |
| `ign_provincia` | 2 | 0.3116 | 2 | 0.0 | 17.1 | 9.53 |
| `indec_gobiernos_locales` | 14 | 0.2838 | 15 | 16.1519 | 6.53 | 45,037.4 |
| `ign_municipio` | 8 | 0.1175 | 1 | 159.5611 | 2.05 | 50,074.72 |
| `indec_localidades` | 2 | 0.0001 | 0 | 0 | 0.0 | 63,687.84 |

- **Notable overlaps**: `ign_departamento` (`Catán Lil` / `Collón Curá`: 0.7805 km²), `ign_provincia` (`Río Negro` / `Chubut`: 0.3112 km²), `indec_departamentos` (`Pilcaniyeu` / `Ñorquinco`: 0.2366 km²).
- **Coverage boundary discrepancy**: `argentina_indec_minus_ign_km2 = 9.53` km² and `argentina_ign_minus_indec_km2 = 17.1` km².
- **Unincorporated / non-municipal areas**: `indec_gobiernos_locales` leaves 45,037.4 km² uncovered (15 internal gaps totaling 16.1519 km²); `ign_municipio` leaves 50,074.72 km² uncovered (1 internal gap of 159.5611 km²).

### License & Redistribution Status
- **Clear license (`license: "clear"`, `redistribution_allowed: true`)**: 3 layers (`osm_rutas`, `energia_at_lineas`, `energia_at_lineas_b`).
- **Ambiguous license (`license: "ambiguous"`)**: 14 layers:
  - 9 IGN layers (`ign_area_protegida`, `ign_provincia`, `ign_departamento`, `ign_municipio`, `ign_localidad_bahra`, `ign_vial_nacional`, `ign_vial_provincial`, `ign_vial_terciaria`, `ign_lineas_energia`) have `redistribution_allowed: true` but `license: "ambiguous"`.
  - 5 layers (`ambiente_areas_protegidas`, `indec_departamentos`, `indec_gobiernos_locales`, `indec_localidades`, `cobertura_argentina`) have `license: "ambiguous"` and `redistribution_allowed: null`.
- All 17 layers have `reference_date: null`.
