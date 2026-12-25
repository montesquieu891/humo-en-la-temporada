# HUMO Phase 1.3 — Análisis de Falsos Positivos y Fuentes Antropogénicas (`FALSE_POSITIVE_ANALYSIS.md`)

**Auditoría científica independiente — Fecha:** 2026-12-25  
**Salida reproducible:** [evidence_mcd_trace_audit.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/outputs/evidence_mcd_trace_audit.json)

---

## 1. Análisis espacial de los 5 eventos del Vertedero Municipal de Bariloche

Los 5 eventos etiquetados como `landfill_urban` en la muestra (`EVT-20240103-4117S-7135W-dcd989a5`, `EVT-20241209-4117S-7136W-ee7543ca`, `EVT-20241231-4117S-7135W-242f3664`, `EVT-20260107-4117S-7135W-abdb8535`, `EVT-20260226-4117S-7135W-689269a9`) **no son eventos espacialmente independientes**: todos se concentran en torno a **`-41.17108°, -71.35215°`** (Vertedero Municipal de San Carlos de Bariloche sobre RN40), dentro de un mismo componente conexo de `< 2 km`.

En la muestra, esos 5 eventos se repartieron entre:
- `probable_wildfire`: **2** (`EVT-20241209-4117S-7136W-ee7543ca`, `EVT-20260107-4117S-7135W-abdb8535`)
- `suspected_wildfire`: **1** (`EVT-20241231-4117S-7135W-242f3664`)
- `thermal_detection`: **1** (`EVT-20260226-4117S-7135W-689269a9`)
- `unclassified`: **1** (`EVT-20240103-4117S-7135W-dcd989a5`)

Esto generó **3 de los 3 falsos positivos** observados dentro de `probable_wildfire + suspected_wildfire`.

---

## 2. Impacto no muestreado en el catálogo completo (`v1.1.1`, 142 eventos)

Al consultar todo el catálogo canónico `v1.1.1` alrededor de `-41.17108°, -71.35215°`:
- **Dentro de 2 km del vertedero:** existen **10 eventos canónicos** (`4` `thermal_detection`, `3` `suspected_wildfire`, `2` `probable_wildfire`, `1` `unclassified`), de los cuales **5 permanecen sin validar fuera de la muestra**.
- **Dentro de 5 km del vertedero:** existen **17 eventos canónicos** (`7` `thermal_detection`, `6` `suspected_wildfire`, `3` `probable_wildfire`, `1` `unclassified`).

La ausencia de un catálogo territorial de fuentes fijas antropogénicas provoca **falsos positivos sistemáticos y recurrentes** en el mismo punto geográfico cada temporada.

---

## 3. Insuficiencia de la proximidad a localidades y requerimientos territoriales

En el catálogo `v1.1.1`:
- **35 eventos** se encuentran a `<= 6 km` de una localidad (`17` `thermal_detection`, `11` `suspected_wildfire`, `6` `probable_wildfire`, `1` `unclassified`).
- **47 eventos** se encuentran a `<= 10 km` de una localidad (`19` `thermal_detection`, `14` `suspected_wildfire`, `12` `probable_wildfire`, `1` `unclassified`, `1` `other_thermal_anomaly`).

Sin embargo, el clasificador **no utiliza contexto territorial** para distinguir interfaz urbano-forestal (WUI) de instalaciones industriales o vertederos, y una regla simplista por distancia a localidades degradaría incendios periurbanos reales (ej. Epuyén, El Bolsón). Para resolver este problema sin falsos negativos en WUI se requieren capas territoriales explícitas (que corresponden a Phase 4):
1. Catastro verificado de vertederos, basurales, plantas industriales, aserraderos, yacimientos y antorchas hidrocarburíferas.
2. Cobertura y uso del suelo (bosque nativo, matorral, plantación forestal, urbano, agrícola, suelo desnudo).
3. Análisis de persistencia térmica multi-anual en celdas estacionarias de `< 500 m` separado de propagación espacial.
