# Informe de Validación — HUMO Phase 1 (`VALIDATION_REPORT.md`)

**Fecha:** 24 de diciembre de 2026  
**Versión del motor:** `1.0.0`  
**Base de verificación:** PostgreSQL 16 + PostGIS 3.4 (`humo_postgis`) y GeoParquet 1.1 (`data/platform/derived/v1.0.0/` y `v1.0.0-multisensor-pilot/`).

> **Corrección del 25/12/2026.** Este informe describe la versión `1.0.0` y se conserva como registro histórico. Dos lecturas suyas no son válidas:
> - **"Incendios reales" e "incendios recuperados" (sección 2) son eventos térmicos, no incendios comprobados.** En datos de 2016 a 2022, solo 18 de 38 eventos `probable_wildfire` coincidieron con un incendio mapeado de 10 ha o más ([resultados](../../research/autonomous_engine_recovery/EXPERIMENT_RESULTS.md), de desarrollo y sin validación independiente).
> - **Los km² de envolvente térmica no son superficie quemada.** En esos mismos años fueron de 0,4 a 7,4 veces el área mapeada.

---

## 1. Reconstrucción Histórica de Patagonia e Idempotencia en PostGIS

Se procesaron los 5 archivos históricos de NASA FIRMS VIIRS S-NPP (`data/raw/firms_crudo_sp*.csv`, `2023-11-03` a `2026-03-03`) en modo *read-only*:

| Corrida | `run_id` | `records_fetched` | `records_inserted` | `records_deduplicated` | `events_total` | `events_canonical` | `merges_total` |
|---|---|---:|---:|---:|---:|---:|---:|
| **Corrida 1 (Backfill)** | `RUN-20261224T180124Z-bfee7871` | 17.676 | **17.672** | 4 (duplicados crudos) | 158 | 140 | 18 |
| **Corrida 2 (Idempotencia)** | `RUN-20261224T180215Z-155852e9` | 17.676 | **0** | **17.676** | 158 | 140 | 18 |

### Principales Eventos Reconstruidos (sin fragmentación indebida)

| `event_id` | Inicio (UTC) | Fin (UTC) | Detecciones activas | FRP total (MW) | Envolvente térmica (km²) | Localidad ref. (distancia geométrica) | `evidence_tier` |
|---|---|---|---:|---:|---:|---|---|
| `EVT-20260104-4270S-7190W-0b5a1b37` | `2026-01-04` | `2026-02-10` | 4.991 | 135.483,13 | 518,29 | Cholila (22,1 km) | `confirmed_wildfire` |
| `EVT-20260105-4213S-7153W-af236d9d` | `2026-01-05` | `2026-02-10` | 3.456 | 77.854,86 | 384,28 | Epuyén (8,2 km) | `confirmed_wildfire` |
| `EVT-20250130-3952S-7133W-bd6b8f66` | `2025-01-30` | `2025-02-27` | 3.496 | 76.245,45 | 260,90 | Villa La Angostura (138,9 km) | `confirmed_wildfire` |
| `EVT-20241226-4145S-7176W-d0079569` | `2024-12-26` | `2025-02-22` | 2.399 | 46.800,55 | 181,62 | Bariloche (49,6 km) | `confirmed_wildfire` |
| `EVT-20240126-4280S-7161W-58df10a5` | `2024-01-26` | `2024-02-15` | 721 | 17.712,44 | 76,08 | Villa Futalaufquen (7,4 km) | `confirmed_wildfire` |
| `EVT-20251203-4230S-7193W-615258fa` | `2025-12-03` | `2025-12-11` | 700 | 16.185,33 | 57,94 | Lago Puelo (35,9 km) | `confirmed_wildfire` |
| `EVT-20250115-4224S-7141W-0feddf17` | `2025-01-15` | `2025-01-30` | 277 | 7.592,94 | 39,44 | Epuyén (5,4 km) | `confirmed_wildfire` |
| `EVT-20250216-4307S-7131W-e63311f6` | `2025-02-16` | `2025-02-26` | 229 | 6.762,60 | 34,78 | Esquel (16,5 km) | `confirmed_wildfire` |
| `EVT-20250220-4292S-7162W-5d721222` | `2025-02-20` | `2025-03-01` | 247 | 6.231,82 | 28,40 | Villa Futalaufquen (4,1 km) | `confirmed_wildfire` |
| `EVT-20250131-4187S-7156W-4940d10a` | `2025-01-31` | `2025-02-12` | 335 | 6.105,54 | 34,15 | El Bolsón (10,0 km) | `confirmed_wildfire` |

---

## 2. Comparación Cuantitativa vs. Clustering DBSCAN Anterior

