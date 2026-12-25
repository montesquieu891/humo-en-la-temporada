# Pre-registro — HUMO Phase 4

**Versión:** 1, del 25/12/2026.
**Estado:** aprobado por el usuario el 25/12/2026. No autoriza ninguna implementación ni descarga.
**Qué fija:** hipótesis, datos, distancias, capas, reglas de comparación y criterios de decisión, antes de calcular resultados y de leer las respuestas de los organismos.
**Respaldo:** [propuesta](PHASE_4_IMPLEMENTATION_PROPOSAL.md) (decisiones D1 a D6), [métodos](SPATIAL_ANALYSIS_METHODS.md), [informe](RESEARCH_REPORT.md) y [catálogo de fuentes](DATA_SOURCE_CATALOG.md).

Los valores marcados con † son supuestos de diseño, no resultados. Se fijan acá para no elegirlos después de ver los datos.

## 1. Resumen

1. **El catálogo actual no alcanza para confirmar las hipótesis sobre sitios térmicos.** Ya se cruzó con los vertederos. Sin Bariloche, solo 3 sitios tienen eventos. Lo que salga de ahí es exploratorio.
2. **La prueba se hace con datos que nadie miró:** el archivo de S-NPP de noviembre de 2018 a octubre de 2023 (§3). Descargarlo y procesarlo requiere tu autorización.
3. **Un parte coincide con un evento si sus horarios se superponen con 3 horas de margen†** (§7).
4. **Bariloche queda fuera de las pruebas,** porque es el caso que motivó las hipótesis.
5. **Un resultado negativo o no concluyente se publica igual.**

## 2. Qué se sabía antes de escribir esto

Un pre-registro solo vale para lo que todavía no se miró.

| Ya visto | Consecuencia |
|---|---|
| Cruce de los 142 eventos canónicos con los vertederos de IGN y OSM: 16 tocan alguno | H4-1 y H4-2 no pueden confirmarse con este catálogo |
| Conteos con centroides a 0,375, 0,75, 1,2 y otras distancias | Las distancias de sensibilidad no son ciegas para el catálogo actual |
| Prensa fechada para 7 de los 10 eventos del vertedero de Bariloche, con diferencias horarias de 40 a 65 minutos en dos de ellos | El margen de 3 horas se eligió conociendo esos casos |
| Cobertura WorldCover del vertedero de Bariloche: 57 % suelo desnudo y 36 % pastizal | La regla de H4-2 se escribió conociendo ese valor |
| Cobertura WorldCover de la envolvente de los eventos que tocan un vertedero de OSM | Ídem |
| Coincidencia entre IGN y Ambiente en cinco parques: IoU de 0,980 a 1,000 | H4-4 parte de una expectativa favorable |
| Dos sitios recurrentes sin explicación, con una cantera y un cementerio cerca de uno y un aeropuerto cerca del otro | No pueden sumarse como sitios térmicos para H4-1 (§5.2) |

**No se miró:** el modelo nulo de H4-1, las capas de control, la pertenencia de los eventos a parques, la exposición de localidades y rutas, ningún dato de FIRMS anterior a noviembre de 2023 y ninguna respuesta de organismos.

### Sitios de residuos con eventos en el catálogo actual

Polígonos de IGN y OSM a 500 m o menos entre sí, contados como un sitio. "Evento" significa que la envolvente toca el polígono.

| Sitio | Fuente | Eventos |
|---|---|---:|
| Bariloche | IGN y OSM | 10 |
| Zona de Lago Puelo (`way/912946943`) | OSM | 3 |
| Zona de El Bolsón (`way/1299060842`) | OSM | 2 |
| Junín de los Andes | IGN y OSM | 1 |
| Otros seis sitios | IGN u OSM | 0 |

## 3. Datos

| Muestra | Período y fuente | Uso | Estado |
|---|---|---|---|
| **E, exploratoria** | Catálogo `v1.1.1`: 142 eventos, 03/11/2023 a 03/03/2026, `VIIRS_SNPP_SP` | Descripción de contexto, H4-4 y ensayo del código | Disponible |
| **V, validación** | 01/11/2018 a 31/10/2023, `VIIRS_SNPP_SP`, misma área | H4-1 y H4-2 | **No descargada. Requiere autorización** |
| **P, prospectiva** | Eventos desde el 26/12/2026 hasta el 30/04/2027, con el sensor registrado | Réplica descriptiva | Depende de la fuente operativa |

