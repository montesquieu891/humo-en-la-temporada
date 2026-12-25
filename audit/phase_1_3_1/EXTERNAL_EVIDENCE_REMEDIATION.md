# Remediación de la evidencia institucional (`v1.3.1`)

**Hallazgo:** IA-004 (High) · **Datos:** `data/platform/validation/v1_3_1/institutional_evidence_register.json`, `original_19_records_review.json`, `evidence_archive/`

## 1. Conclusión

- **Ninguno de los 19 registros originales es verificable.** 13 son `unverified_reference` y 6 `invalid_reference`. Sus identificadores no aparecieron en ninguna fuente pública localizada y sus URL son portadas.
- Se buscó de nuevo cada evento: 14 de los 19 tienen ahora un documento específico verificado. **Los otros 5 quedan sin respaldo** y vuelven a `unverified`.
- Los registros originales se conservan en la base, sin efecto sobre la clasificación.

## 2. Requisitos para que un documento cuente

Fuente primaria o secundaria identificada · URL específica · copia consultada con SHA-256 · afirmación explícita · correspondencia temporal **y** espacial. Si falta algo, el motor lo trata como `unverified`.

- **Primaria:** publicada por el organismo (SNMF, APN, SPLIF, SERNAGEOMIN). **Secundaria:** prensa o tercero que cita al organismo.
- **Texto:** las cadenas clave (nombre, fecha, hectáreas) se buscan por código en la copia descargada.
- **Espacio:** distancia a la detección más cercana; ≤ 3 km con coordenadas impresas, ≤ 5 km con el topónimo en OpenStreetMap.
- **Tiempo:** los intervalos se superponen y, si es un incendio, la primera detección no es anterior al inicio documentado menos 1 día.

OpenStreetMap se usa solo como nomenclátor geográfico.

## 3. Los 19 registros originales

| Evento | ID original | Clasificación | ha original | Documento verificado que lo reemplaza |
|---|---|---|---|---|
| `20240126…cef0c04d` | `APN-PNLA-2024-ARROYO-CENTINELA` | `unverified_reference` | 5 971,00 | `snmf_20240228#vegetation_fire` (primaria, 6 924,00 ha) |
| `20241226…bfc18728` | `APN-PNNH-2024-LOS-MANZANOS` | `invalid_reference` | 10 000,00 | `snmf_2025_01#vegetation_fire` (primaria, 3 420,00 ha)<br>`snmf_2025_03#vegetation_fire` (primaria, 12 600,00 ha)<br>`anb_97392#vegetation_fire` (secundaria, 11 475,00 ha) |
| `20250130…ab947cc0` | `APN-PNL-2025-VALLE-MAGDALENA` | `unverified_reference` | 19 380,00 | `snmf_2025_03#vegetation_fire` (primaria, 24 100,00 ha)<br>`nqn_312470#vegetation_fire` (secundaria, 19 380,00 ha) |
| `20250115…64420528` | `SPMF-2025-EPUYEN` | `unverified_reference` | 3 530,00 | `anb_96949#vegetation_fire` (secundaria, 3 075,00 ha) |
| `20250131…bdd48865` | `SPLIF-2025-CONFLUENCIA-EL-BOLSON` | `unverified_reference` | 3 825,00 | `rn_53087#vegetation_fire` (primaria, 3 892,00 ha) |
| `20250216…36dd5f06` | `SPMF-2025-PIEDRA-HOLDICH-NAHUELPAN` | `unverified_reference` | 2 000,00 | **ninguno** |
| `20250220…0cf79300` | `APN-PNLA-2025-BUSTAMANTE` | `unverified_reference` | 320,00 | `jor_390137#vegetation_fire` (secundaria, 1 046,00 ha)<br>`cho_bust#vegetation_fire` (secundaria, 320,00 ha) |
| `20260105…823eb9a2` | `SPMF-2026-PUERTO-PATRIADA-EPUYEN` | `unverified_reference` | 30 600,00 | `rio_patr#vegetation_fire` (secundaria, 11 970,00 ha) |
| `20260104…eda238b8` | `APN-PNLA-2026-PUERTO-CAFE-CHOLILA` | `unverified_reference` | — | `apn_497937#vegetation_fire` (primaria) |
| `20241209…ee7543ca` | `BARILOCHE-VERTEDERO-RN40-20241209` | `unverified_reference` | — | `anb_96446#non_wildfire_origin` (secundaria) |
| `20260107…abdb8535` | `BARILOCHE-VERTEDERO-RN40-20260107` | `unverified_reference` | — | `anb_101723#non_wildfire_origin` (secundaria) |
| `20231103…e01d719f` | `OVDAS-VILLARRICA-20231103` | `invalid_reference` | — | `eu_villarrica#non_wildfire_origin` (secundaria) |
| `20231121…2fd892d7` | `OVDAS-VILLARRICA-20231121` | `invalid_reference` | — | `ddc_naranja#non_wildfire_origin` (secundaria) |
| `20240501…ec7f1a5f` | `OVDAS-VILLARRICA-20240501` | `invalid_reference` | — | **ninguno** |
| `20240510…0a51b2b1` | `OVDAS-VILLARRICA-20240510` | `invalid_reference` | — | **ninguno** |
| `20240723…8ec5f229` | `OVDAS-VILLARRICA-20240723` | `invalid_reference` | — | **ninguno** |
| `20241231…242f3664` | `BARILOCHE-VERTEDERO-RN40-20241231` | `unverified_reference` | — | `anb_96698#non_wildfire_origin` (secundaria)<br>`anb_96698#vegetation_fire` (secundaria) |
| `20260226…689269a9` | `BARILOCHE-VERTEDERO-RN40-20260226` | `unverified_reference` | — | `rn_58055#non_wildfire_origin` (primaria) |
| `20240103…dcd989a5` | `BARILOCHE-VERTEDERO-RN40-20240103` | `unverified_reference` | — | **ninguno** |

