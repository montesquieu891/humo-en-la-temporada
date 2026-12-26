# Diseño de experimentos (escrito antes de cruzar datos)

**Fecha:** 25/12/2026. **Sello:** el commit que agrega este archivo es anterior a todo resultado. Los desvíos se anotan en §8, sin reescribir lo anterior.

## 1. Qué se sabía al escribirlo

Se había leído toda la documentación de Phases 1 a 1.3.1, incluidos los resultados de los 78 eventos ya analizados. De los datos nuevos se conocían: cantidad de incendios de referencia por año y tamaño, ancho de sus intervalos de fecha, y cantidad de detecciones FIRMS por año. **No se había hecho ningún cruce entre detecciones y referencia.**

## 2. Barrera con los eventos reservados

El catálogo de HUMO empieza el 03/11/2023. Todo el desarrollo usa datos **anteriores al 01/07/2023** (`lab/guard.py` falla si entra algo posterior). Ningún evento, detección ni etiqueta reservada puede entrar. El repositorio de Barberá tiene una actualización 2023–2025 que se superpone con los reservados: **no se descargó**.

## 3. Datos

| Rol | Fuente | Detalle |
|---|---|---|
| Señal | FIRMS, archivo anual por país, calidad estándar | VIIRS S-NPP (desde 20/01/2012), MODIS, VIIRS NOAA-20 (desde 2018) |
| Referencia A | Barberá et al. 2025, perímetros Landsat ≥ 10 ha, NO de Patagonia, hasta 06/2022 | Encontrados con NBR/NDVI y editados a mano. Los focos MODIS solo se usaron para fechar algunos |
| Referencia B | CONAF vía Miranda et al. 2022 (PANGAEA), incendios ≥ 10 ha, Chile, hasta 06/2018 | Punto de ignición, fechas y superficie. Es un registro administrativo |

**Particiones, por año de incendio (julio a junio):** DEV = 2012–2016. TEST = 2017–2022. TRANSFER = Chile al sur de 38° S. Los parámetros se eligen solo en DEV. TEST se mira una vez por experimento.

**Coincidencia (primaria):** detección a ≤ 750 m del perímetro y entre 7 días antes de la cota inferior y 7 después de la superior (la más amplia de imagen, registro y fecha puntual). Sensibilidad: 375 y 1.500 m. **Complejo:** perímetros a ≤ 1 km con ventanas superpuestas; es la unidad de análisis y de *bootstrap*.

## 4. Experimentos

**E1. ¿Qué proporción de los incendios ≥ 10 ha ve el satélite?** Fracción con al menos una detección S-NPP, por tamaño. *Control:* misma zona con la ventana corrida ±1 y ±2 años, que mide la coincidencia por azar. En Chile, radio = 1 km + radio del círculo de igual superficie, y de 1 día antes de la ignición a 2 después del control. También: aporte de MODIS y NOAA-20.
- H1: la detección supera 80 % en ≥ 100 ha y es menor en 10–25 ha.

**E2. ¿Qué algoritmo agrupa mejor?** Candidatos: A0, el asociador v1.3.1 sin cambios; A1, componentes conexas espacio-tiempo (radio, ventana); A2, ST-DBSCAN; A3, HDBSCAN; A4, seguimiento de objetos por envolvente (tipo FEDS); A5, radio que crece con el tiempo transcurrido.
- *Métrica primaria:* F1 BCubed sobre detecciones con referencia, con igual peso por complejo. *Secundarias:* eventos por complejo, eventos que unen dos o más complejos, pares que se separan al llegar datos nuevos (inestabilidad), tiempo.
- H2: algún candidato supera a A0 en TEST en ≥ 0,02 con IC 95 % pareado que excluye 0. Si no, se elige el más simple entre los que no son peores que A0 en más de 0,02.

