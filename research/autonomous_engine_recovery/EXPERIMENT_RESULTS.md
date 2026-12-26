# Resultados de los experimentos

> **Sin validación científica independiente.** Son resultados de desarrollo, obtenidos por quien construyó el prototipo, con datos de 2012 a 2022. La auditoría independiente de Phase 1.3 sigue en **FAIL** y la de esta investigación no se hizo. No usar estas cifras como desempeño de HUMO.

Diseño sellado en el commit `b08900b`, antes de cruzar datos. Todo es anterior al 01/07/2023. Los intervalos son del 95 %. Las cifras salen de [results/](results/).

## Resumen

| Experimento | Hipótesis o criterio | Resultado |
|---|---|---|
| E1 Detección | > 80 % en ≥ 100 ha; menor en 10–25 ha | **Se cumple como estimación puntual** (90 %); el intervalo incluye 80 % |
| E2 Agrupamiento | Algún algoritmo supera a producción | **Falla.** Ninguno |
| E3 Recurrencia | ≤ 5 % de los incendios marcados | **Se cumple como estimación puntual** (0 de 30); el límite superior es 11 % |
| E4 Señal | Mejora la calibración de la etiqueta actual | **Se cumple** con una sola variable |
| E5 Superficie | Cobertura de 80–97 % | **Falla** (68 %) |
| E6 Cicatriz Sentinel-2 | Descriptivo | 24 de 29 eventos de incendio; 1 falsa cicatriz de 28 |
| E7 MCD64A1 | Descriptivo | Casi ciego por debajo de 100 ha |
| E8 Eventos sin referencia (agregado) | Descriptivo | 12 de 40 tienen cicatriz; 0 de 11 en sitios recurrentes |

## E1. ¿Qué incendios ve el satélite?

118 incendios ≥ 10 ha en 103 complejos.

| Tamaño | Argentina, VIIRS S-NPP | Chile, VIIRS S-NPP |
|---|---|---|
| 10–25 ha | 15/38 = 39 % [26–55] | 249/439 = 57 % |
| 25–100 ha | 24/40 = 60 % [45–74] | 252/335 = 75 % |
| 100–1.000 ha | 22/25 = 88 % [70–96] | 143/153 = 93 % |
| ≥ 1.000 ha | 14/15 = 93 % [70–99] | 16/17 = 94 % |
| Todos | **75/118 = 64 % [55–72]** | 660/944 = 70 % [67–73] |

- **Coincidencia por azar** (ventana corrida): 14 de 445 = 3,2 %.
- **Sensibilidad a la distancia:** con 375 m son 73; con 1.500 m, 76. No cambia nada.
- Chile no es comparable de forma directa: usa punto de ignición y otro criterio de coincidencia.
- **Cuatro incendios ≥ 100 ha sin detectar.** Dos no tienen ningún foco en ± 400 días y el mayor, de 1.458 ha (2015), uno solo dos meses después. El cuarto tiene cuatro focos un mes antes de su ventana: puede ser un error de fecha en la referencia.

## E2. Agrupamiento
Detalle en [ALGORITHM_COMPARISON.md](ALGORITHM_COMPARISON.md). Producción: F1 0,924 [0,863–0,975] en TEST. El mejor candidato queda a −0,012 [−0,034; 0,000].

## E3. Fuentes recurrentes
Con 3 meses distintos con calor a ≤ 1 km en los 36 previos:

| | DEV | TEST |
|---|---|---|
| Incendios de referencia marcados | 0 / 54 | 0 / 30 |
| Otros eventos marcados | 15 / 166 (9 %) | 37 / 143 (26 %) |

- `type` de FIRMS: no marca ningún incendio (0 de 84), pero identifica solo 219 de los 416 eventos recurrentes.
- Eventos recurrentes con etiqueta de incendio probable o sospechado hoy: 14 de 69 en TEST.
- **No hay verdad de terreno de que esos sitios no sean incendios.** Por eso son candidatos a verificar.

## E4. Qué significa la señal
Fracción de eventos que coincide con un incendio mapeado ≥ 10 ha:

| Focos en el evento | DEV | TEST |
|---|---|---|
| 1 | 4/95 (4 %) | 5/101 (5 %) |
| 2–4 | 9/59 (15 %) | 7/46 (15 %) |
| 5–9 | 12/27 (44 %) | 4/10 (40 %) |
| 10–24 | 8/15 (53 %) | 4/5 (80 %) |
| ≥ 25 | 21/24 (88 %) | 10/11 (91 %) |

Brier 0,091 contra 0,115 de la etiqueta actual, diferencia [−0,041; −0,004]. **No se transfiere a Chile** (predice 18 %, observado 4,8 %).

**Primeras horas** (posterior, no planificado). Eventos de incendio que llegan a probabilidad ≥ 0,5: 6 de 30 a las 12 h, 9 a las 24 h, 12 a las 72 h, 13 al final.

