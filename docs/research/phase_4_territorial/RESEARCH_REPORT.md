# Informe de investigación — HUMO Phase 4, Territorial Intelligence

**Fecha:** 25/12/2026.
**Tipo:** discovery. No se modificó código, base de datos, roadmap ni documentación de otras fases.
**Datos de HUMO usados:** `data/platform/derived/v1.1.1/` en modo lectura (142 eventos canónicos, 17.672 detecciones).

## 1. Conclusiones

1. **Phase 4 es viable con fuentes abiertas, con un alcance menor que el previsto.** Áreas protegidas, límites administrativos, rutas, alta tensión, cobertura del suelo y relieve están disponibles. Faltan un inventario completo de vertederos, un mapa validado de combustibles y una capa de jurisdicción del fuego.
2. **El contexto territorial aporta información real sobre las detecciones.** 16 de los 142 eventos canónicos tienen una envolvente que toca un vertedero mapeado en OSM. En Bariloche son **10**, no solo los 5 que entraron en la muestra de Phase 1.3.
3. **Ese contexto no permite clasificar por sí solo.** El 31/12/2024 el fuego salió del vertedero de Bariloche hacia pastizales, a menos de 50 m de viviendas. Una máscara lo habría descartado justo cuando era un incendio de interfaz.
4. **La cobertura del suelo no resuelve el problema del vertedero.** WorldCover ve ese predio como 57 % suelo desnudo y 36 % pastizal. Hace falta una capa específica de sitios térmicos.
5. **Ninguna fuente de vertederos alcanza sola.** IGN tiene 4 de los 10 sitios que surgen de unir IGN y OSM en el AOI.
6. **La etiqueta de vertedero de Phase 1.3 necesita revisión antes de usarse como verdad de referencia** (§4). La conclusión de fondo se sostiene mejor con evidencia fechada que con la que quedó registrada.

**Recomendación:** avanzar con Phase 4 como capa de **contexto y exposición**, sin modificar `evidence_tier`. El detalle está en [PHASE_4_IMPLEMENTATION_PROPOSAL.md](PHASE_4_IMPLEMENTATION_PROPOSAL.md).

## 2. Método

- Se revisaron el roadmap, la gobernanza científica, el modelo de datos, las migraciones y la validación de Phase 1.3.
- Se consultaron los servicios originales (WFS, CKAN, Overpass, COG) y se leyeron metadatos y licencias. Cada fuente lleva su nivel de verificación en [DATA_SOURCE_CATALOG.md](DATA_SOURCE_CATALOG.md).
- Se hizo un cruce exploratorio de eventos contra vertederos. Sirve para diseñar, **no es un resultado de Phase 4**: no se pre-registró y se eligió el caso después de conocer el hallazgo de Phase 1.3.

Los pasos para reproducirlo están en el §9.

## 3. Caso de estudio: vertederos

### 3.1 Cobertura de las fuentes

| Medida en el AOI | IGN | OSM |
|---|---:|---:|
| Polígonos | 4 | 10 |
| Sitios (agrupando polígonos contiguos) | 4 | 8 |
| Eventos cuya envolvente los toca | 11 | 16 |
| Eventos con centroide dentro | 8 | 11 |

- **Solo en OSM:** seis sitios, entre ellos los de las zonas de El Bolsón, Lago Puelo, El Hoyo y Esquel. La localidad se asignó por coordenadas.
- **Solo en IGN:** el de San Martín de los Andes. El de Las Coloradas también falta como `landfill` en OSM, donde figura como estación de transferencia.
- **En ambas, con diferencias:** en Bariloche, OSM dibuja 59,1 ha e IGN 55,8 ha, con 42,7 ha en común (IoU ≈ 0,59). En Junín de los Andes, IoU ≈ 0,87.

La unión de fuentes da 10 sitios. Es un piso: puede haber basurales que ninguna registre. IGN cubre 4 de 10 (40 %), por debajo del 50 % que [PHASE_04.md](../../roadmap/phases/PHASE_04.md) §20 fija para declarar parcial una capa crítica.

### 3.2 Los eventos de Bariloche

Los 10 eventos canónicos cuya envolvente toca el polígono del vertedero de Bariloche (`relation/21293877`), contrastados con prensa local:

