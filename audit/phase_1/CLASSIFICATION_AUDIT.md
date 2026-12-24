# Auditoría de Clasificación y Casos Históricos — HUMO Phase 1 (`CLASSIFICATION_AUDIT.md`)

**Alcance:** Reglas exactas de [`classifier.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/classifier.py), validez semántica de `evidence_tier` y `uncertainty_flags`, análisis cuantitativo (Sección 11) y auditoría de los 3 casos históricos (54 eventos `<50`, Volcán Villarrica, y Esquel/Trevelin).  
**Evidencia primaria:** [`historical_quantitative.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/historical_quantitative.json), [`recovered_54_events.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/recovered_54_events.csv), [`villarrica_all_events.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/villarrica_all_events.csv), [`esquel_event_detail.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/esquel_event_detail.json), [`sensitivity_analysis.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/sensitivity_analysis.json).

---

## 1. Reglas Exactas de Clasificación (`classifier.py:22-83`)

Sobre las detecciones activas (`superseded_by is None`) de un evento, `classify_event_evidence()` calcula:
- `n = len(dets)`, `static_count` (`source_class in {"active_volcano", "other_static"}`), `water_count` (`"offshore_water"`), `nom_high` (`confidence_tier in {"nominal", "high"}`), `low_only` (`"low"`), `frp_max`, `n_overpasses = len({(acq_date, acq_time_hhmm[:3])})`.

Orden de evaluación (cascada `if/elif`):
1. `static_or_volcanic`: `static_count > n / 2.0`.
2. `single_detection_unconfirmed`: `n == 1`.
3. `low_confidence_anomaly`: `water_count > n / 2.0` o `(nom_high == 0 and low_only >= 2)`.
4. `confirmed_wildfire`: `(n_overpasses >= 2 and nom_high >= 2)` o `(nom_high >= 5 and frp_max >= 25.0)`.
5. `probable_wildfire`: `nom_high >= 2` o `(n >= 3 and n_overpasses >= 2)`.
6. `low_confidence_anomaly`: resto.

---

## 2. Respuestas a las 7 Preguntas Críticas

1. **¿Utiliza evidencia independiente o solo características del mismo clustering?**  
   **Solo características internas de FIRMS y del propio clustering** (`n`, `n_overpasses`, `confidence_tier`, `frp_max`, `firms_type`). No consulta ninguna fuente independiente (ni cobertura de suelo, ni volcanes, ni áreas quemadas, ni partes oficiales).
2. **¿El número de detecciones influye de manera excesiva?**  
   Sí, junto con el bucket de 10 minutos: **2 detecciones** nominales en 2 buckets (`05:39` y `05:40` de **una misma pasada**, o dos días seguidos con `4,67 MW` en Bariloche) bastan para alcanzar `confirmed_wildfire`.
3. **¿El FRP se interpreta correctamente?**  
   En `classifier.py` solo se usa `frp_max >= 25.0` como compuerta en la rama de 1 sola pasada (`nom_high >= 5`); sin embargo, en `comparison.py`, `VALIDATION_REPORT.md` y `explain_event`, `frp_total_mw` se presenta como indicador de magnitud/importancia del evento sin distinguir entre potencia radiativa instantánea, duración y número de satélites.
4. **¿Distingue incendios de actividad volcánica?**  
   **No de forma confiable.** Depende exclusivamente de que FIRMS marque `type=1` (`active_volcano`). Cuando FIRMS marca `type=0` sobre el cráter del Villarrica —o cuando se usa `NRT` (sin `type`)— el algoritmo clasifica el volcán como `confirmed_wildfire`.
5. **¿Qué sucede con quemas agrícolas, industriales y otras fuentes térmicas?**  
   Toda quema agrícola, basural, quema de residuos o fuente industrial no marcada por FIRMS como `type=2` (especialmente si ocurre en 2 días o en 2 pasadas) recibe la etiqueta **`confirmed_wildfire`** o **`probable_wildfire`**. En `v1.0.0`, el mismo punto periurbano en Bariloche (`-41.17°, -71.35°`, ~5,7 km del centro) aparece repetidamente como evento independiente (`2024-12-02`, `2024-12-09`, `2024-12-31`, `2025-01-27`, `2026-01-07`) clasificado como `confirmed_wildfire`/`probable_wildfire`.
