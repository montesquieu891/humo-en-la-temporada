# Informe de Pruebas de Regresión y Propiedades — HUMO Phase 1.1 (`REGRESSION_TEST_REPORT.md`)

**Comando ejecutado:**
```powershell
$env:HUMO_TEST_POSTGIS_URL='postgresql+psycopg://humo:humo_dev_password@localhost:5433/humo_v1_1_0'
python -X utf8 -m pytest -v
```
**Resultado:** **`26 passed in 181.53s`** ([`pytest_v1_1_0_full.txt`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_1/outputs/pytest_v1_1_0_full.txt)).

---

## Cobertura de Regresión y Propiedades (`tests/test_remediation_v1_1.py` + Suite Base)

| Escenario obligatorio (Sección 5) | Test(s) verificados | Estado |
|---|---|---|
| Villarrica con datos NRT y SP coherentes (`AUD-001`) | `test_villarrica_nrt_and_sp_both_volcanic_never_confirmed_wildfire`, `test_volcano_type1_never_classified_as_wildfire` | **PASSED** |
| Evento sin evidencia externa vs con `ExternalEvidenceRecord` (`AUD-010`) | `test_external_confirmation_required_for_externally_confirmed_wildfire` | **PASSED** |
| Dos incendios independientes cercanos con MODIS off-nadir (`AUD-006`/Exp G) | `test_two_independent_nearby_fires_with_offnadir_modis_stay_separate` | **PASSED** |
| Pasada única cruzando límite de 10 min y medianoche UTC (`AUD-004`) | `test_single_overpass_crossing_10min_bucket_and_utc_midnight_counts_as_one` | **PASSED** |
| Detecciones fuera de orden sin filas zombi ni FKs colgantes (`AUD-003`) | `test_late_arriving_detection_reconciles_without_zombies_or_dangling_fks` | **PASSED** |
| Reconciliación NRT↔SP simétrica 1-a-1 + alias `N20`/`NOAA-20` (`AUD-005`) | `test_nrt_sp_reconciliation_symmetric_one_to_one_and_aliases`, `test_dedup_exact_and_nrt_to_sp_reconciliation_preserves_cross_satellite` | **PASSED** |
| Fusiones transitivas `C→B→A` + cero doble conteo + `explain_event` (`AUD-006b/c`) | `test_transitive_merge_closure_and_zero_double_counting` | **PASSED** |
| Gating temporal por detección individual (`AUD-006`) | `test_per_detection_temporal_gating_prevents_old_pixel_absorption` | **PASSED** |
| Geometrías discontinuas `MultiPolygon` sin inflación `ConvexHull` (`AUD-002`) | `test_discontinuous_multipolygon_area_matches_reported_area` | **PASSED** |
| Calidades MODIS `30–49` y nadir VIIRS `0,1406 km²` (`AUD-007`, `AUD-009`) | `test_modis_confidence_and_viirs_nadir_footprint_accuracy` | **PASSED** |
| Piloto multisensor real (4 fuentes) + `content_sha256` determinista (`AUD-011`) | `test_multisensor_pilot_and_deterministic_content_sha256` | **PASSED** |
| Correcciones del proveedor sin duplicación (`AUD-008`) | `test_provider_correction_updates_attributes_without_duplication` | **PASSED** |
| Antimeridiano y zona UTM dinámica (`AUD-013`) | `test_antimeridian_circular_centroid_and_utm_zone` | **PASSED** |
| Propiedades Hypothesis (FKs + cero doble conteo) | `test_property_zero_double_counting_and_fk_integrity` | **PASSED** |
| Reconstrucción histórica completa + PostGIS `humo_v1_1_0` + GiST | `test_historical_patagonia_reconstruction_deterministic`, `test_postgis_integration_roundtrip` | **PASSED** |
