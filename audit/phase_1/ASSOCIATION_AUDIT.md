# Auditoría del Motor de Asociación Espacio-Temporal — HUMO Phase 1 (`ASSOCIATION_AUDIT.md`)

**Alcance:** Análisis del algoritmo cronológico incremental ([`associator.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/associator.py)), métricas espaciales y temporales, los 10 experimentos obligatorios (A–J), identidad persistente de eventos y linaje de fusiones.  
**Evidencia primaria:** [`association_experiments.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/association_experiments.json), [`reproducibility_audit.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/reproducibility_audit.json).

---

## 1. Anatomía del Algoritmo y Supuestos Estructurales

El motor `associate_detections()` ordena todas las detecciones por `(acq_datetime_utc, 0 if SP else 1, detection_uid)` y las procesa secuencialmente:
- **Radio espacial:** `rad_km = base_assoc_km (3.5) + footprint_radius_km` (`~3.7 km` para VIIRS nadir; hasta `~5.6 km` para MODIS off-nadir).
- **Distancia al evento (`d_min`):** Mínima distancia Haversine entre la detección entrante y **todas las coordenadas históricas acumuladas** (`ev.lats`, `ev.lons`) de cada evento candidato.
- **Ventana temporal:** `gap_h = (dt_utc - ev.last_seen_utc) <= 120.0 h` (5 días), usando el `last_seen_utc` **global del evento**, no el timestamp de los píxeles cercanos.
- **Separación estática:** Exige `ev.is_static == is_static` (`source_class in {"active_volcano", "other_static"}`).
- **Fusiones:** Si `len(candidates) > 1`, elige el candidato con menor `first_seen_utc` como `canonical_event_id` y fusiona los restantes en él.

---

## 2. Resultados de los 10 Experimentos Obligatorios (A–J)

| Exp. | Escenario probado | Comportamiento observado (medido) | Dictamen | Justificación física / técnica |
|---|---|---|---|---|
| **A** | Dos incendios independientes cercanos (`2.0, 3.0, 3.5, 3.8, 4.5 km`, 2 pasadas) | Separación `<= 3.5 km` → **1 evento**; `>= 3.8 km` → **2 eventos**. | **Indeterminado / Riesgo alto** | Con VIIRS nadir (`rad = 3.7 km`), dos igniciones independientes en valles paralelos a `3.5 km` se fusionan sin haber convergido físicamente; en terreno complejo patagónico el umbral `3.5 + r` es permisivo para focos simultáneos pequeños. |
| **B** | Incendio en expansión progresiva (`1.5 km/día` por 8 días) + **ignición no relacionada en Día 21** a `3.0 km` del píxel de Día 0 (`23 km` del frente activo de Día 20) | Expansión 8d → **1 evento** (`168 h`). Ignición de Día 21 a `23 km` del frente activo → **1 evento (absorbida)** (`bug_absorbed_unrelated_fire = true`). | **Incorrecto (`AUD-006`)** | La expansión continua funciona, pero porque `ev.lats`/`ev.lons` conserva píxeles apagados hace 20 días y `gap_h` usa `ev.last_seen_utc` global, un foco nuevo a `23 km` del frente activo queda absorbido como si fuera el mismo frente. |
| **C** | Incendio con detecciones intermitentes cruzando `120 h` (`119.5 h` vs `120.5 h`) | `119.5 h` → **1 evento**; `120.5 h` → **2 eventos** (`confirmed_wildfire` + `single_detection_unconfirmed`). | **Indeterminado (frágil)** | Un corte rígido a `120.0 h` sin histéresis ni vínculo de re-ignición parte un incendio ocluido por nubes por una diferencia de `1 hora` sin dejar rastro de continuidad. |
| **D** | Evento que recibe detecciones tardías (Día 2 en Corrida 1, Día 1 en Corrida 2) | `associate_detections` cambia el `event_id` canónico de `E2` a `E1`; en BD persiste **`E2` como fila zombi** (`links_to_e2 = 0`, `merges = 0`), y en Parquet `initial_event_id = E2` es **FK colgante**. | **Incorrecto (`AUD-003`)** | Rompe la estabilidad de identidad prometida en `ADR-002` y corrompe la integridad referencial entre `fire_events` y `event_detection_links`. |
| **E** | Dos incendios conectados por cadena (*single-linkage*) + **fusión transitiva `C→B` luego `B→A`** | E1: 5 puntos cada `3.5 km` y `3 días` (`14 km` totales) → **1 evento** (`confirmed_wildfire`). E2: en `C→B→A`, **`C.canonical_event_id == B`** mientras los links de `C` apuntan a **`A`**, y la suma de `detection_count` da `9` para `5` detecciones. | **Incorrecto (`AUD-006b`, `AUD-006c`)** | El *single-linkage* encadena incendios distintos en temporadas largas; además, las fusiones transitivas dejan `canonical_event_id` apuntando a un evento intermedio `merged` en lugar de la raíz canónica. |
| **F** | Incendio que se divide espacialmente en 2 frentes divergentes (`15 km` de separación en 5 días) | Permanece como **1 evento**; la geometría almacenada cae en Convex Hull con **`11.6804 km²`** vs `4.8285 km²` reportados (**2,42×**). | **Incorrecto (`AUD-002`)** | Aunque mantener 1 identidad histórica tras una bifurcación es discutible, el motor no modela sub-frentes y fabrica un polígono convexo que cubre el corredor no quemado entre ambos frentes. |
| **G** | Dos incendios próximos (`4.3 km`) fusionados temporalmente por criterio permisivo | Solo VIIRS → **2 eventos**; al agregar MODIS off-nadir (`scan=2.5, track=1.5`, `r=0.968 km`, `rad=4.468 km`) → **1 evento** (`1 merge`). | **Incorrecto** | La fusión depende de la geometría del sensor (ángulo de barrido MODIS) y no de la física del fuego: dos incendios distintos separados `4.3 km` se fusionan solo porque MODIS observó fuera del nadir. |
| **H** | Evento que cambia de sensor (S-NPP → NOAA-20 → NOAA-21 → MODIS) | H1: S-NPP (`05:32`) + N20 (`05:37`) → colapsados en **`overpass_count = 1`**. H2: S-NPP + N20 → `sensor_count = 2` pero **sin** `multi_sensor_corroborated`. H3: MODIS `type=2` dentro de fuego VIIRS → **2 eventos** (uno `static_or_volcanic`). | **Incorrecto** | El bucket de 10 min colapsa dos satélites distintos como 1 pasada; `multi_sensor_corroborated` ignora constelaciones VIIRS multi-satélite; y `is_static` aísla píxeles `type=2` espurios dentro de un incendio real. |
| **I** | Evento cruzando límites de ventana temporal (`05:39`/`05:40`, `23:59`/`00:00`) | Ambos pares de 1 sola pasada satelital producen **`overpass_count = 2`** y **`confirmed_wildfire`**. | **Incorrecto (`AUD-004`)** | Error algorítmico grave: `acq_time_hhmm[:3]` parte una única pasada en 2 pasadas independientes si cruza cualquier múltiplo de 10 minutos o la medianoche UTC. |
| **J** | Evento en límite geográfico del AOI / antimeridiano (`179.99°E` y `-179.99°W`) | Haversine `2.127 km` → **1 evento**, pero **`centroid_lon = 0.0°`** (en el Atlántico) y proyección UTM 19S inválida. | **Incorrecto** | La media aritmética de longitudes y la proyección fija `EPSG:32719` fallan catastróficamente en el antimeridiano (y Villarrica queda cortado a `2.2 km` del borde norte del bbox). |

---

## 3. Identidad Persistente, Linaje (`initial_event_id`) y Doble Conteo

La auditoría demuestra que Phase 1 **no separa limpiamente** identidad persistente de evento, agrupación espacio-temporal y estado de fusión:

1. **Doble conteo en `fire_events` (`AUD-006c`):** Los 18 eventos `merged` conservan sus propios `detection_count`, `frp_total_mw` y `thermal_envelope_km2` previos a la fusión. En `v1.0.0`, sumar `detection_count` sobre las 158 filas da **`17.760`** (vs `17.672` reales, **`+88` duplicadas**) y sumar `frp_total_mw` da **`413.641,02 MW`** (vs `412.159,60 MW` reales, **`+1.481,42 MW`**).
2. **`explain_event()` roto en eventos `merged`:** Al consultar `explain_event("EVT-20260126-4268S-7141W-5cbd6df5")`, `repository.py:264` busca enlaces con `current_event_id == event_id`. Como sus 44 detecciones ya apuntan al evento canónico, la ficha reporta `detection_count: 44` pero `sample_detections: []` y `association_reasons: {}`.
3. **Inconsistencia en fusiones transitivas (`AUD-006b`):** Verificado en Experimento E2 (`C.canonical_event_id == B` mientras sus enlaces apuntan a `A`).
4. **Inmutabilidad retrospectiva de `initial_event_id` rota ante llegadas tardías (`AUD-003`):** Una detección tardía anterior a `first_seen_utc` crea un nuevo `event_id` y deja el `initial_event_id` previo huérfano en `fire_events`.
5. **Estado de ciclo de vida congelado:** `ref_now = max(d.acq_datetime_utc)` (`associator.py:121`) hace que, si se ingiere un lote histórico antiguo después de datos recientes, o si el sistema queda sin ingesta nueva, `lifecycle_status` (`active`/`cooling`/`closed`) quede anclado a la última detección del catálogo y no al reloj operativo.
