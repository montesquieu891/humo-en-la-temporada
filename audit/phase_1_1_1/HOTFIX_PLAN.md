# Plan de Hotfix Controlado — HUMO Phase 1.1.1 (`HOTFIX_PLAN.md`)

**Rama de trabajo:** `hotfix/phase-1-1-1` (aislada de `main` `ac4ce0a` y del tag congelado `v1.1.0` `ad6325d`).  
**Versión candidata:** `1.1.1`.  
**Mandato:** Resolver los 4 bloqueantes (`VER-001`, `VER-002`, `VER-003`, `VER-007`) y abordar los 3 riesgos adicionales (`VER-004`, `VER-005`, `VER-006`) detectados en Phase 1.2, preservando intactas las versiones `v1.0.0` y `v1.1.0`, sus derivados y sus bases PostGIS (`humo`, `humo_v1_1_0`).

---

## 1. Alcance por Hallazgo

| ID | Prioridad | Estrategia aplicada | Criterio de aceptación |
|---|---|---|---|
| **VER-001** | Bloqueante (Critical) | `UTCDateTime` (`TypeDecorator`) + `ensure_utc(allow_naive_utc=False)` en `time_utils.py`, `orm.py`, `domain.py`, `pipeline.py`, `deduplicator.py`. | `NRT→SP` y `SP→NRT` equivalentes en SQLite y PostgreSQL; rechazo explícito de `datetime` naive; 0 `TypeError`. |
| **VER-002** | Bloqueante (High) | Transacción `BEGIN/COMMIT` en `002_v1_1_0_hardening.sql`: `DROP CONSTRAINT` legacy antes de `UPDATE` no destructivo de 158 filas `v1.0.0` (preservando `legacy_evidence_tier`), luego `ADD CONSTRAINT`; montaje de `002` en `docker-compose.yml`. | 5/5 escenarios aprobados: BD vacía, clon `v1.0.0`, clon `v1.1.0`, reejecución idempotente, arranque Docker Compose desde cero. |
| **VER-003** | Bloqueante (Medium) | `merged_at_utc` determinístico desde `earliest.associated_at_utc` en reconciliación tardía + preservación de `existing_merges` en cadenas inversas. | Paridad exacta PostGIS/SQLite ↔ GeoParquet en `Día 2→Día 1→Día 10` y `Día 3→Día 2→Día 1`. |
| **VER-007** | Bloqueante (Medium) | Buffer NumPy podado por `max_gap_hours`, prefiltro latitudinal, `haversine_vec_km` y `shapely.points/buffer` vectorizados (`quad_segs=16`). | Reducción sustancial vs `v1.1.0` (`61,16 s`) y mejor que `v1.0.0` (`15,16 s`), con equivalencia semántica total. |
| **VER-004** | Riesgo científico | Contención de edificio volcánico en `associator.py` + regla `R3B_MIXED_VOLCANIC_AND_NON_VOLCANIC_AMBIGUOUS` en `classifier.py`. | 4 escenarios de prueba pasando; `5/5` Villarrica históricos preservados; sin usar `type=0` como confirmación externa. |
| **VER-005** | Riesgo trazabilidad | `original_state` + `revision_history` incremental en `raw_metadata_json` y `reconstruct_detection_state()`. | Reconstrucción determinística de estados `0..k` tras múltiples correcciones del proveedor. |
| **VER-006** | Riesgo estructural | Caracterización cuantitativa en `analyze_ver006_spatial.py` sin alterar `base_assoc_km=3.5`. | Inventario reproducible y limitación documentada para Phase 1.3 y Phase 4. |