## E5. Superficie desde focos
Cobertura del intervalo del 90 %: 13 de 19. Error típico: un factor de 1,7. **Hipótesis abandonada.**

## E6. Cicatriz Sentinel-2
Prueba de producción sin cambios.

| | Eventos de incendio (29, de 19 complejos) | Misma zona un año antes (28) |
|---|---|---|
| Cicatriz detectada | **24 (83 %) [64–100]** | **1 (4 %) [0–14]** |
| Señal no robusta | 2 | 1 |
| Sin cicatriz | 3 | 26 |

Intervalos por *bootstrap* de complejos (19 y 18).

- **Funciona donde los focos no alcanzan:** 10 de 12 eventos con 1 a 4 focos.
- **La falsa cicatriz desaparece con la imagen siguiente** (8 días después). Exigir una segunda imagen posterior da 0 de 28 falsas y 18 de 29 eventos de incendio. Es exploratorio: la regla se pensó después de ver el caso.
- **Subestima la superficie:** mediana 0,54 del área mapeada (14 casos con un solo evento por complejo; p10–p90 0,17–0,99), porque solo mide dentro de la envolvente térmica.
- **Límite:** los controles son bosque y matorral que se quemaron al año siguiente. No representan basurales, volcanes ni campos cultivados.

## E7. MCD64A1

| Tamaño | Detecta |
|---|---|
| 10–25 ha | 1/38 |
| 25–100 ha | 1/40 |
| 100–1.000 ha | 17/25 (68 %) |
| ≥ 1.000 ha | 14/15 (93 %) |

Cuando detecta ≥ 100 ha, la superficie es razonable: mediana 1,06 del área mapeada (p10–p90 0,22–1,35). De los 33 que detecta, 32 ya tenían foco VIIRS.

## E8. Eventos sin incendio de referencia
Muestra al azar de 40 sobre 78 eventos del período 2018–2022.

| | Con cicatriz | Sin cicatriz | No robusta o no evaluable |
|---|---|---|---|
| Todos (40) | **12 (30 %) [18–45]** | 26 | 2 |
| En sitios recurrentes (11) | **0 [0–26]** | — | — |
| Fuera de sitios recurrentes (29) | 12 (41 %) [26–59] | — | — |

- **Un evento sin perímetro no es un falso positivo:** casi un tercio tiene superficie quemada.
- Diez de las doce cicatrices miden 6,4 ha o menos: están por debajo del mínimo de la referencia. Las otras dos (52 y 96 ha) pueden ser omisiones de la referencia, diferencias de fecha o falsas cicatrices. No se investigaron.
- Las más chicas (1 a 2 ha) están cerca del límite de la prueba y son las menos seguras.
- La recurrencia y la imagen, que son independientes, coinciden: ningún sitio recurrente mostró cicatriz. Son solo 11 casos.

### Prototipo con y sin imagen

| | Eventos de incendio (29) | | Sin referencia (40) | |
|---|---|---|---|---|
| | Solo señal | Con Sentinel-2 | Solo señal | Con Sentinel-2 |
| Superficie quemada observada | — | **24** | — | **12** |
| Señal compatible con ≥ 10 ha | 12 | 1 | 1 | 0 |
| Fuente recurrente a verificar | 0 | 0 | 11 | 11 |
| Información insuficiente | **17** | **4** | 28 | 17 |

**Es el resultado que ordena la arquitectura:** la imagen, no el modelo sobre focos, es lo que permite concluir.

## Reejecución del prototipo en TEST, solo con señal y contexto

173 eventos, 30 con incendio de referencia.

| Salida actual | Con referencia | | Salida del prototipo | Con referencia |
|---|---|---|---|---|
| `probable_wildfire` | 18/38 (47 %) | | Señal compatible con incendio ≥ 10 ha | **13/15 (87 %) [62–96]** |
| `suspected_wildfire` | 7/31 (23 %) | | Anomalía, información insuficiente | 17/120 (14 %) |
| `thermal_detection` | 5/100 (5 %) | | Fuente recurrente a verificar | 0/38 |

**El costo es visible:** la etiqueta actual cubre 18 de 30 eventos de incendio como "probables" y el prototipo afirma solo 13. Los otros 17 quedan en "información insuficiente" hasta tener imagen o documento. Se cambia cobertura por afirmaciones que se sostienen, y la imagen recupera buena parte (ver E8).

## Reproducibilidad

Se repitieron nueve de los programas (E1, E2 en TEST, E3, E4, E5, E7, diagnósticos, congelado y análisis posteriores) y dieron archivos idénticos. `experiments/check_doc_numbers.py` contrasta con los resultados las cifras principales de los documentos. La búsqueda de parámetros de E2 y las lecturas de imágenes no se repitieron.
