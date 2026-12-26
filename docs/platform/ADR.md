# Registro de Decisiones de Arquitectura (`ADR.md`)

## ADR-001: Ingesta FIRMS Multisensor con Conservación Cross-Satélite
- **Decisión:** Soportar VIIRS (`S-NPP`, `NOAA-20`, `NOAA-21`) y `MODIS` (`SP` y `NRT`) en ventanas ≤5 días, conservando detecciones simultáneas de distintos satélites.
- **Motivo:** Un único satélite (S-NPP) sufre huecos por nubosidad y pasada única. La corroboración multi-satélite aumenta las pasadas observadas (`overpass_count`) y permite validar eventos pequeños rápidamente.

## ADR-002: Asociación Espacio-Temporal Persistente vs. DBSCAN por Lotes
- **Decisión:** Reemplazar `DBSCAN(eps=2 km, 3 d)` por asociación cronológica incremental con radio adaptativo `3,5 km + footprint_radius_km`, ventana `120 h` (5 días), IDs estables y linaje de fusiones (`event_merges`).
- **Motivo:** DBSCAN renumeraba eventos en cada corrida y fragmentaba mega-incendios (ej. PN Nahuel Huapi 2024–25 en 9 piezas). El nuevo asociador garantiza equivalencia `batch == incremental` y estabilidad de IDs.

## ADR-003: Eliminación del Umbral Arbitrario `>=50` Detecciones
- **Decisión:** Conservar todos los eventos (incluyendo 1 detección) y clasificarlos por `evidence_tier` + `uncertainty_flags`.
- **Motivo:** El corte legacy `>=50` descartó 41 de 61 clusters, ocultando incendios reales (ej. rebrote de Esquel el 24/02/2026 y focos de 1.300–1.800 MW).

## ADR-004: Semántica Explícita de Envolvente Térmica vs. Área Quemada
- **Decisión:** Etiquetar toda geometría de eventos como `thermal_detection_envelope_not_burned_area` y calcular el área de la unión de huellas en UTM 19S (`EPSG:32719`), en lugar de usar un convex hull inflado como área.
- **Motivo:** Evitar confundir anomalías térmicas con hectáreas quemadas reales hasta integrar Sentinel-2 (dNBR) en una fase posterior.

## ADR-005: Persistencia Dual PostGIS + GeoParquet 1.1 Versionado
- **Decisión:** Usar PostgreSQL+PostGIS para el registro operativo transaccional y GeoParquet 1.1 (`data/platform/derived/v{tag}/`) con `manifest.json` SHA-256 para snapshots analíticos inmutables.
- **Motivo:** PostGIS habilita consultas espaciales (`GIST`, `ST_DWithin`) e idempotencia transaccional; GeoParquet garantiza portabilidad analítica y reproducibilidad versionada.

## ADR-006: Reconciliación NRT → SP con Trazabilidad
- **Decisión:** Cuando llega una detección `SP` del mismo satélite/instrumento dentro de `±120 s` y `≤0,45 km` de una `NRT`, marcar `superseded_by` en la `NRT` sin borrarla.
- **Motivo:** Evita doble conteo manteniendo auditoría completa de qué se observó en tiempo casi real.

## ADR-007: Aislamiento Estricto de los Análisis Históricos Originales
- **Decisión:** Todo código nuevo vive en `humo_platform/`, `migrations/`, `tests/`, `data/platform/` y `docs/platform/`. No se modifica `src/`, `data/raw/`, `data/processed/` ni `docs/*.md`.
- **Motivo:** Preservar integridad probatoria de los entregables históricos y de auditoría.

## ADR-008: Ausencia de `docs/product/` en el Repositorio
- **Decisión:** Registrar explícitamente que el directorio `docs/product/` mencionado en el prompt no existe en el repositorio local ni en `origin/main`.
- **Motivo:** Ninguna especificación se inventó; el diseño de Fase 1 se ancló en la auditoría integral verificada y en los requisitos explícitos de Fase 1.

---

## ADR-009: Separación de Persistencia Térmica y Confirmación Externa (Reemplaza taxonomía de `ADR-003`)
- **Decisión (Phase 1.1):** Reemplazar la etiqueta `confirmed_wildfire` basada en heurísticas internas por una taxonomía de 7 niveles (`externally_confirmed_wildfire`, `probable_wildfire`, `suspected_wildfire`, `thermal_detection`, `volcanic_or_persistent_source`, `other_thermal_anomaly`, `unclassified`) acompañada de `thermal_persistence_tier`, `external_confirmation_status` y `external_evidence_json`.
- **Motivo:** Auditoría `AUD-001` y `AUD-010` demostraron que sin validación externa (SNMF/APN/Sentinel-2) no puede afirmarse confirmación de incendio ni aislar actividad volcánica solo mediante `firms_type`.