6. **¿La clasificación es sensible a la región geográfica?**  
   Indirectamente sí: en zonas de alta nubosidad o latitud alta varía la frecuencia de sobrepasos, y el umbral `scan >= 0.65` y `type=1` depende de las máscaras estáticas globales de FIRMS, no de una capa regional patagónica.
7. **¿Se puede llamar `confirmed_wildfire` a un evento sin confirmación externa?**  
   **No.** Llamar `confirmed_wildfire` a una anomalía térmica agrupada puramente por reglas internas (como 2 píxeles nocturnos sobre el cráter del Villarrica o 24 píxeles en 1 minuto cruzando `04:59/05:00`) constituye una **sobreafirmación científica**.

### Propuesta Arquitectónica: Separar Detección Térmica de Identificación Semántica
Se recomienda dividir `evidence_tier` en dos ejes ortogonales:
- **Eje 1 — Persistencia / Calidad de Anomalía Térmica (`thermal_persistence_tier`):** `single_detection`, `single_overpass_cluster`, `multi_overpass_persistent`, `multi_sensor_corroborated`, `low_confidence_cluster`.
- **Eje 2 — Atribución Semántica del Fenómeno (`phenomenon_class`):** `unattributed_thermal_anomaly` (por defecto hasta cruzar con máscaras externas), `probable_volcanic_or_static` (por máscara espacial de volcanes SERNAGEOMIN/Smithsonian + industria/basurales), `externally_confirmed_wildfire` (solo tras validación SNMF/APN/Sentinel-2 dNBR).

---

## 3. Auditoría de Casos Históricos (`v1.0.0`)

### A. Los 54 eventos pequeños recuperados (`< 50` detecciones)
Fuente: [`recovered_54_events.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/recovered_54_events.csv) (29 `confirmed_wildfire`, 25 `probable_wildfire`):
- **Con evidencia externa verificada en esta auditoría:** **0/54** (ninguno cuenta aún con cruce SNMF/APN/Sentinel-2 en el repositorio; requieren el protocolo de [`VALIDATION_PROTOCOL.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/VALIDATION_PROTOCOL.md)).
- **Posibles falsos positivos volcánicos (Villarrica):** **5 eventos** (`EVT-20231123-3942S-7195W-c1e52927`, `EVT-20231219-3942S-7195W-39bf76cf`, `EVT-20240110-3942S-7192W-8496eaf1`, `EVT-20240211-3941S-7195W-2fba0b1a`, `EVT-20240303-3942S-7194W-92d85766`), todos a `0,27–1,05 km` del cráter del Volcán Villarrica y 100% nocturnos.
- **Artefacto de bucket de 10 minutos (1 sola pasada real):** **1 evento** (`EVT-20251118-4217S-7142W-41f3c923`, 24 det. a las `04:59` y `05:00` UTC, `0,017 h` de duración, `61,24 MW`), promovido falsamente a `confirmed_wildfire` con 1 única pasada.
- **Posibles rebrotes / escisiones cercanas a mega-incendios (`<= 12 km` y `<= 30 días`):** **7 eventos** (incluyendo los 5 de Villarrica más `EVT-20260104-4233S-7188W-bc714837` y `EVT-20250206-4214S-7140W-26c5d474`).
- **Candidatos periurbanos / bajo FRP (`<= 5 km` de localidad, `frp_max < 25 MW`):** **9 eventos** (ej. `EVT-20260303-4110S-7117W-fb748f4b` con `0,32 MW` totales a `3,29 km` de Dina Huapi; múltiples eventos recurrentes en `-41.17°, -71.35°` cerca de Bariloche).
- **Con muy pocas observaciones (`<= 5` detecciones):** **41 de 54 (`75,9%`)**; con `<= 2` detecciones: **23 (`42,6%`)**.
- **Con FRP pico elevado (`frp_max >= 50 MW`):** **8 eventos** (ej. `EVT-20260110-4234S-7180W-2743effc` con `371,36 MW` en 14 det., y `EVT-20251228-4003S-7094W-7251d5d9` con `152,75 MW` en **solo 3 det. de 1 sola pasada** — alta intensidad térmica instantánea no implica gran superficie quemada).
- **Conclusión:** Todos los 49 no-volcánicos requieren inspección manual/Sentinel-2 antes de presentarse como "54 incendios reales recuperados".

