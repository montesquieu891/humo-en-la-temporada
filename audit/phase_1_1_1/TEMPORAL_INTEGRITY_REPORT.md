# Informe de Integridad Temporal y Trazabilidad (`TEMPORAL_INTEGRITY_REPORT.md`)

**Módulos modificados:** [`time_utils.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/time_utils.py), [`orm.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/models/orm.py), [`domain.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/models/domain.py), [`pipeline.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/pipeline.py), [`deduplicator.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/ingestion/deduplicator.py), [`associator.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/associator.py), [`repository.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/storage/repository.py).

---

## 1. `VER-001` — Política Explícita UTC en Límites de Persistencia y Dominio

- **Política aplicada:** `ensure_utc(dt, allow_naive_utc=False)` rechaza con `ValueError` cualquier `datetime` *naive* en modelos Pydantic (`domain.py`) y en escritura de BD (`UTCDateTime.process_bind_param`). Los `datetime` *aware* con otro offset (ej. `-03:00`) se convierten explícitamente a UTC.
- **Paridad SQLite / PostgreSQL:** En SQLite, `UTCDateTime` convierte a UTC antes de quitar `tzinfo` al escribir y re-adjunta `timezone.utc` al leer. En `pipeline.py`, `active_nrt` y `active_sp` pasan por `_orm_to_domain_detection()`.
- **Verificación (`test_ver001_*`):**
  - `NRT→SP` y `SP→NRT` en SQLite producen ambos `2` detecciones, `1` evento canónico, `1` NRT suplantada por el mismo `sp.detection_uid`, `frp_total_mw == 22.0`, y todos los `datetime` recuperados poseen `tzinfo == timezone.utc`.
  - Roundtrip `-03:00 → UTC` verificado tanto en SQLite como en PostgreSQL (`test_ver001_postgres_utc_roundtrip`).

---

## 2. `VER-003` — Semántica de `merged_at_utc` y Linaje en Cadenas Inversas

- **Semántica adoptada:** `merged_at_utc` representa el **momento de observación/asociación del fenómeno que desencadena la fusión lógica** (`earliest.associated_at_utc` de `linked_now`), nunca el reloj global de procesamiento (`ref_now`) ni el reloj de pared de persistencia (`updated_at_utc`).
- **Cadenas inversas (`Día 3 → Día 2 → Día 1`):** Al recibir `existing_merges`, `associate_detections()` preserva el registro histórico `E3→E2` con su `merged_at_utc` original y emite únicamente `E2→E1` (`2` filas en `event_merges` tanto en BD como en GeoParquet), manteniendo el cierre transitivo `fire_events[E3].canonical_event_id == E1`.
- **Verificación (`test_ver003_*`):** En `Día 2 → Día 1 → Día 10`, BD y `event_merges.parquet` coinciden exactamente en `2025-02-21T04:30:00+00:00`.

---

## 3. `VER-005` — Historial Inmutable de Correcciones del Proveedor FIRMS

- `apply_provider_updates()` compara los 8 campos científicos rastreados (`frp_mw`, `confidence_raw`, `confidence_tier`, `firms_type`, `source_class`, `version`, `brightness_primary_k`, `brightness_secondary_k`), conserva `original_state` y anexa cada actualización en `revision_history` dentro de `raw_metadata_json` (con `revision_number`, `received_at_utc`, `run_id`, `source_product`, `source_file_or_url` y `changes`).
- `reconstruct_detection_state(raw_metadata_json, revision_index)` reconstruye exactamente los estados `0`, `1` y `2` (`10.0 → 150.0 → 125.0 MW`) y una re-ingesta sin cambios reporta `records_updated == 0`.