## ADR-010: Envolvente `MultiPolygon` Exacta de Área Equivalente y UTM Dinámico (Refina `ADR-004`)
- **Decisión (Phase 1.1):** Almacenar `thermal_envelope_geom` como `GEOMETRY(MultiPolygon, 4326)` proyectado en la zona UTM local (`choose_local_utm_epsg`) o AEQD en el antimeridiano, eliminando el fallback a `ConvexHull` y el piso artificial de `0,375 km` (reemplazado por radio circular de área equivalente `sqrt(scan * track / pi)`).
- **Motivo:** Auditoría `AUD-002`, `AUD-009` y `AUD-013` demostraron discrepancias de hasta `5,86×` entre polígono almacenado y `thermal_envelope_km2`, inflación de `3,12×` en VIIRS nadir y colapso en antimeridiano.

## ADR-011: Reconciliación Simétrica 1-a-1 `NRT ↔ SP` y Actualización de Proveedor (Refina `ADR-006`)
- **Decisión (Phase 1.1):** Utilizar emparejamiento bipartito óptimo 1-a-1 (`linear_sum_assignment`) por `(canonical_satellite, instrument)` independiente del orden de llegada, más actualización controlada (`records_updated`) cuando el proveedor corrige atributos sobre el mismo `detection_uid`.
- **Motivo:** Auditoría `AUD-005` y `AUD-008` demostraron pérdida 1-a-muchos en frentes densos NRT, asimetría en orden `SP→NRT`, fallas por alias (`N20` vs `NOAA-20`) y descarte silencioso de correcciones.

## ADR-012: Conteo Continuo de Pasadas y Gating Temporal por Detección (Refina `ADR-002`)
- **Decisión (Phase 1.1):** Reemplazar el bucket fijo de 10 minutos (`hhmm[:3]`) por agrupación continua por `(satellite, instrument)` con brecha `<= 30 min`, aplicar `max_gap_hours` por detección individual (evitando absorción por píxeles apagados) y garantizar cierre transitivo + cero doble conteo en filas `merged`.
- **Motivo:** Auditoría `AUD-004` y `AUD-006/b/c`.

## ADR-013: Reconciliación Transaccional de Llegadas Tardías y Hash de Contenido Determinista
- **Decisión (Phase 1.1):** Materializar eventos desplazados por llegadas tardías como `lifecycle_status='merged'` con `EventMergeRecord` dentro de una única transacción atómica, omitir `event_snapshots` en corridas idempotentes sin cambios, y registrar `content_sha256` determinista en `manifest.json`.
- **Motivo:** Auditoría `AUD-003` y `AUD-011`.

---

## ADR-014: Política Estricta de Normalización UTC en Persistencia y Dominio (`VER-001`)
- **Decisión (Phase 1.1.1):** Introducir `UTCDateTime` (`TypeDecorator`) en SQLAlchemy y `ensure_utc(allow_naive_utc=False)` en los modelos Pydantic y límites del pipeline. Todo `datetime` naive es rechazado explícitamente en escritura/validación; los valores `aware` se normalizan a UTC antes de persistir (en SQLite sin tzinfo en disco y re-adjuntando `timezone.utc` al leer).
- **Motivo:** Phase 1.2 (`VER-001`) demostró que SQLite devuelve `datetime` naive y provocaba `TypeError` en conciliación incremental `NRT↔SP`.

## ADR-015: Migración SQL No Destructiva e Idempotente (`VER-002`)
- **Decisión (Phase 1.1.1):** Hacer `migrations/002_v1_1_0_hardening.sql` transaccional e idempotente para bases vacías, clones poblados `v1.0.0` (eliminando el `CHECK` legacy antes de mapear `confirmed_wildfire -> probable_wildfire`, `static_or_volcanic -> volcanic_or_persistent_source`, etc., preservando `legacy_evidence_tier` en `classification_rationale_json`) y montarla en `docker-compose.yml`.
- **Motivo:** Phase 1.2 (`VER-002`) demostró falla de `CHECK constraint` sobre clones `v1.0.0` y ausencia de `002` en el arranque limpio de Docker.

## ADR-016: Semántica Observacional de `merged_at_utc` y Contención Volcánica (`VER-003`, `VER-004`)
- **Decisión (Phase 1.1.1):** En llegadas tardías, `merged_at_utc` se deriva del timestamp de asociación más temprano (`earliest.associated_at_utc`) y se preservan `existing_merges` en cadenas inversas (nunca `ref_now`). En asociación/clasificación volcánica, los eventos anclados en el cráter no absorben detecciones no volcánicas externas a `edifice_radius_km` y señales mixtas se clasifican como `unclassified` (`R3B_MIXED_VOLCANIC_AND_NON_VOLCANIC_AMBIGUOUS`).
- **Motivo:** Phase 1.2 (`VER-003`, `VER-004`).

