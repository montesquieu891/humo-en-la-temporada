# Remediación de Sentinel-2 dNBR (`v1.3.1`)

**Hallazgos:** IA-001 (Critical), IA-007, IA-008 · **Código:** `humo_platform/validation/s2_radiometry.py`, `s2_dnbr.py`

## 1. Conclusión

1. El defecto era real, pero **la causa no es la que indicó la auditoría**. No faltaba un `clip`: el offset radiométrico se restaba **dos veces**.
2. Los valores físicamente imposibles desaparecieron: 0 % de píxeles con |dNBR| > 2 en los 78 eventos reprocesados.
3. De las 25 confirmaciones Sentinel-2 de Phase 1.3 se mantienen 20 como superficie quemada, 5 se pierden y aparecen 3 nuevas.
4. Ninguna detección de cicatriz confirma un incendio por sí sola: apoya la hipótesis *superficie quemada*. **La ausencia de cicatriz nunca se lee como ausencia de fuego.**

## 2. Causa raíz (verificada)

Desde el *processing baseline* 04.00, ESA guarda `DN = 10 000 × reflectancia + 1000`. Los COG de Earth Search v1 ya traen restados
esos 1000 DN, pero sus metadatos STAC siguen publicando `offset = -0.1`. Phase 1.3 creyó en el metadato y volvió a restar 0,1.
Las superficies oscuras quedaron con reflectancia negativa y el denominador del NBR cerca de cero.

Evidencia: comparación píxel a píxel contra el producto ESA sin modificar (Planetary Computer).

| Escenas | Total | Offset ya aplicado | Indeterminadas | Sin contraparte | **Sin aplicar** |
|---|---|---|---|---|---|
| Phase 1.3 | 64 | 49 | 13 | 2 | **0** |
| `v1.3.1` | 256 | 202 | 47 | 7 | **0** |

*Indeterminada* = la contraparte es otro reproceso (diferencia mediana de 961 a 1045 DN, compatible con 1000 pero no exacta) o no tiene píxeles válidos.
El indicador `earthsearch:boa_offset_applied` tampoco es fiable: vale `False` en 25 escenas de `v1.3.1` que sí lo tienen aplicado.

**Consecuencia para la auditoría:** acotar a [0, 1], como recomendó, oculta el síntoma y conserva el error de 0,1. Sus valores
recalculados (11,40; 0,72 y 132,94 ha) tampoco son correctos. El informe de auditoría no se modificó; se deja la discrepancia para que la segunda auditoría la verifique.

## 3. Correcciones

| Tema | Antes | Ahora |
|---|---|---|
| Offset | metadato STAC | inferido de los píxeles de B12 de cada escena; si no se resuelve, la escena no se usa. Se guarda *baseline*, flag, offset STAC y estado |
| Píxeles inválidos | ninguno | `no_data`, reflectancia ≤ 0 (incluye el piso DN = 1) y > 1 pasan a `NaN` y se cuentan por causa |
| Rango | sin control | **sin clipping**: con ambas bandas en (0, 1], NBR queda en (−1, 1) por construcción |
| Resolución | variable (`max_dim = 768`) | 20 m fijos en UTM, vecino más cercano |
| Escenas | la menos nublada en 45 días | la más cercana en el tiempo con ≥ 60 % útil dentro de la envolvente |
| Nubes | porcentaje de la escena | SCL {4, 5, 7} local; sensibilidad con {4, 5} y {2, 4, 5, 7} |
| Falsas cicatrices | sin control | contraste con anillo 2–4 km, placebo espacial y atribución a otros eventos |

En los píxeles evaluados: 7 194 638 válidos, 59 806 no positivos (0,8 %), 112 mayores que 1.
**Los umbrales dNBR de Phase 1.3 no se tocaron**; las condiciones nuevas solo pueden restar confirmaciones.

## 4. Efecto aislado de la radiometría

Se ejecutó el código original de Phase 1.3 con sus mismas escenas, cambiando solo el offset. Con el offset erróneo reproduce los 38 resultados publicados.

