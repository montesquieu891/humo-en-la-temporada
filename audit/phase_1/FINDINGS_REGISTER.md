# Registro Maestro de Hallazgos — HUMO Phase 1 (`FINDINGS_REGISTER.md`)

**Criterio de clasificación:** Cada hallazgo distingue explícitamente entre **Error demostrado**, **Riesgo metodológico**, **Limitación de datos**, **Decisión de diseño** y **Falta de evidencia**. Todos los hallazgos marcados `Confirmado` cuentan con reproducción reproducible en [`audit/phase_1/outputs/`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/) y/o [`test_audit_findings.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/tests/test_audit_findings.py).

---

## Tabla Resumen

| ID | Severidad | Naturaleza | Componente | Título breve | Estado |
|---|---|---|---|---|---|
| `AUD-001` | **Critical** | Error demostrado | `classifier.py`, `associator.py` | Fuga volcánica en Villarrica (`type=0` y `NRT`) clasificada como `confirmed_wildfire` | Confirmado |
| `AUD-002` | **Critical** | Error demostrado | `geo.py:89-95` | Geometría `MultiPolygon → ConvexHull` contradice `thermal_envelope_km2` (hasta `5,86×`) | Confirmado |
| `AUD-003` | **Critical** | Error demostrado | `associator.py`, `repository.py`, `geoparquet.py` | Llegada tardía crea filas zombi en BD y FKs colgantes en GeoParquet | Confirmado |
| `AUD-004` | **Critical** | Error demostrado | `classifier.py:35`, `associator.py:263` | Bucket de 10 min (`hhmm[:3]`) parte 1 pasada en 2 → falso `confirmed_wildfire` | Confirmado |
| `AUD-005` | **High** | Error demostrado | `deduplicator.py:46-63` | Reconciliación NRT→SP 1-a-muchos, falla en orden inverso y por alias de satélite | Confirmado |
| `AUD-006` | **High** | Error demostrado | `associator.py:145-158` | `last_seen_utc` global + puntos históricos absorben igniciones nuevas a `23 km` del frente | Confirmado |
| `AUD-006b` | **High** | Error demostrado | `associator.py:214-230` | Fusiones transitivas (`C→B→A`) dejan `canonical_event_id` inconsistente con enlaces | Confirmado |
| `AUD-006c` | **High** | Error demostrado | `associator.py`, `repository.py:264` | Eventos `merged` causan doble conteo (`+88` det., `+1.481 MW`) y rompen `explain_event()` | Confirmado |
| `AUD-007` | **High** | Error demostrado | `normalizer.py:39`, `classifier.py:77` | MODIS `30–49` degradado a `low` (`12,8%`) y nadir `scan=1.0` marcado como off-nadir (`100%`) | Confirmado |
| `AUD-008` | **High** | Error demostrado | `repository.py:113`, `normalizer.py:80` | Correcciones del proveedor ignoradas (`ON CONFLICT DO NOTHING`) o duplicadas si mueve `1,1 m` | Confirmado |
| `AUD-009` | **High** | Error demostrado | `geo.py:85` | Piso `max(radius_km, 0.375)` confunde diámetro/radio e infla píxel VIIRS `3,12×` (`97,7%` det.) | Confirmado |
| `AUD-010` | **High** | Riesgo metodológico | `classifier.py:47-50` | Etiqueta `confirmed_wildfire` sin confirmación externa ni exclusión de quemas/industrias | Confirmado |
| `AUD-011` | **Medium** | Error demostrado | `geoparquet.py`, `repository.py:200` | Exportación GeoParquet no determinista en SHA-256 y duplicación de `event_snapshots` | Confirmado |
| `AUD-012` | **Medium** | Riesgo metodológico | `associator.py:136,285` | `frp_total_mw` suma potencia instantánea multi-pasada/multi-sensor; `single-linkage` encadena | Confirmado |
| `AUD-013` | **Medium** | Error demostrado | `geo.py:14`, `associator.py:256` | UTM 19S fija (sin portabilidad, cruza `-72°W`) y centroide aritmético colapsa en antimeridiano | Confirmado |
| `AUD-014` | **Medium** | Error demostrado | `orm.py:18`, `cli.py:71`, `config.py:66` | `init_schema()` omite índices GiST; `compare-legacy` omite `existing_links`; `config_hash` incompleto | Confirmado |
| `AUD-015` | **Low** | Limitación de datos | `data/raw/`, `pipeline.py:203` | Sin ground truth externo (SNMF/APN/S2); `reconstruct_history()` hardcodea `VIIRS_SNPP_SP` | Confirmado |

---

## Ficha Detallada de Hallazgos

### `AUD-001` — Fuga volcánica en Villarrica clasificada como `confirmed_wildfire`
- **Severidad:** Critical | **Naturaleza:** Error demostrado | **Estado:** Confirmado
- **Componente:** [`classifier.py:41-48`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/classifier.py#L41-L48), [`associator.py:134,149`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/associator.py#L134-L149)
- **Evidencia:** En `v1.0.0`, 5 eventos a `0,27–1,05 km` del cráter del Villarrica (`47` det., 100% nocturnas, `type=0`) están clasificados como `confirmed_wildfire`. Al procesar `type=1` de Villarrica en modo `VIIRS_SNPP_NRT` (sin `type`), se genera `confirmed_wildfire`.
- **Reproducibilidad:** `pytest -k test_aud001` y [`villarrica_all_events.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/villarrica_all_events.csv).
- **Impacto:** Emite falsos positivos de incendios forestales confirmados sobre actividad volcánica persistente.
- **Recomendación:** Incorporar máscara espacial de volcanes activos (SERNAGEOMIN/Smithsonian) independiente de `firms_type` y no promover `unknown_nrt` sobre fuentes estáticas conocidas a `wildfire`.