- **Disponibilidad de V:** el servicio de FIRMS informó el 25/12/2026 que `VIIRS_SNPP_SP` va del 20/01/2012 al 30/09/2026. No se descargó ningún dato para comprobarla.
- **Por qué cinco años:** es el mismo satélite que E y queda cerca de la fecha de las capas. Ir más atrás aumenta el riesgo de usar predios que no existían.
- **Motor:** V y P se procesan con la versión `1.1.1` y la configuración `c09ac74e72f3b522`, sin cambios. Si el motor cambia, se registra una enmienda (§10).
- **P no se combina con V.** Usa otro satélite, y mezclarlos crearía cambios falsos de recurrencia.
- **Sin V,** H4-1 y H4-2 quedan como "no evaluadas". No se reemplaza V por E.

**Eventos incluidos:** canónicos (`lifecycle_status` distinto de `merged`), de cualquier `evidence_tier`. Se excluye de las pruebas lo que esté en Chile, que se informa como `outside_coverage` (D3).

**Los 64 eventos reservados** para la segunda auditoría de Phase 1.3 no están intactos: esta investigación ya los usó.

- El cruce espacial incluyó los 142 eventos.
- Se buscó prensa para 4 reservados del vertedero de Bariloche: `…24968683` y `…01fb2ee7`, con nota compatible, y `…4bcbadb5` y `…64691d9c`, sin nota. Los resultados están en el [informe](RESEARCH_REPORT.md) §3.2.

Quien audite tiene que saberlo antes de usarlos como muestra no vista. Hasta que la auditoría cierre, no se buscará más evidencia sobre los eventos reservados.

## 4. Capas

| Tema | Principal | Contraste |
|---|---|---|
| Sitios térmicos | Unión de INF-01 (IGN) e INF-02 (OSM) | IGN solo |
| Áreas protegidas nacionales | AP-01 (Ambiente) | AP-02 (IGN) |
| Áreas protegidas provinciales | AP-02 (IGN) | Ninguno regional |
| Límites administrativos | ADM-02 (INDEC) | ADM-01 (IGN) |
| Localidades | POB-03 (INDEC), polígono | POB-04 (BAHRA) |
| Rutas | INF-04 (IGN) | INF-05 (OSM) |
| Alta tensión | INF-07 (Energía) | INF-08 (IGN) |
| Cobertura del suelo | WorldCover 2021 v200 (LC-05) | Bosque nativo 2017 o MapBiomas |
| Control, sin emisión térmica esperable | OSM: cementerios (52), escuelas (351) y plantas de aguas residuales (15) | — |

Los conteos de control son objetos de OSM en el área, incluida la parte chilena, al 25/12/2026.

**Reglas:**

- **Congelar antes de cruzar.** Cada capa se guarda con fecha de descarga y `content_sha256`. La versión usada no se cambia después de ver un resultado.
- **Vigencia.** Un sitio cuenta para V solo si hay constancia de que existía en ese período, por imagen o documento. Si no la hay, va al análisis de sensibilidad.
- **Lista cerrada.** No se agregan capas a las pruebas. Una capa nueva solo entra como exploratoria.

## 5. Definiciones

### 5.1 Relación entre evento y elemento

- **Coincidencia (principal):** la envolvente térmica toca el polígono. La envolvente es la unión de las huellas del sensor, con radio propio de cada detección (en el catálogo actual, de 209 a 446 m).
- **Sensibilidad:** detecciones cuyo centro está a 375, 750 y 1.200 m o menos del borde. Se informan las tres.
- **Proximidad a un sitio térmico:** se informa hasta 2 km†. Más allá, `checked_none_found`.
- **Exposición de localidades, rutas y alta tensión:** 1, 5 y 10 km†, siempre las tres juntas.
- **Distancias** sobre el elipsoide. **Áreas y fracciones** en EPSG:6933.

### 5.2 Sitio

- **Sitio térmico:** polígonos de la capa a 500 m† o menos entre sí.
- **Sitio de eventos:** eventos con centroides encadenados a 1 km† o menos.
- **Unidad de análisis:** siempre el sitio. Diez eventos en un predio son un caso, no diez.
- **Origen del sitio:** los que se descubran mirando detecciones o respuestas a consultas sobre detecciones no cuentan para H4-1. Incluirlos garantizaría la coincidencia.

## 6. Hipótesis

H4-1 y H4-2 son pruebas, con nivel de 0,05 a una cola y corrección de Holm entre las dos. Si una resulta no concluyente, la otra se evalúa sola. H4-3 y H4-4 son estimaciones con un umbral de decisión, sin valor p.

### H4-1 — Los eventos coinciden con sitios térmicos más de lo esperable por estar cerca de localidades

