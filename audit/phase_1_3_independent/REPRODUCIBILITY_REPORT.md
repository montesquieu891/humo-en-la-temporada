# HUMO Phase 1.3 — Informe de Reproducibilidad y Trazabilidad (`REPRODUCIBILITY_REPORT.md`)

**Auditoría científica independiente — Fecha:** 2026-12-25  
**Scripts de reproducción:** [audit_sampling_and_stats.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/scripts/audit_sampling_and_stats.py), [audit_s2_dnbr_repro.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/scripts/audit_s2_dnbr_repro.py), [audit_evidence_mcd_trace.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/scripts/audit_evidence_mcd_trace.py)

---

## 1. Qué resultados se reprodujeron exactamente

1. **Conteos del universo `v1.1.1`:** `164` filas en `fire_events.parquet`, `142` eventos canónicos, `22` `merged`, `17.672` detecciones VIIRS.
2. **Métricas resumen de `validation_metrics.json`:** `35/38` verificables (`92,11 %`), `20/23` precisión condicional (`86,96 %`, Wilson IC `[67,87 %, 95,46 %]`), `H1 = 16/16`, `H2 = 5/5`.
3. **Cálculos sin clamping de `s2_dnbr.py` sobre Earth Search AWS:**
   - Esquel/Trevelin (`EVT-20260220-4317S-7166W-e9bdebdb`): reproducción bit a bit (`30,92 ha`, `dnbr_bg_median = -0.605`, `dnbr_p90 = 0.3427`, `dnbr_p95 = 1.6565`), revelando al mismo tiempo `34,59 %` de píxeles con `|dNBR| > 2.0`.
   - `EVT-20240225-4183S-7122W-51052303`: reproducción exacta (`1,36 ha`, `dnbr_p90 = -0.0786`, `dnbr_bg_median = -0.2027`).
   - Arroyo Centinela (`EVT-20240126-4280S-7162W-cef0c04d`): reproducción exacta (`176,92 ha`, `dnbr_p95 = 2.2111`).
4. **Fallo de MODIS MCD64A1:** Reproducción exacta de `items_checked: []` (`37` `not_detected` + `1` `no_items`) debido al error HTTP `403` con `/api/sas/v1/token/modis-64A1-061`.

---

## 2. Qué resultados no pudieron reproducirse o divergieron

1. **Rango de razón envolvente / S2:** El informe cita `1,414×` a `33,627×`, mientras que `validation_metrics.json` contiene valores hasta **`62,442×`** (y hasta **`37,309×`** entre incendios reales).
2. **Hipótesis H3:** Reportada como `100 % (3/3)`, pero solo se obtiene mediante el filtro post-hoc `nearest_locality_km <= 6.0` en `metrics.py`; sobre el estrato `suspected_wildfire` la tasa real es **`25,0 % (1/4)`** verificables.
3. **Verificación de tabla `external_evidence` en PostgreSQL y `data/platform/derived/v1.3.0/`:**
   - El directorio `data/platform/derived/v1.3.0/` **no existe** en el repositorio.
   - Docker Desktop no se encontraba en ejecución durante la auditoría, por lo que no fue posible consultar directamente la tabla viva `external_evidence` en PostgreSQL.
4. **Reproducibilidad documental de los 19 registros de agencia:** No existen archivos fuente descargados ni URLs específicas de partes o boletines (19/19 son portadas genéricas).

---

## 3. Dependencias externas y supuestos

- **Earth Search AWS STAC (`sentinel-2-l2a`):** Reproducible en vivo, pero dependiente de disponibilidad online de COGs y sensible a cambios de Processing Baseline (`05.x` con `offset = -0.1`).
- **Microsoft Planetary Computer STAC (`modis-64A1-061`):** Requiere firma por asset (`/api/sas/v1/sign?href=...`); el esquema actual (`/token/...`) está roto.
- **Curación manual:** Tanto `STRATIFIED_SAMPLE` (38 IDs) como `OFFICIAL_RECORDS` (19 registros) residen codificados manualmente en `run_external_validation.py`.