| Estado con código v1.3 → mismo código, mismas escenas, solo radiometría corregida | Eventos |
|---|---|
| confirmed → confirmed | 20 |
| inconclusive → inconclusive | 8 |
| inconclusive → refuted | 4 |
| confirmed → inconclusive | 3 |
| confirmed → refuted | 2 |
| refuted → confirmed | 1 |

En un caso (Villarrica, `…e01d719f`) la radiometría corregida **con el método viejo** habría confirmado 9 ha de "cicatriz" sobre un volcán.
Por eso no alcanzaba con corregir el offset: hicieron falta las máscaras y los controles.

## 5. Resultados: 38 eventos originales

| Evento | v1.3: estado | v1.3 (ha) | v1.3.1: estado | v1.3.1 (ha) | Rango sensibilidad (ha) | p placebo | MCD64A1 (ha) |
|---|---|---|---|---|---|---|---|
| `20231103…e01d719f` | refuted | 0,00 | `insufficient_clear_observations` | — | — | — | 0,00 |
| `20231121…2fd892d7` | inconclusive | — | `insufficient_clear_observations` | — | — | — | 0,00 |
| `20240103…dcd989a5` | inconclusive | 0,00 | `no_scar_detected` | 0,00 | 0,00 – 0,00 | 0,06 | 0,00 |
| `20240126…cef0c04d` | confirmed | 176,92 | `burn_scar_detected` | 3 152,96 | 3 125,68 – 4 695,24 | — | 6 632,95 |
| `20240130…6054757d` | confirmed | 495,00 | `burn_scar_detected` | 322,64 | 321,88 – 517,68 | — | 1 073,29 |
| `20240205…f1101203` | confirmed | 110,96 | `burn_scar_detected` | 218,48 | 190,96 – 359,88 | — | 472,25 |
| `20240211…7cead8ac` | confirmed | 1,32 | `no_scar_detected` | 0,52 | 0,36 – 0,52 | 0,01 | 0,00 |
| `20240225…51052303` | confirmed | 1,36 | `burn_scar_detected` | 1,92 | 1,88 – 3,60 | 0,01 | 0,00 |
| `20240409…a2269751` | confirmed | 5,36 | `burn_scar_detected` | 1,28 | 1,04 – 1,68 | 0,01 | 0,00 |
| `20240501…ec7f1a5f` | inconclusive | — | `insufficient_clear_observations` | — | — | — | 0,00 |
| `20240510…0a51b2b1` | inconclusive | — | `insufficient_clear_observations` | — | — | — | 0,00 |
| `20240723…8ec5f229` | inconclusive | — | `insufficient_clear_observations` | — | — | — | sin producto |
| `20241009…ae3b51f7` | confirmed | 1,44 | `burn_scar_detected` | 1,44 | 1,04 – 7,84 | 0,04 | 0,00 |
| `20241030…bf6fcdfc` | confirmed | 5,00 | `burn_scar_detected` | 2,52 | 2,52 – 3,04 | 0,02 | 0,00 |
| `20241209…ee7543ca` | confirmed | 1,44 | `no_scar_detected` | 0,00 | 0,00 – 0,00 | — | 0,00 |
| `20241226…bfc18728` | confirmed | 2 578,15 | `burn_scar_detected` | 8 347,80 | 5 985,36 – 9 806,80 | — | 8 994,20 |
| `20241231…242f3664` | confirmed | 1,84 | `no_scar_detected` | 0,52 | 0,48 – 0,56 | 0,03 | 0,00 |
| `20250115…64420528` | confirmed | 857,21 | `burn_scar_detected` | 1 040,72 | 845,64 – 1 619,20 | — | 3 112,55 |
| `20250126…f9936910` | confirmed | 33,40 | `burn_scar_detected` | 7,80 | 1,76 – 10,72 | 0,02 | 0,00 |
| `20250130…ab947cc0` | confirmed | 6 424,57 | `burn_scar_detected` | 11 808,12 | 11 765,56 – 13 646,76 | — | 20 328,18 |
| `20250131…bdd48865` | confirmed | 741,63 | `burn_scar_detected` | 1 123,28 | 1 107,16 – 1 829,76 | — | 2 683,23 |
| `20250208…67b83d2d` | confirmed | 9,08 | `burn_scar_ambiguous_attribution` | 7,40 | 7,40 – 12,40 | 0,01 | 0,00 |
| `20250216…36dd5f06` | confirmed | 1 805,57 | `burn_scar_detected` | 1 377,72 | 1 313,60 – 2 175,24 | — | 3 670,66 |
| `20250220…0cf79300` | confirmed | 950,21 | `burn_scar_detected` | 832,76 | 690,92 – 980,52 | — | 643,98 |
| `20250224…554ef591` | confirmed | 447,96 | `burn_scar_detected` | 82,92 | 82,92 – 141,00 | — | 1 051,83 |
| `20250904…82324f9f` | inconclusive | — | `burn_scar_detected` | 2,28 | 0,20 – 7,88 | 0,02 | sin producto |
| `20251001…565b995f` | inconclusive | 0,52 | `no_scar_detected` | 0,00 | 0,00 – 0,00 | 0,27 | sin producto |
| `20251118…b73fb200` | confirmed | 127,40 | `burn_scar_detected` | 99,60 | 81,60 – 188,24 | — | 0,00 |
| `20251203…3c703888` | confirmed | 2 815,96 | `burn_scar_detected` | 1 777,28 | 1 548,68 – 2 245,04 | — | 1 738,74 |
| `20251228…0bb944cf` | confirmed | 83,32 | `burn_scar_detected` | 63,56 | 40,76 – 121,04 | 0,02 | 279,06 |
| `20260104…eda238b8` | inconclusive | — | `burn_scar_detected` | 21 357,92 | 19 441,80 – 27 807,56 | — | 39 604,53 |
| `20260104…7d8454ec` | inconclusive | — | `no_scar_detected` | 0,88 | 0,88 – 13,28 | 0,05 | 0,00 |
| `20260105…823eb9a2` | inconclusive | — | `burn_scar_detected` | 18 217,12 | 15 495,00 – 21 441,92 | — | 28 764,26 |
| `20260107…abdb8535` | inconclusive | 0,64 | `no_scar_detected` | 0,00 | 0,00 – 0,08 | 0,03 | 0,00 |
| `20260110…0db19b30` | confirmed | 7,20 | `burn_scar_detected` | 53,04 | 48,36 – 54,44 | 0,03 | 0,00 |
| `20260205…8d87360a` | confirmed | 201,60 | `burn_scar_detected` | 171,04 | 165,92 – 217,20 | — | 150,26 |
| `20260220…e9bdebdb` | confirmed | 30,92 | `scar_signal_not_robust` | 45,64 | 42,68 – 49,40 | — | 0,00 |
| `20260226…689269a9` | inconclusive | 0,56 | `no_scar_detected` | 0,00 | 0,00 – 0,00 | 0,01 | 0,00 |