Diferencias de hecho detectadas: Arroyo Centinela 5 971 ha frente a 6 924 (SNMF); Epuyén 3 530 frente a 3 075; Confluencia 3 825 frente a 3 892; Bustamante 320 (parcial) frente a 1 046 final; Puerto Patriada 30 600 frente a 11 970 al 11/01/2026.

## 4. Registro nuevo: 45 afirmaciones evaluadas, 36 con efecto

| Evento | Documento | Clase | Fecha doc. | Afirmación | Hipótesis | Dist. (km) | T / E | Efecto |
|---|---|---|---|---|---|---|---|---|
| `20240126…cef0c04d` | [Reporte diario de incendios 28-02-2024](https://www.argentina.gob.ar/sites/default/files/2024/01/reporte_diario_28-02-2024.pdf) | primaria | 2024-02-28 | Incendio El Centinela, Chubut, iniciado 25/01/2024, controlado; 6.924 ha. | `vegetation_fire` | 0,11 | sí / sí | `supports` |
| `20240126…cef0c04d` | [Incendios simultáneos en distintas áreas protegidas](https://www.argentina.gob.ar/node/415848) | primaria | 2024-02-09 | El Centinela, PN Los Alerces, unas 8.000 ha a dos semanas del inicio. | `vegetation_fire` | — | sí / no | `inconclusive` |
| `20240130…6054757d` | [Reporte diario de incendios 31-01-2024](https://www.argentina.gob.ar/sites/default/files/2024/01/reporte_diario_31-01-2024.pdf) | primaria | 2024-01-31 | Incendio Estancia El Maitén, Chubut, iniciado 30/01/2024, activo. | `vegetation_fire` | 0,96 | sí / sí | `supports` |
| `20240205…f1101203` | [Reporte diario de incendios 02-03-2024](https://www.argentina.gob.ar/sites/default/files/2024/01/reporte_diario_02-03-2024.pdf) | primaria | 2024-03-02 | Incendio Arroyo Cretón, Río Negro, iniciado 05/02/2024, contenido. | `vegetation_fire` | 0,70 | sí / sí | `supports` |
| `20240205…f1101203` | [Incendios simultáneos en distintas áreas protegidas](https://www.argentina.gob.ar/node/415848) | primaria | 2024-02-09 | Incendio Arroyo Cedrón-Brazo Tristeza, PN Nahuel Huapi, unas 500 ha. | `vegetation_fire` | — | sí / no | `inconclusive` |
| `20240225…51052303` | [Reporte diario de incendios 26-02-2024](https://www.argentina.gob.ar/sites/default/files/2024/01/reporte_diario_26-02-2024.pdf) | primaria | 2024-02-26 | Incendio Antilef, Río Negro, iniciado 25/02/2024. | `vegetation_fire` | 0,13 | sí / sí | `supports` |
| `20240409…a2269751` | [Reporte diario de incendios 10-04-2024](https://www.argentina.gob.ar/sites/default/files/2024/01/reporte_diario_10-04-2024.pdf) | primaria | 2024-04-10 | Incendio Ea. El Pollo, Chubut, iniciado 09/04/2024, extinguido. | `vegetation_fire` | 0,37 | sí / sí | `supports` |
| `20231225…7b2b7dac` | [Reporte diario de incendios 01-01-2024](https://www.argentina.gob.ar/sites/default/files/2024/01/reporte_diario_01-01-2024.pdf) | primaria | 2024-01-01 | Incendio Las Mercedes, Chubut, iniciado 25/12/2023, controlado. | `vegetation_fire` | 0,50 | sí / sí | `supports` |
| `20240108…3ade8e0a` | [Reporte diario de incendios 08-01-2024](https://www.argentina.gob.ar/sites/default/files/2024/01/reporte_diario_08-01-2024.pdf) | primaria | 2024-01-08 | Incendio Ruta 40 Tecka, Chubut, iniciado 08/01/2024, extinguido. | `vegetation_fire` | 0,12 | sí / sí | `supports` |
| `20241226…bfc18728` | [Informe Nacional de Peligro de Incendios de Vegetación, enero 2025](https://www.argentina.gob.ar/sites/default/files/2018/05/enero_2025.pdf) | primaria | 2025-01 | Incendio iniciado 25/12 en el PN Nahuel Huapi, activo, 3.420 ha. | `vegetation_fire` | 0,22 | sí / sí | `supports` |
| `20241226…bfc18728` | [Informe Nacional de Peligro de Incendios de Vegetación, marzo 2025](https://www.argentina.gob.ar/sites/default/files/2018/05/marzo_2025.pdf) | primaria | 2025-03 | Los Manzanos, PN Nahuel Huapi, 12.600 ha. | `vegetation_fire` | 0,22 | sí / sí | `supports` |
| `20241226…bfc18728` | [El gran incendio del Parque Nacional Nahuel Huapi se encuentra detenido](https://www.anbariloche.com.ar/noticias/2025/03/03/97392-el-gran-incendio-del-parque-nacional-nahuel-huapi-se-encuentra-detenido) | secundaria | 2025-03-03 | Los Manzanos, iniciado 25/12, 11.475 ha, detenido. | `vegetation_fire` | 0,22 | sí / sí | `supports` |
| `20250130…ab947cc0` | [Informe Nacional de Peligro de Incendios de Vegetación, marzo 2025](https://www.argentina.gob.ar/sites/default/files/2018/05/marzo_2025.pdf) | primaria | 2025-03 | Magdalena, PN Lanín, 24.100 ha. | `vegetation_fire` | 0,17 | sí / sí | `supports` |
| `20250130…ab947cc0` | [El incendio en Valle Magdalena está extinguido](https://www.noticiasnqn.com.ar/noticias/2025/04/23/312470-el-incendio-en-valle-magdalena-en-el-parque-nacional-lanin-esta-extinguido-tras-casi-tres-meses-de-combate) | secundaria | 2025-04-23 | Valle Magdalena extinguido tras casi tres meses (inicio aproximado: 90 días antes del 22/04), 19.380 ha según SIG. | `vegetation_fire` | 0,17 | sí / sí | `supports` |
| `20250115…64420528` | [Epuyén: el fuego consumió más de 3 mil hectáreas de bosque](https://www.anbariloche.com.ar/noticias/2025/01/27/96949-epuyen-el-fuego-consumio-mas-de-3-mil-hectareas-de-bosque) | secundaria | 2025-01-27 | Epuyén, iniciado 15/01, 3.075 ha según parte del SPMF. | `vegetation_fire` | 2,44 | sí / sí | `supports` |
| `20250131…bdd48865` | [Gobierno provincial coordina con instituciones por el incendio Confluencia](https://rionegro.gov.ar/articulo/52689/gobierno-provincial-coordina-con-instituciones-por-el-incendio-confluencia) | primaria | 2025-01-30 | Incendio Confluencia, inicio en la Confluencia, interfase, combate del SPLIF. | `vegetation_fire` | 1,17 | no / sí | `inconclusive` |
| `20250131…bdd48865` | [Está controlado el incendio en El Bolsón](https://rionegro.gov.ar/articulo/53087/esta-controlado-el-incendio-en-el-bolson) | primaria | 2025-03-05 | Incendio de El Bolsón controlado, 3.892 ha. | `vegetation_fire` | 1,17 | sí / sí | `supports` |
| `20250216…36dd5f06` | [Incendio Trevelin 2000 hectáreas](https://cholilaonline.ar/2025/02/incendio-trevelin-2000-hectareas.html) | secundaria | 2025-02-18 | Incendio en cercanías de Piedra Holdich, Ruta 34, unas 2.000 ha. | `vegetation_fire` | — | sí / no | `inconclusive` |
| `20250220…0cf79300` | [Dieron por extinguido el incendio de ex población Bustamante](https://diariojornada.com.ar/390137/policiales/dieron_por_extinguido_el_incendio_de_ex_poblacion_bustamante) | secundaria | 2025-03-14 | Ex población Bustamante, PN Los Alerces, iniciado 19/02, 1.046 ha, extinguido. | `vegetation_fire` | 2,11 | sí / sí | `supports` |
| `20250220…0cf79300` | [Incendio en Parque](https://cholilaonline.ar/2025/02/incendio-en-parque.html) | secundaria | 2025-02-26 | Bustamante, iniciado 19/02, faldeo del Alto El Dedal, cerca de 320 ha. | `vegetation_fire` | 2,11 | sí / sí | `supports` |
| `20250224…554ef591` | [Incendio en Nahuelpan](https://cholilaonline.ar/2025/02/incendio-en-nahuelpan.html) | secundaria | 2025-02-24 | Fuego en Nahuelpan con gran intensidad el domingo 23/02. | `vegetation_fire` | 11,26 | sí / no | `inconclusive` |
| `20260105…823eb9a2` | [Incendio en Puerto Patriada en números](https://www.rionegro.com.ar/?p=4431857) | secundaria | 2026-01-11 | Puerto Patriada, iniciado 05/01/2026, 11.970 ha al 11/01. | `vegetation_fire` | 0,24 | sí / sí | `supports` |
| `20260104…eda238b8` | [Declaran extinguido el incendio en el Parque Nacional Los Alerces](https://www.argentina.gob.ar/node/497937) | primaria | 2026-04-13 | Puerto Café, PN Los Alerces, detectado 9 de diciembre sobre el lago Menéndez, extinguido en abril. | `vegetation_fire` | 1,02 | sí / sí | `supports` |
| `20251203…3c703888` | [Más de 3 mil hectáreas arrasadas por el fuego en El Turbio](https://www.anbariloche.com.ar/noticias/2025/12/10/101303-mas-de-3-mil-hectareas-arrasadas-por-el-fuego-en-el-turbio) | secundaria | 2025-12-10 | El Turbio, Loma de la Chancha, iniciado 01/12, unas 3.000 ha. | `vegetation_fire` | 9,15 | sí / no | `inconclusive` |
| `20251118…b73fb200` | [El Pedregoso-Epuyén: el fuego ya arrasó más de 200 hectáreas](https://www.anbariloche.com.ar/amp/noticias/2025/11/19/100986-el-pedregoso-epuyen-el-fuego-ya-arraso-mas-de-200-hectareas) | secundaria | 2025-11-19 | El Pedregoso, jurisdicción de Epuyén, iniciado el lunes, cerca de 200 ha. | `vegetation_fire` | 4,78 | sí / sí | `supports` |
| `20251228…0bb944cf` | [Brigadistas rescataron un cervatillo durante un incendio en Junín de los Andes](https://www.noticiasnqn.com.ar/noticias/2025/12/29/325774-brigadistas-rescataron-un-cervatillo-durante-un-incendio-en-junin-de-los-andes) | secundaria | 2025-12-29 | Estancia Chacayal, entre La Rinconada y Junín de los Andes, más de 400 ha de pastizal y matorral. | `vegetation_fire` | 4,93 | sí / sí | `supports` |
| `20260104…7d8454ec` | [Un incendio forestal demandó un arduo trabajo de brigadistas y bomberos](https://www.anbariloche.com.ar/noticias/2026/01/05/101678-un-incendio-forestal-demando-un-arduo-trabajo-de-brigadistas-y-bomberos) | secundaria | 2026-01-05 | Incendio del domingo 04/01 en cercanías de Cholila, ruta a Lago Rivadavia. | `vegetation_fire` | 3,28 | sí / sí | `supports` |
| `20260205…8d87360a` | [Continúa activo el incendio en la desembocadura del río Tigre](https://www.anbariloche.com.ar/noticias/2026/02/09/102294-continua-activo-el-incendio-en-la-desembocadura-del-rio-tigre) | secundaria | 2026-02-09 | Desembocadura del río Tigre, lago Cholila, activo. El documento no da fecha de inicio. | `vegetation_fire` | 3,10 | sí / sí | `supports` |
| `20260220…e9bdebdb` | [Incendio forestal en el acceso sur del Parque Nacional Los Alerces](https://cholilaonline.ar/2026/02/urgente-se-desata-un-incendio-forestal-en-el-acceso-sur-del-parque-nacional-los-alerces.html) | secundaria | 2026-02-20 | Foco en Población Burgos, frente a Los Cipreses, iniciado el jueves 19/02. | `vegetation_fire` | 1,57 | sí / sí | `supports` |
| `20260220…e9bdebdb` | [El viento reactivó el fuego en el Parque Nacional Los Alerces](https://www.anbariloche.com.ar/noticias/2026/02/24/102547-el-viento-reactivo-el-fuego-en-el-parque-nacional-los-alerces) | secundaria | 2026-02-24 | La Tapera, PN Los Alerces, activo con focos secundarios. | `vegetation_fire` | 1,57 | sí / sí | `supports` |
| `20250105…3885d4c4` | [Fuego controlado en Los Cipreses](https://cholilaonline.ar/2025/01/incendio-forestal-los-cipreses.html) | secundaria | 2025-01-06 | Los Cipreses, Arroyo Blanco, iniciado 04/01, unas 100 ha. | `vegetation_fire` | 3,87 | sí / sí | `supports` |
| `20260122…ff0a08b4` | [Parte SPLIF: continúan las jornadas de alto riesgo por incendios](https://rionegro.gov.ar/articulo/57593/parte-splif-continuan-las-jornadas-de-alto-riesgo-por-incendios) | primaria | 2026-01-23 | Incendio forestal del 22/01 entre el barrio Nahuel Hue y Circunvalación, unas 2 ha. | `vegetation_fire` | 0,62 | sí / sí | `supports` |
| `20260105…e3013aac` | [Incendios de ayer: Bariloche en liquidación y El Bolsón controlado](https://rionegro.gov.ar/articulo/57341/incendios-de-ayer-bariloche-en-liquidacion-y-el-bolson-controlado) | primaria | 2026-01-06 | Foco del 05/01 en la cantera Eva Perón, en liquidación. | `vegetation_fire` | 0,11 | sí / sí | `supports` |
| `20260105…e3013aac` | [Tarde crítica en Bariloche: dos focos de incendio activaron un amplio operativo](https://www.anbariloche.com.ar/noticias/2026/01/05/101693-dos-incendios-forestales-se-desataron-en-simultaneo-y-generan-preocupacion) | secundaria | 2026-01-05 | Dos incendios forestales la tarde del 05/01; uno en la cantera del barrio Eva Perón, denunciado a las 16:06. | `vegetation_fire` | 0,11 | sí / sí | `supports` |
| `20260222…7a8fe6bb` | [Extinguen incendio en Villa Lago Rivadavia](https://cholilaonline.ar/2026/04/chubut-extinguen-el-voraz-incendio-que-arraso-26-mil-hectareas.html) | secundaria | 2026-04-03 | Incendio iniciado 21/01 en Laguna Villarino, dado por extinguido el 02/04. | `vegetation_fire` | 6,74 | sí / no | `inconclusive` |
| `20260225…5a394264` | [Extinguen incendio en Villa Lago Rivadavia](https://cholilaonline.ar/2026/04/chubut-extinguen-el-voraz-incendio-que-arraso-26-mil-hectareas.html) | secundaria | 2026-04-03 | Incendio iniciado 21/01 en Laguna Villarino, dado por extinguido el 02/04. | `vegetation_fire` | 5,04 | sí / no | `inconclusive` |
| `20260208…520d9e26` | [Extinguen incendio en Villa Lago Rivadavia](https://cholilaonline.ar/2026/04/chubut-extinguen-el-voraz-incendio-que-arraso-26-mil-hectareas.html) | secundaria | 2026-04-03 | Incendio iniciado 21/01 en Laguna Villarino, dado por extinguido el 02/04. | `vegetation_fire` | 4,13 | sí / sí | `supports` |
| `20241209…ee7543ca` | [Una mañana cubierta de humo en el alto de Bariloche](https://www.anbariloche.com.ar/noticias/2024/12/11/96446-una-manana-cubierta-de-humo-en-el-alto-de-bariloche) | secundaria | 2024-12-11 | Focos en distintos puntos del vertedero en la noche del 10 al 11/12; el municipio dice que hubo incendios todos los días. | `non_wildfire_origin` | 0,39 | sí / sí | `supports` |
| `20241231…242f3664` | [Vecinos preocupados por los reiterados incendios en el vertedero](https://www.anbariloche.com.ar/noticias/2025/01/06/96698-vecinos-preocupados-por-los-reiterados-incendios-en-el-vertedero) | secundaria | 2025-01-06 | El 31/12 por la tarde se originó un incendio en el vertedero. | `non_wildfire_origin` | 0,24 | sí / sí | `supports` |
| `20241231…242f3664` | [Vecinos preocupados por los reiterados incendios en el vertedero](https://www.anbariloche.com.ar/noticias/2025/01/06/96698-vecinos-preocupados-por-los-reiterados-incendios-en-el-vertedero) | secundaria | 2025-01-06 | El mismo incendio fue de interfase y se extendió fuera del predio, a 50 m de viviendas. | `vegetation_fire` | 0,24 | sí / sí | `supports` |
| `20260107…abdb8535` | [El incendio del Vertedero se encuentra contenido](https://www.anbariloche.com.ar/noticias/2026/01/07/101723-el-incendio-del-vertedero-se-encuentra-contenido) | secundaria | 2026-01-07 | Fuego iniciado el martes 06/01 en el sector de residuos forestales del vertedero. | `non_wildfire_origin` | 0,08 | sí / sí | `supports` |
| `20260226…689269a9` | [Parte SPLIF: se sostienen índices elevados por riesgo de incendios](https://rionegro.gov.ar/articulo/58055/parte-splif-se-sostienen-indices-elevados-por-riesgo-de-incendios) | primaria | 2026-02-27 | Incendio en el vertedero de Bariloche activo; el día 26 hubo descarga de agua desde helicóptero. | `non_wildfire_origin` | 0,24 | sí / sí | `supports` |
| `20231103…e01d719f` | [Yellow alert for volcanic activity at the Villarica volcano](https://eu-space.europa.eu/components/earth-observation-copernicus/image-of-day/yellow-alert-volcanic-activity-villarica-volcano) | secundaria | 2023-11 | Actividad explosiva a inicios de noviembre de 2023 y anomalía térmica en la cumbre el 04/11. | `non_wildfire_origin` | 0,06 | sí / sí | `supports` |
| `20231121…2fd892d7` | [Emiten un alerta naranja por fuerte actividad en el volcán Villarrica](https://diariodecuyo.com.ar/mundo/Emiten-un-alerta-naranja-por-fuerte-actividad-en-el-volcan-Villarrica-en-el-limite-entre-Chile-y-Neuquen-20231225-0022.html) | secundaria | 2023-12-25 | Alerta naranja por incandescencia y tremor, con actividad desde una semana antes del 25/12/2023. | `non_wildfire_origin` | 0,03 | sí / sí | `supports` |
| `20240723…8ec5f229` | [Reporte de Actividad Volcánica (RAV) N°13, Región de Los Ríos, 1-15 julio 2024](https://rionegro.com.ar/wp-content/uploads/2024/07/RAV_20240720_LosRios_v13.pdf) | primaria | 2024-07-19 | Lago de lava y anomalías térmicas VIIRS del 1 al 15 de julio de 2024; no cubre el 23/07. | `non_wildfire_origin` | 0,33 | no / sí | `inconclusive` |

*T / E* = correspondencia temporal / espacial.

## 5. Casos que conviene revisar

- **`…242f3664` (vertedero, 31/12/2024):** el mismo documento dice que el fuego empezó en el vertedero **y** que fue de interfase y se extendió. Queda `conflicting`, sin resolver.
- **`…36dd5f06` (Piedra Holdich):** hay documento, pero "Holdich" no tiene coordenada publicada. No cuenta.
- **`…3c703888` (El Turbio) y `…554ef591` (Nahuel Pan):** topónimo a 9,15 y 11,26 km. No cuentan. Tienen cicatriz satelital.
- **`…8ec5f229` (Villarrica, 23/07/2024):** el RAV N.º 13 cubre del 1 al 15 de julio. No cuenta.
- **`…e01d719f` (Villarrica, nov-2023):** la página de Copernicus se apoya en parte en una imagen Sentinel-2, además de la alerta volcánica. Es independiente de FIRMS, no de los satélites en general.
- **`…520d9e26`:** el documento describe un incendio de 26 306 ha, mucho mayor que el evento. Prueba fuego en la zona y el período, no ese foco en particular.

## 6. Limitaciones

1. **Las tolerancias de 3 y 5 km se fijaron después de ver los documentos y las distancias**; no estaban en el protocolo sellado. Sensibilidad para los topónimos: con 3 km hay 18 eventos con documento de incendio, con 5 km 24 y con 10 km 27. Los de origen no forestal son 6 en los tres casos.
2. **La búsqueda no fue simétrica.** Para la temporada 2023-24 se cruzaron 242 reportes diarios del SNMF; para el resto fueron búsquedas web dirigidas. Los eventos grandes son más fáciles de documentar.
3. De la prensa no se guarda copia, por derechos de autor: queda URL, SHA-256 y paráfrasis. Son páginas dinámicas, así que una descarga futura puede dar otro hash. Los documentos oficiales sí están archivados.
4. El RAV N.º 13 proviene de una copia alojada por un diario; el archivo de SERNAGEOMIN no respondió.
5. Al recomprobar las 40 URL respondieron 35. Las 5 de `rionegro.gov.ar` dieron error de servidor o demora, aunque se habían descargado antes; su copia está archivada.
6. "Verificado" significa que el documento existe y dice lo registrado, no que el documento sea exacto.
