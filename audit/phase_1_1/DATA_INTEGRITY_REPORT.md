# Informe de Integridad de Datos y Trazabilidad — HUMO Phase 1.1 (`DATA_INTEGRITY_REPORT.md`)

**Evidencia primaria:** [`data_integrity_check.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_1/outputs/data_integrity_check.json), [`data/platform/derived/v1.1.0/manifest.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/derived/v1.1.0/manifest.json).

---

## 1. Verificación de Invariantes en `v1.1.0` y `humo_v1_1_0`

| Invariante verificada | Resultado | Valor medido |
|---|---|---|
| **Integridad referencial `initial_event_id`** (`links → fire_events`) | **PASS** | `17.672 / 17.672` válidos (`0` FKs colgantes). |
| **Integridad referencial `current_event_id`** (`links → fire_events`) | **PASS** | `17.672 / 17.672` válidos. |
| **Integridad referencial `event_merges`** (`merged_event_id` y `canonical_event_id`) | **PASS** | `22 / 22` válidos. |
| **Cierre transitivo de fusiones** (`merged` nunca apunta a otro `merged`) | **PASS** | `0` cadenas transitivas abiertas. |
| **Cero doble conteo de detecciones** (`SUM(detection_count)` sobre todas las filas) | **PASS** | `17.672 == 17.672` (exacto). |
| **Cero doble conteo de FRP** (`SUM(frp_total_mw)` sobre todas las filas) | **PASS** | `412.159,60 MW == 412.159,60 MW`. |
| **Validez topológica en GeoParquet y PostGIS** (`ST_IsValid`) | **PASS** | `164 / 164` (`100%` válidos, `MultiPolygon`). |
| **Paridad área polígono vs `thermal_envelope_km2`** | **PASS** | Error relativo máximo `0,0288%` (`0,000288`). |
| **Índices GiST nativos en `humo_v1_1_0`** | **PASS** | `3` índices GiST activos (`detections.geom`, `fire_events.centroid_geom`, `fire_events.thermal_envelope_geom`). |
| **Snapshots sin duplicación en corrida idempotente** | **PASS** | `164` tras Corrida 1 → **`164`** tras Corrida 2 (`0` filas duplicadas). |
| **Reproducibilidad criptográfica `content_sha256`** (`humo_v1_1_0` vs SQLite aislado) | **PASS** | **4/4** tablas `.parquet` con `content_sha256` idéntico. |

---

## 2. Preservación Histórica de `v1.0.0`

- La base histórica `humo` permanece intacta (`2` corridas, `17.672` detecciones, `158` eventos, `17.672` links, `18` merges, `316` snapshots).
- Los artefactos en `data/platform/derived/v1.0.0/` y `audit/phase_1/` permanecen intactos sin modificaciones.
