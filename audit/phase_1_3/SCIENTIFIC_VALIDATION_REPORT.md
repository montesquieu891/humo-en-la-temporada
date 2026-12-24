# Informe de Validación Científica Externa — HUMO Phase 1.3 (`SCIENTIFIC_VALIDATION_REPORT.md`)

**Versión evaluada:** Motor `v1.1.1` + módulo de validación `humo_platform/validation/` + tabla `external_evidence` (`003_external_evidence.sql`) sobre base aislada `humo_v1_3_0`.  
**Evidencia primaria:** [`benchmark_sample.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/validation/v1_3/benchmark_sample.json), [`s2_dnbr_evidence.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/validation/v1_3/s2_dnbr_evidence.json), [`official_agency_evidence.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/validation/v1_3/official_agency_evidence.json), [`validation_metrics.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/validation/v1_3/validation_metrics.json), [`pytest_v1_3_full.txt`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3/outputs/pytest_v1_3_full.txt).

---

## 1. Fuentes Independientes Utilizadas y Limitaciones de Acceso

| Fuente | Uso en Phase 1.3 | Cobertura observada en muestra (`n=38`) | Limitaciones documentadas |
|---|---|---|---|
| **Copernicus Sentinel-2 L2A (Earth Search AWS STAC COGs)** | Cálculo real pre/post de $\Delta\text{NBR}$ (`B8A`, `B12`, máscara `SCL in {4,5,7}`, anillo de control externo 2–4 km). | **35 / 38** pares pre/post evaluados (`valid_frac >= 0.40`); 3 eventos sin par libre de nubes/concluyente en S2. | Oclusión por nubes en cordillera patagónica (especialmente en eventos cortos o invierno/otoño). |
| **APN / SNMF / SPMF Chubut / SPLIF Río Negro** | Confirmación oficial de incendios históricos y hectáreas reportadas. | **9** mega-incendios y eventos medianos verificados (`Arroyo Centinela`, `Lago Los Manzanos`, `Valle Magdalena`, `Epuyén`, `Confluencia`, `Piedra Holdich/Nahuelpan`, `Bustamante`, `Puerto Patriada`, `Puerto Café/Cholila`). | No existe descarga masiva unificada de polígonos vectoriales oficiales para incendios menores rurales/periurbanos. |
| **SERNAGEOMIN / OVDAS (Chile)** | Boletines de actividad cratérica del Volcán Villarrica (Alerta Naranja/Amarilla 2023–2024). | **5 / 5** eventos `volcanic_or_persistent_source` confirmados como actividad volcánica. | — |
| **Municipalidad de Bariloche / SPLIF (RN 40 Sur)** | Identificación territorial del **Vertedero Municipal de Bariloche** (`41°10'29"S 71°21'17"W`). | **5** eventos de muestra ubicados a `<= 1,2 km` del vertedero (`landfill_urban`, incendios de residuos). | Muestra la necesidad urgente de incorporar capas de infraestructura/vertederos en Phase 4. |
| **MODIS MCD64A1 v6.1 (Planetary Computer STAC)** | Intento de cruce automático de área quemada mensual (500 m). | **`0` tiles leídos** (`items_checked: []` en `mcd64a1_evidence.json`). | La lectura COG sinusoidal vía `/vsicurl/` + SAS falló silenciosamente dentro del lector; no se simuló ningún resultado. |

---

## 2. Evaluación en 5 Capas (Principio Rector de `VALIDATION_PROTOCOL.md`)

1. **Detección térmica:** Todas las detecciones de la muestra fueron verificadas como anomalías térmicas reales en VIIRS; no hubo artefactos aislados de reflejo solar puro en la muestra verificable.
2. **Existencia real de incendio de vegetación:** **25 / 38** eventos se confirmaron como incendios de vegetación (`externally_confirmed_wildfire`), **5 / 38** como actividad volcánica persistente (Villarrica), **5 / 38** como quema de residuos en el **Vertedero Municipal de Bariloche** (`other_thermal_anomaly`), y **3 / 38** quedaron no verificables/inconclusos (`unverifiable_cloud_occluded` / `inconclusive`).
3. **Identidad del evento:** Los mega-incendios consolidados (`Los Manzanos`, `Valle Magdalena`, `Puerto Patriada`, `Cholila/Los Alerces`, `Confluencia`) coinciden espacial y temporalmente con los incidentes oficiales reportados; no obstante, las cicatrices $\Delta\text{NBR}$ muestran discontinuidades internas que justifican calcular perímetros exactos en **Phase 3**.
4. **Superficie quemada (`thermal_envelope_km2` vs. S2 $\Delta\text{NBR}$ y partes oficiales):**
   - La razón `env_ha / s2_ha` varió entre **`1,414×`** (`EVT-20251228-4003S-7095W-0bb944cf`) y **`33,627×`** (`Arroyo Centinela` por nubes en una fracción de la escena post-fuego), y frente a hectáreas oficiales entre **`0,713×`** (`Confluencia`) y **`7,454×`** (`Bustamante`).
   - Esto confirma empíricamente que **`thermal_detection_envelope_not_burned_area` NO puede usarse como área quemada** (requiere Phase 3).
