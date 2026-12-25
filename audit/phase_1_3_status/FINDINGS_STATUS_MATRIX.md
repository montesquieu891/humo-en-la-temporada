# Matriz de hallazgos IA-001 a IA-010

"Verificación independiente" significa comprobado en esta evaluación con código o datos propios, no solo con los tests del proyecto. El cierre formal corresponde a la segunda auditoría. Rutas de código relativas a `humo_platform/`.

| ID | Severidad | Problema | Estado | Implementación | Evidencia | Verificación independiente | Riesgo residual |
|---|---|---|---|---|---|---|---|
| IA-001 | Critical | dNBR con valores imposibles | **Resolved** | `validation/s2_radiometry.py:26-68`; `validation/s2_dnbr.py:259-377` | dNBR entre −1,29 y 1,42; áreas comparables con ESA | **Sí:** 21 eventos con el producto ESA; 78/78 re-ejecutados | Umbral del offset con margen chico; una rama sin probar con datos reales; `f1101203` difiere 12 % |
| IA-002 | Critical | MCD64A1 fallaba con 403 y se informaba "no detectado" | **Resolved** | `validation/mcd64a1.py:46-75` y `93-165` | 71 leídos, 7 sin producto | **Sí:** lector propio 71/71; errores simulados | Resolución de 500 m: no detecta incendios chicos |
| IA-003 | High | H3 con corte de 6 km puesto después de ver los datos | **Resolved** | `validation/metrics.py:153-158` | Sin corte ni marcas de aprobado; H1–H3 exploratorias | **Sí:** métricas recalculadas | Ninguna hipótesis quedó probada. Los documentos generales siguen citando los 100 % |
| IA-004 | High | 19/19 registros oficiales con URL genérica y campos satelitales | **Partially resolved** | `engine/evidence_policy.py:42-65`; `migrations/004…sql:56-66` | 14 eventos con documento; 5 sin ninguno | **Sí:** 40 URLs abiertas; cifras buscadas en cada texto | Prensa sin copia; cifra errónea en Arroyo Cretón; una portada marcada como válida pasa el control; independencia autodeclarada |
| IA-005 | High | Muestra elegida a mano y sitios repetidos | **Partially resolved** | `validation/sampling.py:19-59`; `validation/metrics.py:40-69` | 40 eventos al azar; intervalos por sitio | **Sí:** sorteo repetido, idéntico | 13 de 18 predichos sin etiqueta; ningún evento volcánico ni `probable` de 10 o más detecciones en la muestra nueva; sin prueba externa de que el protocolo fuera previo |
| IA-006 | High | Una confirmación tapaba una refutación | **Resolved** | `engine/evidence_policy.py:82-115`; `engine/classifier.py:172` y `212-224` | `conflicting` explícito e historial | **Sí:** casos propios; al sabotear la regla fallan 7 tests | El reemplazo de registros puede cerrar un conflicto sin revisión |
| IA-007 | Medium | Escena elegida por nubosidad; resolución variable | **Resolved** | `validation/s2_dnbr.py:157-235` | Escena más cercana; medianas de 6 días antes y 5 después; 20 m fijos | **Sí:** re-ejecución en vivo | 20 de 78 estados cambian con la máscara o la fecha; hasta 40 días de distancia |
| IA-008 | Medium | Rango envolvente/superficie mal informado | **Resolved** | `audit/phase_1_3_1/scripts/render_tables.py` | De 1,84 a 27,81 en la muestra original | **Sí:** recalculado desde los datos | `PROJECT_STATE.md` conserva el rango viejo |
| IA-009 | Medium | Falsos positivos repetidos en el vertedero de Bariloche | **Open** | Sin regla; depende de Phase 4 | 10 eventos a 2 km o menos: 3 refutados, 1 en conflicto, 6 sin verificar | **Sí:** distancias calculadas | 3 de esos 10 siguen como `suspected_wildfire` (uno en conflicto y dos sin verificar) |
| IA-010 | Low | Sin exportación `v1.3.0`; PostgreSQL sin auditar | **Partially resolved** | `data/platform/derived/v1.3.1`; base `humo_v1_3_0` | v1.3.1 exportada; base v1.3.0 legible | **Sí:** bases consultadas en solo lectura | La exportación `v1.3.0` sigue sin existir; su estado depende de una base local |

## Hallazgos que abrió la remediación

| ID | Severidad | Tema | Estado |
|---|---|---|---|
| N-01 | High | El recorte recomendado por la auditoría es incorrecto | Confirmado aquí con ESA. Debe resolverlo la segunda auditoría |
| N-02 | High | Pérdida de historial al migrar | Resolved: 220 registros y 220 en el historial |
| N-03 | Medium | Marcas nuevas activadas por datos viejos | Resolved, con test |
| N-04 | Medium | La evidencia de un evento fusionado no pasa al canónico | Open; hoy afecta a 0 eventos según la remediación |
| N-05 | Medium | 20/78 estados sensibles a máscara o fecha | Open |
| N-06 | Medium | MCD64A1/Sentinel-2 entre 0,77 y 12,68 | Open |
| N-07 | Low | Tolerancias de 3 y 5 km fijadas después de ver los datos | Open |

## Hallazgos nuevos de esta evaluación

| ID | Severidad | Hallazgo | Evidencia |
|---|---|---|---|
| ST-01 | High | No se evaluaron los criterios de aceptación y de detención de la fase | `PHASE_01_3.md` §18 y §20; ver [GATE_ASSESSMENT.md](GATE_ASSESSMENT.md) |
| ST-02 | High | La documentación general presenta como validado un resultado refutado, y es pública | `PROJECT_STATE.md`, `DECISION_LOG.md:15`, `ADR.md:81` |
| ST-03 | Medium | Un conflicto puede cerrarse por reemplazo sin control | `evidence_policy.py:82-87`; `migrations/004…sql:66` |
| ST-04 | Medium | La prensa citada no puede verificarse a futuro | 22 de 23 hashes ya no coinciden |
| ST-05 | Medium | El comando de reconstrucción documentado falla | `REPRODUCIBILITY_REPORT.md:59`; `storage/geoparquet.py:55` |
| ST-06 | Low | 635 ha atribuidas a un parte que dice 650,77 | `build_evidence_register.py:80`; `snmf_20240302.pdf` |
| ST-07 | Low | Un test exige una base llamada `humo` con datos v1.0.0 y no está documentado | `tests/test_hotfix_v1_1_1.py:155` |
| ST-08 | Low | Cobertura conjunta mínima de 0,45 no indicada en el protocolo | `s2_dnbr.py:259-296`; afecta a `b73fb200` (0,598) |
