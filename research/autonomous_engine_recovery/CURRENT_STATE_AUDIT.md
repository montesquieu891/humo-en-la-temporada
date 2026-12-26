# Auditoría del estado actual (motor v1.3.1)

> **Sin validación científica independiente.** Son resultados de desarrollo, obtenidos por quien construyó el prototipo, con datos de 2012 a 2022. La auditoría independiente de Phase 1.3 sigue en **FAIL** y la de esta investigación no se hizo. No usar estas cifras como desempeño de HUMO.

**Fecha:** 25/12/2026. **Base:** commit `0794711`. Se separa lo que dice la documentación del proyecto, lo que se verificó en el código y lo que se midió en esta investigación con datos anteriores al 01/07/2023.

## 1. Estado declarado por el proyecto

| Dato | Valor (documentación de Phase 1.3.1) |
|---|---|
| Catálogo | 142 eventos canónicos, 17.672 detecciones, desde el 03/11/2023 |
| Con incendio documentado / superficie quemada / refutados / en conflicto / sin verificar | 23 / 13 / 5 / 1 / 100 |
| Analizados / reservados | 78 (38 elegidos a mano + 40 al azar) / 64 |
| Muestra al azar resuelta | 24,6 % |
| Compuertas | Ingeniería: condicional. **Científica: FAIL.** Integridad: condicional. **Auditoría independiente: FAIL** |

## 2. Qué funciona y conviene conservar

- **Ingesta, normalización y deduplicación** de FIRMS, con reconciliación NRT → SP y configuración con hash.
- **Política de evidencia externa** ([evidence_policy.py](../../humo_platform/engine/evidence_policy.py)): solo cuentan documentos trazables y conserva el conflicto.
- **Prueba de cicatriz Sentinel-2** corregida en v1.3.1. Tiene control radiométrico, anillo de referencia y placebos, y declara cuándo no puede evaluar. Se midió por primera vez en E6.
- **Lector MCD64A1**, linaje de eventos, GeoParquet/PostGIS.

## 3. Problemas, por gravedad

### P1. La etiqueta principal afirma más de lo que el dato permite
La regla R6 ([classifier.py](../../humo_platform/engine/classifier.py)) llama `probable_wildfire` a cualquier evento con dos pasadas y dos detecciones de confianza nominal. Eso mide **persistencia térmica**, no incendio. Medido en 2016–2022: de 38 eventos con esa etiqueta, **18 (47 %, IC 95 % 32–63 %)** coinciden con un incendio mapeado de 10 ha o más. El resto no es necesariamente falso, porque la referencia no tiene incendios chicos, pero "probable" no tiene respaldo cuantitativo.

### P2. Las fuentes recurrentes pasan por incendios
- **Vertedero de Bariloche:** 41 eventos a ≤ 2 km en 2012–2023; **18 quedaron como incendio probable o sospechado**. Hay detecciones en 32 meses distintos de 9 años. FIRMS las tipifica como vegetación, así que su campo `type` no ayuda.
- **Cordón Caulle:** el catálogo de volcanes ([reference_sources.py](../../humo_platform/engine/reference_sources.py)) ubica el volcán a **8,1 km** del punto que emite calor (−40,521 / −72,148) y usa un radio de 6 km. De 61 eventos en ese punto, 9 quedaron como incendio probable o sospechado.
- El catálogo solo tiene volcanes: no hay historia del lugar.

### P3. Un solo campo mezcla preguntas distintas
`evidence_tier` resume persistencia, tipo de fuente y confirmación documental. Un evento puede tener señal fuerte, fuente recurrente y documento en contra a la vez; la etiqueta única obliga a elegir una y esconde la contradicción.

### P4. No se sabía cuántos incendios se pierden
Ninguna fase estimó omisión. En 2012–2022, VIIRS S-NPP no detectó 43 de 118 incendios mapeados de 10 ha o más (36 %). Con menos de 25 ha se pierden 23 de 38 (61 %).

### P5. La envolvente térmica no es superficie
Va de 0,4 a 7,4 veces el área mapeada (p10–p90 en 2016–2022).

### P6. El FAIL científico no se arregla con mejor código
Tres cuartos de los eventos no se pueden resolver con las fuentes usadas y la muestra es chica. Es un problema de **pregunta y de referencia** (ver [PROBLEM_REFRAMING.md](PROBLEM_REFRAMING.md)).

### P7. Los tests no se reproducen desde un clon
En este worktree: **112 pasan, 3 fallan, 27 se omiten**. Los tres fallos leen `data/raw/firms_crudo_*.csv`, que no se versiona ni tiene respaldo documentado:
`test_ver007_multisensor_pilot_speed_and_consistency`, `test_villarrica_nrt_and_sp_both_volcanic_never_confirmed_wildfire` y `test_multisensor_pilot_and_deterministic_content_sha256`. El "113 pasan" documentado vale solo en la máquina que tiene esos archivos.

## 4. Lo que se sospechaba y resultó falso

**El asociador no es el cuello de botella.** Se esperaba encontrar un algoritmo mejor y ninguno de los cinco probados lo superó en el período de evaluación ([ALGORITHM_COMPARISON.md](ALGORITHM_COMPARISON.md)). Sí se puede simplificar: sus 569 líneas producen casi lo mismo que unas componentes conexas de pocas líneas.

## 5. Qué no se tocó

Ningún archivo de `humo_platform/`, `tests/` ni `audit/`, ni los eventos posteriores al 01/07/2023.
