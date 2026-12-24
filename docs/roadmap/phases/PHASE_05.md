# Phase 5 — Risk Intelligence (`5A` Descriptivo / `5B` Predictivo Calibrado)

| Gate | Estado objetivo | Criterio clave |
|---|---|---|
| **Engineering Gate** | Bloqueante | Entrenamiento/evaluación reproducible por *splits* espacio-temporales sin fuga de datos. |
| **Scientific Gate** | **Crítico / Bloqueante** | `5B` exige calibración, incertidumbre y superar baselines climatológicos/persistencia. |
| **Product Gate** | Requerido | Prohibición estricta de mostrar scores heurísticos como "probabilidad de incendio". |

---

## 1. Objetivo
Evaluar recurrencia histórica, exposición y vulnerabilidad territorial (`5A`), y desarrollar modelos predictivos calibrados de peligro/riesgo solo si superan baselines rigurosos (`5B`).

## 2. Problema que resuelve
Los gestores territoriales y aseguradoras necesitan distinguir zonas de recurrencia histórica y peligro meteorológico sin caer en mapas de "riesgo" arbitrarios sin calibración.

## 3. Justificación científica
Separa el análisis descriptivo observacional (`5A`: frecuencia histórica de quemas 2001–2026 + combustible + pendiente) de la inferencia predictiva (`5B`), exigiendo validación espacio-temporal fuera de muestra.

## 4. Justificación de producto
Sustenta suscripción de pólizas (aseguradoras), planificación de cortafuegos (forestales) y prevención estacional (defensa civil).

## 5. Alcance
- **5A (Descriptivo):** Densidad histórica de áreas quemadas (MCD64A1 + S2), exposición de interfase urbano-forestal y vulnerabilidad física (combustible/pendiente/acceso).
- **5B (Predictivo):** Modelado de probabilidad calibrada de ignición/peligro con hipótesis explícita, baselines (climatología + persistencia), calibración isotónica/Platt y cuantificación de incertidumbre.

## 6. Fuera de alcance
Simulación de comportamiento de llama en tiempo real (tipo FARSITE/Prometheus) o causalidad económica.

## 7. Dependencias
**Phase 2**, **Phase 3** y **Phase 4** aprobadas. `5B` depende de `5A`.

## 8. Fuentes de datos
MCD64A1 (2001–2026), áreas quemadas S2 (Phase 3), ERA5/WRF-SMN (Phase 2: FWI/VPD/viento), DEM (pendiente/orientación), cobertura y cercanía a rutas/localidades (Phase 4).

## 9. Disponibilidad y licencias
100% abierto (`NASA`, `Copernicus`, `IGN`, `SMN`).

## 10. Arquitectura
Pipelines reproducibles de *feature engineering* espacial en GeoParquet/COG (`spatial_block_cv` + `temporal_forward_split`) y registro de experimentos con versión de dataset y semilla fija.

## 11. Modelo de datos
Tablas `risk_recurrence_grid` (`5A`, `epistemic_level='estimation'`) y `risk_prediction_grid` (`5B`, `epistemic_level='prediction'`, `prob_calibrated`, `ci_lower`, `ci_upper`, `baseline_diff`).

## 12. Componentes que deben desarrollarse
Módulo `humo_platform/risk/` (`recurrence.py`, `exposure_index.py`, `predictive_model.py`, `calibration.py`).

## 13. Riesgos
Fuga espacial (*spatial autocorrelation leakage*) en validación cruzada aleatoria; desbalance extremo de clases (igniciones raras); sobreajuste a años anómalos (2025–2026).

## 14. Hipótesis que deben validarse
- H1 (`5A`): La recurrencia histórica + interfase + cobertura identifica el top-decil de área quemada futura mejor que densidad uniforme.
- H2 (`5B`): Un modelo calibrado con variables meteorológicas + territoriales supera en Brier Skill Score y PR-AUC al baseline climatológico en años no vistos (`leave-one-season-out`).

## 15. Experimentos
Validación cruzada por bloques espaciales (cuencas/departamentos) y temporal estricta (*leave-one-fire-season-out*: entrenar 2001–2023, evaluar 2024, 2025, 2026).

## 16. Tests
Tests de ausencia de fuga temporal/espacial en splits, suma de probabilidades calibradas, reproducibilidad exacta de predicciones y presencia obligatoria de intervalos de incertidumbre.

## 17. Métricas
Brier Score, Brier Skill Score vs climatología, PR-AUC, ECE (*Expected Calibration Error*), ganancia en decil superior de captura.

## 18. Criterios de aceptación
`5A`: 100% reproducible con metadatos de 10 campos. `5B`: `BSS > 0,10` sobre baseline climatológico en temporadas de test y `ECE < 0,05`.

## 19. Entregables
Módulo `humo_platform/risk/`, grillas GeoParquet/COG `risk_5a` y `risk_5b`, informe `RISK_MODEL_VALIDATION.md`.

## 20. Criterios de detención
Si `5B` no supera al baseline climatológico en validación *leave-one-season-out*, **no desplegar `5B`** y publicar exclusivamente `5A` (recurrencia descriptiva e índices meteorológicos estándar).

## 21. Estimación de esfuerzo
`5A`: 2 semanas; `5B`: 3–4 semanas.

## 22. Dependencias de fases posteriores
Alimenta **Phase 7B** y **Phase 8** (reportes de exposición).
