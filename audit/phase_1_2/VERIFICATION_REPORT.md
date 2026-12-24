# Informe de Verificación Independiente (`v1.1.0`) — HUMO Phase 1.2 (`VERIFICATION_REPORT.md`)

**Baseline auditado:** Tag Git `v1.1.0` (`ad6325d`), código congelado en `humo_platform/` + `migrations/`, base PostGIS `humo_v1_1_0` y derivados `data/platform/derived/v1.1.0/`.  
**Evidencia primaria:** [`adversarial_verification.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_2/outputs/adversarial_verification.json), [`test_adversarial_v1_1.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_2/tests/test_adversarial_v1_1.py) (`5 passed in 6.06s`).

---

## 1. Re-ejecución de Experimentos Obligatorios (A–J): `v1.0.0` vs. `v1.1.0`

| Exp. | Escenario | Resultado `v1.0.0` | Resultado `v1.1.0` | Verificación |
|---|---|---|---|---|
| **A** | Dos incendios cercanos (`2.0 / 3.5 / 3.8 km`) | `1 / 1 / 2` | `1 / 1 / 2` | Mismo umbral base `3.5 km`; `3.5 km` sigue fusionando focos paralelos. |
| **B** | Ignición Día 21 a `3 km` de Día 0 (`23 km` del frente Día 20) | `1` (absorbido) | **`2` (separados)** | **Corregido** por gating temporal por detección. |
| **C** | Brecha `119.5 h` vs `120.5 h` | `1 / 2` | `1 / 2` | Corte discreto idéntico a `120 h`. |
| **D** | Llegada tardía (Día 2 luego Día 1) | Zombis + FK colgante | **Reconciliado (`0` zombis)** | Resuelto para conteos/FKs; ver **regresión `VER-003`** en `merged_at_utc`. |
| **E** | Cadena *single-linkage* (`14 km` / `12 d`) | `1` evento | `1` evento | Limitación estructural persistente (*single-linkage*). |
| **G** | Dos fuegos a `4.3 km` + MODIS off-nadir (`scan=2.5`) | `1` (fusión falsa) | **`2` (separados)** | **Corregido** por tope `0,35 km` en radio de asociación. |
| **I** | Pasada única cruzando `05:39`/`05:40` | `2` pasadas (`confirmed`) | **`1` pasada (`suspected`)** | **Corregido** por agrupación continua `<= 30 min`. |
| **J** | Antimeridiano (`179.99°E` / `-179.99°W`) | `centroid_lon = 0.0°` | **`centroid_lon = 180.0°`, `0.2808 km²`** | **Corregido** por media circular y AEQD. |

---

## 2. Hallazgos Críticos y Regresiones Descubiertas en `v1.1.0`

1. **Crash `TypeError` en `HumoPipeline` sobre SQLite con NRT↔SP incremental (`VER-001` — Critical):**
   - `pipeline.py:101-106` pasa objetos `DetectionORM` (`active_nrt_existing`, `active_sp_existing`) directamente a `deduplicate_and_reconcile()`. En SQLite, `DateTime(timezone=True)` devuelve `datetime` *offset-naive*, mientras `incoming` trae `datetime` *offset-aware* (`UTC`).
   - Resultado verificado: **`nrt_first` y `sp_first` crashean con `TypeError: can't subtract offset-naive and offset-aware datetimes`** (`same_batch` pasa porque no había filas previas en BD). La suite de Phase 1.1 no lo detectó porque probó `deduplicate_and_reconcile()` en memoria sin pasar por SQLite.
2. **Falla de `migrations/002_v1_1_0_hardening.sql` sobre BD `v1.0.0` poblada (`VER-002` — High):**
   - Al ejecutar `002_v1_1_0_hardening.sql` sobre un clon temporal de `humo` (`v1.0.0`), PostgreSQL aborta con `ERROR: check constraint "fire_events_evidence_tier_check" of relation "fire_events" is violated by some row` porque las filas existentes (`confirmed_wildfire`, `static_or_volcanic`, etc.) no son migradas antes de imponer la nueva restricción `CHECK`. Además, `docker-compose.yml` solo monta `001_init_postgis.sql`.
3. **Divergencia de `merged_at_utc` entre PostGIS y GeoParquet ante eventos posteriores (`VER-003` — Medium):**
   - En la secuencia `Día 2 → Día 1 → Día 10` (no relacionado), `associator.py:294` recalcula `merged_at_utc = ref_now` (`Día 10`). La BD conserva `Día 2` vía `ON CONFLICT DO NOTHING`, pero GeoParquet exporta `Día 10` (`2025-02-21` vs `2025-03-02`). Asimismo, una secuencia inversa de 3 días (`Día 3 → Día 2 → Día 1`) genera 3 filas en `event_merges` para 2 eventos fusionados (`E3→E2`, `E2→E1` y `E3→E1`).
4. **Absorción de incendio real cercano a Villarrica (`VER-004` — Medium):**
   - Al eliminar `ev.is_static != is_static`, un incendio real (`type=0`, `80 MW`, propagándose de `2,5 → 8 km`) cercano a Villarrica activo (`type=1`) es absorbido y clasificado como `volcanic_or_persistent_source`.
5. **Sobrescritura de atributos del proveedor sin historial de revisión (`VER-005` — Low):**
   - `apply_provider_updates()` reemplaza `frp_mw` (`10 → 150 MW`) sin registrar el valor anterior en `raw_metadata_json`.

---

## 3. Verificaciones Positivas Confirmadas

- **Geometrías y GeoParquet:** `22/22` filas `merged` en `humo_v1_1_0` almacenan `MULTIPOLYGON EMPTY` con `ST_IsValid = true` y `ST_IsEmpty = true`; `fire_events.parquet` incluye `covering` bbox (`has_covering_bbox = true`).
- **Compuerta externa:** `ExternalEvidenceRecord` con `source_agency="   "` o `status="inconclusive"` es rechazado correctamente (`p2d_whitespace_or_inconclusive_external_rejected = true`).
- **Rendimiento `linear_sum_assignment`:** Emparejamiento denso `500 × 500` ejecutado en `0,549 s` (`500/500` emparejados).
- **Anomalías periurbanas no catalogadas:** En `v1.1.0`, el foco recurrente de Bariloche (`-41.17, -71.35`) sigue generando `10` eventos (`2` `probable_wildfire`, `3` `suspected_wildfire`, `4` `thermal_detection`, `1` `unclassified`) y Dina Huapi (`0,32 MW`) sigue como `suspected_wildfire`, confirmando la necesidad de capas territoriales (Phase 4) y validación externa (Phase 1.3).