- **Datos:** muestra V, sin el sitio de Bariloche ni los eventos que lo tocan.
- **Medida:** cantidad de sitios térmicos tocados por al menos un evento.
- **Modelo nulo:** cada sitio de eventos se reubica entero, sin deformarlo, en un punto al azar de su mismo estrato. Se repite 9.999 veces con semilla 20261226.
- **Estratos†:** distancia a la localidad más próxima (dentro, 0–2, 2–5, 5–15 y más de 15 km), combinada con distancia a una ruta (hasta 1 km o más). Se excluyen agua, nieve permanente y Chile.
- **Control:** se llevan los mismos polígonos a cementerios, escuelas y plantas de aguas residuales elegidos al azar en el estrato de cada sitio, 999 veces. Se descartan los que estén a 1 km o menos de un sitio térmico. Si un estrato tiene menos de 3 controles, se une al contiguo.

| Resultado | Condición |
|---|---|
| **Se sostiene** | p corregido ≤ 0,05 **y** la medida supera el percentil 95 de los controles |
| **Se rechaza** | No cumple alguna de las dos |
| **No concluyente** | Hay menos de 5 sitios térmicos evaluables fuera de Bariloche |

Que se sostenga significa que hay **coincidencia espacial**. No prueba origen ni causa. Con unos 9 sitios la potencia puede ser baja: un rechazo no demuestra que no haya relación.

### H4-2 — La capa de sitios térmicos aporta información que WorldCover más zonas urbanas no dan

- **Datos:** eventos de V, sin Bariloche, con evidencia fechada e independiente de la distancia.
- **Referencia:** *origen en el predio*, si un documento dice que el fuego empezó allí; *vegetación*, si describe un incendio sin relación con el predio; *mixto*, si empezó en el predio y salió. El mixto cuenta como origen en el predio y se informa aparte.
- **Método A:** el evento toca un sitio térmico.
- **Método B†:** al menos la mitad de la envolvente es suelo construido o desnudo en WorldCover, o el centroide cae dentro de una localidad del INDEC.
- **Cobertura previa:** WorldCover v200 describe 2021, así que la prueba usa eventos desde el 01/01/2022. De V quedan menos de dos años. Los anteriores van a sensibilidad.
- **Prueba:** un método identifica un sitio si marca más de la mitad de sus eventos con origen en el predio. Se comparan los sitios en que A y B difieren, con prueba binomial exacta.

| Resultado | Condición |
|---|---|
| **Se sostiene** | p corregido ≤ 0,05 a favor de A |
| **Se rechaza** | Hay 5 o más sitios con evidencia y no se cumple lo anterior |
| **No concluyente** | Hay menos de 5 sitios con evidencia fuera de Bariloche |

También se informa cuántos incendios de vegetación marca cada método por error. **Hoy el resultado sería "no concluyente":** no hay evidencia reunida para ningún sitio fuera de Bariloche. Es una prueba exigente: hacen falta al menos 6 sitios en que A y B difieran, todos a favor de A. Alcanzan 5 si H4-1 también se sostuvo o si fue no concluyente, por la corrección de Holm.

### H4-3 — La unión de IGN y OSM es más completa que cada fuente

La unión nunca puede tener menos sitios que una de sus partes, así que probar "es mayor" no informa nada. Se estima **cuánto** agrega.

- **Referencia:** sitios de residuos visibles en imagen de alta resolución a 10 km† o menos de las localidades argentinas del área.
- **A ciegas:** revisa alguien que no haya leído el informe, sin ver eventos, detecciones ni capas. Una segunda persona repite el 30 %† y se informa el acuerdo.
- **Se informa:** completitud de IGN, de OSM y de la unión, con intervalo exacto del 95 %.

| Decisión | Condición |
|---|---|
| La unión se justifica por completitud | Agrega 10 puntos† o más sobre la mejor fuente |
| La capa se declara parcial y sale de agregados | La unión cubre menos del 50 % (criterio del roadmap) |

La muestra solo describe el entorno de localidades, no los basurales aislados.

### H4-4 — La fuente de límites no altera la pertenencia a un parque

- **Datos:** muestra E, en las cinco unidades nacionales que tienen ambas fuentes.
- **Denominador:** eventos que tocan al menos una unidad según alguna de las dos. Contar los 142 diluiría las diferencias.
- **Medida principal:** cambia que la mitad o más de la envolvente esté dentro. **Secundaria:** cambia que toque el parque.
- **Se rechaza** si cambia de estado más del 5 %† de los eventos.

Con cualquier resultado, los eventos que cambian llevan la marca `boundary_sensitive`.

## 7. Comparación con partes de organismos

Es un análisis descriptivo, aparte de las hipótesis. Responde si los registros locales y las detecciones hablan de los mismos episodios.

### 7.1 Orden de trabajo

1. Transcribir **todos** los registros recibidos a una tabla, con fecha, hora, lugar y fuente, antes de cruzarlos. Conviene que lo haga alguien que no conozca las fechas de los eventos.
2. Guardar la tabla con su `sha256`.
3. Cruzar con un script. No corregir fechas después, salvo errores de transcripción documentados.

