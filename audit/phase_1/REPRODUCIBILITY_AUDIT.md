# Auditoría de Idempotencia y Reproducibilidad — HUMO Phase 1 (`REPRODUCIBILITY_AUDIT.md`)

**Alcance:** Reconstrucción desde estado limpio en bases aisladas, comparación contra PostGIS `humo_postgis` y GeoParquet `v1.0.0`, estabilidad de identificadores, linaje, checksums SHA-256, llegadas tardías y correcciones del proveedor.  
**Evidencia primaria:** [`reproducibility_audit.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/reproducibility_audit.json), [`pipeline.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/pipeline.py), [`repository.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/storage/repository.py), [`geoparquet.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/storage/geoparquet.py).

---

## 1. Reproducción Independiente del Resultado Histórico

Se ejecutó `HumoPipeline.reconstruct_history()` desde cero sobre dos bases SQLite limpias y aisladas (`repro_a` con 2 corridas, `repro_b` con 1 corrida) y se contrastó en modo solo-lectura contra PostGIS `humo_postgis` y `data/platform/derived/v1.0.0/`:

| Métrica | Reportado (`VALIDATION_REPORT.md`) | PostGIS `humo_postgis` (solo-lectura) | Clean-Room `repro_a` (Corrida 1 / Corrida 2) | Clean-Room `repro_b` (Corrida 1) |
|---|---:|---:|---:|---:|
| `records_fetched` | 17.676 | 17.676 / 17.676 | 17.676 / 17.676 | 17.676 |
| `records_inserted` | 17.672 / 0 | 17.672 / **0** | 17.672 / **0** | 17.672 |
| `records_deduplicated` | 4 / 17.676 | 4 / 17.676 | 4 / 17.676 | 4 |
| `events_total` | 158 | 158 | 158 / 158 | 158 |
| `events_canonical` | 140 | 140 | 140 / 140 | 140 |
| `merges_total` | 18 | 18 | 18 / 18 | 18 |
| `event_snapshots` | — | **316** (2 × 158) | 158 / **316** | 158 |

**Conclusión de reproducción numérica:** Todas las cifras agregadas históricas (`17.676`, `17.672`, `4`, `158`, `140`, `18`, `54` recuperados `<50`, `5` `static_or_volcanic`, y `0` inserciones en la segunda corrida) son **100% reproducibles**.  
Además, las listas de `event_id`, `active_detection_count`, `frp_total_mw`, `evidence_tier`, `lifecycle_status`, `thermal_envelope_km2` y geometrías WKT coinciden **exactamente** entre `repro_a`, `repro_b` y `v1.0.0` (`semantic_equal_a_vs_b = True`, `semantic_equal_a_vs_prod_v1_0_0 = True`).

---

## 2. Distinción Conceptual: Ingesta vs. Procesamiento vs. Reproducibilidad Científica

| Concepto | Estado en Phase 1 | Evidencia |
|---|---|---|
| **1. Idempotencia de ingesta** (re-ingestar el mismo lote no duplica registros en `detections`) | **Cumplida para registros exactos**, pero **frágil ante cambios de proveedor** (`AUD-008`). | `on_conflict_do_nothing(index_elements=["detection_uid"])` produce `0` inserciones en la corrida 2, pero ignora correcciones de `frp`/`type`/`confidence` y duplica registros si `lat`/`lon` cambia `0.00001°` (~1,1 m). |
| **2. Idempotencia de procesamiento** (re-correr el motor sobre el mismo estado no altera eventos ni tablas derivadas) | **Parcialmente cumplida.** | `fire_events`, `event_detection_links` y `event_merges` permanecen estables, **pero `event_snapshots` duplica las 158 filas en cada corrida idempotente** (`158 → 316` en `repro_a` y en `humo_postgis`) sin verificar si hubo cambios. Además, `lifecycle_status` depende de `max(acq_datetime_utc)` (solo estable mientras no ingresen detecciones posteriores en la región). |
| **3. Reproducibilidad del resultado científico** (mismos datos producen exactamente los mismos artefactos verificables) | **Semánticamente reproducible en batch cronológico; NO reproducible byte-a-byte ni invariante ante llegadas tardías.** | Ver secciones 3 y 4. |