## ADR-017: Historial Inmutable de Revisiones del Proveedor FIRMS (`VER-005`)
- **Decisión (Phase 1.1.1):** `apply_provider_updates()` conserva `original_state` y anexa cada cambio en `revision_history` dentro de `raw_metadata_json`, habilitando reconstrucción determinística vía `reconstruct_detection_state()`.
- **Motivo:** Phase 1.2 (`VER-005`).

## ADR-018: Vectorización NumPy/GEOS del Motor Espacio-Temporal (`VER-007`)
- **Decisión (Phase 1.1.1):** Reemplazar la iteración Python punto a punto por buffer NumPy podado por `max_gap_hours`, prefiltro latitudinal y `shapely.points`/`shapely.buffer` vectorizados (`quad_segs=16`), preservando equivalencia exacta respecto a `v1.1.0`.
- **Motivo:** Phase 1.2 (`VER-007`) detectó regresión `4,44×` (`61–67 s` en `v1.1.0` vs `15,16 s` en `v1.0.0`), reducida a `5,54 s` en `v1.1.1`.

## ADR-019: Registro Persistente de Evidencia Externa y Validación Sentinel-2 $\Delta\text{NBR}$ (Phase 1.3)
- **Decisión (Phase 1.3):** Crear tabla `external_evidence` (`003_external_evidence.sql`), módulo `humo_platform/validation/` (Sentinel-2 L2A Earth Search STAC, MCD64A1, loader JSON y métricas Wilson 95%) y subcomando CLI `attach-external-evidence`, re-evaluando `fire_events` transaccionalmente sin perder la evidencia en corridas incrementales posteriores.
- **Motivo:** Contraste externo sobre 38 eventos. Resultados informados entonces: `92,11%` verificables; `H1=100%`, `H2=100%`; detección del Vertedero Municipal de Bariloche como fuente de `5` anomalías `landfill_urban`.
- **Estado de esa evidencia (25/12/2026):** **No validada.** La auditoría independiente dictaminó [`FAIL`](../../audit/phase_1_3_independent/FINAL_VERDICT.md), y H1 y H2 quedaron como [exploratorias](../../audit/phase_1_3_1/STATISTICAL_REMEDIATION.md). La remediación `1.3.1` está implementada y es reproducible, en estado [`READY_FOR_INDEPENDENT_AUDIT`](../../audit/phase_1_3_status/FINAL_STATUS.md), no aprobada.

## ADR-020: Texto para personas separado de los códigos internos (v1.3.2)
- **Decisión:** `evidence_tier` conserva sus valores, por compatibilidad. Lo que lee una persona sale de `engine/product_text.py`: "anomalía térmica persistente, sin confirmar como incendio". Las hectáreas se muestran solo si las da una imagen o un documento que apoya el evento, con su fuente. La ficha y `status` informan qué incendios no ve HUMO.
- **Motivo:** [E1, E4 y E5](../../research/autonomous_engine_recovery/EXPERIMENT_RESULTS.md).
- **Estado de esa evidencia:** resultados de desarrollo, **sin validación científica independiente**. Vale también para `ADR-021`.

## ADR-021: Historial del sitio y punto emisor de Cordón Caulle como marcas (v1.3.2)
- **Decisión:** `engine/site_history.py` y `KNOWN_EMISSION_POINTS` agregan marcas y no cambian etiquetas ni agrupamiento. El punto de Cordón Caulle **no** entra en `REFERENCE_VOLCANO_CATALOG`, porque ese catálogo sí reclasifica y la cercanía no puede descartar un incendio.
- **Motivo:** [E3](../../research/autonomous_engine_recovery/EXPERIMENT_RESULTS.md). El catálogo ubica el volcán a 8,1 km de donde se observan los focos.
- **Verificación:** sobre 2012–2022, los 2.008 registros de eventos son iguales a los de `1.3.1` salvo por las marcas nuevas, y ninguno de los 88 eventos con incendio de referencia quedó marcado ([resultado](../../research/autonomous_engine_recovery/results/v1_3_2_equivalence.json)).
- **Límites:** la posición sale de detecciones, no de una coordenada oficial. El umbral se midió solo con VIIRS S-NPP. El catálogo de HUMO empieza en noviembre de 2023, así que muchos eventos van a dar `insufficient_history`.
- **Alcance:** el catálogo publicado `v1.3.1` no se reprocesó. Las marcas aparecen en corridas nuevas.

## ADR-022: Respaldo verificable de los datos sin versionar
- **Decisión:** `src/respaldo_datos.py` copia fuera del repositorio lo que Git no guarda y verifica cada archivo con SHA-256. El manifiesto queda con el respaldo y en Git solo su hash, porque lista archivos locales. Los tests que necesitan esos datos se omiten con un aviso si faltan.
- **Motivo:** sin esos archivos fallaban 3 tests y el catálogo no se podía reconstruir.
