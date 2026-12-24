# Comparación Histórica `v1.0.0` vs. `v1.1.0` vs. `v1.1.1` (`HISTORICAL_COMPARISON.md`)

**Evidencia primaria:** [`historical_comparison_v1_1_1.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_1_1/outputs/historical_comparison_v1_1_1.json), [`postgis_db_integrity.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_1_1/outputs/postgis_db_integrity.json), [`data/platform/derived/v1.1.1/manifest.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/derived/v1.1.1/manifest.json).

---

## 1. Comparación Cuantitativa entre Versiones

| Métrica | `v1.0.0` (`humo`) | `v1.1.0` (`humo_v1_1_0`) | `v1.1.1` (`humo_v1_1_1`) |
|---|---:|---:|---:|
| Detecciones procesadas / insertadas | `17.676` / `17.672` | `17.676` / `17.672` | `17.676` / `17.672` |
| `fire_events` totales / canónicos | `158` / `140` | `164` / `142` | `164` / `142` |
| `event_merges` | `18` | `22` | `22` |
| `event_snapshots` (tras 2 corridas) | `316` | `164` | `164` (`0` en 2ª corrida) |
| `ST_IsValid(thermal_envelope_geom)` | `158 / 158` (ConvexHull) | `164 / 164` (`MultiPolygon`) | `164 / 164` (`MultiPolygon`) |
| `externally_confirmed_wildfire` / `confirmed_wildfire` | `39` (sin evidencia externa) | `0` | `0` |
| `volcanic_or_persistent_source` | `5` (`static_or_volcanic`) | `5` | `5` |
| `probable_wildfire` / `suspected_wildfire` | `25` / `—` | `37` / `26` | `37` / `26` |
| `thermal_detection` / `other_thermal_anomaly` / `unclassified` | `68` / `3` / `0` | `71` / `1` / `2` | `71` / `1` / `2` |

---

## 2. Checksums, Idempotencia y Paridad PostGIS ↔ SQLite

- **Idempotencia en `humo_v1_1_1`:** 2ª corrida reportó `records_inserted = 0`, `records_deduplicated = 17676`, `snapshots_after_run1 == snapshots_after_run2 == 164`.
- **Paridad PostGIS ↔ SQLite (`content_sha256`):** **`true`** en los 4 archivos (`detections.parquet`, `fire_events.parquet`, `event_detection_links.parquet`, `event_merges.parquet`).
- **Trazabilidad de `content_sha256` (`v1.1.0` vs. `v1.1.1`):**
  - `detections.parquet`: **idéntico** (`4ab1c96773f9b087...`).
  - `event_detection_links.parquet`: **idéntico** (`359c654cf25e63cf...`).
  - `event_merges.parquet`: **idéntico** (`c1697085ac3246dc...`).
  - `fire_events.parquet`: cambia determinísticamente de `9bcb8c705e610211...` a `c0582d673264ed67...` únicamente por la actualización de `engine_version` (`1.1.0 → 1.1.1`) y los nuevos campos de auditoría en `classification_rationale_json` (`edifice_det_share`, `outside_edifice_non_volcanic_count`).