5. **Severidad:** El $\Delta\text{NBR}$ `p90` dentro de los incendios confirmados validó cicatrices moderadas-altas ($\Delta\text{NBR} \ge 0.27$), mientras el mapeo calibrado de severidad queda reservado para **Phase 3**.

---

## 3. Matriz por Estrato, Tasa de Verificabilidad e Hipótesis (H1, H2, H3)

- **Tasa de verificabilidad global:** **`35 / 38 = 92,11%`** (supera ampliamente el umbral mínimo de `50%` del criterio de detención).
- **Precisión condicional de incendio en estratos predichos (`probable_wildfire + suspected_wildfire`):** **`20 / 23 = 86,96%`** (IC Wilson 95%: **`[0,6787, 0,9546]`**). Los `3` falsos positivos en esos estratos corresponden íntegramente al **Vertedero Municipal de Bariloche**.

| Estrato (`v1.1.1`) | Total | Verificables | `wildfire` | `volcanic` | `landfill_urban` | `unverifiable` / `inconclusive` |
|---|---:|---:|---:|---:|---:|---:|
| **`probable_wildfire >= 10` det.** | 16 | 16 | **16** | 0 | 0 | 0 |
| **`probable_wildfire < 10` det.** | 3 | 3 | **1** | 0 | **2** *(Bariloche)* | 0 |
| **`volcanic_or_persistent_source`** | 5 | 5 | 0 | **5** *(Villarrica)* | 0 | 0 |
| **`suspected_wildfire`** | 6 | 4 | **3** | 0 | **1** *(Bariloche)* | 2 |
| **`thermal_detection` (1 det.)** | 5 | 4 | **3** | 0 | **1** *(Bariloche)* | 1 |
| **`unclassified` / `other_thermal_anomaly`** | 3 | 3 | **2** | 0 | **1** *(Bariloche)* | 0 |
| **Total** | **38** | **35** | **25** | **5** | **5** | **3** |

### Evaluación de Hipótesis Pre-registradas
- **H1 (`>= 85%` de `probable_wildfire >= 10` det. son incendios reales):** **APROBADA — `16 / 16 = 100,0%`** (IC Wilson 95%: `[0,8064, 1,0000]`). Incluye `EVT-20260220-4317S-7166W-e9bdebdb` (Esquel/Trevelin, 26 det., cicatriz S2 confirmada de **`30,92 ha`**) y `EVT-20260110-4233S-7181W-0db19b30` (Lago Puelo, 14 det., cicatriz S2 **`7,2 ha`**).
- **H2 (`100%` de `volcanic_or_persistent_source` de Villarrica corresponden a actividad volcánica):** **APROBADA — `5 / 5 = 100,0%`**.
- **H3 (`<= 2` det. cerca de localidades tienen tasa significativa de no-incendio):** **OBSERVADA — `3 / 3 = 100,0%`** de los verificables en ese subconjunto (`6` totales, `3` no verificables) correspondieron a `landfill_urban` (Vertedero Bariloche), validando mantenerlos como `unverified` hasta incorporar capas territoriales en Phase 4.

---

## 4. Verificación de Ingeniería (`humo_v1_3_0` y Tests)

- **Migración `003_external_evidence.sql` + CLI `attach-external-evidence`:** `38` eventos actualizados (`47` registros adjuntados) en `humo_v1_3_0` (`25` `externally_confirmed_wildfire`, `5` `volcanic_or_persistent_source`, `5` `other_thermal_anomaly`, `18` `probable_wildfire`, `22` `suspected_wildfire`, `67` `thermal_detection`).
- **Suite completa (`pytest -v` contra `humo_v1_3_0`):** **`43 passed, 0 failed, 0 skipped in 54.97s`**.

---

## 5. Evaluación de Gates y Dictamen Final

- **Engineering Gate:** **APROBADO (PASS)** — Esquema `external_evidence`, `ExternalEvidenceRecord` con rechazo de agencia/ID vacíos, CLI `attach-external-evidence`, persistencia tras re-corridas del pipeline y `43/43` tests aprobados.
- **Scientific Gate:** **APROBADO CON CONDICIONES (PASS WITH DOCUMENTED SCOPE)** — `35/38` (`92,11%`) eventos verificados independientemente; `H1` (`100%`) y `H2` (`100%`) superadas; hallazgo cuantitativo de falso positivo periurbano (Vertedero Bariloche) y brecha `1,4×–33,6×` entre envolvente térmica y cicatriz S2. Se mantiene la restricción de que `112` eventos fuera de la muestra conservan estado `unverified` y ninguna envolvente térmica debe mostrarse como área quemada.
- **Product Gate:** **N/A (Habilita Phase 7A con restricciones epistémicas)** — La plataforma puede mostrar `externally_confirmed_wildfire` únicamente para eventos con `ExternalEvidenceRecord` verificado y debe etiquetar los demás como anomalías térmicas / `probable_wildfire` no verificadas.

**Dictamen Global: `GO` (habilita Phase 2, Phase 3, Phase 4 y Phase 7A previa autorización explícita del usuario)**, con la condición obligatoria de incorporar la capa de vertederos/infraestructura urbana en **Phase 4** y la cuantificación dNBR en **Phase 3**.
