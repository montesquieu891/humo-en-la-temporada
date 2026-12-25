# Estado de Phase 1.3 — Resumen ejecutivo

**Fecha:** 25/12/2026. **Código evaluado:** `380a196` (los commits posteriores, `6919b4a` y `3d5fdf1`, solo agregan documentos).

## Dictamen: `READY_FOR_INDEPENDENT_AUDIT`

La remediación 1.3.1 está implementada y sus resultados se reproducen. **Phase 1.3 no está aprobada científicamente:** la única auditoría independiente que existe dictaminó `FAIL` y no hay una segunda.

## Gates

| Gate | Estado |
|---|---|
| Engineering | CONDITIONAL |
| Scientific | **FAIL** |
| Data Integrity | CONDITIONAL |
| Product | NOT EVALUATED |
| Independent Audit | **FAIL** (segunda auditoría pendiente) |

Detalle en [GATE_ASSESSMENT.md](GATE_ASSESSMENT.md).

## Hallazgos de la primera auditoría

| Estado | Cantidad | IDs |
|---|---:|---|
| Resolved | 6 | IA-001, IA-002, IA-003, IA-006, IA-007, IA-008 |
| Partially resolved | 3 | IA-004, IA-005, IA-010 |
| Open | 1 | IA-009 |

La remediación declara corregidos nueve. Acá se rebajan tres. Los motivos están en la [matriz](FINDINGS_STATUS_MATRIX.md).

## Qué puede sostener HUMO hoy

| Afirmación | Evidencia |
|---|---|
| 23 de los 142 eventos canónicos tienen un documento que respalda un incendio en ese lugar y fecha | 13 con fuente primaria; 10 solo con prensa |
| 31 de los 78 eventos analizados muestran una cicatriz en Sentinel-2 según la regla usada | Recalculado en vivo: 78/78 iguales. Solo 6 de las 31 tienen control placebo válido y además no cambian con la máscara o la fecha |
| 16 de los 78 tienen superficie quemada en MCD64A1 | Leído con código propio: 71/71 iguales |
| La muestra original exageraba el respaldo satelital | 65,7 % (23/35) en la original; 21,1 % ponderado (9/38), IC 95 % 8,8 a 36,5 %, en la aleatoria |

## Qué no puede sostener

- **Una precisión del sistema.** En la muestra aleatoria, 13 de los 18 eventos clasificados como incendio no tienen etiqueta documental. La precisión real puede estar entre 27,8 % y 100 %.
- **Qué proporción de los incendios detecta.** No hay un listado independiente de incendios contra el cual medirlo.
- **Qué son los 100 eventos `unverified`.** No son falsos positivos ni incendios: no se sabe.
- **Hectáreas quemadas exactas.** MCD64A1 y Sentinel-2 difieren entre 0,77 y 12,68 veces.
- **"92,11 % de verificabilidad", "H1 = 100 %" y "H2 = 100 %".** Siguen publicadas en la documentación del proyecto y no tienen sustento.

## Problemas que la remediación no declara

1. **No evaluó los criterios de la propia fase.** La especificación pide al menos 30 eventos etiquetados con procedencia verificable: con documento hay 29. También fija un criterio de detención si no se verifica el 50 % de la muestra: en la muestra aleatoria se resuelve el 24,6 %.
2. **La documentación oficial contradice el `FAIL`.** `PROJECT_STATE.md`, `RM-011` y `ADR-019` presentan la Phase 1.3 original como validada. Desde hoy eso está en un repositorio público.
3. **Un dato mal citado.** El registro atribuye 635 ha de Arroyo Cretón al parte del 02/03/2024, que dice 650,77 ha.
4. **El comando de reconstrucción documentado falla** tal como está escrito.
5. **Un conflicto entre evidencias puede cerrarse sin control.** Alcanza con que un registro declare que reemplaza al contrario, con cualquier motivo. Hoy no se usó en ningún caso.

## Independencia de esta evaluación

No es la segunda auditoría independiente. En esta misma sesión se editaron documentos de `docs/roadmap/` y se había analizado el problema del offset antes de la remediación. Por eso las comprobaciones centrales se hicieron con código propio y contra datos externos.
