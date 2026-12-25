# Regresión (`v1.3.1`)

## 1. Suite completa

**113 pasan, 0 fallan, 0 omitidos**, con PostGIS activo (`humo_v1_3_1`). Punto de partida: 39 pasan y 4 omitidos por falta de PostGIS.
Se ejecutó un proceso por archivo; detalle en `outputs/pytest_summary.txt`.

| Archivo | Tests | |
|---|---|---|
| `test_v1_3_1_evidence_policy.py` | 40 | nuevo |
| `test_v1_3_1_validation.py` | 30 | nuevo |
| los 9 archivos previos | 43 | mismos 43 tests |

## 2. Qué cubren los nuevos

- **Contradicciones:** combinaciones a favor, en contra, satelitales y sin verificar, en todos los órdenes; mayoría que no silencia; reemplazo con motivo.
- **Documentos:** falta cualquiera de los requisitos → no cuenta; circularidad; el paquete de Phase 1.3 no confirma nada.
- **Radiometría:** offset aplicado y no aplicado dan el mismo NBR; el doble offset reproduce valores imposibles; píxeles inválidos contados y no recortados.
- **MCD64A1:** 403, 404, 500, red, archivo inválido, falla parcial, fechas, dos *tiles*, lectura de un ráster sinusoidal.
- **Estadística y muestra:** denominadores, ponderación, sitios repetidos, muestra reproducible y disjunta.
- **Artefactos:** 78 resultados físicos, hashes del archivo documental, ninguna URL firmada.
- **PostGIS:** restricciones de la migración y trazabilidad de cada evento confirmado.

## 3. Tests anteriores modificados

Tres exigían justamente el comportamiento defectuoso:

| Test | Cambio | Motivo |
|---|---|---|
| `test_external_confirmation_required_for_externally_confirmed_wildfire` | primero comprueba que un `confirmed` sin URL **no** confirma; después agrega los requisitos | IA-004 |
| `test_attach_external_evidence_sqlite_…` | los registros de ejemplo llevan ahora verificación completa; mismas aserciones | IA-004 |
| `test_postgis_external_evidence_table_populated` | se quitó `n_conf >= 15`; se exige coherencia entre clase y estado | premiaba confirmar más |

`test_validation_metrics_reproducible_on_v1_3_benchmark` solo cambió el módulo importado: sigue reproduciendo Phase 1.3.

## 4. Compatibilidad

- **Cambio de comportamiento:** `external_confirmation_status` suma `burned_area_supported` y `conflicting`. Quien consuma ese campo debe contemplarlos.
- `verify_event_s2_dnbr` y `verify_event_mcd64a1` cambiaron parámetros y salida.
- La migración 004 solo agrega; es idempotente (se ejecutó dos veces).
- Sin cambios en asociación, deduplicación ni reglas térmicas R3–R8.

## 5. Sin cobertura automática

La lectura en vivo de Earth Search y Planetary Computer se probó con la corrida real de 78 eventos, no con un test: depende de la red.
