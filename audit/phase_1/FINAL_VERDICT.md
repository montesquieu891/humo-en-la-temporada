# Dictamen Final de Auditoría — HUMO Phase 1 (`FINAL_VERDICT.md`)

**Fecha de auditoría:** 24 de diciembre de 2026  
**Versión auditada:** `humo_platform` `1.0.0`  
**Documentos de respaldo:** [`FINDINGS_REGISTER.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/FINDINGS_REGISTER.md), [`DETECTION_AUDIT.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/DETECTION_AUDIT.md), [`ASSOCIATION_AUDIT.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/ASSOCIATION_AUDIT.md), [`CLASSIFICATION_AUDIT.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/CLASSIFICATION_AUDIT.md), [`GEOSPATIAL_AUDIT.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/GEOSPATIAL_AUDIT.md), [`REPRODUCIBILITY_AUDIT.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/REPRODUCIBILITY_AUDIT.md), [`VALIDATION_PROTOCOL.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/VALIDATION_PROTOCOL.md), [`TEST_GAPS.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/TEST_GAPS.md).

---

## 1. Respuestas Explícitas a las 8 Preguntas del Dictamen (Sección 14)

### 1. ¿El pipeline procesa correctamente los datos FIRMS?
**Parcialmente.** Lee e ingesta sin fallas los CSVs históricos de VIIRS S-NPP y el piloto multisensor de la API FIRMS (`17.676` y `1.605` registros), redactando credenciales y validando esquemas básicos. Sin embargo, introduce errores sistemáticos de normalización en MODIS (degrada `confidence` `30–49` a `low` en `12,8%` del piloto y marca el `100%` de MODIS como off-nadir por usar el umbral VIIRS `0,65 km`), descarta silenciosamente correcciones del proveedor sobre misma clave (`ON CONFLICT DO NOTHING`) y falla en `NRT` sobre fuentes estáticas al perder `firms_type`.

