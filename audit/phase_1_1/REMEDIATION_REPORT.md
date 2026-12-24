# Informe de Remediación — HUMO Phase 1.1 (`REMEDIATION_REPORT.md`)

**Versión resultante:** `humo_platform` `1.1.0`  
**Registro detallado:** [`docs/platform/REMEDIATION_LOG.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/platform/REMEDIATION_LOG.md)

---

## Resumen de Cambios Implementados por Etapa

### Etapa A — Clasificación y Evidencia Científica (`AUD-001`, `AUD-010`)
- Se creó [`reference_sources.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/reference_sources.py) con coordenadas GVP/SERNAGEOMIN de 8 volcanes andinos en/cerca del AOI patagónico.
- Se rediseñó [`classifier.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/classifier.py) y [`domain.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/models/domain.py) para separar:
  - `thermal_persistence_tier` (persistencia observacional: `single_detection`, `single_overpass_cluster`, `multi_overpass_persistent`, `multi_sensor_corroborated`, `low_confidence_cluster`).
  - `evidence_tier` (taxonomía semántica de 7 niveles: `externally_confirmed_wildfire`, `probable_wildfire`, `suspected_wildfire`, `thermal_detection`, `volcanic_or_persistent_source`, `other_thermal_anomaly`, `unclassified`).
  - `external_confirmation_status` + `ExternalEvidenceRecord` obligatorio para `externally_confirmed_wildfire`.
  - `corroboration_flags` separado de `uncertainty_flags` + `classification_rationale_json` auditable.

### Etapa B — Integridad Geoespacial y Sensores (`AUD-002`, `AUD-007`, `AUD-009`, `AUD-013`)
- [`geo.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/geo.py): eliminado el fallback `MultiPolygon → ConvexHull` y el piso `0,375 km`; la envolvente se exporta como `MultiPolygon` real proyectado en zona UTM local (`choose_local_utm_epsg`) o AEQD en el antimeridiano, con `circular_mean_lon` para centroides.
- [`normalizer.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/ingestion/normalizer.py): normalización canónica de satélites (`canonicalize_satellite`), radio circular de área equivalente `sqrt(scan * track / pi)`, confianza MODIS `>=30` para `nominal`, y metadatos de banda/resolución en `raw_metadata_json`.
- [`classifier.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/classifier.py): umbral off-nadir diferenciado (`0,65 km` VIIRS, `1,75 km` MODIS).
- [`002_v1_1_0_hardening.sql`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/migrations/002_v1_1_0_hardening.sql) y [`orm.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/models/orm.py): columna `GEOMETRY(MultiPolygon, 4326)` e índices `GiST` habilitados desde ORM (`spatial_index=True`).

### Etapa C — Integridad Temporal, Deduplicación e Identidad (`AUD-003`, `AUD-004`, `AUD-005`, `AUD-006`, `AUD-008`, `AUD-011`–`AUD-015`)
- [`classifier.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/classifier.py): `count_independent_overpasses()` con agrupación continua `<= 30 min` por `(satellite, instrument)` y cálculo de `frp_max_overpass_sum_mw`.
- [`deduplicator.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/ingestion/deduplicator.py): emparejamiento bipartito óptimo 1-a-1 simétrico (`linear_sum_assignment`) y detección de `provider_updates`.
- [`associator.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/associator.py): gating temporal por detección individual, tope de `0,35 km` al aporte de huella en radio de asociación, cierre transitivo de fusiones, reconciliación explícita de llegadas tardías como `merged` y conteos `0` + `MULTIPOLYGON EMPTY` en filas `merged` (conservando `pre_merge_detection_count` y `pre_merge_frp_total_mw`).
- [`repository.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/storage/repository.py) & [`geoparquet.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/storage/geoparquet.py): `reconcile_events_transactional()`, `apply_provider_updates()`, snapshots solo ante cambios, `explain_event()` corregido para eventos `merged`, `write_covering_bbox=True` y `content_sha256` determinista en `manifest.json`.
