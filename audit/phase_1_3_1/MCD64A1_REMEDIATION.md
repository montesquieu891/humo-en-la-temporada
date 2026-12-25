# Remediación de MODIS MCD64A1 (`v1.3.1`)

**Hallazgo:** IA-002 (Critical) · **Código:** `humo_platform/validation/mcd64a1.py`

## 1. Conclusión

MCD64A1 ahora se lee de verdad. En Phase 1.3 ningún píxel se había leído: los 37 `not_detected` eran errores HTTP 403 ocultos.
Con la lectura corregida, 15 de los 38 eventos originales tienen superficie quemada MODIS compatible en fecha y lugar.

## 2. Causa raíz

- El token de colección devuelve 403 al abrir el archivo. La firma por archivo (`/sign?href=`) funciona. Por qué el almacenamiento rechaza el token de colección no se determinó.
- `except Exception: continue` convertía el fallo en "no detectado".
- La clave de píxel no incluía el *tile*, así que píxeles de dos *tiles* podían pisarse.
- No se comparaba `Burn_Date` con la fecha del evento.

## 3. Correcciones

- Firma por archivo. La URL firmada nunca se guarda: los resultados llevan la URL sin firma (un test lo comprueba).
- Estados explícitos: `no_items_found`, `asset_access_denied`, `network_error`, `invalid_asset`, `no_burned_area_detected`, `burn_area_detected`, `inconclusive`. Un fallo parcial nunca se informa como "sin área quemada".
- Lectura en la grilla sinusoidal nativa, sin remuestreo. Se rechaza un archivo con otra proyección o tamaño (463,3127 m; 21,466 ha por píxel).
- `Burn_Date` compatible: de 8 días antes de la primera detección a 8 después de la última. Lo quemado en otras fechas se cuenta aparte.
- Por evento se guarda ítem STAC, archivo, período, URL, *tile*, píxeles leídos y fechas de quema.

## 4. Resultados (78 eventos, ejecución real)

| Muestra | Estado | Eventos |
|---|---|---|
| original_sample | `burn_area_detected` | 15 |
| original_sample | `inconclusive` | 2 |
| original_sample | `no_burned_area_detected` | 18 |
| original_sample | `no_items_found` | 3 |
| prospective_validation_sample | `burn_area_detected` | 1 |
| prospective_validation_sample | `no_burned_area_detected` | 35 |
| prospective_validation_sample | `no_items_found` | 4 |

Sin errores de acceso en la corrida final. `no_items_found` corresponde a meses que el catálogo no tiene (por ejemplo, septiembre y octubre de 2025).

## 5. Comparación de superficies

| Evento | Documentos (ha) | Sentinel-2 en la envolvente (ha) | MCD64A1 (ha) |
|---|---|---|---|
| `20240126…cef0c04d` | 6 924,00 | 3 152,96 | 6 632,95 |
| `20240205…f1101203` | 635,00 | 218,48 | 472,25 |
| `20241226…bfc18728` | 3 420,00 / 12 600,00 / 11 475,00 | 8 347,80 | 8 994,20 |
| `20250130…ab947cc0` | 24 100,00 / 19 380,00 | 11 808,12 | 20 328,18 |
| `20250115…64420528` | 3 075,00 | 1 040,72 | 3 112,55 |
| `20250131…bdd48865` | 3 892,00 | 1 123,28 | 2 683,23 |
| `20250220…0cf79300` | 1 046,00 / 320,00 | 832,76 | 643,98 |
| `20260105…823eb9a2` | 11 970,00 | 18 217,12 | 28 764,26 |
| `20251118…b73fb200` | 200,00 | 99,60 | 0,00 |
| `20251228…0bb944cf` | 400,00 | 63,56 | 279,06 |
| `20250105…3885d4c4` | 100,00 | 10,80 | 0,00 |
| `20260122…ff0a08b4` | 2,00 | 1,52 | 0,00 |
| `20260208…520d9e26` | 26 306,00 | 26,64 | 0,00 |

- En los 15 eventos con ambas señales, MCD64A1/Sentinel-2 va de 0,77 a 12,68 (mediana 2,10). No se exige coincidencia: un píxel MODIS cubre 21,5 ha y se cuenta entero.
- Las hectáreas documentadas son del incendio completo a la fecha del documento. Un evento HUMO puede ser solo una parte: `…520d9e26` (26,64 ha) está dentro de un incendio de 26 306 ha.

## 6. Limitaciones

- MCD64A1 no ve incendios pequeños: `no_burned_area_detected` **no aporta evidencia en contra**.
- No es independiente de FIRMS en sentido estricto: su algoritmo usa focos activos MODIS. HUMO usa detecciones VIIRS, así que el sensor es distinto, pero la familia de método es cercana.
- `Burn_Date` tiene incertidumbre propia; la tolerancia de 8 días es una convención del protocolo.
