# Investigación y referencias

> **Sin validación científica independiente.** Son resultados de desarrollo, obtenidos por quien construyó el prototipo, con datos de 2012 a 2022. La auditoría independiente de Phase 1.3 sigue en **FAIL** y la de esta investigación no se hizo. No usar estas cifras como desempeño de HUMO.

Se distingue: **[M]** medido en esta investigación, **[L]** leído en la fuente o en su resumen, **[G]** conocimiento general no verificado acá.

## 1. Referencias independientes encontradas

| Referencia | Qué aporta | Límites |
|---|---|---|
| **Barberá et al. 2025**, *Fire Ecology*, [10.1186/s42408-025-00353-8](https://doi.org/10.1186/s42408-025-00353-8), datos en [GitHub](https://github.com/barberaivan/patagonian_fires) | Perímetros Landsat ≥ 10 ha, 1998–2022, noroeste de la Patagonia argentina, encontrados con NBR/NDVI y editados a mano [L]. 118 caen en el período VIIRS [M] | Sin incendios < 10 ha. Fechas aproximadas (ventana mediana de 30 días) [M]. **Sin licencia explícita:** se usa y se cita, no se redistribuye. Focos y registros solo se usaron para fechar [L] |
| **CONAF** vía Miranda et al. 2022, [PANGAEA 941127](https://doi.org/10.1594/PANGAEA.941127), CC-BY-4.0 | 944 incendios ≥ 10 ha al sur de 38° S en el período VIIRS, con fecha y superficie [M] | Punto de ignición, no perímetro. Otro régimen: plantaciones y quemas |

**Aviso para la auditoría:** el repositorio de Barberá tiene una **actualización 2023–2025** que se superpone con los eventos reservados. No se abrió ni se descargó. Es la mejor referencia disponible para que un tercero mida desempeño.

## 2. Antecedentes técnicos

- **Detección VIIRS 375 m.** Algoritmo de Schroeder et al. 2014 [G]. Una estimación global reciente da 78 % de detección para MODIS y 88 % para VIIRS (Sofiev y Kouznetsov, *Geoscientific Model Development*, 2026) [L, resumen]. Acá, por incendio y no por píxel: 52 % y 64 % [M]. Son definiciones distintas y no se contradicen.
- **Seguimiento de objetos (FEDS).** [Chen et al. 2022](https://doi.org/10.1038/s41597-022-01343-0): sigue el perímetro cada 12 h en California [L]. Está pensado para incendios grandes. Reproducido en versión simple (A4), no supera a producción acá [M].
- **Máscara de anomalías estáticas de FIRMS.** Grilla de 400 m, ≥ 5 detecciones en 2023, experimental (blog de FIRMS en wiki.earthdata.nasa.gov, 28/02/2025) [L]. Misma idea que la recurrencia causal de E3, pero con umbral fijo y un solo año.
- **Aprendizaje con positivos y no etiquetados (PU).** Sin supuestos, la proporción de incendios entre los no etiquetados **no es identificable** ([1808.08755](https://arxiv.org/abs/1808.08755), [1809.03207](https://arxiv.org/abs/1809.03207), [2303.08269](https://arxiv.org/abs/2303.08269)) [L]. Los incendios documentados de HUMO son más grandes y más visibles que el resto, así que el supuesto habitual (etiquetado al azar) no se cumple. **Se descarta PU** como vía para estimar precisión.
- **Superficie quemada gruesa.** VNP64A1: omisión ≈ 72 % y comisión ≈ 37 % a escala global [L]. Sentinel-2 en África registra ≈ 80 % más superficie que MODIS [L]. Coherente con E7.

## 3. Lo que esta investigación agrega

| Medida | Resultado |
|---|---|
| Detección VIIRS por incendio en los Andes patagónicos argentinos | 40 / 60 / 88 / 93 % según tamaño |
| Omisión de MCD64A1 en la misma zona | 97 % por debajo de 100 ha (76 de 78) |
| Comparación de cinco algoritmos con perímetros independientes | Ninguno supera al actual |
| Probabilidad calibrada de incendio mapeado según cantidad de focos | Válida en Argentina, no en Chile |
| Sensibilidad y falsa cicatriz de la prueba Sentinel-2 | 24 de 29 y 1 de 28 (E6) |

No se afirma que sean inéditas: es lo que no se encontró en las fuentes revisadas, y la revisión no fue exhaustiva.
