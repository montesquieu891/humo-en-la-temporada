# Estado de implementación

## 1. Versión efectiva

| Pregunta | Respuesta | Evidencia |
|---|---|---|
| Versión implementada | **1.3.1** | `humo_platform/config.py`, `pyproject.toml:7`; `config_hash` `9c491f5e04c7595d` |
| Última versión reproducible | **1.3.1**, con los datos crudos locales | Reconstruida desde una base vacía: 164 eventos idénticos a `humo_v1_3_1` |
| Última versión con tag | `v1.1.1` | No hay tags `v1.3.0` ni `v1.3.1` |
| Versión en `main` | 1.1.1 | La 1.3 y la 1.3.1 viven en ramas sin fusionar |

## 2. Lo que declaran los documentos y lo que hay

| Documento | Dice | Realidad |
|---|---|---|
| `docs/roadmap/PROJECT_STATE.md` | Rama `main` en `d216d8f`, motor v1.1.x, Phase 1.3 validada con 92,11 %, H1 y H2 = 100 % | Rama de remediación, motor 1.3.1, dictamen `FAIL` |
| `docs/roadmap/DECISION_LOG.md:15` (RM-011) | Phase 1.3 "demostró 92,11 % de verificabilidad" y habilita Phases 2, 3 y 4 | El resultado fue refutado por la primera auditoría |
| `docs/roadmap/MASTER_ROADMAP.md:35-36` | Phase 1.2 "lista para iniciar"; Phase 1.3 "bloqueada" | Las dos se ejecutaron |
| `docs/platform/ADR.md:79-81` (ADR-019) | "Validación científica" con H1 y H2 = 100 % | Ídem RM-011 |
| `pyproject.toml:8` | "Phase 1.1.1" en la descripción | Versión 1.3.1 |
| `audit/phase_1_3_1/FINAL_VERDICT.md` | "No se hizo ningún commit" | Era cierto al escribirse; hoy existe `380a196` |

No hay una especificación de Phase 1.3.1 en `docs/roadmap/phases/`. Su plan está en `audit/phase_1_3_1/REMEDIATION_PLAN.md`.

## 3. Sentinel-2

| Aspecto | Estado | Comprobación |
|---|---|---|
| Corrección radiométrica | Correcta | El offset se restaba dos veces. Comparado con el producto original de ESA en 21 eventos: diferencia de unos 1.000 DN (999 a 1.006) en todas las escenas comparadas |
| Detección del offset | Funciona, con margen chico | `s2_radiometry.py:26-37`. Las 322 escenas usadas dan `already_applied`; la proporción mínima fue 0,0129 y el umbral es 0,01. El caso contrario nunca apareció con datos reales |
| Rangos físicos | Correctos | dNBR entre −1,29 y 1,42 en los 78 eventos |
| Píxeles inválidos | Tratados como faltantes, sin recortar | `s2_radiometry.py:40-68` |
| Reprocesamiento de los 38 | Completo, más 40 nuevos | Re-ejecución en vivo: estado, hectáreas y MCD64A1 iguales en 38/38 y 40/40 |
| Áreas | Reproducidas | Coinciden con ESA dentro del 1,5 % en casi todos los casos comparados. Los que se apartan más: `f1101203`, 218,48 ha publicadas y 245,36 con ESA (12 %, causa no determinada), y `a2269751`, 1,28 y 1,24 ha |

### Los dos casos pedidos

| Evento | Phase 1.3.1 | Con el producto ESA | Lectura |
|---|---|---|---|
| Esquel/Trevelin, `EVT-…e9bdebdb` | 45,64 ha, `scar_signal_not_robust` | 45,92 ha, dNBR máximo 1,19 | La corrupción numérica desapareció. La señal no supera los controles: Sentinel-2 no la confirma. El evento se sostiene por dos notas de prensa |
| `EVT-20240225-…51052303` | 1,92 ha, `burn_scar_detected`, placebo p = 0,01 | 1,92 ha, dNBR máximo 0,94 | Reproducido. Hay un parte del SNMF del mismo día (incendio Antilef). MCD64A1 no detecta quema |

