# Catálogo de fuentes territoriales — HUMO Phase 4

**Fecha de verificación:** 25/12/2026.
**AOI de referencia:** `-72.3,-43.4,-70.5,-39.4` (oeste, sur, este, norte), el de `humo_platform/config.py`. Incluye una franja de Chile.
**Alcance:** investigación. Ninguna fuente fue incorporada al proyecto.

## 0. Cómo leer este catálogo

Cada fila declara cómo se verificó. Que un organismo sea oficial no cuenta como verificación.

| Marca | Significado |
|---|---|
| **V** | Se consultó el servicio, el archivo o el documento original el 25/12/2026 y respondió. |
| **P** | Verificación parcial: se confirmó que existe, pero falta algún dato clave, que se indica. |
| **S** | Solo se conoce por resúmenes de un buscador. Hay que abrir la fuente original antes de usarla. |
| **X** | Se intentó y falló. No prueba que la fuente no exista. |

Los conteos "en AOI" salen de filtros `BBOX` sobre WFS. **En capas de polígonos son una cota superior**: en las pruebas, un recuadro de unos 40 m dentro de Bariloche devolvió dos ecorregiones a la vez, lo que sugiere que el servidor compara envolventes y no geometrías. Los conteos definitivos requieren intersección local.

La columna "Autom." resume la viabilidad de automatización: **Alta**, **Media**, **Baja** o **Nula**.

---

## 1. Cobertura y uso del suelo

### 1.1 Características

| ID | Fuente | Organismo | Cobertura | Resolución espacial | Resolución temporal / actualización | Formato y CRS |
|---|---|---|---|---|---|---|
| LC-01 | Cobertura de bosque, región Bosque Andino Patagónico (BAP) 2017, por provincia | Subsecretaría de Ambiente, con CIEFAP | Región BAP: Neuquén, Río Negro, Chubut, Santa Cruz y Tierra del Fuego | El mapa previo (CIEFAP y MAyDS, 2016) es 1:50.000 con unidad mínima de 1 ha. El informe 2017 presenta mapas 1:100.000 | Foto de 2017, sin periodicidad declarada | WFS vectorial, EPSG:4326 |
| LC-02 | Monitoreo de pérdida y recuperación de bosque nativo BAP 2001–2024 | Subsecretaría de Ambiente | Región BAP | Polígonos. Fuente: mosaicos en Google Earth Engine | Por períodos; atributos `dts`, `dte` y causa (`infobs`) | WFS vectorial |
| LC-03 | Ordenamiento Territorial de Bosques Nativos (OTBN) | Provincias; compila Ambiente | Nacional | Según provincia | Chubut 2010, Río Negro 2010, Neuquén 2011 | WFS vectorial, EPSG:4326 |
| LC-04 | Plantaciones forestales (`forestacion_macizos`, `forestacion_cortinas`) | Publica Ambiente | 13.798 macizos y 4.440 cortinas en AOI | Polígonos y líneas | **Sin fecha en los atributos** | WFS vectorial, EPSG:3857 |
| LC-05 | ESA WorldCover 2021 v200 | ESA y consorcio WorldCover | Global | 10 m, 11 clases | 2020 (v100) y 2021 (v200) | COG, EPSG:4326 |
| LC-06 | MapBiomas Argentina, Colección 2 | Red MapBiomas | Argentina | 30 m, 18 clases; uso recomendado hasta 1:100.000 | Anual, 1985–2024. Existe un lanzamiento 2.2 (12/03/2026) no analizado | GeoTIFF; CRS no verificado |
| LC-07 | Mapa Nacional de Cobertura de Suelo | IGN | Nacional | No verificada | No verificada | Servicio WMTS y web |
| LC-08 | Cobertura de bosque 2021; tipos forestales | COPADE, Neuquén | Solo Neuquén | No verificada | 2021 | WFS vectorial, EPSG:4326 |

### 1.2 Acceso, licencia y límites

