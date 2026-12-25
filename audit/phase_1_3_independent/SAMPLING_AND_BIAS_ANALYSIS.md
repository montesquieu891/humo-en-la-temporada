# HUMO Phase 1.3 — Análisis de Muestreo, Representatividad y Sesgos (`SAMPLING_AND_BIAS_ANALYSIS.md`)

**Auditoría científica independiente — Fecha:** 2026-12-25  
**Script de verificación:** [audit_sampling_and_stats.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/scripts/audit_sampling_and_stats.py)  
**Salida reproducible:** [sampling_and_stats_audit.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/outputs/sampling_and_stats_audit.json)

---

## 1. Universo de partida vs. muestra evaluada

El catálogo canónico `v1.1.1` ([fire_events.parquet](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/derived/v1.1.1/fire_events.parquet)) contiene **164 filas totales**, de las cuales **142 son eventos canónicos** (`lifecycle_status != 'merged'`) y **22 son eventos fusionados** (`merged`), construidos sobre **17.672 detecciones VIIRS** (0 detecciones MODIS en `v1.1.1`, según [detections.parquet](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/derived/v1.1.1/detections.parquet)).

La muestra de Phase 1.3 ([benchmark_sample.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/validation/v1_3/benchmark_sample.json)) comprende **38 eventos (26,76 % del universo canónico)**, definidos mediante una lista fija codificada manualmente (`STRATIFIED_SAMPLE`) en [run_external_validation.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3/scripts/run_external_validation.py#L21-L66), sin procedimiento probabilístico ni semilla reproducible de muestreo aleatorio estratificado.

---

## 2. Fracciones de muestreo y sesgo estructural por clase y tamaño

| Clase (`evidence_tier`) | Universo (`n=142`) | % Universo | Muestra (`n=38`) | % Muestra | Fracción muestreada |
|---|---:|---:|---:|---:|---:|
| `probable_wildfire` | 37 | 26,06 % | 19 | 50,00 % | 51,35 % |
| `suspected_wildfire` | 26 | 18,31 % | 6 | 15,79 % | 23,08 % |
| `thermal_detection` | 71 | 50,00 % | 5 | 13,16 % | **7,04 %** |
| `volcanic_or_persistent_source` | 5 | 3,52 % | 5 | 13,16 % | 100,00 % |
| `unclassified` | 2 | 1,41 % | 2 | 5,26 % | 100,00 % |
| `other_thermal_anomaly` | 1 | 0,70 % | 1 | 2,63 % | 100,00 % |

Por tamaño en detecciones (`detection_count`):

| Rango de detecciones | Universo | Muestra | Fracción muestreada |
|---|---:|---:|---:|
| `1` detección | 72 | 6 | **8,33 %** |
| `2–4` detecciones | 40 | 10 | 25,00 % |
| `5–9` detecciones | 8 | 2 | 25,00 % |
| `>= 10` detecciones | 22 | 20 | **90,91 %** |

**Hallazgo crítico de representatividad:** El estrato `thermal_detection` representa exactamente el **50,00 % del catálogo canónico (71/142 eventos)**, pero solo recibe **5 eventos en la muestra (7,04 %)**. En contraste, los eventos grandes (`>= 10` detecciones) están sobrerrepresentados al **90,91 % (20/22)**.

---

## 3. Sesgo de severidad, FRP y duración entre muestra y no-muestreados

La comparación cuantitativa entre los **38 eventos muestreados** y los **104 eventos no muestreados** demuestra que la muestra no es representativa de la distribución típica del catálogo:

| Métrica | Mediana Universo (`n=142`) | Mediana Muestra (`n=38`) | Mediana No-Muestreados (`n=104`) | Media Muestra vs. No-Muestreados |
|---|---:|---:|---:|---:|
| `detection_count` | 1,0 | **12,0** | **1,0** | 459,42 vs. 2,06 |
| `frp_max_mw` | 4,25 | **27,24** | **3,09** | 128,95 vs. 6,90 MW |
| `frp_total_mw` | 5,54 | **177,36** | **3,32** | 10.803,26 vs. 15,73 MW |
| `thermal_envelope_km2` | 0,28 | **1,81** | **0,22** | 38,07 vs. 0,37 km² |
| `overpass_count` | 1,0 | **2,0** | **1,0** | 19,95 vs. 1,25 |

La muestra captura **17.458 de las 17.672 detecciones (98,79 % de las detecciones)**, pero deja sin validar al **73,24 % de los eventos (104/142)**, cuya mediana es 1 detección, 1 pasada y 3,09 MW.

---

## 4. Dependencia espacial y pseudorreplicación (N efectivo de sitios)

El agrupamiento por componentes conexos a **5 km** y **10 km** sobre los 38 eventos muestreados revela que solo existen **28 sitios espacialmente independientes a 5 km** y **26 sitios a 10 km**:

1. **Volcán Villarrica (`-39.4189°, -71.9405°`, 5 eventos):** Todos los eventos `volcanic_or_persistent_source` ocurren en el mismo edificio volcánico (`EVT-20231103-3942S-7194W-e01d719f`, `EVT-20231121-3942S-7194W-2fd892d7`, `EVT-20240501-3942S-7194W-ec7f1a5f`, `EVT-20240510-3942S-7194W-0a51b2b1`, `EVT-20240723-3942S-7194W-8ec5f229`). El **N efectivo de volcanes evaluados es 1**.
2. **Vertedero Municipal de Bariloche (`-41.1711°, -71.3522°`, 5 eventos):** Cinco eventos separados temporalmente sobre la misma fuente antropogénica persistente (`EVT-20240103-4117S-7135W-dcd989a5`, `EVT-20241209-4117S-7136W-ee7543ca`, `EVT-20241231-4117S-7135W-242f3664`, `EVT-20260107-4117S-7135W-abdb8535`, `EVT-20260226-4117S-7135W-689269a9`). El **N efectivo de fuentes antropogénicas evaluadas es 1**.
3. **Zona Epuyén / Puerto Patriada (`-42.2591°, -71.4358°`, 3 eventos):** `EVT-20250115-4223S-7142W-64420528`, `EVT-20250208-4229S-7142W-67b83d2d`, `EVT-20260105-4214S-7153W-823eb9a2`.

Además, el catálogo completo `v1.1.1` no contiene **ninguna detección MODIS** (`sensor_counts_detections: {"VIIRS": 17672}`), por lo que la muestra no evalúa en absoluto el comportamiento multi-sensor con MODIS.

---

## 5. Respuesta a la pregunta central

> **¿Los 38 eventos permiten sostener alguna afirmación general sobre el desempeño de HUMO o únicamente describir el comportamiento sobre esa muestra?**

**Únicamente describen el comportamiento sobre la muestra evaluada y sobre eventos grandes (`>= 10` detecciones).** No permiten extrapolar precisión global al catálogo completo de 142 eventos ni a futuras detecciones en Patagonia porque:
1. La selección fue manual (`STRATIFIED_SAMPLE` codificado en Python), no aleatoria estratificada.
2. El 73,24 % del catálogo (104 eventos pequeños, mediana `frp_max_mw = 3,09 MW`, `1` detección) está severamente submuestreado en `thermal_detection` (7,04 %).
3. No existe muestreo negativo fuera de detecciones FIRMS (imposible estimar tasa de omisión o recall).
4. Diez de los 38 eventos corresponden a apenas **2 sitios repetidos** (Villarrica y Vertedero Bariloche).