*Sensibilidad* = mínimo y máximo de hectáreas al cambiar máscara, escena previa, escena posterior y margen de 500 m.

## 6. Los dos eventos críticos

**`EVT-20260220-4317S-7166W-e9bdebdb`** — de `confirmed` (30,92 ha) a `scar_signal_not_robust`.
- Phase 1.3 usó una escena 43 días posterior; ahora son 18/02 y 05/03/2026 (2 días antes, 8 después).
- 34,6 % de píxeles con |dNBR| > 2 según la auditoría; ahora 0 % (rango −0,42 a 1,19; p90 = 0,23).
- Hay 45,64 ha sobre el umbral, estables entre 42,68 y 49,40. Cubren el 9,05 % de la envolvente frente a 0,02 % del anillo.
- Solo hubo 10 placebos válidos (el protocolo pide 19) y la regla alternativa exige 10 % de cobertura. **No la cumple por un punto y no se movió el umbral.**
- La señal es fuerte, pero el protocolo la deja sin concluir. El incendio está confirmado **por documento** (La Tapera / Población Burgos), no por Sentinel-2.

**`EVT-20240225-4183S-7122W-51052303`** — de `confirmed` (1,36 ha) a `burn_scar_detected` (1,92 ha).
- Escenas 19/02 y 29/02/2024; 100 % de píxeles válidos; rango −0,05 a 0,95.
- 0 de 99 placebos igualan la señal (p = 0,01). Estable entre 1,88 y 1,96 ha (3,60 con margen de 500 m).
- La auditoría la daba por perdida (0,72 ha) por aplicar `clip` sobre el doble offset. Coincide con el incendio *Antilef* del SNMF (5 ha, 25/02/2024).