### `AUD-002` — Contradicción `MultiPolygon → ConvexHull` vs. `thermal_envelope_km2`
- **Severidad:** Critical | **Naturaleza:** Error demostrado | **Estado:** Confirmado
- **Componente:** [`geo.py:89-95`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/geo.py#L89-L95)
- **Evidencia:** En 20 eventos canónicos (`12,66%`) y 6 `merged` (`26` totales en `v1.0.0`), `thermal_envelope_geom` es un Convex Hull inflado hasta `5,864×` (`EVT-20260107-4265S-7170W-e3dfb45c`) y `2,165×` en Cholila (`1.121,84 km²` en polígono vs `518,29 km²` reportados).
- **Reproducibilidad:** `pytest -k test_aud002` y [`geospatial_envelope_discrepancies.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/geospatial_envelope_discrepancies.csv).
- **Impacto:** Cualquier mapa o consulta PostGIS (`ST_Area`) sobre `thermal_envelope_geom` contradice `thermal_envelope_km2` y muestra áreas no detectadas como envolvente térmica.
- **Recomendación:** Cambiar el tipo de columna a `GEOMETRY(MultiPolygon, 4326)` (o `Geometry`) y almacenar `merged_utm` real sin Convex Hull.

### `AUD-003` — Llegada tardía crea filas zombi en BD y FKs colgantes en GeoParquet
- **Severidad:** Critical | **Naturaleza:** Error demostrado | **Estado:** Confirmado
- **Componente:** [`associator.py:165-193`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/associator.py#L165-L193), [`repository.py:158-170`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/storage/repository.py#L158-L170)
- **Evidencia:** Al ingestar Día 2 y luego Día 1, la BD conserva el evento de Día 2 (`E2`) como fila zombi (`active_detection_count = 1`, `canonical_event_id = NULL`, `0` links), mientras `event_detection_links.parquet` exporta `initial_event_id = E2` ausente de `fire_events.parquet`.
- **Reproducibilidad:** `pytest -k test_aud003` y [`reproducibility_audit.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/reproducibility_audit.json).
- **Impacto:** Rompe la estabilidad de `event_id` y la integridad referencial en análisis históricos incrementales o re-ingestas tardías.
- **Recomendación:** Desacoplar `event_id` de `first_seen_utc` (o permitir que un evento existente absorba detecciones anteriores sin cambiar de `event_id` ni dejar huérfanos).

### `AUD-004` — Bucket de 10 minutos (`hhmm[:3]`) parte 1 pasada en 2
- **Severidad:** Critical | **Naturaleza:** Error demostrado | **Estado:** Confirmado
- **Componente:** [`classifier.py:35`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/classifier.py#L35), [`associator.py:263`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/associator.py#L263)
- **Evidencia:** Dos píxeles de la misma pasada a las `05:39` y `05:40` producen `overpass_count = 2` y `confirmed_wildfire`. En `v1.0.0` real, `EVT-20251118-4217S-7142W-41f3c923` (24 det. entre `04:59` y `05:00`, `0,017 h`) fue clasificado `confirmed_wildfire` con 1 sola pasada real.
- **Reproducibilidad:** `pytest -k test_aud004` y [`historical_quantitative.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/historical_quantitative.json).
- **Impacto:** Infla artificialmente `overpass_count` y promueve eventos de una sola pasada a `confirmed_wildfire`.
- **Recomendación:** Agrupar pasadas por `(satellite, instrument)` y brecha temporal continua (`<= 30 min`).

### `AUD-005` — Reconciliación NRT→SP 1-a-muchos, asimétrica en orden inverso y sensible a alias
- **Severidad:** High | **Naturaleza:** Error demostrado | **Estado:** Confirmado
- **Componente:** [`deduplicator.py:46-63`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/ingestion/deduplicator.py#L46-L63)
- **Evidencia:** 1 detección `SP` (`30 MW`) suplantó 3 detecciones `NRT` vecinas (`100 MW`); en orden inverso (`SP` primero, `NRT` después), `NRT` entra con `superseded_by = None`; `NOAA-20` vs `N20` produce `0` reconciliaciones.
- **Reproducibilidad:** `pytest -k test_aud005` y [`detection_audit.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/detection_audit.json).
- **Impacto:** Pérdida silenciosa de píxeles en frentes densos NRT o doble conteo NRT+SP.
- **Recomendación:** Implementar emparejamiento 1-a-1 óptimo (húngaro o distancia mínima), reconciliación bidireccional y normalización canónica de `satellite`.

### `AUD-006` — Absorción espacial por `last_seen_utc` global + historial completo de puntos
- **Severidad:** High | **Naturaleza:** Error demostrado | **Estado:** Confirmado
- **Componente:** [`associator.py:145-158`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/associator.py#L145-L158)
- **Evidencia:** Un incendio que avanza `20 km` en 20 días absorbe una ignición nueva en el Día 21 a `3,0 km` del píxel del Día 0 (y a `23 km` del frente activo).
- **Reproducibilidad:** `pytest -k test_aud006`.
- **Impacto:** Agrupa igniciones nuevas independientes con incendios antiguos de larga duración.
- **Recomendación:** Comparar `dt_utc - det_i.acq_datetime_utc <= max_gap_hours` por detección individual (no solo `ev.last_seen_utc` global).

### `AUD-006b` — Inconsistencia en fusiones transitivas (`C→B→A`)
- **Severidad:** High | **Naturaleza:** Error demostrado | **Estado:** Confirmado
- **Componente:** [`associator.py:214-230`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/associator.py#L214-L230)
- **Evidencia:** Cuando `C` se fusiona en `B` y luego `B` en `A`, `C.canonical_event_id` queda igual a `B` mientras los enlaces de `C` apuntan a `A`.
- **Reproducibilidad:** `pytest -k test_aud006b`.
- **Impacto:** Rompe la navegación de linaje en grafos de fusión multi-paso.
- **Recomendación:** Actualizar transitivamente `canonical_event_id` de los hijos de `sec_ev` hacia `canon_id`.

### `AUD-006c` — Doble conteo en eventos `merged` y fallo de `explain_event()`
- **Severidad:** High | **Naturaleza:** Error demostrado | **Estado:** Confirmado
- **Componente:** [`associator.py:249-288`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/associator.py#L249-L288), [`repository.py:264`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/storage/repository.py#L264)
- **Evidencia:** Sumar las 158 filas de `v1.0.0` da `17.760` det. (`+88`) y `413.641,02 MW` (`+1.481,42 MW`). `explain_event()` sobre un evento `merged` devuelve `sample_detections: []`.
- **Reproducibilidad:** `pytest -k test_aud006c` y [`association_experiments.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/association_experiments.json).
- **Recomendación:** Exponer vistas SQL canónicas (`WHERE lifecycle_status != 'merged'`) y resolver `explain_event()` vía `initial_event_id` o redirección al canónico.

### `AUD-007` — Degradación de confianza MODIS `[30, 49]` y falso flag off-nadir en nadir MODIS
- **Severidad:** High | **Naturaleza:** Error demostrado | **Estado:** Confirmado
- **Componente:** [`normalizer.py:39`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/ingestion/normalizer.py#L39), [`classifier.py:77`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/classifier.py#L77)
- **Evidencia:** En el piloto real `MODIS_SP` (125 det.), `16` (`12,8%`) tienen `30 <= confidence < 50` (nominal NASA) y caen a `low`; `125/125` (`100%`) reciben `high_off_nadir_scan_angle_pixel_growth` por usar el corte VIIRS `0,65 km`.
- **Reproducibilidad:** `pytest -k test_aud007` y [`detection_audit.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/detection_audit.json).
- **Recomendación:** Parametrizar `normalize_confidence` (`>=30` para MODIS) y umbral `scan_km` por `sensor_family` (`>=0.65` VIIRS, `>=1.7` MODIS).

### `AUD-008` — Correcciones del proveedor descartadas o duplicadas
- **Severidad:** High | **Naturaleza:** Error demostrado | **Estado:** Confirmado
- **Componente:** [`repository.py:113`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/storage/repository.py#L113), [`normalizer.py:80`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/ingestion/normalizer.py#L80)
- **Evidencia:** Corrección sobre igual `detection_uid` (`10 → 150 MW`) es ignorada (`records_inserted = 0`); cambio de `0.00001°` (~1,1 m) inserta fila duplicada (`160 MW` total).
- **Reproducibilidad:** `pytest -k test_aud008`.
- **Recomendación:** Implementar versionado/actualización controlada de atributos cuando cambian `frp`/`type`/`confidence` y tolerancia espacial en reconciliación `SP` revisada.

### `AUD-009` — Piso `max(radius_km, 0.375)` infla área de píxel VIIRS `3,12×`
- **Severidad:** High | **Naturaleza:** Error demostrado | **Estado:** Confirmado
- **Componente:** [`geo.py:85`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/geo.py#L85)
- **Evidencia:** Afecta a `17.267 / 17.672` detecciones (`97,71%`). Un píxel VIIRS nadir (`0,1406 km²`) genera `0,4390 km²` (`3,12×`).
- **Reproducibilidad:** `pytest -k test_aud002b` y [`geospatial_audit.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/geospatial_audit.json).
- **Recomendación:** Eliminar el piso `0.375` (o usar `0.1875` si se requiere radio mínimo de VIIRS nadir).

### `AUD-010` — Etiqueta `confirmed_wildfire` sin confirmación externa
- **Severidad:** High | **Naturaleza:** Riesgo metodológico | **Estado:** Confirmado
- **Componente:** [`classifier.py:47-50`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/classifier.py#L47-L50)
- **Evidencia:** Ningún evento tiene validación externa (SNMF/APN/Sentinel-2), pero 39 eventos en `v1.0.0` (incluidos 5 en Villarrica y eventos periurbanos de 2 detecciones) llevan la etiqueta pública `confirmed_wildfire`.
- **Recomendación:** Renombrar a `persistent_thermal_anomaly` y reservar `confirmed_wildfire` para eventos con corroboración externa.

### `AUD-011` — Exportación GeoParquet no determinista en SHA-256 y bloat de `event_snapshots`
- **Severidad:** Medium | **Naturaleza:** Error demostrado | **Estado:** Confirmado
- **Componente:** [`geoparquet.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/storage/geoparquet.py), [`repository.py:200`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/storage/repository.py#L200)
- **Evidencia:** `detections.parquet` y `fire_events.parquet` producen distinto SHA-256 entre dos corridas limpias; `event_snapshots` duplica `158 → 316` filas en corrida idempotente sin cambios.
- **Reproducibilidad:** [`reproducibility_audit.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/reproducibility_audit.json).

### `AUD-012` — `frp_total_mw` suma potencia instantánea multi-pasada y *single-linkage* encadena
- **Severidad:** Medium | **Naturaleza:** Riesgo metodológico | **Estado:** Confirmado
- **Componente:** [`associator.py:136,285`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/associator.py#L136-L285)
- **Evidencia:** Piloto 4 sensores multiplica `frp_total_mw` ~3,6× respecto a S-NPP solo; cadena de 5 puntos en `14 km` / `12 días` se fusiona en 1 evento.

### `AUD-013` — UTM 19S fija y centroide aritmético colapsan fuera de Patagonia / antimeridiano
- **Severidad:** Medium | **Naturaleza:** Error demostrado | **Estado:** Confirmado
- **Componente:** [`geo.py:14`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/geo.py#L14), [`associator.py:256`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/associator.py#L256)
- **Evidencia:** 7 eventos al oeste de `-72°W` proyectados en UTM 19S; en antimeridiano (`±179.99°`), `centroid_lon = 0.0°`.

### `AUD-014` — Brechas de infraestructura (`orm.py` sin GiST, `cli.py compare-legacy`, `config_hash`)
- **Severidad:** Medium | **Naturaleza:** Error demostrado | **Estado:** Confirmado
- **Componente:** [`orm.py:18`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/models/orm.py#L18), [`cli.py:71`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/cli.py#L71), [`config.py:66`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/config.py#L66)
- **Evidencia:** `spatial_index=False` omite GiST en `init_schema()`; `compare-legacy` no pasa `existing_links`; `config_hash()` omite `firms_sources` y `local_tz_offset_hours`.

### `AUD-015` — Ausencia de ground truth externo y hardcodeo de `VIIRS_SNPP_SP` en backfill
- **Severidad:** Low | **Naturaleza:** Limitación de datos / Decisión de diseño | **Estado:** Confirmado
- **Componente:** [`pipeline.py:203`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/pipeline.py#L203)
- **Evidencia:** `reconstruct_history()` fuerza `source_product="VIIRS_SNPP_SP"`; no existen capas SNMF/APN/Sentinel-2 en el repo.