| ID | Acceso | Licencia y restricciones | Calidad, limitaciones y sesgos | Autom. | Verif. |
|---|---|---|---|---|---|
| LC-01 | [WFS de Ambiente](https://geo.ambiente.gob.ar/geoserver/ows?service=wfs&version=2.0.0&request=GetCapabilities), `bosques:cobertura_bosque_bap_2017_{chubut,rionegro,neuquen}` | El servicio declara "Creative Commons. Esta licencia es una licencia libre", **sin variante** | El [informe oficial](https://www.argentina.gob.ar/sites/default/files/2018/04/actualizacion_coberturas_bosque_bap_2017.pdf) dice que los datos "aún no cuentan con una evaluación de exactitud". Es anterior a los incendios de 2024–2026. Descarga truncada si no se pagina (§9) | Media | V |
| LC-02 | Mismo WFS, `bosques:monitoreo_{perdida,recuperacion}_bap_2001_2024` | Ídem | Tiene causa declarada, útil para auditar. El informe 2017 reconoce incertidumbre por cambios omitidos | Media | V |
| LC-03 | Mismo WFS, `bosques:{CU_2010,RN_2010,NQ_2011}_OTBN` | Ídem | **Categoría legal de conservación, no cobertura observada.** Tiene unos 15 años | Media | V |
| LC-04 | Mismo WFS | Ídem | `genero` puede venir nulo. Sin fecha, una plantación talada o quemada sigue figurando | Media | V |
| LC-05 | [Zenodo](https://zenodo.org/records/7254221) y bucket `esa-worldcover` (AWS) | CC BY 4.0 | Exactitud global 76,7 ± 0,5 %; Sudamérica 77,9 ± 1,1 % ([informe de validación](https://pure.iiasa.ac.at/18981/1/WorldCover_PVR_V2.0.pdf), tabla 3). Arbustos con exactitud baja en todos los continentes, y el matorral es clave en Patagonia. **Sin clase "residuos" ni distinción nativo/plantado** | Alta | V |
| LC-06 | [Mapas de la colección](https://argentina.mapbiomas.org/en/mapas-de-la-coleccion) | CC BY 4.0 con citación (pie del sitio) | La [página de exactitud](https://argentina.mapbiomas.org/en/analisis-de-precision/) dice que el análisis está en curso. No se halló cifra para Patagonia. Su ventaja es la serie anual | Alta | P |
| LC-07 | [Página del IGN](https://www.ign.gob.ar/NuestrasActividades/InformacionGeoespacial/mapa-nacional-de-cobertura-de-suelo) | No verificada | Un WMTS entrega imágenes, no valores de clase | Baja | P |
| LC-08 | [WFS de COPADE](https://giscopade.neuquen.gov.ar/geoserver/ows?service=wfs&request=GetCapabilities), `copade:cobertura_bosque_2021`, `copade:tipo_forestal_cob_suelo` | El servicio declara `NONE`: **no equivale a dominio público** | Límite provincial: introduce un salto artificial con Río Negro | Media | V |

**Selección:** LC-01 como referencia temática regional, LC-05 como capa homogénea para muestreo y LC-06 para el estado anual previo a cada evento. LC-03 se usa solo como atributo legal.

**Brecha:** no se verificó un mapa nacional de cultivos (INTA) ni el inventario de plantaciones de Agricultura. Las URLs probadas en `magyp.gob.ar` respondieron 404.

---

## 2. Infraestructura y focos térmicos antropogénicos

### 2.1 Características

| ID | Fuente | Organismo | Cobertura | Resolución | Actualización | Formato y CRS |
|---|---|---|---|---|---|---|
| INF-01 | Vertedero, basurero (`areas_de_gestion_de_residuos_AB000`) | IGN | 147 polígonos en el país; **4 en AOI** | Polígono digitalizado | Metadato: 24/10/2021. Las fuentes citadas por polígono son imágenes de 2010 | WFS, SHP, KML, GeoJSON, CSV; EPSG:4326 |
| INF-02 | `landuse=landfill` | OpenStreetMap | **10 objetos en AOI, unos 8 sitios** | Polígono voluntario | Continua | Overpass, PBF, GPKG; EPSG:4326 |
| INF-03 | Relleno sanitario y planta de tratamiento de residuos | IGN | No verificada | Polígono y punto | Metadato publicado | WFS y descargas |
| INF-04 | Red vial nacional, provincial y terciaria (`vial_nacional`, `vial_provincial`, `vial_terciaria`) | IGN, con datos de Vialidad | En AOI: 111, 224 y 3.459 tramos | Línea | Metadato: 24/10/2021 | WFS y descargas; EPSG:4326 |
| INF-05 | Red vial y ferroviaria OSM | OpenStreetMap | 231 vías `railway` en AOI | Línea | Continua | Overpass y [Geofabrik](https://download.geofabrik.de/south-america/argentina.html) (diario) |
| INF-06 | Ferrocarril (`lineas_de_transporte_ferroviario_AN010`) | IGN | 7 objetos en AOI (incluye La Trochita) | Línea | No verificada | WFS |
| INF-07 | Transporte eléctrico AT: líneas, estaciones y estructuras | Secretaría de Energía | 1.299 líneas en el país; 9 con algún vértice en AOI | Línea y punto | Recurso modificado el 18/11/2026 | CSV con GeoJSON, SHP |
| INF-08 | Líneas de energía (`lineas_de_energia_AT030`) | IGN | 1.732 tramos en AOI | Línea | Muchas con fuente "imagen satelital" | WFS |
| INF-09 | Centrales de generación | Energía; también IGN | IGN: 15 en AOI | Punto | Energía: 18/11/2026 | SHP, CSV, WFS |
| INF-10 | Gasoductos y plantas compresoras | Energía, ENARGAS | Nacional | Línea y punto | 18/11/2026 | CSV, SHP |
| INF-11 | Detección satelital de venteos | Secretaría de Energía | 41.194 filas; **0 en AOI** | Punto | 18/11/2026 | CSV, SHP |
| INF-12 | Áreas industriales, canteras y chimeneas | OpenStreetMap | En AOI: 111 industriales, 56 canteras, 20 hornos o chimeneas | Polígono y punto | Continua | Overpass |
| INF-13 | Máscara de anomalías térmicas estáticas (STA) | NASA FIRMS | Global | Celdas de 400 m con ≥ 5 detecciones en 2023, filtradas con inventarios | Provisional, base 2023 | Capa del visor; descarga no verificada |
| INF-14 | VIIRS Nightfire (antorchas) | Earth Observation Group | Global | Sitio | Anual | Web y suplemento |
| INF-15 | Volcanes y yacimientos | SEGEMAR | Nacional | Punto y polígono | No verificada | [WFS](https://sigam.segemar.gov.ar/geoserver217/ows?service=wfs&version=2.0.0&request=GetCapabilities), EPSG:4326 |

### 2.2 Acceso, licencia y límites

| ID | Acceso | Licencia y restricciones | Calidad, limitaciones y sesgos | Autom. | Verif. |
|---|---|---|---|---|---|
| INF-01 | [Capas SIG del IGN](https://www.ign.gob.ar/NuestrasActividades/InformacionGeoespacial/CapasSIG); [metadato](https://www.ign.gob.ar/capas-sig/metadata/areas_de_gestion_de_residuos_AB000.pdf) | "Libre uso de la información, cumpliendo con la cita adecuada" (texto propio, no es una licencia estándar) | **Incompleta:** no figuran los sitios que OSM registra en las zonas de El Bolsón, Lago Puelo, El Hoyo y Esquel. No indica estado (activo o cerrado) | Media | V |
| INF-02 | [Overpass](https://overpass-api.de/) | [ODbL](https://www.openstreetmap.org/copyright): atribución y compartir igual para bases derivadas | El polígono de Bariloche (`relation/21293877`) se creó el 29/08/2026 y los de Esquel el 17/11/2026, **después de los eventos**. No tiene el de San Martín de los Andes, que sí está en IGN | Alta | V |
| INF-03 | Mismo portal | Mismo texto presumible, no leído | La consulta agotó 40 s dos veces | Baja | X |
| INF-04 | Mismo portal; [metadato](https://www.ign.gob.ar/capas-sig/metadata/red_vial_provincial.pdf) | "Libre uso…" con cita | Huellas y sendas rurales están en capas aparte. No es ruteable sin tratamiento | Media | V |
| INF-05 | Overpass y Geofabrik | ODbL | Completitud desigual entre zonas turísticas y rurales. Overpass limitó consultas (HTTP 429): usar extractos | Alta | V |
| INF-06 | Mismo portal IGN | "Libre uso…" con cita, según el patrón del organismo; el metadato enlazado es un ejemplo genérico | Las trazas pueden no tener servicio | Media | P |
| INF-07 | [datos.energia.gob.ar](https://datos.energia.gob.ar/dataset/transporte-electrico-at-lineas-) (API CKAN) | Creative Commons Attribution, versión no indicada | **Solo alta tensión.** No cubre distribución, que es la red próxima a viviendas. Contar vértices puede omitir líneas que cruzan el AOI | Alta | V |
| INF-08 | Portal IGN | "Libre uso…" con cita, según el patrón del organismo | Más densa que INF-07. No distingue bien la tensión y puede tener tramos obsoletos | Media | V |
| INF-09 | [datos.energia.gob.ar](https://datos.energia.gob.ar/) y portal IGN | CC BY / IGN | Una hidroeléctrica no es una fuente térmica: exige filtrar por tecnología | Alta | V |
| INF-10 | [datos.energia.gob.ar](https://datos.energia.gob.ar/) | CC BY, versión no indicada | No se midió cobertura en AOI | Alta | P |
| INF-11 | [Venteos](https://datos.energia.gob.ar/dataset/deteccion-satelital-de-venteos) | CC BY, versión no indicada | Irrelevante en el AOI andino. Clave si HUMO se expande a las cuencas Neuquina o San Jorge | Alta | V |
| INF-12 | Overpass | ODbL | La etiqueta describe uso del suelo, **no emisión térmica** | Alta | V |
| INF-13 | [Nota de FIRMS, 28/02/2025](https://wiki.earthdata.nasa.gov/spaces/FIRMS/blog/2025/2) | No verificada | Exige ≥ 5 detecciones por celda y año: una fuente episódica como un vertedero puede no aparecer | Baja | P |
| INF-14 | [EOG](https://eogdata.mines.edu/products/vnf/global_gas_flare.html) | Suplemento **CC BY-NC 4.0**; uso comercial con permiso | Incompatible con el producto profesional sin acuerdo | Baja | V |
| INF-15 | WFS | Creative Commons con atribución; variante no indicada | Escala 1:2.500.000 para volcanes: insuficiente para radios de pocos km | Media | V |

**Selección:** unión de INF-01 e INF-02 con revisión manual. **Ninguna de las dos alcanza sola** (ver [RESEARCH_REPORT.md](RESEARCH_REPORT.md) §3).

**Brecha principal:** no se halló un inventario nacional abierto y georreferenciado de basurales que cubra la zona. La búsqueda en `datos.gob.ar` devolvió la cuenca Matanza Riachuelo y un indicador de hogares.

---

## 3. Áreas protegidas

| ID | Fuente | Organismo | Cobertura | Resolución / actualización | Formato y CRS |
|---|---|---|---|---|---|
| AP-01 | Áreas protegidas nacionales (`areas_protegidas:APN_limite_areas_wgs84`, `SiFAP_APN`) | APN y SiFAP; publica Ambiente | 5 unidades en AOI: Lanín, Nahuel Huapi, Los Arrayanes, Lago Puelo y Los Alerces | Polígono; fecha de corte no indicada | WFS, EPSG:4326 |
| AP-02 | Área protegida (`area_protegida`) | IGN | 21 en AOI, con reservas provinciales; separa parque de reserva nacional | Metadato: 26/04/2019; cita norma legal por polígono | WFS y descargas, EPSG:4326 |
| AP-03 | Áreas naturales protegidas provinciales | COPADE, Neuquén | Solo Neuquén | No verificada | WFS, EPSG:4326 |
| AP-04 | Reservas de biosfera MAB | Comité MaB; publica Ambiente | Reserva Andino Norpatagónica: 2.321.786 ha | Designación 2007, ampliación 2018 | WFS |
| AP-05 | Reservas privadas | Ambiente | 3 puntos en AOI | Junio de 2019 | WFS, **puntos sin límite** |
| AP-06 | WDPA | UNEP-WCMC | Global | Mensual (S) | Descarga y API |

| ID | Acceso | Licencia y restricciones | Calidad, limitaciones y sesgos | Autom. | Verif. |
|---|---|---|---|---|---|
| AP-01 | [WFS de Ambiente](https://geo.ambiente.gob.ar/geoserver/ows?service=wfs&version=2.0.0&request=GetCapabilities) | "Creative Commons", sin variante | Hay errores de codificación en nombres (`Lani­n`). La capa `ParquesNacionale_limites_marzo2022` tiene solo 2 objetos y ninguno en AOI, pese a su nombre | Alta | V |
| AP-02 | [Portal IGN](https://www.ign.gob.ar/NuestrasActividades/InformacionGeoespacial/CapasSIG); [metadato](https://www.ign.gob.ar/capas-sig/metadata/area_protegida.pdf) | "Libre uso…" con cita | Mezcla fuentes por polígono (`fdc`), una de ellas a 1:500.000 | Media | V |
| AP-03 | WFS de COPADE | `NONE` | Sin equivalentes verificados para Chubut y Río Negro | Media | V |
| AP-04 | WFS de Ambiente | "Creative Commons" | **Se superpone con parques y reservas.** No sumar superficies | Alta | V |
| AP-05 | WFS de Ambiente | "Creative Commons" | No permite intersección | Baja | V |
| AP-06 | [Términos](https://www.protectedplanet.net/en/legal) | **Prohíbe uso comercial y redistribución sin permiso escrito** | Excluir: bloquearía Phase 8 | Nula | V |

**Contraste AP-01 / AP-02 (parque más reserva, proyección EPSG:6933):**

| Unidad | Ambiente (km²) | IGN (km²) | Diferencia simétrica (km²) | IoU |
|---|---:|---:|---:|---:|
| Lanín | 4.118,3 | 4.116,0 | 19,3 | 0,995 |
| Nahuel Huapi | 7.161,9 | 7.164,4 | 17,7 | 0,998 |
| Lago Puelo | 275,9 | 272,3 | 5,4 | 0,980 |
| Los Alerces | 2.598,7 | 2.599,5 | 1,0 | 1,000 |
| Los Arrayanes | 17,9 | 17,9 | 0,0 | 0,998 |

El acuerdo entre capas es alto, pero no prueba exactitud: ambas pueden compartir origen (IGN cita al SIB de APN). Para límites legales vale la norma, no el polígono.

**No verificado:** los hosts probados para un geoportal propio de APN no resolvieron. El [SiFAP](https://sifap.gob.ar/) y el [SIB](https://sib.gob.ar/) están en línea.

---

## 4. Asentamientos humanos

| ID | Fuente | Organismo | Cobertura | Resolución / actualización | Formato y CRS |
|---|---|---|---|---|---|
| POB-01 | Radios censales | INDEC | Nacional; hasta 562 en AOI | Censos 1991 a 2022 | WFS (EPSG:3857), CSV, GeoJSON, SHP |
| POB-02 | Población y viviendas por radio, Censo 2022 | INDEC (REDATAM) | Nacional | Decenal | Base REDATAM |
| POB-03 | Localidades censales (polígono y punto) | INDEC | 50 en AOI | Censo 2022 | WFS |
| POB-04 | Localidades BAHRA | IGN, INDEC y otros | Nacional | Recurso de Energía: 18/11/2026 | WFS, SHP, CSV |
| POB-05 | Huellas de edificios | Microsoft; también en Overture | Global | Edificio | GeoJSON, GeoParquet |
| POB-06 | GHS-POP y GHS-BUILT-S R2023A | JRC, Comisión Europea | Global | 100 m; quinquenal 1975–2030 | GeoTIFF |
| POB-07 | WorldPop | U. de Southampton | Global | 100 m; anual (S) | GeoTIFF |
| POB-08 | Interfaz urbano-forestal global | Schug et al. 2023 | Global | 10 m, 8 clases; circa 2020 | GeoTIFF, grilla EQUI7 |
| POB-09 | Ejidos urbanos | CONAE, con fuente IGN | 22 en AOI | Sin fecha | WFS, EPSG:4326 |

| ID | Acceso | Licencia y restricciones | Calidad, limitaciones y sesgos | Autom. | Verif. |
|---|---|---|---|---|---|
| POB-01 | [WFS del INDEC](https://geonode.indec.gob.ar/geoserver/ows?service=wfs&version=2.0.0&request=GetCapabilities); [datos.gob.ar](https://datos.gob.ar/dataset/radios-censales-censos-1991-a-2022) | CC BY 4.0 en datos.gob.ar; el WFS declara `NONE` | **La geometría no trae población.** Los radios rurales son enormes | Alta | V |
| POB-02 | [Censo 2022](https://www.indec.gob.ar/Nivel4/Tema/2/41/165) | No verificada | Mide residentes, **no turistas**. En enero y febrero subestima a los presentes en la Comarca y Bariloche | Baja | S |
| POB-03 | WFS del INDEC | Ídem POB-01 | "Localidad censal" no equivale a municipio ni a área edificada actual | Alta | V |
| POB-04 | IGN (`localidad_bahra`) y [Energía](https://datos.energia.gob.ar/dataset/localidades-bahra) | IGN / CC BY | Punto. La distancia a un punto no es distancia a las casas | Alta | P |
| POB-05 | [Atribuciones de Overture](https://docs.overturemaps.org/attribution/) | ODbL | Generadas por modelo: omiten casas bajo dosel. Confunden galpón con vivienda | Media | P |
| POB-06 | [JRC](https://data.jrc.ec.europa.eu/collection/GHSL); [AWS](https://registry.opendata.aws/ghs-pop/) | CC BY 4.0 | Modelo que reparte el censo; no es dato independiente. El servicio del JRC estaba fuera de línea "until 4 January" | Media | P |
| POB-07 | [WorldPop](https://hub.worldpop.org/) | CC BY 4.0; ODbL los derivados de OSM o Microsoft | Misma dependencia del censo | Media | P |
| POB-08 | [Zenodo](https://zenodo.org/records/7941460) | CC BY 4.0 | Definición global; no calibrada para vivienda dispersa patagónica | Alta | V |
| POB-09 | [WFS de CONAE](https://geoservicios.conae.gov.ar/geoserver/ows?service=wfs&version=2.0.0&request=GetCapabilities) | `NONE` | El valor de habitantes no indica año | Media | V |

**Antecedente regional:** [Sanucci et al. (2022)](https://doi.org/10.3390/IECF2022-13041) definen la interfaz de Bariloche como viviendas que bordean o están a menos de 500 m de parches de vegetación silvestre de al menos 20 ha, con huellas de Microsoft y ajuste por pendiente.

---

## 5. Topografía

| ID | Fuente | Organismo | Resolución | Formato y CRS | Acceso y licencia | Calidad y límites | Autom. | Verif. |
|---|---|---|---|---|---|---|---|---|
| TOP-01 | Copernicus DEM GLO-30 | ESA / Copernicus | 30 m global; producto estático con ediciones | COG; vertical EGM2008 | [AWS](https://registry.opendata.aws/copernicus-dem/); gratuito bajo licencia propia | **Es un modelo de superficie:** incluye dosel y edificios. En bosque alto sesga elevación y pendiente. Exactitud vertical oficial no leída | Alta | P |
| TOP-02 | MDE-Ar v2.1 | IGN | 30 m, Argentina continental | Referencia vertical SRVN16 | [IGN](https://www.ign.gob.ar/NuestrasActividades/Geodesia/ModeloDigitalElevaciones/Introduccion); licencia no leída | Combina SRTM (año 2000) y ALOS. Precisión vertical declarada ≈ 2 m. No cubre Chile. Automatización de la descarga no probada | Media | P |

La pendiente y la orientación se derivan del modelo elegido y dependen de la resolución. TOP-01 cubre la franja chilena del AOI; TOP-02 sirve como contraste.

---

## 6. Contexto ecológico

| ID | Fuente | Organismo | Resolución y actualización | Acceso y licencia | Calidad y límites | Autom. | Verif. |
|---|---|---|---|---|---|---|---|
| ECO-01 | Ecorregiones de Argentina 2021 (`ecoregiones2021`) | Ambiente | Nacional; 2 en AOI: Bosques Patagónicos y Estepa Patagónica | WFS de Ambiente; "Creative Commons" | El ecotono es gradual y la capa lo dibuja como línea | Alta | V |
| ECO-02 | Ecoregions 2017 | RESOLVE | Global | [Ficha en Earth Engine](https://developers.google.com/earth-engine/datasets/catalog/RESOLVE_ECOREGIONS_2017); CC BY 4.0 | Más gruesa; sirve para la parte chilena | Alta | V |
| ECO-03 | Unidades de vegetación de la Argentina | Oyarzabal et al. (2018), *Ecología Austral* 28:40–63 | 50 unidades | [Artículo](https://core.ac.uk/download/268916684.pdf); archivo SIG no hallado | Fisonómico-florístico, escala nacional | Baja | S |
| ECO-04 | Modelos de combustible del ecotono bosque-estepa | CIEFAP (Bianchi et al., 2012) | Asociaciones arbustivas | [Registro](https://sidalc.net/search/Record/KOHA-OAI-FCF:11314) | **No es un mapa.** Texto completo no leído | Nula | S |
| ECO-05 | Informe nacional de peligro de incendios | SNMF | Mensual, por región | [Ejemplo, feb-2025](https://argentina.gob.ar/sites/default/files/2018/05/febrero_2025.pdf) | PDF. El propio informe advierte que no considera efectos locales | Baja | V |

**Brecha:** no se halló un mapa regional abierto y validado de combustibles. Asignar combustibilidad a clases de cobertura sin validarla sería inventar un dato.

Meteorología, sequía y humedad del combustible corresponden a Phase 2 y no se duplican aquí.

---

## 7. Contexto administrativo y gestión del fuego

| ID | Fuente | Organismo | Cobertura | Acceso y licencia | Calidad y límites | Autom. | Verif. |
|---|---|---|---|---|---|---|---|
| ADM-01 | Provincias, departamentos, municipios | IGN | Nacional | [Portal IGN](https://www.ign.gob.ar/NuestrasActividades/InformacionGeoespacial/CapasSIG); "Libre uso…" | Límites interprovinciales con controversias posibles | Media | P |
| ADM-02 | Departamentos y gobiernos locales | INDEC | Hasta 12 y 26 en AOI | WFS del INDEC | El tipo de gobierno local varía por provincia. Hay territorio sin municipio | Alta | V |
| ADM-03 | API Georef | Datos Argentina | Nacional | [Documentación](https://datosgobar.github.io/georef-ar-api/) | Buena para normalizar nombres y códigos. Hoy ofrece también autenticación JWT | Alta | V |
| ADM-04 | geoBoundaries ADM2 | William & Mary | Global; Argentina 2020 | [API](https://www.geoboundaries.org/api/current/gbOpen/ARG/ADM2/); CC BY 3.0 IGO | Deriva de IGN/OCHA. Respaldo y uso para Chile | Alta | V |
| ADM-05 | Jurisdicción de manejo del fuego | Ley 26.815 | Nacional | [Texto](https://servicios.infoleg.gob.ar/infolegInternet/anexos/205000-209999/207401/norma.htm) | **No hay capa.** Art. 6: en parques nacionales la autoridad competente es APN; en el resto, la que cada jurisdicción determine. Art. 7: cada jurisdicción pertenece a una única región | Nula | V |
| ADM-06 | Incendios reportados por provincia (`INCENDIOS_CANT`) | Agencia Federal de Emergencias; publica Ambiente | 2017–2026 | WFS de Ambiente | Conteo anual por provincia: no sirve para validar eventos | Alta | V |

La jurisdicción del fuego se puede **derivar** de ADM-01 más AP-01, pero es una inferencia jurídica simplificada. Debe etiquetarse así y consultarse con SPLIF, SPMF, el sistema provincial de Neuquén y APN.

---

## 8. Fuentes intentadas sin éxito

| Fuente | Resultado | Siguiente paso |
|---|---|---|
| `GetCapabilities` del WFS de IGN | Agotó 25 s en tres intentos y dio un 504 en otro. **`GetFeature` por capa sí respondió, en 1 a 3 s** | Usar URLs por capa y guardar copia |
| Geoportal de APN | Los hosts probados no resolvieron | Pedir a APN la capa y su fecha de corte |
| IDE Chubut | El host probado no resolvió | Buscar la URL vigente en IDERA |
| IDE Río Negro | 404 en la ruta probada | Ídem |
| Plantaciones, Agricultura | 404 en las rutas probadas | Pedir el inventario a la Dirección forestal |
| Datos de Transporte | Certificado TLS vencido en `datos.transporte.gob.ar` | Usar datos.gob.ar. **No desactivar la verificación TLS** |
| Chile (CONAF, IDE Chile) | No evaluado | Pendiente: el AOI incluye territorio chileno |

## 9. Trampas técnicas verificadas

1. **Truncamiento silencioso.** El WFS de Ambiente tiene `CountDefault = 28000`. Una petición simple de cobertura de Chubut devuelve 28.000 de **233.918** polígonos, sin error. También afecta a Neuquén (151.449) y Río Negro (56.235). Regla: leer `numberMatched` con WFS 2.0, paginar y comparar el total.
2. **Orden de ejes o tipo de filtro.** Una consulta puntual con `CQL` en WFS 1.1.0 devolvió vacío incluso en ecorregiones, que cubren todo el país. La misma consulta con `BBOX` en WFS 1.0.0 devolvió datos. La causa probable es el orden latitud/longitud, pero no se aisló. Regla: probar cada conector con un punto de resultado conocido.
3. **Filtro por envolvente.** Ver §0.
4. **Nombre distinto del contenido.** Ver AP-01.
5. **Texto en CRS y codificación.** Hay capas en EPSG:3857 y otras en 4326, y nombres con caracteres dañados.

## 10. Matriz de licencias

| Grupo | Fuentes | Uso interno | Publicación abierta | Producto comercial |
|---|---|---|---|---|
| Atribución estándar | LC-05, LC-06, POB-01 (datos.gob.ar), POB-06, POB-07, POB-08, INF-07, ECO-02 | Sí | Sí, con cita | Sí, con cita |
| Texto propio | IGN | Sí | Sí, con cita | **Consultar.** Un paquete cartográfico del IGN ([condiciones](https://www.ign.gob.ar/archivos/sig250/Instrucciones-y-licencia-de-uso_Continental_QGIS.pdf)) limita el uso comercial a obras derivadas y prohíbe alterar la información; no está claro si rige para las capas sueltas |
| Creative Commons sin variante | Ambiente, SEGEMAR | Sí | Pedir aclaración | **Pedir aclaración** (podría ser NC o ND) |
| Compartir igual | OSM, Microsoft, varios temas de Overture | Sí | Sí, base derivada bajo ODbL | Sí, con separación de bases |
| Sin declaración | COPADE, CONAE | Sí, con cautela | **No redistribuir** | **No** hasta aclarar |
| Restrictivas | WDPA, suplemento VNF | Solo investigación | No | **No** |

Este cuadro es una lectura técnica, no un dictamen legal.