### 2. ¿La deduplicación conserva la información científica?
**No completamente.** La deduplicación exacta por `detection_uid` elimina correctamente los `4` duplicados crudos históricos y conserva observaciones simultáneas cross-satélite. Sin embargo, la reconciliación `NRT → SP` en [`deduplicator.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/ingestion/deduplicator.py) presenta tres fallas demostradas (`AUD-005`): (a) 1 detección `SP` suplanta a *todas* las `NRT` vecinas dentro de `0,45 km` (pérdida 1-a-muchos), (b) si `SP` llega antes que `NRT`, no hay supresión (doble conteo), y (c) compara `satellite` por igualdad exacta de string (`NOAA-20 != N20`).

### 3. ¿El motor identifica eventos de manera físicamente razonable?
**No de forma robusta.** Mejora frente a DBSCAN al no fragmentar grandes frentes continuos y conservar eventos pequeños, pero comete errores físicos demostrados: (a) absorbe igniciones nuevas a `23 km` del frente activo si están cerca de un píxel apagado semanas atrás (`AUD-006`), (b) encadena eventos por *single-linkage* espacio-temporal (`14 km` en `12 días`), (c) une focos independientes por variación de ángulo off-nadir MODIS, y (d) sobreestima las pasadas independientes cuando una sola pasada cruza un múltiplo de 10 minutos (`AUD-004`).

### 4. ¿La identidad persistente es confiable?
**Solo bajo ingesta estrictamente cronológica y sin fusiones transitivas.** Ante llegadas tardías fuera de orden (`AUD-003`), el motor reasigna detecciones a un nuevo `event_id` más antiguo, deja filas zombi en `fire_events` (BD) y genera claves foráneas colgantes (`initial_event_id`) en GeoParquet. En fusiones transitivas `C→B→A` (`AUD-006b`), `C.canonical_event_id` queda apuntando a `B` mientras sus detecciones apuntan a `A`. Además, las filas `merged` causan doble conteo (`+88` detecciones y `+1.481,42 MW` en `v1.0.0`) y rompen `explain_event()`.

### 5. ¿Las categorías semánticas están justificadas?
**No.** La etiqueta `confirmed_wildfire` carece de confirmación externa (SNMF/APN/Sentinel-2) y se asigna por reglas internas vulnerables: **5 eventos** en el cráter del Volcán Villarrica (`type=0`), **1 evento** de 1 minuto (`EVT-20251118-4217S-7142W-41f3c923`) y múltiples anomalías periurbanas recurrentes de 2 detecciones recibieron la etiqueta `confirmed_wildfire`. Debe separarse la persistencia térmica de la atribución semántica (`AUD-001`, `AUD-010`).

### 6. ¿Los resultados históricos son reproducibles?
**Sí a nivel semántico de catálogo; no a nivel criptográfico (SHA-256) ni en `event_snapshots`.** Dos ejecuciones limpias independientes reproducen exactamente los `158` eventos (`140` canónicos, `18` fusiones, `54` `<50`, `5` volcánicos), pero los `.parquet` de detecciones y eventos cambian su SHA-256 entre corridas por incluir `run_id`, `ingested_at_utc` y `updated_at_utc`, y las corridas idempotentes duplican `event_snapshots` (`158 → 316`).

### 7. ¿La implementación está preparada para incorporar fuentes atmosféricas?
**No todavía.** Un modelo de dispersión de humo (Phase 2: WRF/CAMS) que consuma `fire_events` de Phase 1 sufriría cuatro riesgos directos: (1) modelar columnas de humo sobre **falsos incendios confirmados del Volcán Villarrica**, (2) utilizar **geometrías de Convex Hull infladas hasta `5,86×`** (`1.121,8 km²` en Cholila en lugar de `518,3 km²`) como área emisora, (3) **doble conteo de `FRP` y detecciones** si no filtra `lifecycle_status != 'merged'`, y (4) usar `frp_total_mw` acumulado multi-sensor/multi-pasada sin normalización temporal (tasa instantánea vs energía).

### 8. ¿Qué componentes necesitan corrección antes de avanzar?
1. **`geo.py`:** Eliminar el fallback `MultiPolygon → ConvexHull` (usar `MultiPolygon` real) y corregir el piso `0.375` (radio `0.1875 km`).
2. **`classifier.py` & `associator.py`:** Reemplazar `hhmm[:3]` por agrupación real de pasadas por satélite (`<=30 min`); agregar máscara espacial volcánica/estática independiente de `firms_type`; renombrar `confirmed_wildfire` a nivel de persistencia térmica; corregir `ev.last_seen_utc` por detección, cierre transitivo de `canonical_event_id` e invariancia de identidad ante llegadas tardías.
3. **`normalizer.py` & `deduplicator.py`:** Corregir umbral MODIS `confidence >= 30`, umbral `scan` por sensor, normalización de alias satelitales, reconciliación `NRT↔SP` 1-a-1 simétrica y política de actualizaciones del proveedor.
4. **`repository.py` & `geoparquet.py`:** Corregir `explain_event()` para `merged`, evitar snapshots duplicados en corridas sin cambios, y separar metadatos de corrida de exportaciones deterministas.

---

## 2. Veredicto de Auditoría y Decisión de Avance

- **Calificación de Phase 1:** **NO APROBADA** (en su estado actual contiene defectos críticos que invalidan afirmaciones públicas y entradas a Phase 2).
- **Decisión:** **NO-GO** — **Phase 1 debe corregirse antes de incorporar fuentes atmosféricas o avanzar a Phase 2.**

### Lista Mínima Bloqueante para Re-evaluación (GO Gate)
1. Resolver `AUD-001` (cero `confirmed_wildfire` sobre volcanes activos sin confirmación externa), `AUD-002` + `AUD-009` (paridad exacta entre `thermal_envelope_geom` y `thermal_envelope_km2` sin inflación 3×), `AUD-003` (cero zombis / cero FKs colgantes ante llegadas tardías), y `AUD-004` (conteo físico real de pasadas).
2. Resolver `AUD-005`, `AUD-006`/`b`/`c`, `AUD-007` y `AUD-010` (reconciliación NRT↔SP 1:1, linaje transitivo limpio, confianza/scan MODIS correctos y separación de persistencia térmica vs confirmación externa).
3. Incorporar las pruebas `T-01` a `T-08` de [`TEST_GAPS.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/TEST_GAPS.md) a la suite oficial y ejecutar [`VALIDATION_PROTOCOL.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/VALIDATION_PROTOCOL.md) sobre la muestra estratificada.
