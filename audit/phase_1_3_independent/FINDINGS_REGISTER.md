# HUMO Phase 1.3 — Registro de Hallazgos (`FINDINGS_REGISTER.md`)

**Auditoría científica independiente — Fecha:** 2026-12-25

---

## IA-001 — Corrupción matemática de NBR/dNBR por offset `-0.1` sin clamping en Sentinel-2 L2A
- **ID:** `IA-001`
- **Severidad:** `Critical`
- **Evidencia observada:** En [s2_dnbr.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/validation/s2_dnbr.py#L105-L109), las reflectancias `nir` y `swir` con `offset = -0.1` (Processing Baseline `05.x`) no se acotan a `[0, 1]` ni se filtran por `> 0`. En `s2_dnbr_evidence.json`, `9/38` eventos tienen `|dnbr_p95| > 2.0` (hasta `5.698`), `6/38` tienen `|dnbr_p90| > 2.0` y `11/38` tienen `dnbr_bg_median < -0.15`. En Esquel/Trevelin (`EVT-20260220-4317S-7166W-e9bdebdb`), `34,59 %` de los píxeles evaluados tienen `|dNBR| > 2.0` (`min = -680.86`, `max = +148.84`); al corregir a `[0, 1]`, `s2_burned_area_ha` cae de `30,92 ha` a `11,40 ha`. En `EVT-20240225-4183S-7122W-51052303`, `s2_burned_area_ha` cae de `1,36 ha` a `0,72 ha`, perdiendo la confirmación S2.
- **Método de verificación:** Escaneo completo de `s2_dnbr_evidence.json` y reproducción en vivo contra COGs de Earth Search AWS mediante [audit_s2_dnbr_repro.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/scripts/audit_s2_dnbr_repro.py).
- **Impacto científico:** Invalida la integridad física de las métricas `dNBR` y puede generar confirmaciones falsas (`EVT-20240225-4183S-7122W-51052303`) y distorsiones severas de área quemada (`2,7x` en Esquel/Trevelin).
- **Limitación o incertidumbre:** No se re-ejecutaron en vivo los 38 eventos completos para cuantificar cuántos de los otros 24 `confirmed` cambian de estado al aplicar clamping.
- **Recomendación:** Acotar `np.clip(refl, 0.0, 1.0)` y exigir `(nir > 0) & (swir > 0)` en `s2_dnbr.py`, re-ejecutar toda la corrida S2 y auditar todo evento cuya confirmación dependa únicamente de S2.

---

## IA-002 — Fallo HTTP 403 silencioso en MODIS MCD64A1 reportado como `not_detected`
- **ID:** `IA-002`
- **Severidad:** `Critical`
- **Evidencia observada:** En [mcd64a1_evidence.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/validation/v1_3/mcd64a1_evidence.json), `38/38` eventos tienen `items_checked: []` y `burned_pixels: 0`, con `37` marcados como `not_detected`. La reproducción en vivo demuestra que `mcd64a1.py` concatena el token de `/api/sas/v1/token/modis-64A1-061` y recibe `HTTP 403` en `rasterio.open()`, el cual es capturado por `except Exception: continue` ([mcd64a1.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/validation/mcd64a1.py#L88-L89)).
- **Método de verificación:** Reproducción directa contra Planetary Computer STAC/SAS en [audit_evidence_mcd_trace.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/scripts/audit_evidence_mcd_trace.py), contrastando `/token` (HTTP 403 al abrir) frente a `/sign?href=` (HTTP 200 y lectura exitosa).
- **Impacto científico:** Confunde un fallo técnico de autenticación con ausencia física de fuego (`not_detected`) y deja a Phase 1.3 sin validación cruzada MODIS.
- **Limitación o incertidumbre:** La resolución de 500 m (`~21,47 ha/px`) limitará igualmente MCD64A1 a eventos medianos y grandes incluso tras corregir la firma.
- **Recomendación:** Migrar a `/api/sas/v1/sign?href=...`, propagar errores como `status="fetch_error"` (nunca `not_detected`), incluir tile ID en la clave de deduplicación de píxeles y filtrar `Burn_Date` por día juliano compatible con el evento.

---

## IA-003 — Hipótesis H3 definida mediante recorte post-hoc (`nearest_locality_km <= 6.0`)
- **ID:** `IA-003`
- **Severidad:** `High`
- **Evidencia observada:** `validation_metrics.json` reporta `H3 = 100 % (3/3, total=6)`. En [metrics.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/validation/metrics.py#L62-L68), `h3_pool` filtra `detection_count <= 2 and nearest_locality_km <= 6.0`, recortando exactamente los 3 eventos verificables del vertedero de Bariloche y excluyendo los incendios reales de `suspected_wildfire`. Sobre el estrato `suspected_wildfire` completo, la tasa no-incendio es `25,0 % (1/4)` verificables (`16,67 %` total).
- **Método de verificación:** Inspección de código en `metrics.py` y recálculo estratificado en [audit_sampling_and_stats.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/scripts/audit_sampling_and_stats.py).
- **Impacto científico:** Distorsiona la interpretación de `suspected_wildfire` e introduce sesgo de confirmación post-hoc.
- **Limitación o incertidumbre:** Tamaño muestral muy pequeño en `suspected_wildfire` (`n=6`, `4` verificables).
- **Recomendación:** Eliminar umbrales post-hoc no preregistrados y reportar las métricas directamente sobre los estratos definidos (`suspected_wildfire`, `thermal_detection`).

---

## IA-004 — Evidencia institucional sin enlaces primarios verificables y contaminada con campos S2
- **ID:** `IA-004`
- **Severidad:** `High`
- **Evidencia observada:** Los `19/19` registros en [official_agency_evidence.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/validation/v1_3/official_agency_evidence.json) provienen de un diccionario manual en `run_external_validation.py`, usan `record_id` sintéticos y apuntan únicamente a `6` portadas genéricas (`argentina.gob.ar`, `chubut.gob.ar`, `bariloche.gov.ar`, `senapred.cl`, `rionegro.gov.ar`, `earthobservatory.nasa.gov`). Además, los `9` registros `official_agency_report` de `external_evidence_v1_3.json` embeben metadatos de `sentinel2_dnbr`.
- **Método de verificación:** Auditoría programática de URLs y campos en [audit_evidence_mcd_trace.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/scripts/audit_evidence_mcd_trace.py).
- **Impacto científico:** Impide auditar de forma independiente la correspondencia documental primaria de los 19 registros (especialmente los 5 de Villarrica y los 5 de Bariloche).
- **Limitación o incertidumbre:** Los grandes incendios de Patagonia (Epuyén, Arroyo Centinela, Valle Magdalena, Los Manzanos) son hechos públicos reales, pero su trazabilidad documental individual en el repositorio es insuficiente.
- **Recomendación:** Exigir URLs específicas de boletines/partes oficiales o archivos archivados localmente con fecha de consulta, y prohibir campos espectrales S2 dentro de registros de tipo `official_agency_report`.

---

## IA-005 — Sesgo severo de selección muestral y pseudorreplicación espacial
- **ID:** `IA-005`
- **Severidad:** `High`
- **Evidencia observada:** La muestra de 38 eventos fue codificada manualmente y solo muestrea el `7,04 %` (`5/71`) de `thermal_detection` (que es el `50,0 %` del universo `v1.1.1`), frente al `90,91 %` (`20/22`) de eventos `>= 10` detecciones. Mediana `frp_max_mw` muestra vs. no-muestreados: `27,24 MW` vs. `3,09 MW`. Diez de los 38 eventos corresponden a apenas `2` sitios repetidos (Villarrica `5`, Bariloche `5`), dejando `28` sitios independientes a 5 km. Además, `v1.1.1` contiene `0` detecciones MODIS.
- **Método de verificación:** Análisis comparativo universo vs. muestra y componentes conexos espaciales en [audit_sampling_and_stats.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/scripts/audit_sampling_and_stats.py).
- **Impacto científico:** Prohíbe generalizar la precisión condicional (`86,96 %`) al catálogo completo de 142 eventos o a sensores MODIS.
- **Limitación o incertidumbre:** El comportamiento real de los `66` eventos `thermal_detection` no muestreados sigue desconocido.
- **Recomendación:** Implementar muestreo aleatorio estratificado proporcional (especialmente en `thermal_detection` y `suspected_wildfire`) y reportar métricas separadas por tamaño y sitio independiente.

---

## IA-006 — Conflictos de evidencia externa silenciados y flag S2 obsoleto en `classifier.py`
- **ID:** `IA-006`
- **Severidad:** `High`
- **Evidencia observada:** En [classifier.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/classifier.py#L162-L215), si un evento recibe simultáneamente un registro `confirmed` y un registro `refuted`, `if confirmed_ext:` prevalece sin registrar flag de conflicto. Asimismo, todo evento confirmado por `sentinel2_dnbr` sigue recibiendo `"no_burned_area_sentinel2_validation"` en `uncertainty_flags`.
- **Método de verificación:** Prueba unitaria reproducible contra `classify_event_evidence()` en [audit_evidence_mcd_trace.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/scripts/audit_evidence_mcd_trace.py).
- **Impacto científico:** Oculta contradicciones entre fuentes de validación y emite metadatos contradictorios de incertidumbre.
- **Limitación o incertidumbre:** En `external_evidence_v1_3.json` no se observaron conflictos `confirmed`+`refuted` simultáneos, pero el código está expuesto a cualquier carga futura mixta.
- **Recomendación:** Introducir estado `conflicted` / flag explícito cuando coexistan `confirmed` y `refuted`, y suprimir `no_burned_area_sentinel2_validation` cuando exista evidencia `sentinel2_dnbr` válida.

---

## IA-007 — Selección de escenas S2 por nubosidad ignora proximidad temporal y distorsiona área/fenología
- **ID:** `IA-007`
- **Severidad:** `Medium`
- **Evidencia observada:** `_search_s2_items()` en [s2_dnbr.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/validation/s2_dnbr.py#L40) ordena únicamente por `eo:cloud_cover` ascendente dentro de 45 días. En Esquel/Trevelin (`2026-02-20`), eligió `2026-04-04` (43 días después). Además `max_dim=768` varía la resolución efectiva por evento y el buffer de 500 m (`~78,5 ha`) amplifica el riesgo de falsas cicatrices en eventos puntuales.
- **Método de verificación:** Inspección de `s2_dnbr.py` y fechas obtenidas en [audit_s2_dnbr_repro.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/scripts/audit_s2_dnbr_repro.py).
- **Impacto científico:** Introduce ruido estacional/fenológico y subestimación o sobreestimación dependiente del tamaño del bounding box.
- **Limitación o incertidumbre:** No se evaluó la sensibilidad completa frente a la primera escena post-incendio disponible para todos los casos.
- **Recomendación:** Priorizar escenas más cercanas al evento dentro de un umbral aceptable de nubosidad local sobre la envolvente (no global de la escena MGRS) y fijar resolución de muestreo uniforme (20 m).

---

## IA-008 — Discrepancia en el rango reportado de razones envolvente / superficie S2
- **ID:** `IA-008`
- **Severidad:** `Medium`
- **Evidencia observada:** El informe de Phase 1.3 reporta un rango `1,414×` a `33,627×`, mientras que `validation_metrics.json["envelope_vs_s2_area_ratios"]` contiene `28` registros con rango real **`1,414×` a `62,442×`** (y `1,414×` a `37,309×` solo entre `wildfire`).
- **Método de verificación:** Recálculo completo sobre `validation_metrics.json` en [audit_sampling_and_stats.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/scripts/audit_sampling_and_stats.py).
- **Impacto científico:** Subestima hasta qué punto la envolvente térmica sobreestima la superficie quemada real en eventos pequeños o dispersos.
- **Limitación o incertidumbre:** En algunos eventos pequeños (`env = 32,47 ha`, `s2 = 0,52 ha`), parte de la razón extrema también refleja limitaciones de detección S2 a 10–20 m.
- **Recomendación:** Reportar el rango completo (`1,414×` a `62,442×`) y explicar el efecto del radio mínimo del buffer térmico en eventos de 1–2 detecciones.

---

## IA-009 — Falsos positivos sistemáticos en Vertedero de Bariloche no resueltos en catálogo
- **ID:** `IA-009`
- **Severidad:** `Medium`
- **Evidencia observada:** Existen `10` eventos canónicos dentro de `2 km` y `17` dentro de `5 km` del Vertedero Municipal de Bariloche en `v1.1.1`; `5` de los `10` están fuera de la muestra de validación. Todos los `3` FP de `probable + suspected` provienen de ese único sitio.
- **Método de verificación:** Consulta espacial sobre los 142 eventos canónicos en [audit_evidence_mcd_trace.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/scripts/audit_evidence_mcd_trace.py).
- **Impacto científico:** Contaminación recurrente de estadísticas y alertas en un sitio antropogénico conocido.
- **Limitación o incertidumbre:** Sin partes locales individuales no puede descartarse que alguno de los 17 eventos a <=5 km sea quema de pastizal vecina.
- **Recomendación:** Incorporar en Phase 4 un registro territorial auditado de vertederos/fuentes fijas industriales combinado con análisis de persistencia espacial estacionaria.

---

## IA-010 — Ausencia de `v1.3.0` derivado en disco e imposibilidad de auditar PostgreSQL offline
- **ID:** `IA-010`
- **Severidad:** `Low`
- **Evidencia observada:** `data/platform/derived/v1.3.0/` no existe en el repositorio y Docker Desktop no se encontraba activo durante la auditoría, impidiendo verificar en vivo la tabla `external_evidence` en PostgreSQL.
- **Método de verificación:** Inspección de sistema de archivos y `docker ps`.
- **Impacto científico:** La trazabilidad de código (`orm.py` / `repository.py`) está verificada por lectura y test en memoria, pero el estado vivo de la base PostgreSQL de Phase 1.3 no pudo ser auditado directamente.
- **Limitación o incertidumbre:** Restricción del entorno local durante la auditoría.
- **Recomendación:** Exportar un snapshot GeoParquet/JSON versionado de `v1.3.0` junto a las métricas cuando se ejecute `attach-external-evidence` contra PostgreSQL.