---

## 3. Checksums SHA-256 y No-Determinismo Byte-a-Byte (`AUD-011`)

Al comparar los archivos exportados entre dos corridas limpias idénticas (`vrepro-a` vs `vrepro-b`) y contra `v1.0.0`:

| Archivo | `repro_a == repro_b` (SHA-256) | `repro_a == prod v1.0.0` (SHA-256) | Causa raíz de divergencia |
|---|---|---|---|
| `detections.parquet` | **False** | **False** | Contiene columnas `run_id` (UUID aleatorio) e `ingested_at_utc` (timestamp del sistema). |
| `fire_events.parquet` | **False** | **False** | Contiene columna `updated_at_utc` (`datetime.now(timezone.utc)`). |
| `event_detection_links.parquet` | **True** | **False** | Determinista entre `repro_a` y `repro_b`; difiere de `v1.0.0` por metadatos/orden o versión de escritura Parquet. |
| `event_merges.parquet` | **True** | **False** | Determinista entre `repro_a` y `repro_b`. |

Por lo tanto, el `manifest.json` de `geoparquet.py` verifica integridad de almacenamiento (*bit-rot* tras exportar), **no** reproducibilidad criptográfica entre ejecuciones independientes.

---

## 4. Comportamiento ante Datos Tardíos y Correcciones del Proveedor

### A. Llegada tardía fuera de orden (`AUD-003`)
Experimento controlado en `audit/phase_1/tmp/late_arrival`:
1. **Corrida 1:** Ingresa detección `d2` (`2025-02-21 04:30 UTC`). Se crea `E2 = EVT-20250221-4291S-7161W-5143d17d` en `fire_events`.
2. **Corrida 2:** Ingresa detección `d1` (`2025-02-20 04:30 UTC`, 24 h antes y a ~0,7 km).
3. **Resultado observado:**
   - `associate_detections()` reordena cronológicamente `[d1, d2]` y crea un nuevo evento `E1 = EVT-20250220-4290S-7160W-38974c7b`, asociando `d2` a `E1` (`current_event_id = E1`), mientras conserva `initial_event_id = E2`.
   - En la **BD SQLite**, `E2` **permanece como fila zombi** (`run2_db_events_count = 2`, `lifecycle_status = "candidate"`, `canonical_event_id = NULL`, `active_detection_count = 1`, `0` enlaces apuntando a `E2`, y `0` registros en `event_merges`).
   - En **GeoParquet (`vlate2`)**, solo se exporta `E1` (`run2_geoparquet_events_count = 1`), dejando en `event_detection_links.parquet` una **clave foránea colgante**: `initial_event_id = E2` no existe en `fire_events.parquet`.

### B. Correcciones del proveedor (`AUD-008`)
1. **Corrección sobre misma clave (`lat, lon, acq_date, acq_time, sat, instr, tier`):** Al re-ingestar una detección con `frp` corregido de `10.0 → 150.0 MW`, `confidence` `l → h` y `type` `0 → 1`, `insert_detections_idempotent()` ejecuta `ON CONFLICT DO NOTHING`, reporta `records_inserted = 0` y **descarta silenciosamente la corrección** (la BD conserva `10.0 MW` y `type = 0`).
2. **Reprocesamiento SP con desplazamiento de `0.00001°` (~1,1 m):** Genera un `detection_uid` distinto, inserta una **segunda fila duplicada** y suma ambos FRP (`10 + 150 = 160 MW`).

### C. Brecha en `cli.py compare-legacy` e Incompletitud de `config_hash`
- En [`cli.py:69-78`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/cli.py#L69-L78), el subcomando `compare-legacy` llama a `associate_detections()` **sin pasar `existing_links` ni `existing_events_meta`**, por lo que no utiliza el linaje persistido en BD.
- En [`config.py:66-77`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/config.py#L66-L77), `config_hash()` **omite `firms_sources` y `local_tz_offset_hours`**, de modo que cambiar fuentes o zona horaria local no altera el hash de configuración registrado en `ingestion_runs` ni en `manifest.json`.
