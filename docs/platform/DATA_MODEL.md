# Modelo de Datos — HUMO Phase 1.1 (`DATA_MODEL.md`)

**Motor espacial:** PostgreSQL 16 + PostGIS 3.4 (con soporte dual SQLite WKT para tests unitarios y normalización estricta `UTCDateTime`).  
**DDL oficial:** [`migrations/001_init_postgis.sql`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/migrations/001_init_postgis.sql) + migración no destructiva e idempotente [`migrations/002_v1_1_0_hardening.sql`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/migrations/002_v1_1_0_hardening.sql).  
**CRS:** `EPSG:4326` (WGS84) en almacenamiento (`MultiPolygon` para `thermal_envelope_geom`); zona UTM dinámica (`choose_local_utm_epsg`) o AEQD en antimeridiano (`area_projection_epsg`) para cálculo métrico de áreas.

---

## 1. Tablas Relacionales y Espaciales

1. **`ingestion_runs`**: Auditoría de cada corrida (`run_id`, `started_at_utc`, `finished_at_utc`, `status`, `mode`, `sources_json`, `bbox`, `records_fetched`, `records_inserted`, `records_deduplicated`, `records_superseded`, `engine_version`, `config_hash`, `error_message`).
2. **`detections`**: Observaciones térmicas normalizadas (`detection_uid` SHA-256 determinístico PK, `run_id` FK, `source_product`, `sensor_family`, `satellite`, `instrument`, `processing_tier` `SP|NRT`, `latitude`, `longitude`, `geom` `GEOMETRY(Point, 4326)` + índice `GIST`, `acq_datetime_utc` `TIMESTAMPTZ`, `acq_datetime_local`, `brightness_primary_k`, `brightness_secondary_k`, `frp_mw`, `scan_km`, `track_km`, `footprint_radius_km`, `confidence_raw`, `confidence_tier`, `firms_type`, `source_class`, `superseded_by`, `raw_file_or_url`).
3. **`fire_events`**: Registro persistente de eventos (`event_id` determinístico `EVT-YYYYMMDD-LAT-LON-HASH`, `event_uuid`, `lifecycle_status`, `evidence_tier`, `canonical_event_id`, `first_seen_utc`, `last_seen_utc`, `duration_hours`, `detection_count`, `active_detection_count`, `overpass_count`, `sensor_count`, `sensors_json`, `nominal_high_count`, `low_conf_count`, `frp_total_mw`, `frp_max_mw`, `frp_mean_mw`, `centroid_geom` `GEOMETRY(Point, 4326)` + `GIST`, `thermal_envelope_geom` `GEOMETRY(Polygon, 4326)` + `GIST`, `thermal_envelope_km2`, `geometry_semantics`, `nearest_locality_name`, `nearest_locality_km`, `uncertainty_flags_json`, `engine_version`).
4. **`event_detection_links`**: Trazabilidad detección → evento (`detection_uid` PK/FK, `initial_event_id` inmutable, `current_event_id`, `associated_at_utc`, `association_distance_km`, `time_since_prev_hours`, `association_reason`).
5. **`event_merges`**: Linaje explícito de fusión de frentes convergentes (`merge_id` PK, `merged_event_id`, `canonical_event_id`, `merged_at_utc` determinístico desde la observación desencadenante — nunca reloj global `ref_now`, `trigger_detection_uid`, `merge_distance_km`, `reason`).
6. **`event_snapshots`**: Historial versionado de estado y métricas por corrida (`snapshot_id`, `event_id`, `run_id`, `captured_at_utc`, `lifecycle_status`, `evidence_tier`, `detection_count`, `frp_total_mw`, `thermal_envelope_km2`).

> **Trazabilidad de revisiones FIRMS (v1.1.1):** Cuando un proveedor actualiza atributos sobre un `detection_uid` existente (`apply_provider_updates`), `detections.raw_metadata_json` conserva `original_state` y anexa cada cambio en `revision_history` (reconstruible vía `reconstruct_detection_state()`).

---

## 2. Semántica y Clasificación Científica (v1.1.0)

- **Semántica geométrica (`geometry_semantics` y `geometry_representation`):** Siempre `"thermal_detection_envelope_not_burned_area"` y `"multipolygon_sensor_footprint_union"` (sin `ConvexHull` ni piso artificial de `0,375 km`). Las filas `merged` almacenan `MULTIPOLYGON EMPTY` y `0` conteos/FRP para evitar doble contabilización (preservando `pre_merge_detection_count` y `pre_merge_frp_total_mw`).
- **Ciclo de vida (`lifecycle_status`):** `candidate` (≤1 det. activa reciente), `active` (última detección ≤24h), `cooling` (24–168h), `closed` (>168h), `merged` (absorbido por un evento canónico).
- **Niveles de evidencia semántica (`evidence_tier`):**
  - `externally_confirmed_wildfire`: **requiere** `ExternalEvidenceRecord` verificable (`external_confirmation_status = "externally_confirmed"`).
  - `volcanic_or_persistent_source`: mayoría de detecciones estáticas (`type` 1/2) o coincidencia espacial dentro del edificio de un volcán catalogado (`reference_sources.py`).
  - `probable_wildfire`: `>= 2` pasadas continuas (`<= 30 min` por satélite) y `nominal_high >= 2`, o `nominal_high >= 5` y `frp_max >= 25.0 MW` (sin confirmación externa).
  - `suspected_wildfire`: `nominal_high >= 2` o `n >= 3` en `>= 2` pasadas.
  - `thermal_detection`: 1 sola detección activa (conservada, nunca eliminada).
  - `other_thermal_anomaly`: mayoría `type=3` (agua/borde), `>= 2` detecciones de baja confianza sin nominal/high, o refutado externamente.
  - **Cómo mostrarlos (v1.3.2):** `probable_wildfire` y `suspected_wildfire` son códigos internos de persistencia térmica y **no se muestran como "incendio probable"**. El texto para personas sale de `engine/product_text.py` y aparece en `explain-event` como `plain_language_es`.
  - `unclassified`: resto de anomalías no resueltas, incluyendo señales mixtas volcánicas/vegetación (`R3B_MIXED_VOLCANIC_AND_NON_VOLCANIC_AMBIGUOUS`).
- **Marcas de contexto (v1.3.2), en `uncertainty_flags_json` y `classification_rationale_json`.** Anotan; nunca cambian `evidence_tier` ni el agrupamiento:
  - `recurrent_heat_site_requires_verification` y `site_history`: meses distintos con detecciones a 1 km o menos, en los 36 meses que terminan 30 días antes del evento. Marca con 3 o más. `status` es `recurrent`, `not_recurrent` o `insufficient_history`. Este último significa que el archivo ingerido no cubre 36 meses, no que el sitio esté limpio.
  - `proximity_to_known_emission_point_requires_verification` y `known_emission_point`: detección a 4 km o menos de un punto de `KNOWN_EMISSION_POINTS`.