**E3. ¿Se pueden marcar fuentes recurrentes sin descartar incendios?** Recurrencia causal: meses distintos con detecciones a ≤ 1 km en los 36 meses que terminan 30 días antes del evento. Umbral: el menor de {3, 4, 6, 9} que marque ≤ 2 % de los incendios de referencia en DEV. *Criterio:* ≤ 5 % en TEST. **La marca anota; nunca descarta.** Se compara con el campo `type` de FIRMS y con el catálogo de volcanes.

**E4. ¿Qué dice la señal térmica sobre si hubo un incendio mapeable?** Objetivo bien definido: *el evento corresponde a un incendio mapeado ≥ 10 ha*. **La clase 0 no significa "no hubo incendio".** Modelos: M0 clase térmica actual; M1 logaritmo del número de detecciones; M2 logística con pocas variables; M3 *gradient boosting*. Métricas en TEST: precisión media, Brier, calibración. Se elige el más simple a ≤ 1 error estándar del mejor en validación cruzada dentro de DEV.
- H4: M1 o M2 mejora el Brier de M0 en TEST con IC que excluye 0.

**E5. ¿Se puede estimar superficie con la señal térmica?** Envolvente actual contra regresión log-log con intervalos conformes al 90 %, ajustada en DEV. *Criterio:* cobertura en TEST entre 80 y 97 %.

**E6. ¿Cuánto falla la prueba de cicatriz Sentinel-2 actual?** Se corre `verify_event_s2_dnbr` sin cambios sobre la envolvente térmica de los incendios detectados de 2019–2022 y, como control negativo, sobre la **misma envolvente un año antes**. Da sensibilidad y tasa de falsa cicatriz, que hoy no existen. Se excluyen controles con otro incendio de referencia en esa ventana.

**E7. ¿Qué omite MCD64A1?** Lector actual sobre los mismos incendios: detección por tamaño y razón de superficies.

## 5. Inferencia

*Bootstrap* por complejo, 2.000 réplicas, semilla 20261225. Con proporciones 0 o 1, Wilson. Nada con n < 5 lleva intervalo.

## 6. Qué no se va a poder concluir

- Omisión de incendios < 10 ha: la referencia no los tiene.
- Precisión respecto de "incendio": un evento sin perímetro puede ser un incendio chico, una quema, un vertedero o un error.
- Que el desempeño de 2012–2022 se mantenga en 2023–2026. Eso lo mide la auditoría sobre los 64 reservados.

## 7. Reglas de abandono

Un algoritmo más complejo que no mejora en TEST se descarta. Una fuente que no agrega incendios detectados ni información se descarta para esa función. Una hipótesis fallida se informa como fallida.

## 8. Desvíos

(vacío al sellar)

*Agregado el 25/12/2026, después de E1–E7. Lo anterior no se modificó.*

1. **Geometría:** los perímetros se amplían tras simplificarlos a 10 m, por tiempo de cálculo.
2. **E2:** se agregó el F1 de complejos con ≥ 5 focos y A1 con los parámetros de producción. No cambian la decisión.
3. **E4–E6:** la unidad es el evento de producción (A0), no el de un candidato, porque H2 falló.
4. **E3:** el criterio de TEST (≤ 5 %) se cumple solo como estimación puntual (0 de 30; el límite superior es 11 %).
5. **Análisis posteriores, no planificados:** `diag_missed.py` (incendios no detectados, vertedero, Cordón Caulle) y `posthoc_online_and_power.py` (primeras horas, precisión de la auditoría). Son exploratorios.
6. **E8, agregado después de ver E6 y antes de correrlo.** Pregunta: ¿qué fracción de los eventos **sin** incendio de referencia puede resolver la prueba Sentinel-2? Muestra al azar simple de 40 eventos dentro del área de referencia, desde el 15/12/2018 hasta el fin de TEST, con la semilla del estudio. Se informa la proporción con cicatriz, sin cicatriz y no evaluable. **No hay criterio de éxito:** es descriptivo. Una cicatriz sin perímetro no es un error de nadie: puede ser un incendio menor de 10 ha.
