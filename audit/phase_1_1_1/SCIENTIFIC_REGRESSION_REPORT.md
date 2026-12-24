# Informe de Regresión Científica y Riesgos Espaciales (`SCIENTIFIC_REGRESSION_REPORT.md`)

**Evidencia primaria:** [`pytest_v1_1_1_full.txt`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_1_1/outputs/pytest_v1_1_1_full.txt), [`phase12_adversarial_post_fix.txt`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_1_1/outputs/phase12_adversarial_post_fix.txt), [`ver006_spatial_analysis.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_1_1/outputs/ver006_spatial_analysis.json).

---

## 1. `VER-004` — Desambiguación Volcánica sin Regla de Proximidad Ciega

- **Persistencia volcánica (SP y NRT):** Las detecciones en el edificio del Volcán Villarrica (`<= 3,0 km`) se clasifican coherentemente como `volcanic_or_persistent_source` tanto en SP como en NRT (`5/5` eventos históricos preservados).
- **Incendio independiente próximo o en expansión hacia el volcán:** Los eventos anclados en el cráter ya no absorben ni fusionan detecciones no volcánicas (`source_class != "active_volcano"`) fuera de `edifice_radius_km`. El incendio cercano queda separado como `probable_wildfire` con `external_confirmation_status = "unverified"` y la bandera `"proximity_to_cataloged_volcano_requires_verification"`.
- **Señales mixtas en un mismo cluster:** Cuando coexisten detecciones volcánicas y `>= 2` detecciones no volcánicas fuera del edificio sin mayoría estática o excediendo `caution_radius_km`, `classifier.py` asigna `unclassified` (`R3B_MIXED_VOLCANIC_AND_NON_VOLCANIC_AMBIGUOUS`) y `"mixed_volcanic_and_vegetation_thermal_signal"`.
- **Limitación residual:** Un foco exclusivamente dentro de `<= 2,0 km` del cráter sin reporte externo sigue siendo indistinguible por termometría FIRMS únicamente y requiere verificación en Phase 1.3 (Sentinel-2 / SERNAGEOMIN).

---

## 2. `VER-006` — Caracterización Espacial sin Ajuste Arbitrario de Umbrales

Se mantuvo intacto `base_assoc_km = 3.5` y se inventariaron las anomalías sobre los `142` eventos canónicos históricos:
- **Eventos extensos (`diag_bbox >= 8 km`):** `10` eventos totales:
  - `5` mega-incendios multi-semana (`24,77 – 59,20 km` de diagonal, `721 – 4.981` detecciones, `480 – 1.378 h`) que requieren perímetros Sentinel-2 / SNMF en Phase 1.3/3 para validar continuidad real.
  - `5` cadenas intermedias (`11,69 – 18,80 km`, `229 – 700` detecciones) susceptibles de puenteo *single-linkage*.
- **Eventos periurbanos (`<= 6 km` de localidades de referencia):** `35` eventos totales:
  - `10` eventos recurrentes en el foco sur de Bariloche (`-41,17°, -71,35°`), compatibles con fuente persistente periurbana/vertedero no catalogada.
  - Eventos de muy bajo FRP (`< 2 MW`, `<= 2` det., ej. El Hoyo `1,67 MW`, Bariloche `1,60 MW`) clasificados como potenciales falsos positivos o quemas antrópicas menores.
  - **Decisión:** No improvisar máscaras urbanas heurísticas; resolver mediante capas territoriales oficiales en **Phase 4** y validación externa en **Phase 1.3**.

---

## 3. Suite de Regresión Completa y Contra-prueba Post-Fix

- **Suite principal (`tests/` contra PostGIS `humo_v1_1_1`):** **`39 passed, 0 failed, 0 skipped in 53.94s`** (incluye los 13 nuevos tests de `test_hotfix_v1_1_1.py` más los 26 tests previos de Phase 1.1).
- **Suite adversarial de Phase 1.2 (`audit/phase_1_2/tests/test_adversarial_v1_1.py`):** **`5 failed in 6.04s`** — todas las aserciones que verificaban presencia de bugs (`VER-001` a `VER-005`) ahora fallan porque los defectos fueron corregidos.
