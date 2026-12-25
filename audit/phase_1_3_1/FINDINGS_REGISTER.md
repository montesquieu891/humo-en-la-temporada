# Registro de hallazgos (`v1.3.1`)

"Corregido" significa corregido y probado por quien remedió. **El cierre corresponde a la segunda auditoría.**

## A. Hallazgos de la auditoría independiente

| ID | Severidad | Evidencia | Causa raíz | Modificación | Prueba | Estado |
|---|---|---|---|---|---|---|
| IA-001 | Critical | \|dNBR\| hasta 680; 34,6 % de píxeles imposibles en `…e9bdebdb` | **offset restado dos veces**, no falta de `clip` | `s2_radiometry.py`, `s2_dnbr.py`; 78 eventos reprocesados | `test_double_offset_…`, `test_nbr_is_bounded_…`, comparación de 256 escenas | Corregido; difiere del diagnóstico de la auditoría |
| IA-002 | Critical | 37 `not_detected` con 0 archivos leídos | token rechazado (403) y excepción silenciada | `mcd64a1.py` | `test_access_errors_…`, `test_mcd_…`, 71 lecturas reales | Corregido |
| IA-003 | High | H3 100 % (3/3) | corte de 6 km posterior a los datos | `metrics.py` sin cortes ni `passed` | `test_report_has_no_pass_flags_…` | Corregido |
| IA-004 | High | 19/19 con URL genérica | referencias cargadas a mano | 19 revisadas; 36 afirmaciones verificadas; política del motor | `test_documentary_record_missing_…`, `test_evidence_register_…` | Corregido; 5 eventos sin documento |
| IA-005 | High | muestra a mano, sitios repetidos | sin diseño muestral | muestra aleatoria de 40; intervalos por sitio | `test_prospective_sample_…`, `test_repeated_events_…` | Corregido en método; diversidad insuficiente |
| IA-006 | High | `confirmed` tapaba `refuted`; flag obsoleto | prioridad fija en el clasificador | `evidence_policy.py`, `classifier.py`, migración 004 | 40 tests de política | Corregido |
| IA-007 | Medium | escena 43 días posterior | orden solo por nubosidad | escena más cercana, 20 m fijos | §3 de `SENTINEL2_REMEDIATION.md` | Corregido |
| IA-008 | Medium | rango publicado distinto del dato | transcripción manual | tablas generadas desde los datos | `render_tables.py` | Corregido |
| IA-009 | Medium | eventos repetidos en el vertedero | sin registro territorial | documentado por fecha; sin regla nueva | — | **Abierto**, depende de Phase 4 |
| IA-010 | Low | sin exportación `v1.3.0` | no se exportó | `v1.3.1` y `v1.3.1-evidence` exportados; base leída en vivo | `compare_reproduction.py` | Corregido |

## B. Hallazgos nuevos

| ID | Severidad | Evidencia | Causa raíz | Modificación | Estado |
|---|---|---|---|---|---|
| N-01 | High | el `clip` recomendado conserva 0,1 de error | la auditoría no comparó con el producto ESA | no se aplicó; documentado | Para la segunda auditoría |
| N-02 | High | al actualizar una base `v1.3.0` se perdían 19 filas originales | el historial empezaba vacío | la migración copia primero las filas previas | Corregido |
| N-03 | Medium | filas Sentinel-2 antiguas podían activar flags nuevos | no se distinguía la versión | se exige `observation_status` | Corregido, con test |
| N-04 | Medium | la evidencia de un evento fusionado no pasa al canónico | la fusión no la contempla | ninguna; hoy afecta a 0 eventos | **Abierto** |
| N-05 | Medium | 20 de 78 estados Sentinel-2 cambian con máscara o fecha | eventos chicos, señal cercana al umbral | marcados con flag y rango | **Abierto** (limitación) |
| N-06 | Medium | MCD64A1/Sentinel-2 entre 0,77 y 12,68 | resolución y envolvente térmica | se informan por separado | **Abierto** (sin perímetros de campo) |
| N-07 | Low | tolerancias de 3 y 5 km fijadas después de ver los datos | el protocolo no las definía | sensibilidad 3/5/10 km publicada | **Abierto** (desvío declarado) |

## C. Desvíos del protocolo sellado

1. Se agregó la etiqueta `scar_signal_not_robust`; ningún umbral ni postura cambió.
2. Las tolerancias documentales se definieron después (N-07).
3. La búsqueda documental no fue simétrica entre temporadas ni muestras.
