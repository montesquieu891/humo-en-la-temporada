# HUMO Phase 1.3 — Informe General de Auditoría Científica Independiente (`INDEPENDENT_AUDIT_REPORT.md`)

**Comité científico independiente — Fecha:** 2026-12-25  
**Repositorio / Commit auditado:** Rama `phase-1-3/external-validation`, commit `0928894` (sin modificaciones al código de producción)

---

## 1. Síntesis ejecutiva

La auditoría adversarial independiente de **HUMO Phase 1.3 — External Scientific Validation** determinó que la plataforma cuenta con una arquitectura de trazabilidad (`ExternalEvidenceORM`, `attach_external_evidence`, separación entre detección térmica y confirmación externa) bien encaminada en ingeniería, pero **las conclusiones científicas y el dictamen `GO` declarados en Phase 1.3 NO están sostenidos por la evidencia primaria**.

Los hallazgos críticos y altos reproducidos en esta auditoría demuestran cuatro fallos estructurales:

1. **Corrupción numérica en Sentinel-2 L2A (`s2_dnbr.py`, `IA-001`):** Al aplicar `offset = -0.1` (Processing Baseline `05.x`) sin acotar reflectancias a `[0, 1]`, píxeles oscuros generan reflectancias negativas y valores físicamente imposibles (`|dNBR| > 2.0` en **9/38 eventos**, hasta `5.698` en `p95`). En Esquel/Trevelin (`EVT-20260220-4317S-7166W-e9bdebdb`), **34,59 %** de los píxeles de evaluación superan `|dNBR| > 2.0` y el área quemada cae de **`30,92 ha` a `11,40 ha`** al corregir el rango físico. En `EVT-20240225-4183S-7122W-51052303`, el evento cae de `1,36 ha` a `0,72 ha` y **pierde la confirmación Sentinel-2**.
2. **MODIS MCD64A1 completamente roto y silenciado (`mcd64a1.py`, `IA-002`):** Los **38/38 eventos** tienen `items_checked: []`. La reproducción en vivo demuestra que `mcd64a1.py` recibe **`HTTP 403`** al usar `/api/sas/v1/token/modis-64A1-061` y lo oculta bajo `except Exception: continue` devolviendo `status = "not_detected"` (`0,0 ha`).
3. **Hipótesis H3 construida mediante recorte post-hoc (`metrics.py`, `IA-003`):** El resultado `H3 = 100 % (3/3)` depende del filtro `nearest_locality_km <= 6.0`, ausente del clasificador y diseñado para aislar el Vertedero de Bariloche. Sobre el estrato `suspected_wildfire` real, la tasa no-incendio es **`25,0 % (1/4)`** verificables.
4. **Evidencia institucional sin trazabilidad primaria (`IA-004`) y muestreo sesgado (`IA-005`):** Los `19/19` registros oficiales apuntan a portadas genéricas (`argentina.gob.ar`, `chubut.gob.ar`, etc.) con IDs sintéticos y campos S2 embebidos en `official_agency_report`. Además, el estrato mayoritario `thermal_detection` (`50 %` del catálogo) solo se muestreó al `7,04 %` (`5/71`), impidiendo extrapolar resultados al universo de 142 eventos.

---

## 2. Resumen de verificaciones por área

| Área auditada | Resultado | Documento detallado |
|---|---|---|
| Muestreo y sesgos | Muestra manual no representativa (`28` sitios a 5 km; `7,04 %` de `thermal_detection`; `0` MODIS) | [SAMPLING_AND_BIAS_ANALYSIS.md](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/SAMPLING_AND_BIAS_ANALYSIS.md) |
| Sentinel-2 L2A dNBR | Reproducido bit a bit; bug crítico de reflectancia negativa (`9/38` `|dnbr_p95|>2`); áreas `1,414×–62,442×` | [SENTINEL2_DNBR_REVIEW.md](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/SENTINEL2_DNBR_REVIEW.md) |
| Evidencia institucional y trazabilidad | `19/19` URLs genéricas; `confirmed` silencia `refuted`; flag S2 obsoleto | [EXTERNAL_EVIDENCE_REVIEW.md](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/EXTERNAL_EVIDENCE_REVIEW.md) |
| MODIS MCD64A1 | Roto por HTTP 403 silenciado como `not_detected`; 0 ítems leídos | [MCD64A1_INTEGRATION_REVIEW.md](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/MCD64A1_INTEGRATION_REVIEW.md) |
| Reanálisis estadístico | `20/23` (`86,96 %`) vs `20/25` (`80,0 %`); H3 post-hoc; recall/especificidad no calculables | [STATISTICAL_REANALYSIS.md](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/STATISTICAL_REANALYSIS.md) |
| Falsos positivos | `10` eventos a `<= 2 km` y `17` a `<= 5 km` del Vertedero Bariloche sin catálogo territorial | [FALSE_POSITIVE_ANALYSIS.md](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/FALSE_POSITIVE_ANALYSIS.md) |
| Reproducibilidad | Reproducción exacta de `s2_dnbr` y `validation_metrics`; `v1.3.0` derivado ausente y Docker DB offline | [REPRODUCIBILITY_REPORT.md](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/REPRODUCIBILITY_REPORT.md) |
| Registro de hallazgos | `10` hallazgos (`2` Critical, `4` High, `3` Medium, `1` Low) | [FINDINGS_REGISTER.md](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/FINDINGS_REGISTER.md) |

---

## 3. Qué sabemos realmente y qué no sabemos todavía

- **Qué sabemos con respaldo:** Los eventos grandes (`>= 10` detecciones VIIRS, `n=16` en muestra) corresponden en esa muestra a incendios forestales reales de Patagonia, y la envolvente térmica VIIRS sobreestima sistemáticamente la cicatriz espectral (`1,414×` a `62,442×`).
- **Qué NO sabemos:** No conocemos la precisión ni la tasa de falsos positivos real del 73,24 % del catálogo (`104` eventos pequeños, mediana 1 detección / 3,09 MW), no conocemos el recall ni la tasa de omisión de HUMO, no tenemos validación MODIS MCD64A1 operativa, y no disponemos de cifras confiables de hectáreas dNBR bajo PB `05.x` hasta corregir el bug de reflectancia negativa.