| Primera detección (UTC) | Evento | Nivel actual | En muestra 1.3 | Prensa fechada |
|---|---|---|---|---|
| 03/01/2024 19:38 | `…dcd989a5` | `unclassified` | Sí | No encontrada |
| 02/12/2024 18:35 | `…24968683` | `suspected_wildfire` | No | [Incendio "pasado el mediodía" del 02/12](https://www.anbariloche.com.ar/noticias/2024/12/02/96338-arduo-trabajo-para-extinguir-un-incendio-en-el-vertedero) |
| 09/12/2024 05:45 | `…ee7543ca` | `probable_wildfire` | Sí | [Focos en la noche del 10 al 11/12; "todos los días tuvimos incendios"](https://www.anbariloche.com.ar/noticias/2024/12/11/96446-una-manana-cubierta-de-humo-en-el-alto-de-bariloche) |
| 26/12/2024 05:27 | `…01fb2ee7` | `thermal_detection` | No | [Foco alrededor de las 3:30 del 26/12](https://www.anbariloche.com.ar/noticias/2024/12/26/96599-incendio-en-el-vertedero-persiste-el-humo-en-la-zona) |
| 31/12/2024 17:51 | `…242f3664` | `suspected_wildfire` | Sí | [Reactivación del 31/12; las llamas salieron del predio](https://www.anbariloche.com.ar/noticias/2024/12/31/96653-nuevo-incendio-en-el-vertedero-municipal) |
| 27/01/2025 05:27 | `…4bcbadb5` | `suspected_wildfire` | No | No encontrada |
| 10/02/2025 18:23 | `…442d569f` | `thermal_detection` | No | [Inicio pasadas las 13 h del 10/02](https://www.anbariloche.com.ar/noticias/2025/02/10/97131-el-viento-complico-las-tareas-para-combatir-un-nuevo-incendio-en-el-vertedero) |
| 01/11/2025 19:16 | `…64691d9c` | `thermal_detection` | No | No encontrada |
| 07/01/2026 06:04 | `…abdb8535` | `probable_wildfire` | Sí | [Inicio la tarde del 06/01](https://www.anbariloche.com.ar/noticias/2026/01/07/101723-el-incendio-del-vertedero-se-encuentra-contenido) y [reactivación del 09 al 10/01](https://www.anbariloche.com.ar/noticias/2026/01/10/101781-se-reactivo-el-incendio-en-el-vertedero-municipal) |
| 26/02/2026 05:27 | `…689269a9` | `thermal_detection` | Sí | [Inicio la tarde-noche del 25/02](https://www.anbariloche.com.ar/noticias/2026/02/28/102634-tres-dias-de-operativo-para-controlar-el-incendio-en-el-vertedero-que-cubrio-de-humo-a-bariloche) |

**Siete de diez** eventos tienen un incendio del vertedero reportado en una fecha compatible. Para los otros tres no se encontró nota, lo que no los refuta.

Matices que importan para el diseño:

- **La hora no siempre coincide.** El 26 y el 31 de diciembre de 2024, la detección es entre 40 y 65 minutos anterior a la hora publicada (hora local = UTC−3). La prensa redondea o informa el momento del aviso.
- **La causa varía.** Las autoridades [descartaron intencionalidad](https://www.anbariloche.com.ar/noticias/2024/12/26/96599-incendio-en-el-vertedero-persiste-el-humo-en-la-zona) el 26/12/2024, mientras que el 11/12/2024 un responsable del predio [la había afirmado](https://www.anbariloche.com.ar/noticias/2024/12/11/96446-una-manana-cubierta-de-humo-en-el-alto-de-bariloche). El lugar no dice la causa.
- **Lugar no es combustible.** El 31/12/2024 ardieron pastizales y vegetación baja fuera del predio, y Bomberos lo describió como incendio de interfase.
- **El predio falta en FIRMS como fuente estática.** Las 20 detecciones a ≤ 1,2 km del polígono tienen `type = 0` (vegetación presunta). En todo el catálogo no hay ninguna `type = 2`.

### 3.3 Otros sitios recurrentes

Agrupando centroides con radio de 1 km y mínimo de 3 eventos aparecen cinco sitios:

| Sitio | Eventos | Interpretación |
|---|---:|---|
| Volcán Villarrica | 5 | Ya catalogado |
| Vertedero de Bariloche | 10 | §3.2 |
| Zona Lago Puelo (−42,024; −71,551) | 3 | Toca el polígono OSM `way/912946943`. Sin contraste externo |
| Bariloche este (−41,160; −71,315) | 4 | **Sin explicación.** A 700 m hay una cantera y el cementerio municipal en OSM |
| Esquel (−42,906; −71,146) | 3 | **Sin explicación.** A 700 m está el aeropuerto |

Los dos últimos muestran el riesgo de atribuir por cercanía: ni la cantera ni el aeropuerto explican por sí mismos una anomalía térmica. Son candidatos a investigar, no hallazgos.

### 3.4 ¿Podría ser azar?

El área a menos de 375 m de vertederos OSM es el 0,012 % del AOI. Con eventos distribuidos al azar se esperarían 0,02 eventos allí; hay 15 con centroide en ese radio. La coincidencia no es casual, pero ese modelo nulo es débil: los eventos y los vertederos se concentran cerca de localidades. Un nulo adecuado debe condicionar por distancia a zonas pobladas ([SPATIAL_ANALYSIS_METHODS.md](SPATIAL_ANALYSIS_METHODS.md) §6).

## 4. Observaciones sobre Phase 1.3

No se modificó nada de esa fase, que está en auditoría. Estas observaciones son para quien la audita.

1. **La etiqueta `landfill_urban` se asignó por distancia.** [run_external_validation.py:260](../../../audit/phase_1_3/scripts/run_external_validation.py) marca todo centroide a ≤ 1,2 km de un punto fijo. El `record_id` (`BARILOCHE-VERTEDERO-RN40-<fecha>`) lo genera el script, el tipo es `municipal_facility_registry` y la URL es la página principal del municipio. **No es un registro externo verificable por evento**, que es lo que exige el nivel `external_confirmation` de la gobernanza.
2. **Consecuencia para Phase 4:** validar una capa de vertederos contra esas etiquetas sería circular. Hay que usar evidencia fechada como la del §3.2, que respalda cuatro de las cinco. La del 03/01/2024 queda sin respaldo externo.
3. **El evento del 31/12/2024 tiene una etiqueta discutible.** Figura como `landfill_urban` y `refuted`, pero incluyó un incendio de vegetación. La taxonomía actual no admite fenómenos mixtos.
4. **Una posible inconsistencia.** `EVT-20240211-4186S-7141W-7cead8ac` está confirmado como `wildfire` por una cicatriz Sentinel-2 de 1,32 ha con dNBR p90 de 0,035. Su centroide está a 106 m de un vertedero en OSM (`way/1299060842`). Los eventos del vertedero de Bariloche tienen cicatrices similares (1,44 y 1,84 ha), así que **una cicatriz pequeña no distingue un incendio forestal de una quema de residuos**. No se afirma que la etiqueta esté mal: necesita otra evidencia.
5. La precisión de 20/23 informada para los niveles probable y sospechoso no cambia por el punto 4, porque ese evento era `thermal_detection`.

## 5. Respuesta a las preguntas científicas

| Pregunta | Qué se puede hacer hoy | Qué no se puede afirmar | Evidencia faltante |
|---|---|---|---|
| Diferenciar incendio forestal de fuente antropogénica | Marcar que un evento coincide con un sitio térmico conocido y con qué recurrencia | Que por estar allí no sea un incendio forestal | Etiquetas independientes en muchos sitios, no en uno |
| Detectar proximidad a vertederos e industrias | Medir distancia y solape con la huella del sensor, en IGN ∪ OSM | Que la ausencia de un sitio cercano descarte una fuente antropogénica | Inventario completo y con fechas de operación |
| Caracterizar incendios en áreas protegidas | Fracción de la envolvente térmica dentro de cada unidad | Hectáreas quemadas dentro del parque: requiere Phase 3 | Perímetros o dNBR |
| Medir exposición de localidades e infraestructura | Contar elementos y población residente dentro de distancias declaradas | Daño, afectación o evacuación. Tampoco población presente en temporada | Perímetros, humo (Phase 2), población estacional |
| Identificar interfaz urbano-forestal | Usar la capa global como referencia y replicar la definición de Bariloche | Que una definición sea válida en toda la región | Validación con catastro o relevamiento |
| Aportar variables a modelos de riesgo | Entregar covariables con fecha, versión e incertidumbre | Capacidad predictiva | Phase 5, con validación espacial y temporal |

**Clasificador automático: no recomendado.** Los 10 eventos de Bariloche son un solo sitio. Un modelo entrenado con ellos aprendería una coordenada, no un fenómeno. En [SPATIAL_ANALYSIS_METHODS.md](SPATIAL_ANALYSIS_METHODS.md) §7 se propone qué evidencia haría falta para reconsiderarlo.

## 6. Hallazgos por dimensión

- **Cobertura del suelo.** El mapa regional de bosque (Ambiente y CIEFAP, 2017) es el más específico, pero declara no tener evaluación de exactitud. WorldCover sí la tiene (77,9 ± 1,1 % en Sudamérica), aunque con debilidad en arbustos. MapBiomas aporta la serie anual sin exactitud publicada para Patagonia. Conviene usar al menos dos y reportar el desacuerdo.
- **Infraestructura.** Energía publica alta tensión con licencia clara. La distribución eléctrica no está cubierta por esa fuente.
- **Áreas protegidas.** IGN y Ambiente coinciden bien (IoU 0,980 a 1,000). La mayor discrepancia relativa es Lago Puelo.
- **Asentamientos.** Los radios del INDEC no incluyen población: hay que unirla desde el Censo 2022. Ese dato no refleja la población turística.
- **Topografía.** Copernicus GLO-30 y MDE-Ar tienen la misma resolución. El primero es un modelo de superficie, con sesgo bajo bosque.
- **Ecología.** Hay ecorregiones. No se halló un mapa de combustibles utilizable.
- **Administración.** La competencia en manejo del fuego surge de la Ley 26.815, no de una capa.

## 7. Tensiones con el roadmap

No se modificó el roadmap. Se propone que quien lo mantiene evalúe estos puntos:

| Documento | Texto actual | Observación |
|---|---|---|
| `PHASE_04.md` §14, H1 | Cruzar con WorldCover y polígonos urbanos reduce la ambigüedad periurbana | El caso de Bariloche no lo respalda. Reformular con una capa de sitios térmicos |
| `PHASE_04.md`, Scientific Gate | "Máscaras estáticas verificadas" | Una máscara ocultaría incendios de interfaz. Se propone "contexto", no máscara |
| `PHASE_04.md`, Engineering Gate | Capas vectoriales y **ráster** en PostGIS | Contradice RM-009, que descarta rásters dentro de PostgreSQL |
| `PHASE_04.md` §9 | Fuentes "abiertas y públicas" | Simplifica: hay ODbL, textos propios, licencias sin variante y servicios sin declaración |
| `PHASE_04.md` §7 | Depende de Phase 1.3 aprobada | La auditoría independiente de 1.3 sigue abierta |

## 8. Hallazgo fuera de alcance: fin de S-NPP

El [aviso de FIRMS](https://firms.modaps.eosdis.nasa.gov/content/notifications/firms/news.html) informa que la entrega de Suomi NPP cesó el 02/11/2026 y la de MODIS Terra el 01/12/2026. El 25/12/2026, el archivo público de Suomi NPP de los últimos 7 días para Sudamérica contenía **solo el encabezado**; el de NOAA-20 tenía 40.911 detecciones.

- Todo el catálogo histórico de HUMO es `VIIRS_SNPP_SP`. Los indicadores de recurrencia deberán registrar el sensor: comparar períodos con satélites distintos crearía cambios falsos.
- El blueprint [make/mvp_firms_nrt.json](../../../make/mvp_firms_nrt.json) consulta `VIIRS_SNPP_NRT`. Si el escenario sigue activo con esa fuente, su silencio no significa ausencia de focos. El estado actual del escenario no se verificó.

El buscador también atribuye a FIRMS una corrección de mayo de 2025 sobre `type`: focos estáticos evidentes habrían quedado como vegetación en versiones anteriores. **No se pudo leer en la fuente original**, así que se deja como punto a verificar.

## 9. Reproducción del cruce exploratorio

1. Vertederos OSM, vía Overpass: `[out:json];(wr["landuse"="landfill"](-43.4,-72.3,-39.4,-70.5););out geom meta;`
2. Vertederos IGN: `https://wms.ign.gob.ar/geoserver/ign/ows?service=WFS&version=1.0.0&request=GetFeature&outputFormat=application/json&typeName=ign:areas_de_gestion_de_residuos_AB000`
3. Eventos: `fire_events.parquet` v1.1.1, `lifecycle_status != 'merged'`.
4. Reproyectar a EPSG:32719. Medir la distancia del centroide a la unión de polígonos y la intersección de la envolvente térmica.
5. Cobertura: teselas `S42W072` y `S45W072` de WorldCover v200, conteo de píxeles por polígono.
6. Sitios recurrentes: DBSCAN sobre centroides, `eps = 1000 m`, `min_samples = 3`.

OSM cambia a diario, por lo que los conteos pueden variar. El sistema UTM 19S se usó en todo el AOI, que empieza levemente al oeste de su límite (−72°); el error es despreciable para distancias de este orden.

## 10. Límites de esta investigación

- Es un relevamiento de escritorio. No se consultó a ningún organismo ni se visitó un sitio.
- Varias fuentes quedaron parciales (**P**) o conocidas solo por buscador (**S**).
- La prensa proviene de un único medio, y notas distintas pueden compartir origen.
- Chile no se evaluó, aunque el AOI lo incluye.
- La lectura de licencias es técnica, no jurídica.