### 7.2 Regla

Las horas locales se convierten a UTC (local = UTC−3). Hay coincidencia si se cumplen las dos condiciones:

- **Lugar:** la envolvente del evento toca el predio que nombra el parte.
- **Tiempo:** el intervalo del parte, ampliado 3 horas† en cada extremo, se superpone con el intervalo entre la primera y la última detección.

| Lo que trae el parte | Intervalo que se usa |
|---|---|
| Inicio y extinción con hora | Los informados |
| Inicio con hora, sin extinción | Desde el inicio hasta 24 horas† después |
| Solo la fecha | El día local completo, sin margen. Se informa como "compatible por día", aparte del resultado principal |
| Solo el mes o "varios días" | No se compara |

- **Por qué 3 horas:** cubre el redondeo y la demora del aviso, y es corto frente a la distancia entre pasadas.
- **Por qué 24 horas:** en el catálogo, S-NPP detecta entre las 04 y las 08 UTC y entre las 17 y las 21 UTC. Un día abarca una pasada nocturna y una diurna.
- **Sensibilidad:** márgenes de 0, 1, 6 y 12 horas. Se informan todos; el principal no cambia.

### 7.3 Coincidencia esperable por azar

Si un predio tuvo fuego casi todos los días, cualquier detección coincidiría. Por eso se compara con fechas desplazadas: se corren juntas las fechas de los eventos dentro de cada temporada (noviembre a abril), 9.999 veces, y se cuenta cuántas coincidirían. Los meses sin registro se excluyen de ambos lados.

### 7.4 Qué se informa y qué no

- Eventos con parte coincidente, sin parte y en meses sin registro, por separado.
- Partes sin detección. **No es la tasa de omisión de HUMO:** influyen las nubes, el tamaño del fuego y la hora de las pasadas.
- La falta de un parte no refuta un evento.
- Una coincidencia no cambia `evidence_tier`. Para usarla como confirmación, una persona la carga en `external_evidence` (D1).
- Los partes son independientes de HUMO, pero pueden compartir origen con la prensa ya consultada.

## 8. Análisis descriptivos

Se publican sin prueba de hipótesis ni lenguaje causal, sobre la muestra E:

- Fracción de envolvente por área protegida, sin convertirla en hectáreas.
- Localidades, población residente, rutas y alta tensión a 1, 5 y 10 km.
- Cobertura previa con dos productos y su desacuerdo, junto a la composición del área disponible.
- Pendiente y orientación.
- Recurrencia por sitio y por satélite.

Cualquier otra pregunta que surja se rotula "exploratoria, no pre-registrada".

## 9. Orden de ejecución

1. Aprobar este documento y dejarlo en un commit.
2. Congelar capas (etapa 4.1).
3. Cerrar el catálogo de sitios y el muestreo a ciegas (etapa 4.2).
4. Ensayar el código con la muestra E.
5. Descargar y procesar V, si se autoriza.
6. Ejecutar H4-1 y H4-2 una sola vez.

Los pasos 3 a 6 esperan el cierre de la auditoría de Phase 1.3 (D5). **El paso 3 termina antes del 5:** quien arma el catálogo de sitios no puede haber visto V.

## 10. Cambios

- Todo cambio posterior a la aprobación va en la tabla de enmiendas, con fecha, motivo y qué datos se habían visto. No se reescribe el texto original.
- Un cambio hecho después de ver el resultado afectado convierte ese análisis en exploratorio.
- Un error de código se corrige y se informan ambos resultados.

| Fecha | Cambio | Motivo | Datos vistos hasta entonces |
|---|---|---|---|
| — | — | — | — |

## 11. Diferencias con la propuesta

La [propuesta](PHASE_4_IMPLEMENTATION_PROPOSAL.md) no se modificó. Este documento precisa su §4 en cuatro puntos:

1. **H4-1 y H4-2 se prueban con V.** La propuesta no indicaba con qué datos, y su etapa 4.4 menciona solo los 142 eventos.
2. **El mínimo de 5 sitios** exige evidencia externa en H4-2. En H4-1 exige sitios evaluables, porque esa prueba es espacial y no usa evidencia.
3. **H4-3 pasa de prueba a estimación.**
4. **H4-4 usa como denominador** los eventos que tocan un parque, no los 142.

## 12. Límites

- Lo escribió quien ya había hecho el cruce exploratorio. La sección 2 lo declara, pero no lo elimina.
- **Todavía no tiene una fecha verificable.** La tendrá cuando esté en un commit; publicado en el repositorio remoto, la fecha no depende solo de esta computadora.
- La cantidad de sitios es chica. No se calculó la potencia de H4-1.
- Todo describe detecciones satelitales, no la población de incendios.