### B. Volcán Villarrica (`villarrica_all_events.csv`)
Dentro de `10 km` del cráter (`-39.420°, -71.939°`) existen **15 eventos (381 detecciones)**:
- **5 eventos `static_or_volcanic`** (`329` det., `type=1`).
- **5 eventos `confirmed_wildfire`** (`47` det., `type=0`, `0,27–1,05 km` del cráter, **100% nocturnos**, intercalados temporalmente entre nov-2023 y mar-2024 durante la actividad volcánica).
- **5 eventos `single_detection_unconfirmed`** (`5` det., `type=0`, `0,47–2,63 km` del cráter, 100% nocturnos).
- **Diagnóstico:** El aislamiento de Villarrica depende **exclusivamente** de una regla basada en `firms_type == 1` (`associator.py:134`). No existe máscara geográfica del cráter, por lo que tanto las detecciones `type=0` como cualquier corrida en `NRT` contaminan el catálogo con falsos incendios forestales confirmados.

### C. Esquel / Trevelin (`EVT-20260220-4317S-7166W-b38d2321`)
- **Observaciones:** 26 detecciones (`25 nominal`, `1 high`), 100% nocturnas, en **4 pasadas reales** (`2026-02-20 05:40` [2 det., `6,46 MW`], brecha de **`94,75 h`** hasta `2026-02-24 04:25` [11 det., `72,86 MW`] y `2026-02-24 06:05` [11 det., `86,68 MW`], y cierre `2026-02-25 05:46` [2 det., `1,80 MW`]).
- **Intensidad y escala:** `frp_total_mw = 167,80 MW`, `frp_max_mw = 15,02 MW`, `frp_mean_mw = 6,454 MW` (intensidad baja-moderada); `thermal_envelope_km2 = 5,652 km²`; a `16,98 km` de Trevelin y `55,64 km` del centroide de Cholila (`10,01 días` tras su cierre).
- **Evaluación:** Las 26 detecciones en 4 pasadas y 3 fechas sostienen la existencia de una **anomalía térmica real y persistente**, pero **no bastan por sí solas** para afirmar un incendio forestal independiente confirmado. Se requiere Sentinel-2 (dNBR del 20–28 feb 2026) y parte oficial de Chubut/SNMF para descartar quema rural/forestal controlada o rebrote periférico. Su estado `cooling` refleja únicamente el corte temporal del archivo (`2026-03-03`).

---

## 4. Evaluación Cuantitativa y Sensibilidad (Sección 11)

- **Distribución `v1.0.0` (140 canónicos / 17.672 det.):** Mediana de detecciones por evento `2,0` (`p25 = 1,0`, `p75 = 3,25`, `p90 = 35,3`, `máx = 4.991`). Mediana de FRP por detección `6,685 MW` (`p90 = 60,58 MW`, `máx = 599,88 MW`). Tasa de duplicados crudos `4 / 17.676 = 0,023%`.
- **Sensibilidad paramétrica (`sensitivity_analysis.json`):**
  - Variando `max_gap_hours` (`24 → 168 h` con `r = 3,5 km`): eventos canónicos pasan de **`284 → 127`**, `static_or_volcanic` de **`41 → 2`**, `recovered_lt50` de **`92 → 51`**, y **`102` detecciones** cambian de categoría en `24 h`.
  - Variando `base_assoc_km` (`1,5 → 7,0 km` con `gap = 120 h`): fusiones caen de **`92 → 3`**, eventos canónicos de **`154 → 133`**, y `25` detecciones cambian de categoría en `1,5 km`.
- **Métricas no calculables:** Sin un conjunto de referencia etiquetado independientemente, **no pueden calcularse *precision*, *recall*, *F1* ni *accuracy***.
