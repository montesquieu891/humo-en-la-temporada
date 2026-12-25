# HUMO Phase 1.3 — Auditoría de Evidencia Institucional y Trazabilidad (`EXTERNAL_EVIDENCE_REVIEW.md`)

**Auditoría científica independiente — Fecha:** 2026-12-25  
**Artefactos auditados:** [official_agency_evidence.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/validation/v1_3/official_agency_evidence.json), [external_evidence_v1_3.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/validation/v1_3/external_evidence_v1_3.json), [orm.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/models/orm.py#L161-L180), [repository.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/storage/repository.py#L282-L390), [classifier.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/classifier.py#L160-L215)  
**Salida reproducible:** [evidence_mcd_trace_audit.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/outputs/evidence_mcd_trace_audit.json)

---

## 1. Inventario de los 19 registros institucionales

El archivo [official_agency_evidence.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/validation/v1_3/official_agency_evidence.json) proviene de un diccionario codificado manualmente (`OFFICIAL_RECORDS`) en [run_external_validation.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3/scripts/run_external_validation.py#L69):

- **9 registros de incendios forestales** (`APN`, `SNMF`, `SPMF Chubut`, `SPLIF Río Negro`).
- **5 registros volcánicos** (`SERNAGEOMIN / OVDAS Chile`) para los 5 eventos de Villarrica.
- **5 registros de vertedero** (`Municipalidad de Bariloche / SPLIF`) para los 5 eventos del Vertedero Municipal RN40.

---

## 2. Evaluación crítica de verificabilidad e independencia

### 2.1 URLs genéricas y ausencia de registros primarios enlazables
Los **19 de 19 registros (100 %)** apuntan exclusivamente a **portadas genéricas** sin identificador de parte oficial, boletín, expediente ni descarga documental verificable:
- `https://www.argentina.gob.ar/` (3 registros)
- `https://www.chubut.gob.ar/` (4 registros)
- `https://rionegro.gov.ar/` (1 registro)
- `https://earthobservatory.nasa.gov/` (1 registro — Lago Los Manzanos)
- `https://www.bariloche.gov.ar/` (5 registros)
- `https://www.senapred.cl/` (5 registros — nótese además que el `source_agency` dice `SERNAGEOMIN / OVDAS Chile` pero la URL apunta a `senapred.cl`)

Asimismo, los `record_id` (`APN-PNLA-2024-ARROYO-CENTINELA`, `OVDAS-VILLARRICA-20231103`, `BARILOCHE-VERTEDERO-RN40-20241209`, etc.) siguen un patrón sintético homogéneo generado por el propio equipo de HUMO, no identificadores oficiales de partes de fuego o boletines REAV individuales con fecha de emisión y consulta.

### 2.2 Contaminación de `official_agency_report` con campos de Sentinel-2
En [external_evidence_v1_3.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/validation/v1_3/external_evidence_v1_3.json) (`47` registros totales sobre `38` eventos), los **9 registros `official_agency_report`** embeben dentro del mismo registro los campos `s2_scar_observed`, `s2_pre_item_id`, `s2_post_item_id`, `s2_dnbr_p90` y `s2_burned_area_ha`. Aunque existen registros `sentinel2_dnbr` separados para esos 9 eventos, mezclar métricas espectrales satelitales dentro del registro de agencia difumina la frontera entre evidencia documental humana e inferencia remota.

### 2.3 Independencia de Villarrica (5) y Bariloche (5)
- **Villarrica:** Los 5 eventos (`EVT-20231103-3942S-7194W-e01d719f`, `EVT-20231121-3942S-7194W-2fd892d7`, `EVT-20240501-3942S-7194W-ec7f1a5f`, `EVT-20240510-3942S-7194W-0a51b2b1`, `EVT-20240723-3942S-7194W-8ec5f229`) ya estaban clasificados como `volcanic_or_persistent_source` mediante el catálogo interno de volcanes y fueron asignados manualmente a `OVDAS-VILLARRICA-<fecha>` con enlace genérico `https://www.senapred.cl/`. No se adjuntó un boletín REAV específico por fecha que descarte incendios de interfaz en las laderas durante cada ventana.
- **Vertedero de Bariloche:** Los 5 eventos en `-41.1711°, -71.3522°` fueron etiquetados como `landfill_urban` por **coincidencia espacial con la ubicación conocida del vertedero sobre la RN40**, sin partes individuales de intervención de bomberos/SPLIF por fecha que distingan quema de residuos dentro de la celda de un incendio de pastizal/matorral adyacente.

---

## 3. Auditoría de persistencia y trazabilidad (`classifier.py`, `orm.py`, `repository.py`)

La inspección del código real y las pruebas en memoria documentadas en [evidence_mcd_trace_audit.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/outputs/evidence_mcd_trace_audit.json) confirman fortalezas estructurales y **dos defectos concretos de trazabilidad**:

1. **Integridad del esquema ORM (`ExternalEvidenceORM`) y `repository.py`:**
   - `evidence_id` determinista mediante `compute_evidence_id(event_id, source_agency, record_id, evidence_type)` + `on_conflict_do_update` previene duplicados en reejecuciones.
   - `event_id` tiene `ForeignKey("fire_events.event_id")`.
   - En ausencia de registros externos, `classify_event_evidence()` conserva `external_confirmation_status = "unverified"`.
2. **Defecto 1 — `confirmed` silencia a `refuted` en conflictos:** En [classifier.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/classifier.py#L162-L178), si un evento posee simultáneamente un registro `confirmed` y un registro `refuted`, la condición `if confirmed_ext:` fuerza `externally_confirmed_wildfire` sin emitir ningún flag de conflicto en `uncertainty_flags`. (Reproducido en test unitario: `uncertainty_flags` no reporta discrepancia).
3. **Defecto 2 — Flag obsoleto tras confirmación Sentinel-2:** En [classifier.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/classifier.py#L212-L215), incluso cuando el evento es confirmado con evidencia `sentinel2_dnbr`, `uncertainty_flags` sigue emitiendo `"no_burned_area_sentinel2_validation"`.
4. **Estado operativo en disco/DB:** En el repositorio actual **no existe** `data/platform/derived/v1.3.0/`, y el daemon de Docker Desktop no se encontraba activo durante esta auditoría, por lo que no pudo inspeccionarse la tabla viva `external_evidence` en PostgreSQL.