Fuente: [`data/platform/derived/v1.0.0/legacy_comparison.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/derived/v1.0.0/legacy_comparison.json)

- **Recuperación de incendios reales `<50` detecciones:** El motor nuevo recupera **54 incendios `confirmed_wildfire` o `probable_wildfire`** con menos de 50 detecciones que la regla legacy `>=50` descartaba, incluyendo:
  - `EVT-20240130-4200S-7107W-ca31f844` (48 det., **1.831,75 MW**).
  - `EVT-20260110-4234S-7180W-2743effc` (14 det., **1.801,85 MW**, FRP máx. 371,36 MW).
  - `EVT-20260220-4317S-7166W-b38d2321` (26 det., **167,80 MW**, rebrote de fines de febrero 2026 a 17,0 km de Trevelin).
- **Consolidación de mega-incendios:** El incendio del PN Nahuel Huapi (dic-2024 a feb-2025), que DBSCAN fragmentaba en ~9 eventos separados, queda consolidado en `EVT-20241226-4145S-7176W-d0079569` (2.399 detecciones) preservando el linaje de fusiones.
- **Aislamiento trazable de fuentes volcánicas:** Las 329 detecciones del Volcán Villarrica (`type=1`) quedaron aisladas en **5 eventos `static_or_volcanic`** sin mezclarse con incendios forestales.

---

## 3. Piloto Multisensor Real (Los Alerces, 16/02–01/03/2025)

Se ejecutó ingesta real desde NASA FIRMS API (`v1.0.0-multisensor-pilot`) sobre el bbox `-72.0,-43.3,-71.0,-42.6` con 4 productos (`VIIRS_SNPP_SP`, `VIIRS_NOAA20_SP`, `VIIRS_NOAA21_SP`, `MODIS_SP`):
- **Detecciones obtenidas:** **1.605** (`VIIRS_NOAA20_SP`: 517, `VIIRS_SNPP_SP`: 516, `VIIRS_NOAA21_SP`: 447, `MODIS_SP`: 125) — **3,11×** el volumen de S-NPP solo.
- **Corroboración:** Ambos incendios principales (`EVT-20250216-4308S-7131W-22f62b78` con 797 det./86 pasadas y `EVT-20250220-4291S-7161W-b175b998` con 804 det./80 pasadas) fueron corroborados por los **4 sensores**.
- **Anomalía real detectada y documentada (limitación):** En el piloto multisensor, **4 detecciones de `MODIS_SP`** cerca de Villa Futalaufquen llegaron etiquetadas con `type=2` (otra fuente estática) por FIRMS y formaron el evento `EVT-20250220-4291S-7162W-d2f8caca` (`static_or_volcanic`). Se deja documentado sin ocultarlo: en Fase 2 deberá evaluarse si un `type=2` de MODIS dentro del radio de un incendio activo multi-sensor debe vincularse como observación secundaria o mantenerse aislado.

---

## 4. Ejemplo de Explicabilidad (`explain-event`)

Salida real verificada sobre `EVT-20250220-4292S-7162W-5d721222` en PostGIS:
- **Identificación:** `confirmed_wildfire`, `closed`, 247 detecciones en 21 pasadas (`VIIRS_SNPP_SP`), `2025-02-20T04:38:00Z` → `2025-03-01T05:09:00Z` (`216,52 h`), FRP total `6.231,82 MW` (máx. `207,0 MW`).
- **Evidencia espacial:** Envolvente térmica `28,404 km²` (`geometry_semantics = "thermal_detection_envelope_not_burned_area"`), centroide `-42.92659, -71.62487` a `4,05 km` de Villa Futalaufquen.
- **Incertidumbres declaradas:** `no_burned_area_sentinel2_validation`, `no_meteorological_smoke_dispersion_data`, `single_satellite_only`.

---

## 5. Pruebas Automatizadas y Limitaciones Abiertas

- **Suite `pytest`:** 12/12 pruebas aprobadas (incluyendo equivalencia batch vs. incremental, fusiones con linaje, redacción de `FIRMS_KEY`, GeoParquet + checksums SHA-256, reconstrucción histórica completa e integración PostGIS con `ST_IsValid` y `ST_DWithin`).
- **Limitación de entrada documentada:** `docs/product/` no existía en el repositorio al iniciar Fase 1 (ADR-008).
- **Limitaciones científicas abiertas (diferidas a fases posteriores):** Sin validación de superficie quemada (Sentinel-2 dNBR), sin transporte atmosférico de humo (WRF-SMN + CAMS) y sin integración NRT en vivo continua en esta fase.

---

## 6. Actualización Phase 1.1 (`v1.1.0` — Remediación Controlada)

Tras la auditoría independiente (`audit/phase_1/`), se ejecutó la remediación controlada `v1.1.0` sobre la base PostGIS aislada `humo_v1_1_0` y GeoParquet `data/platform/derived/v1.1.0/` (preservando intacta `v1.0.0`):
- **Reconstrucción histórica `v1.1.0`:** `17.676` leídas, `17.672` insertadas, `4` duplicadas, `164` eventos (`142` canónicos, `22` `merged`), `0` inserciones y `0` snapshots duplicados en la segunda corrida idempotente.
- **Villarrica (`AUD-001`):** `5` eventos `volcanic_or_persistent_source` (`381` det.), `0` falsos incendios confirmados (coherente entre `SP` y `NRT`).
- **Compuerta externa (`AUD-010`):** `0` eventos `externally_confirmed_wildfire` sin evidencia externa verificable (`37` `probable_wildfire`, `26` `suspected_wildfire`, `71` `thermal_detection`, `5` `volcanic_or_persistent_source`, `2` `unclassified`, `1` `other_thermal_anomaly`).
- **Integridad geométrica y contable (`AUD-002`, `AUD-006c`, `AUD-009`):** `MultiPolygon` real (error máx. área `0,0288%`), `0` doble conteo (`17.672 == 17.672` det., `412.159,60 MW`), `content_sha256` determinista entre PostGIS y SQLite limpio.
- **Piloto multisensor `v1.1.0-multisensor-pilot`:** `1.605` detecciones consolidadas en `2` eventos canónicos (`probable_wildfire`, sin el falso evento `type=2` aislado de `v1.0.0`).
- **Registro completo:** [`docs/platform/REMEDIATION_LOG.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/platform/REMEDIATION_LOG.md) y [`audit/phase_1_1/FINAL_VERDICT.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_1/FINAL_VERDICT.md).