La primera auditoría atribuyó el problema a la falta de un recorte de valores y propuso 11,40 y 0,72 ha. **Ese diagnóstico no se sostiene:** el recorte habría dejado un error de 0,1 en la reflectancia.

### Solidez de las 31 cicatrices

| Condición | Eventos |
|---|---:|
| Con control placebo válido | 15 |
| Estables ante máscara y fecha | 19 |
| Con ambas | **6** |
| Estables o respaldadas por MCD64A1 | 21 |

## 4. Evidencia institucional

| Aspecto | Resultado |
|---|---|
| Los 19 registros originales | 14 eventos tienen ahora documentos específicos; 5 no tienen ninguno |
| URLs | 40 distintas; todas respondieron el 25/12/2026 |
| Copias archivadas | 17 archivos oficiales, con hash correcto |
| Prensa | 23 URLs sin copia guardada. En 22 el hash ya no coincide con la página actual, así que **no puede comprobarse qué se leyó** |
| Contenido | Se buscaron los nombres y cifras en cada texto. Lo principal coincide, con la excepción de Arroyo Cretón (635 en vez de 650,77 ha) |
| Independencia de Sentinel-2 | El motor rechaza documentos con campos satelitales o marcados como solo satelitales. Esa marca la escribe quien carga el registro |
| Trazabilidad a la clasificación | Correcta: cada estado se recalcula desde los registros (78/78) |

**Confirmaciones más débiles:** diez dependen solo de prensa. Seis tienen su documento más cercano a más de 3 km del evento: `b73fb200` (4,78), `0bb944cf` (4,93), `520d9e26` (4,13), `3885d4c4` (3,87), `7d8454ec` (3,28) y `8d87360a` (3,10). El límite de 5 km se fijó después de ver los datos.

## 5. MCD64A1

| Aspecto | Resultado |
|---|---|
| Acceso y lectura | 71 de 78 eventos leídos; 127 archivos, todos correctos |
| Los otros 7 | El catálogo no tiene producto (`no_items_found`), no son errores |
| Proyección | Grilla sinusoidal nativa, sin remuestreo; rechaza otra grilla (`mcd64a1.py:93`) |
| Resultados | 16 con quema, 53 sin quema, 2 no concluyentes. Un lector propio da la misma superficie en 71/71 |
| Error distinto de ausencia | Sí. Simulados: 403 → `asset_access_denied`; 404 → `invalid_asset`; 500 y tiempo agotado → `network_error` |

## 6. Estadística

| Aspecto | Resultado |
|---|---|
| Definiciones y denominadores | Explícitos (`metrics.py:40-69`). Recalculados: iguales |
| Hipótesis | H1 a H3 figuran como exploratorias; no hay ninguna confirmada |
| Dependencia espacial | Intervalos por sitio, con radios de 2, 5 y 10 km |
| Casos inconclusos | Quedan fuera del numerador y se informan cotas |
| Prerregistro | **No demostrable:** el protocolo y los resultados entraron a Git en el mismo commit. Su hash es una declaración propia |
| Generalización | Solo la muestra aleatoria es interpretable para el catálogo, y tiene pocas etiquetas |

## 7. Gobernanza de evidencia

| Aspecto | Resultado |
|---|---|
| Estados | Cinco: confirmado, área quemada respaldada, refutado, en conflicto, sin verificar |
| Contradicciones | 20 registros a favor y 1 en contra dan `conflicting`. El evento `242f3664` está en ese estado |
| Satélite solo | No confirma incendios; da `burned_area_supported` |
| Resolución silenciosa | Bloqueada por mayoría u orden. **Abierta por reemplazo:** `superseded_by_record_id` anula un registro contrario con cualquier texto como motivo. No exige otra persona ni la misma fuente. Queda historial. Hoy: 0 de 220 registros |
| URL genérica | El motor no la detecta: una portada con las marcas en verdadero confirma. La protección depende de quien carga |
