# Auditoría Ejecutiva — HUMO Phase 1 (`EXECUTIVE_AUDIT.md`)

**Objeto auditado:** `HUMO — Phase 1: Data Foundation & Fire Detection Engine` (`humo_platform/` v1.0.0, `migrations/`, `tests/`, `docs/platform/`, `data/platform/derived/v1.0.0/` y `v1.0.0-multisensor-pilot/`).  
**Posición:** Equipo independiente de auditoría científica y de ingeniería de datos.

---

## 1. Evaluación General

Phase 1 representa un avance estructural sustancial respecto al pipeline legacy basado en `DBSCAN(eps=2 km, 3 d)` con corte `>=50` detecciones: introduce persistencia transaccional en PostgreSQL/PostGIS, exportación versionada en GeoParquet 1.1, trazabilidad de fusiones (`event_merges`), banderas explícitas de incertidumbre y redacción de secretos. Los números históricos reportados en [`VALIDATION_REPORT.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/platform/VALIDATION_REPORT.md) (`17.676` leídas, `17.672` insertadas, `158` eventos totales, `140` canónicos, `18` fusiones, `54` eventos `<50` recuperados, `5` `static_or_volcanic`, e idempotencia con `0` inserciones en la segunda corrida) son **100% reproducibles** en bases aisladas.

Sin embargo, **un pipeline reproducible y con 12/12 tests aprobados puede producir resultados científicamente inválidos**. Esta auditoría identificó **4 hallazgos Críticos**, **8 Altos**, **4 Medios** y **1 Bajo**, todos reproducidos empíricamente en [`test_audit_findings.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/tests/test_audit_findings.py) y [`audit/phase_1/outputs/`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/).

---

## 2. Fortalezas Verificadas

1. **Aislamiento de datos originales:** Los CSVs históricos (`data/raw/`) y el código legacy (`src/`) permanecen intactos.
2. **Reproducibilidad semántica en batch cronológico:** Dos corridas limpias independientes en SQLite producen exactamente los mismos 158 `event_id`, conteos, `FRP` y `evidence_tier` que PostGIS `humo_postgis` y `v1.0.0`.
3. **Eliminación del corte arbitrario `>=50`:** Conserva focos pequeños e intensos (ej. `EVT-20260110-4234S-7180W-2743effc`, 14 det., `1.801,85 MW`) y consolida mega-incendios fragmentados por DBSCAN (ej. Nahuel Huapi 2024–25).
4. **Separación conceptual declarada de envolvente vs. área quemada:** La etiqueta `thermal_detection_envelope_not_burned_area` se propaga consistentemente en BD, GeoParquet y `explain-event`.

---

## 3. Fallas Críticas y Riesgos Principales

| Severidad | Hallazgo clave | Evidencia medida |
|---|---|---|
| **Critical** | **Fuga volcánica en Villarrica (`AUD-001`)** | 5 eventos en el cráter del Villarrica (`type=0`, 47 det. nocturnas) fueron clasificados como **`confirmed_wildfire`**; en modo `NRT` (sin columna `type`), **todo** Villarrica se clasifica como `confirmed_wildfire`. |
| **Critical** | **Contradicción geométrica Convex Hull vs. `thermal_envelope_km2` (`AUD-002`)** | En 20 eventos canónicos (`12,66%`) y 6 `merged`, `thermal_envelope_geom` es un Convex Hull inflado hasta **`5,864×`** (`2,165×` en Cholila: `1.121,8 km²` en polígono vs `518,3 km²` reportados), contradiciendo `ADR-004`. |
| **Critical** | **Llegadas tardías rompen identidad e integridad (`AUD-003`)** | Ingestar Día 2 luego Día 1 deja al evento de Día 2 como **fila zombi** en BD y crea **claves foráneas colgantes** en `event_detection_links.parquet`. |
| **Critical** | **Bucket de 10 minutos parte 1 pasada en 2 (`AUD-004`)** | `acq_time_hhmm[:3]` promueve una única pasada cruzando `:x9/:(x+1)0` a `overpass_count = 2` → **`confirmed_wildfire`** (verificado en `EVT-20251118-4217S-7142W-41f3c923`, 1 min de duración). |
| **High** | **Reconciliación `NRT→SP` defectuosa (`AUD-005`)** | 1 `SP` suplanta múltiples `NRT` vecinos (pérdida de píxeles); orden inverso `SP→NRT` falla; alias `NOAA-20` vs `N20` falla. |
| **High** | **Errores en asociación y linaje (`AUD-006/b/c`)** | `last_seen_utc` global absorbe igniciones a `23 km` del frente activo; fusiones transitivas `C→B→A` dejan `canonical_event_id` desfasado; sumar `fire_events` duplica `+88` det. y `+1.481 MW`. |
| **High** | **Errores MODIS y buffer VIIRS (`AUD-007`, `AUD-009`)** | `12,8%` de MODIS (`30–49`) degradado a `low`; `100%` de MODIS marcado off-nadir; piso `0,375 km` infla píxeles VIIRS nadir **`3,12×`** (`97,7%` de detecciones). |
| **High** | **Sobreafirmación semántica (`AUD-010`)** | 0/54 eventos `<50` tienen confirmación externa, pero 29 se etiquetan `confirmed_wildfire` (incluidos 5 volcánicos, 1 artefacto de 1 pasada y candidatos periurbanos de 2 det.). |

---

## 4. Dictamen Final

- **Estado de Phase 1:** **No aprobada** para afirmaciones científicas públicas o paso directo a modelado atmosférico.
- **Decisión de avance:** **NO-GO** para Phase 2 hasta corregir los 4 hallazgos Críticos y los errores de integridad/sensor (`AUD-001` a `AUD-010`). Ver detalle completo y plan de remediación en [`FINAL_VERDICT.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/FINAL_VERDICT.md).
