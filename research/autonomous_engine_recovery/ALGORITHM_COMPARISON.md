# Comparación de algoritmos

> **Sin validación científica independiente.** Son resultados de desarrollo, obtenidos por quien construyó el prototipo, con datos de 2012 a 2022. La auditoría independiente de Phase 1.3 sigue en **FAIL** y la de esta investigación no se hizo. No usar estas cifras como desempeño de HUMO.

Datos: 2012–2022, VIIRS S-NPP, contra perímetros Landsat independientes ([diseño](EXPERIMENT_DESIGN.md)). Los parámetros se eligieron en DEV (2012–2016). TEST es 2017–2022.

## 1. Asociación de detecciones en eventos

F1 BCubed con igual peso por complejo de incendios; 1 = agrupamiento idéntico a la referencia. La diferencia es contra producción, con IC 95 % pareado.

| Algoritmo | Parámetros | F1 DEV (42) | F1 TEST (20) | Diferencia en TEST | Complejos unidos con otro, DEV / TEST |
|---|---|---|---|---|---|
| **A0 producción v1.3.1** | 3,5 km, 120 h | 0,913 | **0,924** | — | 8 / 0 |
| A1 componentes conexas | 2 km, 5 d | 0,964 | 0,912 | −0,012 [−0,034; 0,000] | 0 / 0 |
| A1 con parámetros de producción | 3,5 km, 5 d | 0,913 | 0,924 | 0,000 | 8 / 0 |
| A2 ST-DBSCAN | 1,5 km, 15 d, mín. 3 | 0,921 | 0,877 | −0,047 [−0,110; 0,011] | 2 / 0 |
| A3 HDBSCAN | 0,25 km/día, mín. 5 | 0,881 | 0,864 | −0,060 [−0,133; 0,008] | 4 / 0 |
| A4 seguimiento de objetos (tipo FEDS) | 2 km, 5 d | 0,950 | 0,913 | −0,012 [−0,034; 0,000] | 2 / 0 |
| A5 radio creciente | 1 + 0,5 km/día, máx. 3 | 0,950 | 0,911 | −0,013 [−0,039; 0,000] | 2 / 0 |

**La hipótesis H2 falla: ningún candidato supera a producción.** La ventaja de 2 km en DEV (+0,051) viene de no unir incendios vecinos. En TEST no hubo incendios vecinos simultáneos, así que esa ventaja no se pudo poner a prueba.

### Otras propiedades

| | A0 | A1 | A3 HDBSCAN |
|---|---|---|---|
| Pares que se separan cuando llegan datos nuevos | 0 | 0 (garantizado por construcción) | 0,98 % |
| ¿Depende del orden de llegada? | Diseñado para evitarlo | No | — |
| Tiempo para 22.823 detecciones | 11,1 s | 0,2–0,5 s | — |
| Eventos canónicos | 1.922 | 1.944 | — |

A0 y A1 con los mismos parámetros agrupan casi igual: índice de Jaccard de pares **0,9995**. Las diferencias vienen de la ampliación por huella del píxel y del tratamiento de volcanes.

### Decisión

1. **No cambiar el resultado.** Mantener 3,5 km y 120 h como definición de evento.
2. **Cambiar la implementación** por componentes conexas: mismo resultado, más simple, unas 20 veces más rápida, y estable por construcción.
3. **Agregar un nivel "frente"** a 2 km dentro del evento. Todo frente cae entero dentro de un evento, así que se muestran incendios vecinos sin romper identificadores. Es opcional: su utilidad está apoyada solo por DEV.
4. Descartar HDBSCAN (parte incendios: 4,5–6,6 eventos por complejo, y es inestable), ST-DBSCAN y radio creciente. El seguimiento de objetos se justifica recién si se quiere modelar **propagación**, que hoy no es el objetivo.

**Eventos zombi.** Con 5 días de ventana, una fuente permanente puede encadenarse sin fin. No se arregla con otro algoritmo: se marca con la historia del sitio.

## 2. Significado de la señal

Objetivo: el evento corresponde a un incendio mapeado ≥ 10 ha. TEST: 173 eventos, 30 positivos.

| Modelo | AUC | Precisión media | Brier | Diferencia de Brier con M0 |
|---|---|---|---|---|
| M0 etiqueta actual | 0,797 | 0,398 | 0,1152 | — |
| **M1 cantidad de detecciones** | 0,838 | 0,624 | **0,0908** | [−0,041; −0,004] |
| M2 logística, 7 variables | 0,902 | 0,657 | 0,0903 | [−0,044; +0,0005] |
| M3 *gradient boosting* | 0,885 | 0,673 | 0,0930 | [−0,045; +0,013] |

**Decisión: M1.** Una variable, calibrada en TEST (pendiente 1,00; media predicha 17,1 % contra 17,3 % observada), y explicable en una frase. M2 ordena algo mejor, pero la regla fijada de antemano elegía el más simple y su ventaja no es concluyente.

**Límite fuerte:** en Chile el modelo predice 18 % y lo observado es 4,8 %. **No se puede usar fuera de los Andes patagónicos argentinos** sin recalibrar.

## 3. Superficie desde la señal térmica

El intervalo del 90 % cubrió 13 de 19 casos (68 %; el criterio pedía 80–97 %). **Se abandona**: HUMO no informa hectáreas a partir de focos.

## 4. Qué algoritmo usar en cada caso

| Situación | Usar |
|---|---|
| Agrupar focos, histórico o en tiempo casi real | Componentes conexas 3,5 km / 5 d |
| Distinguir frentes o incendios vecinos | Las mismas a 2 km |
| Señalar fuentes recurrentes | Conteo causal de meses con calor a ≤ 1 km en 36 meses |
| Decir cuánto vale la señal | M1, solo en su dominio y fuera de sitios recurrentes |
| Superficie | Imágenes (Sentinel-2 / Landsat), nunca focos |
| Propagación | Seguimiento de objetos, si se abre ese objetivo |
