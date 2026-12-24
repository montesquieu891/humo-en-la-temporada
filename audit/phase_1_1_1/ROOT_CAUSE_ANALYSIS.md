# Análisis de Causa Raíz — HUMO Phase 1.1.1 (`ROOT_CAUSE_ANALYSIS.md`)

1. **`VER-001` (Crash `TypeError` naive/aware en SQLite):**
   - SQLite no almacena zonas horarias nativas; SQLAlchemy devuelve `datetime` *offset-naive* al leer columnas `DateTime(timezone=True)`.
   - `pipeline.py:101-102` entregaba instancias `DetectionORM` (`active_nrt`, `active_sp`) directamente a `deduplicate_and_reconcile()` sin pasar por `_orm_to_domain_detection()`, causando `TypeError` al restar contra `incoming.acq_datetime_utc` (*offset-aware* UTC).

2. **`VER-002` (Falla de migración `002` sobre BD `v1.0.0` y ausencia en Docker):**
   - `migrations/002_v1_1_0_hardening.sql` ejecutaba `DROP CONSTRAINT ...; ADD CONSTRAINT fire_events_evidence_tier_check CHECK (...)` sin migrar las filas existentes de `v1.0.0` (`confirmed_wildfire`, `static_or_volcanic`, `single_detection_unconfirmed`, `low_confidence_anomaly`), abortando con violación de `CHECK`.
   - Además, `docker-compose.yml` solo montaba `001_init_postgis.sql` en `/docker-entrypoint-initdb.d/`.

3. **`VER-003` (`merged_at_utc` dependiente de `ref_now` y merges duplicados en cadena inversa):**
   - En `associator.py`, la reconciliación de eventos desplazados por llegadas tardías asignaba `merged_at_utc = ref_now` (`max(acq_datetime_utc)` de todo el catálogo). Al ingresar un evento posterior no relacionado (Día 10), GeoParquet exportaba el Día 10 mientras la BD retenía el Día 2 vía `ON CONFLICT DO NOTHING`.
   - En cadenas inversas (`Día 3 → Día 2 → Día 1`), `associator.py` no consultaba `existing_merges`, generando un merge adicional `E3→E1` sobre el existente `E3→E2`.

4. **`VER-004` (Absorción de incendios cercanos a Villarrica):**
   - Al eliminar en `v1.1.0` la separación rígida `is_static` (para evitar fragmentar NRT/SP en el cráter), un evento anclado en el volcán podía atraer detecciones `type=0` fuera del edificio volcánico dentro de `3,5 km` y absorber un frente de incendio completo como `volcanic_or_persistent_source`.

5. **`VER-005` (Sobrescritura de atributos sin historial de revisión):**
   - `repository.py:apply_provider_updates()` reemplazaba `frp_mw`, `confidence_*`, `firms_type` y `raw_metadata_json` in-place, destruyendo los valores originales reportados en ingestas previas.

6. **`VER-006` (Cadenas *single-linkage* y anomalías periurbanas):**
   - Fenómeno estructural esperado de `base_assoc_km=3.5` sin capas territoriales (ej. vertedero/quema recurrente al sur de Bariloche `-41.172, -71.353`) y sin perímetros Sentinel-2 / SNMF para desambiguar incendios extensos (`>= 10 km`).

7. **`VER-007` (Regresión de rendimiento en `associate_detections`):**
   - `associator.py:179-185` iteraba en Python puro sobre todos los puntos históricos (`ev.lats, ev.lons, ev.det_times`) de cada evento activo por cada detección entrante, y `geo.py:131-135` proyectaba y creaba buffers punto a punto en lugar de usar NumPy y Shapely vectorizados.
