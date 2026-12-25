# HUMO Phase 1.3 — Dictamen Científico Independiente (`FINAL_VERDICT.md`)

**Auditoría científica independiente — Fecha:** 2026-12-25

---

## 1. Evaluación independiente por dimensión

| Dimensión | Calificación | Justificación basada en evidencia |
|---|---|---|
| **Validez metodológica** | **NO APROBADA (`FAIL`)** | `s2_dnbr.py` produce valores `|dNBR| > 2.0` (hasta `5.698` en `p95`, `34,59 %` de píxeles corruptos en Esquel/Trevelin) por ausencia de clamping en reflectancias PB `05.x` (`offset = -0.1`), alterando áreas quemadas (`30,92 -> 11,40 ha`) y decisiones de confirmación (`EVT-20240225-4183S-7122W-51052303`: `1,36 -> 0,72 ha`). |
| **Validez estadística** | **NO APROBADA (`FAIL`)** | Hipótesis `H3` definida con filtro post-hoc `nearest_locality_km <= 6.0` (`100 %` reportado vs. `25 %` real en `suspected_wildfire`); pseudorreplicación en Villarrica (`N_sitios = 1`) y Bariloche (`N_sitios = 1`); omisión de cotas conservadoras (`80,0 %` vs `86,96 %`). |
| **Independencia de la evidencia** | **INSUFICIENTE (`FAIL`)** | `19/19` registros oficiales tienen URLs genéricas de portada sin partes primarios verificables, `9` embeben campos Sentinel-2 dentro de `official_agency_report`, y Villarrica/Bariloche se asignaron por proximidad conocida sin evidencia documental por fecha. |
| **Reproducibilidad** | **PARCIAL (`CONDITIONAL`)** | Los números de `validation_metrics.json` y `s2_dnbr_evidence.json` se reproducen exactamente desde el código actual contra Earth Search AWS; sin embargo, faltan fuentes primarias documentales, no existe `data/platform/derived/v1.3.0/` y la DB PostgreSQL no estaba activa para verificación en vivo. |
| **Generalización** | **NO SOSTENIDA (`FAIL`)** | Muestra codificada manualmente (`38/142`) con solo `7,04 %` (`5/71`) en `thermal_detection` (50 % del catálogo), `0` detecciones MODIS y `28` sitios independientes a 5 km. No es extrapolable al catálogo completo ni a nuevos sensores/regiones. |
| **Trazabilidad** | **PARCIAL (`CONDITIONAL`)** | `ExternalEvidenceORM` y `repository.py` garantizan unicidad determinista, FK e estado `unverified` por defecto, pero `classifier.py` permite que `confirmed` silencie a `refuted` sin flag de conflicto y mantiene `no_burned_area_sentinel2_validation` tras confirmar con S2. |
| **Madurez de MCD64A1** | **NO OPERATIVA (`FAIL`)** | `0/38` ítems leídos (`items_checked: []`). El endpoint `/token` provoca `HTTP 403` silenciado como `not_detected (0,0 ha)`, además de colisión de índices entre tiles y ausencia de filtro por día juliano. |

---

## 2. Dictamen Científico Global

# **VEREDICTO INDEPENDIENTE: `FAIL`**

La evidencia presentada en Phase 1.3 **no permite sostener las conclusiones científicas centrales ni el dictamen `GO`** hacia fases posteriores dependientes de validación (`Phase 2 / 3 / 4`).

---

## 3. Condiciones mínimas verificables para revertir el dictamen

Antes de emitir un nuevo dictamen de Phase 1.3 (y antes de usar cifras S2 o de precisión como línea base científica de HUMO), deben completarse las siguientes correcciones sin avanzar a fases posteriores:

1. **Corregir `s2_dnbr.py` (`IA-001`, `IA-007`):** Aplicar `clip [0, 1]` y filtro `(nir > 0) & (swir > 0)`, priorizar proximidad temporal dentro de una nubosidad local aceptable sobre la envolvente, fijar resolución uniforme y re-ejecutar el análisis sobre toda la muestra.
2. **Corregir `mcd64a1.py` (`IA-002`):** Usar `/api/sas/v1/sign?href=...`, distinguir explícitamente `fetch_error` de `not_detected`, corregir la clave de píxel por tile sinusoidal y filtrar por día juliano del incendio.
3. **Corregir `metrics.py` y el diseño muestral (`IA-003`, `IA-005`):** Eliminar la definición post-hoc de `H3`, ejecutar muestreo aleatorio estratificado proporcional (incrementando significativamente `thermal_detection` y `suspected_wildfire`) y reportar cotas conservadoras junto a métricas por sitio independiente.
4. **Corregir `classifier.py` y curación documental (`IA-004`, `IA-006`):** Manejar conflictos `confirmed` vs. `refuted` explícitamente, actualizar `uncertainty_flags` cuando exista S2 válido, y exigir referencias primarias enlazables/archivadas para toda confirmación institucional.
