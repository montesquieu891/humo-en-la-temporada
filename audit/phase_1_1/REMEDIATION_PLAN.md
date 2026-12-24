# Plan de Remediación — HUMO Phase 1.1 (`REMEDIATION_PLAN.md`)

**Objetivo:** Corregir de forma controlada, trazable y verificable los hallazgos `AUD-001` a `AUD-015` identificados en la auditoría independiente de HUMO Phase 1 (`audit/phase_1/`), preservando intactos los datos crudos, la versión `v1.0.0` y la base histórica `humo`.

---

## Estructura de Etapas y Criterios de Aceptación

1. **Línea base y aislamiento:**
   - Registrar estado de Git, conteos de la base histórica `humo` y checksums de `data/platform/derived/v1.0.0/` (`baseline_snapshot.txt`).
   - Reproducir los 11 hallazgos previos (`pre_remediation_findings_repro.txt`).
   - Crear base PostGIS aislada `humo_v1_1_0` y exportar resultados exclusivamente a `data/platform/derived/v1.1.0/` y `v1.1.0-multisensor-pilot/`.
2. **Etapa A — Clasificación y evidencia científica (`AUD-001`, `AUD-010`):**
   - Desacoplar persistencia térmica (`thermal_persistence_tier`) de atribución semántica (`evidence_tier` de 7 niveles) y confirmación externa (`ExternalEvidenceRecord`).
   - Incorporar catálogo de referencia volcánica (`reference_sources.py`) para consistencia NRT/SP en Villarrica.
3. **Etapa B — Integridad geoespacial (`AUD-002`, `AUD-007`, `AUD-009`, `AUD-013`):**
   - Migrar geometrías a `MultiPolygon` real sin `ConvexHull`.
   - Eliminar el piso `0,375 km` y usar radio circular de área equivalente `sqrt(scan * track / pi)`.
   - Corregir umbrales MODIS (`confidence >= 30`, `scan >= 1,75 km`), selección dinámica de zona UTM y media circular en antimeridiano.
4. **Etapa C — Integridad temporal y de identidad (`AUD-003`, `AUD-004`, `AUD-005`, `AUD-006`, `AUD-008`, `AUD-011`–`AUD-015`):**
   - Reemplazar bucket de 10 minutos por agrupación continua de pasadas (`<= 30 min`).
   - Emparejamiento bipartito óptimo 1-a-1 simétrico `NRT ↔ SP` (`linear_sum_assignment`) + normalización de alias satelitales + actualización controlada de atributos del proveedor.
   - Gating temporal por detección individual, cierre transitivo `C→B→A`, reconciliación transaccional de llegadas tardías sin filas zombi ni FKs colgantes, cero doble conteo en filas `merged` y `content_sha256` determinista.
5. **Validación, reconstrucción `v1.1.0` y comparación:**
   - Suite de regresión + pruebas basadas en propiedades (`tests/test_remediation_v1_1.py`).
   - Reconstrucción aislada en `humo_v1_1_0`, diff completo `v1.0.0 vs v1.1.0` y documentación de trazabilidad.
