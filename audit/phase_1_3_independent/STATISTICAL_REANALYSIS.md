# HUMO Phase 1.3 — Reanálisis Estadístico Independiente (`STATISTICAL_REANALYSIS.md`)

**Auditoría científica independiente — Fecha:** 2026-12-25  
**Artefactos auditados:** [validation_metrics.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/validation/v1_3/validation_metrics.json), [metrics.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/validation/metrics.py)  
**Salida reproducible:** [sampling_and_stats_audit.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/outputs/sampling_and_stats_audit.json)

---

## 1. Recálculo de métricas principales e intervalos de confianza Wilson (95 %)

A partir de los **38 registros individuales** en `validation_metrics.json["events"]`:

| Métrica | Valor reportado | Recálculo independiente | IC Wilson 95 % |
|---|---:|---:|---|
| Verificabilidad (`35 / 38`) | 92,11 % | **92,11 %** (`35/38`) | `[79,20 %, 97,28 %]` |
| No verificables (`2` nubes + `1` inconcluso) | 3 | **3** (`7,89 %`) | — |
| Precisión condicional `probable + suspected` (solo verificables `20/23`) | 86,96 % | **86,96 %** (`20/23`) | `[67,87 %, 95,46 %]` |
| **Precisión conservadora `probable + suspected` (no verificables como FP `20/25`)** | *No reportada* | **80,00 %** (`20/25`) | `[60,87 %, 91,14 %]` |
| Precisión `probable_wildfire` aislada (`17/19`) | *No reportada* | **89,47 %** (`17/19`) | `[68,61 %, 97,06 %]` |
| Precisión `suspected_wildfire` verificables (`3/4`) | *No reportada* | **75,00 %** (`3/4`) | `[30,06 %, 95,44 %]` |
| Precisión `suspected_wildfire` conservadora (`3/6`) | *No reportada* | **50,00 %** (`3/6`) | `[18,76 %, 81,24 %]` |

### Matriz de confusión recalculada (`pre_evidence_tier` vs. `final_phenomenon_label`)

| Clase HUMO (`pre_evidence_tier`) | `wildfire` | `landfill_urban` | `volcanic` | `unverifiable_cloud_occluded` | `inconclusive` | Total |
|---|---:|---:|---:|---:|---:|---:|
| `probable_wildfire` | 17 | 2 | 0 | 0 | 0 | **19** |
| `suspected_wildfire` | 3 | 1 | 0 | 1 | 1 | **6** |
| `thermal_detection` | 3 | 1 | 0 | 1 | 0 | **5** |
| `volcanic_or_persistent_source` | 0 | 0 | 5 | 0 | 0 | **5** |
| `unclassified` | 1 | 1 | 0 | 0 | 0 | **2** |
| `other_thermal_anomaly` | 1 | 0 | 0 | 0 | 0 | **1** |
| **Total** | **25** | **5** | **5** | **2** | **1** | **38** |

*Nota sobre sensibilidad Sentinel-2:* Al menos **1 evento (`EVT-20240225-4183S-7122W-51052303`, `unclassified`) pierde su confirmación S2** cuando se corrige el bug de reflectancia negativa (`1,36 ha -> 0,72 ha`).

---

## 2. Hallazgo Crítico: Hipótesis H3 usa un recorte post-hoc (`nearest_locality_km <= 6.0`)

En `validation_metrics.json`, la hipótesis `H3_small_periurban_non_wildfire_rate` reporta **`3/3` (`100 %`, `total = 6`)**. Sin embargo, al inspeccionar [metrics.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/validation/metrics.py#L62-L68):

```python
    h3_pool = [
        e for e in consolidated_events
        if e["detection_count"] <= 2 and float(e.get("nearest_locality_km", 999.0)) <= 6.0
    ]
```

El umbral `nearest_locality_km <= 6.0` **no corresponde a ningún parámetro del clasificador ni del muestreo**, sino que recorta exactamente a los 3 eventos verificables del Vertedero de Bariloche (y 3 no verificables) excluyendo los 3 incendios reales del estrato `suspected_wildfire`:
- Sobre el estrato real `suspected_wildfire` (`n=6`, `4` verificables): hay **3 incendios reales y solo 1 evento no-incendio** → tasa real de no-incendio = **`25,00 %` (`1/4`, IC 95 % `[4,56 %, 69,94 %]`)** entre verificables, o **`16,67 %` (`1/6`, IC `[3,01 %, 56,35 %]`)** sobre el total.
- Presentar `H3 = 100 % (3/3)` constituye una **definición post-hoc (data-peeking)** que invierte la conclusión real sobre `suspected_wildfire`.

---

## 3. Fragilidad estadística de H1 y H2

- **H1 (`16/16 = 100 %`, IC `[80,64 %, 100 %]`):** Resultado sólido dentro de `probable_wildfire >= 10`, pero limitado a eventos grandes (80 % de los `>=10` del universo) y afectado en 9 eventos por `|dNBR| > 2.0` antes de corregir el offset (aunque 9 de esos eventos también cuentan con registro documental de agencia).
- **H2 (`5/5 = 100 %`, IC `[56,55 %, 100 %]`):** Los 5 eventos corresponden al **mismo volcán (Villarrica)**, por lo que representan **N = 1 sitio independiente**. No demuestra capacidad de generalización a otros volcanes ni distingue incendios de ladera próximos a volcanes.
- **Sensibilidad por deduplicación de sitio:** Los 3 falsos positivos de `probable + suspected` corresponden todos al mismo sitio (Vertedero Bariloche). Colapsándolos a 1 sitio único, la precisión condicional sería `20/21 = 95,24 %`, pero eso también reduce la diversidad efectiva de la muestra.

---

## 4. Métricas que NO pueden calcularse

Con el diseño actual de Phase 1.3 **es estadísticamente ilegítimo calcular**:
1. **Recall / Sensibilidad global de HUMO:** No existe muestreo independiente de incendios reales no detectados por VIIRS/HUMO ni validación del 73,24 % de eventos no muestreados (`104/142`).
2. **Especificidad y Tasa de Verdaderos Negativos:** No hay muestra de control negativo en terreno sin detecciones térmicas.
3. **Tasa de falsos positivos global del catálogo (142 eventos):** Dado que `thermal_detection` (50 % del catálogo) solo fue muestreado al 7,04 % (`5/71`), la precisión o FPR ponderada por el universo tendría intervalos de confianza demasiado anchos y sesgo de selección.
4. **F1-score o Accuracy global de la plataforma:** Carecen de sentido sin recall ni ground truth completo del universo.
