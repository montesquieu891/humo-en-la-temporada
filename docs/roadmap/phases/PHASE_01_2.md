# Phase 1.2 — Independent Verification (`v1.1.0`)

| Gate | Estado objetivo | Criterio clave |
|---|---|---|
| **Engineering Gate** | Bloqueante | 0 regresiones, invariantes temporales/espaciales probadas bajo estrés adversario. |
| **Scientific Gate** | Bloqueante | Parámetros de asociación, `linear_sum_assignment` y `MultiPolygon` validados sin sesgos ocultos. |
| **Product Gate** | N/A | Fase interna de verificación técnica y metodológica. |

---

## 1. Objetivo
Auditar de forma independiente y adversaria la versión `v1.1.0` (`humo_platform` + `humo_v1_1_0` + `data/platform/derived/v1.1.0/`) para intentar refutar las correcciones de Phase 1.1 y verificar ausencia de regresiones.

## 2. Problema que resuelve
Evita el sesgo de auto-validación: las correcciones de Phase 1.1 fueron probadas por la misma fase que las implementó y requieren escrutinio independiente antes de cargar datos externos.

## 3. Justificación científica
Un algoritmo de clustering o reconciliación puede pasar pruebas unitarias y aun así introducir nuevos sesgos (p. ej. sensibilidad del gating por detección o impacto de eliminar `is_static` fuera de Villarrica).

## 4. Justificación de producto
Garantiza que la base sobre la que se construirá validación externa y futuras capas no requiera retrabajo estructural.

## 5. Alcance
Auditoría de código `v1.1.0`, análisis de sensibilidad paramétrica sobre `v1.1.0`, pruebas adversarias sobre `deduplicator.py`, `associator.py`, `classifier.py`, `geo.py`, verificación de migración `001 → 002`, y revisión de `v1.0.0 vs v1.1.0`.

## 6. Fuera de alcance
Modificar código de producción, incorporar nuevas fuentes de datos, construir UI/API o validar contra fuentes externas (corresponde a Phase 1.3).

## 7. Dependencias
Phase 1.1 (`v1.1.0`) completada; snapshot congelado en Git (`RM-001`).

## 8. Fuentes de datos
CSVs históricos `data/raw/firms_crudo_sp*.csv`, piloto multisensor `data/platform/raw/multisensor_pilot_2025/`, derivados `v1.0.0` y `v1.1.0`, bases `humo` y `humo_v1_1_0` (solo lectura).

## 9. Disponibilidad y licencias
100% disponible localmente en el repositorio.

## 10. Arquitectura
Ejecución aislada exclusivamente en `audit/phase_1_2/` usando bases SQLite temporales o clones de prueba, sin mutar `humo` ni `humo_v1_1_0`.

## 11. Modelo de datos
Verificación de esquema `002_v1_1_0_hardening.sql` (6 tablas, `MultiPolygon`, `external_confirmation_status`, `pre_merge_*`).

## 12. Componentes que deben desarrollarse
Scripts de estrés adversario y análisis de sensibilidad en `audit/phase_1_2/` (ninguno en `humo_platform/`).

## 13. Riesgos
Detectar regresiones en casos reales no cubiertos por los 26 tests actuales (p. ej. eventos fuera de Villarrica al eliminar `is_static != ev.is_static`, o falsos negativos en reconciliación `NRT↔SP` con `>120 s` de desfase).

## 14. Hipótesis que deben validarse
- H1: Eliminar `ev.is_static != is_static` no fusionó indebidamente fuentes industriales/estáticas con incendios reales fuera de Villarrica.
- H2: La reconciliación 1:1 `linear_sum_assignment` conserva todos los píxeles válidos en frentes densos NRT reales.
- H3: El gating por detección individual mejora la separación física respecto a `v1.0.0` sin fragmentar frentes activos continuos.

## 15. Experimentos
Re-ejecutar matriz A–J de `audit/phase_1/` contra `v1.1.0`; barrido de sensibilidad (`base_assoc_km`, `max_gap_hours`, `overpass_gap_minutes`) sobre `17.672` detecciones; prueba de estrés de llegadas tardías multi-paso y migración incremental sobre `humo` clonado.

## 16. Tests
Suite adversaria independiente en `audit/phase_1_2/tests/` cubriendo casos límite extremos (`ANTIMERIDIAN`, `NaN`, `FRP=0`, `NRT` con >2 sensores simultáneos).

## 17. Métricas
Tasa de reproducción de invariantes (`100%`), estabilidad de `event_id` bajo permutaciones paramétricas, paridad geométrica (`<0,5%`), `0` FKs colgantes y `0` doble conteo.

## 18. Criterios de aceptación
`0` hallazgos Críticos abiertos en `v1.1.0`; todos los experimentos A–J explicados o aprobados; dictamen formal `GO` hacia Phase 1.3.

## 19. Entregables
Directorio `audit/phase_1_2/` con `VERIFICATION_REPORT.md`, `SENSITIVITY_V1_1.md`, `FINDINGS_REGISTER.md` y `FINAL_VERDICT.md`.

## 20. Criterios de detención
Si se descubre un error Crítico en `v1.1.0` (p. ej. corrupción de linaje o fuga semántica), detener avance a Phase 1.3 y abrir remediación `v1.1.1`.

## 21. Estimación de esfuerzo
2–3 días de ingeniería/auditoría.

## 22. Dependencias de fases posteriores
Bloquea directamente **Phase 1.3** (y por transitividad Phases 2–9).
