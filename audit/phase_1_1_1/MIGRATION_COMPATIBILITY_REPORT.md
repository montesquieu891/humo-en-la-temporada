# Informe de Compatibilidad de Migraciones (`MIGRATION_COMPATIBILITY_REPORT.md`)

**Evidencia primaria:** [`migration_matrix.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_1_1/outputs/migration_matrix.json), [`migrations/002_v1_1_0_hardening.sql`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/migrations/002_v1_1_0_hardening.sql), [`docker-compose.yml`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docker-compose.yml).

---

## 1. Estrategia No Destructiva (`002_v1_1_0_hardening.sql`)

La migración se ejecuta íntegramente dentro de `BEGIN; ... COMMIT;` en el siguiente orden seguro:
1. Agrega columnas nuevas (`records_updated`, `thermal_persistence_tier`, `external_confirmation_status`, `classification_rationale_json`, etc.) con `ADD COLUMN IF NOT EXISTS`.
2. Convierte `thermal_envelope_geom` a `GEOMETRY(MultiPolygon, 4326)` mediante `ST_Multi(...)`.
3. Elimina el `CHECK` legacy (`DROP CONSTRAINT IF EXISTS fire_events_evidence_tier_check`) **antes** de actualizar valores.
4. Mapea las filas legacy `v1.0.0` sin eliminar ningún registro (`confirmed_wildfire → probable_wildfire`, `static_or_volcanic → volcanic_or_persistent_source`, `single_detection_unconfirmed → thermal_detection`, `low_confidence_anomaly → other_thermal_anomaly`), guardando `migrated_from_schema`, `legacy_evidence_tier` y `legacy_engine_version` en `classification_rationale_json`.
5. Impone el nuevo `CHECK` de 7 niveles y crea índices `GiST` con `CREATE INDEX IF NOT EXISTS`.

---

## 2. Matriz de Pruebas Verificada en PostGIS

| Escenario | Resultado | Evidencia verificada |
|---|---|---|
| **0. Reproducción pre-fix (`v1.1.0` sobre clon `v1.0.0`)** | **Fallo reproducido** | `ERROR: check constraint "fire_events_evidence_tier_check" of relation "fire_events" is violated by some row` |
| **1. Base vacía (`001` + `002`)** | **PASS (`ok: true`)** | Tablas, columnas, `MultiPolygon`, `CHECK` e índices GiST creados sin errores. |
| **2. Clon poblado de `humo` (`v1.0.0`)** | **PASS (`ok: true`)** | `158/158` filas preservadas (`0` eliminadas), `0` `confirmed_wildfire`, `158/158` con procedencia `migrated_from_schema` (`74` `probable_wildfire`, `76` `thermal_detection`, `5` `volcanic_or_persistent_source`, `3` `other_thermal_anomaly`). |
| **3. Clon ya migrado (`humo_v1_1_0`)** | **PASS (`ok: true`)** | Sin errores ni alteración de filas `v1.1.0`. |
| **4. Reejecución idempotente de `002`** | **PASS (`ok: true`)** | Reejecutado sobre clon `v1.0.0` migrado y base vacía migrada sin fallos. |
| **5. Docker Compose desde cero (`humo_p111_fresh`)** | **PASS (`ok: true`)** | Arranque limpio en puerto `5439`; `3/3` columnas v1.1 presentes, `>= 3` índices `GiST` y `CHECK` v1.1 activo. Limpiado con `down -v`. |