## 7. Muestra prospectiva (40 eventos)

| Evento | v1.3: estado | v1.3 (ha) | v1.3.1: estado | v1.3.1 (ha) | Rango sensibilidad (ha) | p placebo | MCD64A1 (ha) |
|---|---|---|---|---|---|---|---|
| `20231207…f561d5c9` | — | — | `no_scar_detected` | 0,00 | 0,00 – 0,00 | 0,40 | 0,00 |
| `20231214…e83346c8` | — | — | `scar_signal_not_robust` | 3,52 | 3,52 – 24,36 | 0,39 | 0,00 |
| `20231225…7b2b7dac` | — | — | `burn_scar_detected` | 2,28 | 0,64 – 2,76 | 0,03 | 0,00 |
| `20240103…9704d7cd` | — | — | `no_scar_detected` | 0,20 | 0,16 – 0,28 | 0,05 | 0,00 |
| `20240108…3ade8e0a` | — | — | `no_scar_detected` | 0,40 | 0,24 – 0,60 | 0,01 | 0,00 |
| `20240113…e8eb0b23` | — | — | `no_scar_detected` | 0,00 | 0,00 – 0,04 | 0,06 | 0,00 |
| `20240130…d24679b4` | — | — | `no_scar_detected` | 0,00 | 0,00 – 0,00 | 0,31 | 0,00 |
| `20240331…eb7610c9` | — | — | `no_scar_detected` | 0,00 | 0,00 – 0,16 | 1,00 | 0,00 |
| `20240419…5191a5ac` | — | — | `no_scar_detected` | 0,08 | 0,08 – 0,12 | 0,02 | 0,00 |
| `20240807…04f68875` | — | — | `no_scar_detected` | 0,76 | 0,00 – 12,68 | 0,37 | 0,00 |
| `20240823…533df1b0` | — | — | `burn_scar_detected` | 1,76 | 1,76 – 4,60 | 0,01 | 0,00 |
| `20240910…99b7df5d` | — | — | `no_scar_detected` | 0,00 | 0,00 – 0,00 | 0,08 | 0,00 |
| `20241008…4a191cb1` | — | — | `no_scar_detected` | 0,08 | 0,00 – 4,44 | 0,28 | 0,00 |
| `20241030…610c4a59` | — | — | `insufficient_clear_observations` | — | — | — | 0,00 |
| `20241031…be966c31` | — | — | `no_scar_detected` | 0,04 | 0,00 – 0,12 | 0,29 | 0,00 |
| `20250105…3885d4c4` | — | — | `burn_scar_detected` | 10,80 | 4,24 – 26,20 | 0,01 | 0,00 |
| `20250209…ce2f3c54` | — | — | `no_scar_detected` | 0,00 | 0,00 – 0,00 | 1,00 | 0,00 |
| `20250210…442d569f` | — | — | `no_scar_detected` | 0,00 | 0,00 – 0,00 | 1,00 | 0,00 |
| `20250527…17d86554` | — | — | `no_scar_detected` | 0,16 | 0,04 – 0,24 | 0,16 | 0,00 |
| `20250530…61aa5030` | — | — | `no_scar_detected` | 0,00 | 0,00 – 48,80 | 0,50 | 0,00 |
| `20250617…23bed745` | — | — | `no_scar_detected` | 0,12 | 0,00 – 0,28 | 0,27 | 0,00 |
| `20250625…299a3635` | — | — | `no_scar_detected` | 0,04 | 0,04 – 0,12 | 0,28 | 0,00 |
| `20250713…3360c6c6` | — | — | `no_scar_detected` | 0,00 | 0,00 – 0,20 | 0,09 | 0,00 |
| `20250904…b9e60195` | — | — | `insufficient_clear_observations` | — | — | — | sin producto |
| `20250906…ff1aa10d` | — | — | `insufficient_clear_observations` | — | — | — | sin producto |
| `20250921…76e170bf` | — | — | `no_scar_detected` | 0,00 | 0,00 – 0,00 | 0,02 | sin producto |
| `20251008…558f508f` | — | — | `no_scar_detected` | 0,40 | 0,40 – 0,44 | 0,28 | sin producto |
| `20251028…151ff14b` | — | — | `no_scar_detected` | 0,48 | 0,08 – 0,48 | 0,01 | 0,00 |
| `20251126…5ee00c05` | — | — | `scar_signal_not_robust` | 1,04 | 0,52 – 2,28 | — | 0,00 |
| `20260103…cf648656` | — | — | `no_scar_detected` | 0,00 | 0,00 – 0,00 | 1,00 | 0,00 |
| `20260104…7fd1644f` | — | — | `burn_scar_detected` | 11,12 | 10,12 – 19,52 | 0,01 | 0,00 |
| `20260105…e3013aac` | — | — | `no_scar_detected` | 0,76 | 0,76 – 1,24 | 0,01 | 0,00 |
| `20260119…4eda2cfe` | — | — | `burn_scar_ambiguous_attribution` | 36,28 | 27,92 – 132,16 | — | 214,66 |
| `20260122…ff0a08b4` | — | — | `burn_scar_detected` | 1,52 | 1,20 – 1,68 | 0,01 | 0,00 |
| `20260202…9758d79d` | — | — | `no_scar_detected` | 0,24 | 0,00 – 3,24 | 0,08 | 0,00 |
| `20260208…520d9e26` | — | — | `burn_scar_detected` | 26,64 | 26,36 – 30,48 | — | 0,00 |
| `20260212…30eb06a5` | — | — | `no_scar_detected` | 0,00 | 0,00 – 0,08 | 0,03 | 0,00 |
| `20260222…7a8fe6bb` | — | — | `burn_scar_detected` | 4,80 | 4,80 – 12,88 | 0,01 | 0,00 |
| `20260225…5a394264` | — | — | `burn_scar_detected` | 4,00 | 3,36 – 12,24 | 0,03 | 0,00 |
| `20260303…8eed8ae3` | — | — | `no_scar_detected` | 0,00 | 0,00 – 0,20 | 1,00 | 0,00 |

## 8. Limitaciones

- 15 de las 31 detecciones tienen placebo válido. En las otras 16, casi todas grandes, no hay espacio para trasladar la envolvente y se aplica la regla de cobertura ≥ 10 %.
- 20 de 78 eventos cambian de estado con alguna variante de máscara o fecha. Están marcados y no deben citarse sin el rango.
- La superficie es la quemada **dentro de la envolvente térmica**: subestima frente al perímetro real. Razón envolvente/Sentinel-2: 1,84 a 27,70 (original) y 3,82 a 20,81 (prospectiva), que reemplaza el rango de IA-008.
- No hay perímetros de campo: las hectáreas son consistentes y reproducibles, no exactas.
- Los umbrales dNBR no están calibrados para bosque andino-patagónico ni estepa.
- El estado `scar_signal_not_robust` se agregó **después** de sellar el protocolo. Es solo un nombre: esos eventos seguían siendo `inconclusive` y ningún umbral cambió.
