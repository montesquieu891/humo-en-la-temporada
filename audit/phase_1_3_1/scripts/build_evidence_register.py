"""Institutional evidence register v1.3.1: one record per (event, document, claim), every field checked by code.

Usage: build_evidence_register.py <download_dir>      (download_dir holds pdf/ and web/ with the consulted copies)

- Government documents are archived under evidence_archive/; press pages are NOT copied (copyright): only their SHA-256 is kept.
- `must_contain` strings are searched in the consulted copy; if one is missing the record cannot be `verified`.
- Spatial match: distance from the documented point to the NEAREST detection of the event.
    document coordinates <= 3 km; gazetteer point of a named place <= 5 km; otherwise the match fails.
- Temporal match: document and event intervals overlap; for fires the first detection is not earlier than the documented start - 1 day.
  Start dates are only those stated in the document (None = not stated).
Both tolerances were fixed after candidate documents and distances were known: exploratory. Sensitivity (3/5/10 km) is written to outputs/.
"""
import hashlib, html, json, re, shutil, subprocess, sys
from pathlib import Path
import numpy as np, pandas as pd
from _catalog import OUT, detections, events

SRC = Path(sys.argv[1]); ARCH = OUT / "evidence_archive"; ARCH.mkdir(exist_ok=True)
CONSULTED = "2026-12-25T09:00:00Z"
SN = "https://www.argentina.gob.ar/sites/default/files/2024/01/"
ANB = "https://www.anbariloche.com.ar/noticias/"
RN = "https://rionegro.gov.ar/articulo/"
SNMF = "Servicio Nacional de Manejo del Fuego (SNMF)"; SPLIF = "Gobierno de Río Negro - SPLIF"
P, S = "verified_primary_source", "verified_secondary_source"

# id: (file, class, issuing body, publisher, title, url, published, official id or None, agency quoted by a secondary source)
DOCS = {
 "snmf_20240228": ("pdf/reporte_diario_28-02-2024.pdf", P, SNMF, "argentina.gob.ar", "Reporte diario de incendios 28-02-2024", SN + "reporte_diario_28-02-2024.pdf", "2024-02-28"),
 "snmf_20240131": ("pdf/reporte_diario_31-01-2024.pdf", P, SNMF, "argentina.gob.ar", "Reporte diario de incendios 31-01-2024", SN + "reporte_diario_31-01-2024.pdf", "2024-01-31"),
 "snmf_20240302": ("pdf/reporte_diario_02-03-2024.pdf", P, SNMF, "argentina.gob.ar", "Reporte diario de incendios 02-03-2024", SN + "reporte_diario_02-03-2024.pdf", "2024-03-02"),
 "snmf_20240226": ("pdf/reporte_diario_26-02-2024.pdf", P, SNMF, "argentina.gob.ar", "Reporte diario de incendios 26-02-2024", SN + "reporte_diario_26-02-2024.pdf", "2024-02-26"),
 "snmf_20240410": ("pdf/reporte_diario_10-04-2024.pdf", P, SNMF, "argentina.gob.ar", "Reporte diario de incendios 10-04-2024", SN + "reporte_diario_10-04-2024.pdf", "2024-04-10"),
 "snmf_20240101": ("pdf/reporte_diario_01-01-2024.pdf", P, SNMF, "argentina.gob.ar", "Reporte diario de incendios 01-01-2024", SN + "reporte_diario_01-01-2024.pdf", "2024-01-01"),
 "snmf_20240108": ("pdf/reporte_diario_08-01-2024.pdf", P, SNMF, "argentina.gob.ar", "Reporte diario de incendios 08-01-2024", SN + "reporte_diario_08-01-2024.pdf", "2024-01-08"),
 "snmf_2025_01": ("web/snmf_ene25", P, SNMF, "argentina.gob.ar", "Informe Nacional de Peligro de Incendios de Vegetación, enero 2025", "https://www.argentina.gob.ar/sites/default/files/2018/05/enero_2025.pdf", "2025-01"),
 "snmf_2025_03": ("web/snmf_mar25", P, SNMF, "argentina.gob.ar", "Informe Nacional de Peligro de Incendios de Vegetación, marzo 2025", "https://www.argentina.gob.ar/sites/default/files/2018/05/marzo_2025.pdf", "2025-03"),
 "apn_415848": ("web/apn_feb24", P, "Administración de Parques Nacionales (APN)", "argentina.gob.ar", "Incendios simultáneos en distintas áreas protegidas", "https://www.argentina.gob.ar/node/415848", "2024-02-09"),
 "apn_497937": ("web/cafe_ext", P, "Administración de Parques Nacionales (APN)", "argentina.gob.ar", "Declaran extinguido el incendio en el Parque Nacional Los Alerces", "https://www.argentina.gob.ar/node/497937", "2026-04-13"),
 "rn_52689": ("web/rn_conf_ini", P, SPLIF, "rionegro.gov.ar", "Gobierno provincial coordina con instituciones por el incendio Confluencia", RN + "52689/gobierno-provincial-coordina-con-instituciones-por-el-incendio-confluencia", "2025-01-30"),
 "rn_53087": ("web/rn_conf_cierre", P, SPLIF, "rionegro.gov.ar", "Está controlado el incendio en El Bolsón", RN + "53087/esta-controlado-el-incendio-en-el-bolson", "2025-03-05"),
 "rn_57593": ("web/sp57593", P, SPLIF, "rionegro.gov.ar", "Parte SPLIF: continúan las jornadas de alto riesgo por incendios", RN + "57593/parte-splif-continuan-las-jornadas-de-alto-riesgo-por-incendios", "2026-01-23"),
 "rn_57341": ("web/sp57341", P, SPLIF, "rionegro.gov.ar", "Incendios de ayer: Bariloche en liquidación y El Bolsón controlado", RN + "57341/incendios-de-ayer-bariloche-en-liquidacion-y-el-bolson-controlado", "2026-01-06"),
 "rn_58055": ("web/sp58055", P, SPLIF, "rionegro.gov.ar", "Parte SPLIF: se sostienen índices elevados por riesgo de incendios", RN + "58055/parte-splif-se-sostienen-indices-elevados-por-riesgo-de-incendios", "2026-02-27"),
 "anb_97392": ("web/manz_cierre", S, "APN - PN Nahuel Huapi", "ANBariloche", "El gran incendio del Parque Nacional Nahuel Huapi se encuentra detenido", ANB + "2025/03/03/97392-el-gran-incendio-del-parque-nacional-nahuel-huapi-se-encuentra-detenido", "2025-03-03"),
 "nqn_312470": ("web/magd_ext", S, "Comando Unificado PN Lanín / Gobierno de Neuquén", "NoticiasNQN", "El incendio en Valle Magdalena está extinguido", "https://www.noticiasnqn.com.ar/noticias/2025/04/23/312470-el-incendio-en-valle-magdalena-en-el-parque-nacional-lanin-esta-extinguido-tras-casi-tres-meses-de-combate", "2025-04-23"),
 "anb_96949": ("web/epu_parte", S, "SPMF Chubut", "ANBariloche", "Epuyén: el fuego consumió más de 3 mil hectáreas de bosque", ANB + "2025/01/27/96949-epuyen-el-fuego-consumio-mas-de-3-mil-hectareas-de-bosque", "2025-01-27"),
 "cho_2000ha": ("web/hold_2000", S, "SPMF Chubut", "Cholila Online", "Incendio Trevelin 2000 hectáreas", "https://cholilaonline.ar/2025/02/incendio-trevelin-2000-hectareas.html", "2025-02-18"),
 "jor_390137": ("web/bust_ext", S, "APN - PN Los Alerces", "Jornada", "Dieron por extinguido el incendio de ex población Bustamante", "https://diariojornada.com.ar/390137/policiales/dieron_por_extinguido_el_incendio_de_ex_poblacion_bustamante", "2025-03-14"),
 "cho_bust": ("web/bust_ini", S, "APN - PN Los Alerces", "Cholila Online", "Incendio en Parque", "https://cholilaonline.ar/2025/02/incendio-en-parque.html", "2025-02-26"),
 "rio_patr": ("web/patr_num", S, "SPMF Chubut / Protección Civil", "Diario Río Negro", "Incendio en Puerto Patriada en números", "https://www.rionegro.com.ar/?p=4431857", "2026-01-11"),
 "anb_96446": ("web/vert_dic11", S, "Municipalidad de Bariloche - Gestión de Residuos", "ANBariloche", "Una mañana cubierta de humo en el alto de Bariloche", ANB + "2024/12/11/96446-una-manana-cubierta-de-humo-en-el-alto-de-bariloche", "2024-12-11"),
 "anb_96698": ("web/vert_2025", S, "Junta Vecinal Villa Lago Gutiérrez / bomberos", "ANBariloche", "Vecinos preocupados por los reiterados incendios en el vertedero", ANB + "2025/01/06/96698-vecinos-preocupados-por-los-reiterados-incendios-en-el-vertedero", "2025-01-06"),
 "anb_101723": ("web/vert_2026", S, "Protección Civil Bariloche", "ANBariloche", "El incendio del Vertedero se encuentra contenido", ANB + "2026/01/07/101723-el-incendio-del-vertedero-se-encuentra-contenido", "2026-01-07"),
 "anb_101693": ("web/anb_5ene", S, SPLIF, "ANBariloche", "Tarde crítica en Bariloche: dos focos de incendio activaron un amplio operativo", ANB + "2026/01/05/101693-dos-incendios-forestales-se-desataron-en-simultaneo-y-generan-preocupacion", "2026-01-05"),
 "anb_100986": ("web/pedreg", S, "SPMF Chubut", "ANBariloche", "El Pedregoso-Epuyén: el fuego ya arrasó más de 200 hectáreas", "https://www.anbariloche.com.ar/amp/noticias/2025/11/19/100986-el-pedregoso-epuyen-el-fuego-ya-arraso-mas-de-200-hectareas", "2025-11-19"),
 "anb_101303": ("web/turb_3000", S, "SPMF Chubut", "ANBariloche", "Más de 3 mil hectáreas arrasadas por el fuego en El Turbio", ANB + "2025/12/10/101303-mas-de-3-mil-hectareas-arrasadas-por-el-fuego-en-el-turbio", "2025-12-10"),
 "nqn_325774": ("web/chac_29", S, "SPMF Neuquén", "NoticiasNQN", "Brigadistas rescataron un cervatillo durante un incendio en Junín de los Andes", "https://www.noticiasnqn.com.ar/noticias/2025/12/29/325774-brigadistas-rescataron-un-cervatillo-durante-un-incendio-en-junin-de-los-andes", "2025-12-29"),
 "anb_101678": ("web/chol_ini", S, "SPMF Chubut", "ANBariloche", "Un incendio forestal demandó un arduo trabajo de brigadistas y bomberos", ANB + "2026/01/05/101678-un-incendio-forestal-demando-un-arduo-trabajo-de-brigadistas-y-bomberos", "2026-01-05"),
 "anb_102294": ("web/tigre", S, "SNMF - Brigada Nacional Sur", "ANBariloche", "Continúa activo el incendio en la desembocadura del río Tigre", ANB + "2026/02/09/102294-continua-activo-el-incendio-en-la-desembocadura-del-rio-tigre", "2026-02-09"),
 "anb_102547": ("web/alerces_24feb", S, "APN / SPMF Chubut", "ANBariloche", "El viento reactivó el fuego en el Parque Nacional Los Alerces", ANB + "2026/02/24/102547-el-viento-reactivo-el-fuego-en-el-parque-nacional-los-alerces", "2026-02-24"),
 "cho_burgos": ("web/tap_ini", S, "APN - PN Los Alerces", "Cholila Online", "Incendio forestal en el acceso sur del Parque Nacional Los Alerces", "https://cholilaonline.ar/2026/02/urgente-se-desata-un-incendio-forestal-en-el-acceso-sur-del-parque-nacional-los-alerces.html", "2026-02-20"),
 "cho_nahuelpan": ("web/nahuelpan", S, "Municipalidad de Esquel", "Cholila Online", "Incendio en Nahuelpan", "https://cholilaonline.ar/2025/02/incendio-en-nahuelpan.html", "2025-02-24"),
 "cho_cipreses": ("web/cip_ene25", S, "SPMF Chubut", "Cholila Online", "Fuego controlado en Los Cipreses", "https://cholilaonline.ar/2025/01/incendio-forestal-los-cipreses.html", "2025-01-06"),
 "cho_26306": ("web/total26", S, "SPMF Chubut", "Cholila Online", "Extinguen incendio en Villa Lago Rivadavia", "https://cholilaonline.ar/2026/04/chubut-extinguen-el-voraz-incendio-que-arraso-26-mil-hectareas.html", "2026-04-03"),
 "eu_villarrica": ("web/eu_nov23", S, "EU Space Programme - Copernicus", "eu-space.europa.eu", "Yellow alert for volcanic activity at the Villarica volcano", "https://eu-space.europa.eu/components/earth-observation-copernicus/image-of-day/yellow-alert-volcanic-activity-villarica-volcano", "2023-11"),
 "ddc_naranja": ("web/naranja_dic23", S, "SERNAGEOMIN / SENAPRED", "Diario de Cuyo", "Emiten un alerta naranja por fuerte actividad en el volcán Villarrica", "https://diariodecuyo.com.ar/mundo/Emiten-un-alerta-naranja-por-fuerte-actividad-en-el-volcan-Villarrica-en-el-limite-entre-Chile-y-Neuquen-20231225-0022.html", "2023-12-25"),
 "rav13_2024": ("web/rav_jul24", P, "SERNAGEOMIN - RNVV", "copia alojada por Diario Río Negro", "Reporte de Actividad Volcánica (RAV) N°13, Región de Los Ríos, 1-15 julio 2024", "https://rionegro.com.ar/wp-content/uploads/2024/07/RAV_20240720_LosRios_v13.pdf", "2024-07-19"),
}
VF, NW = "vegetation_fire", "non_wildfire_origin"
OSM = "OpenStreetMap "
LANDFILL = (-41.1734, -71.3528, "gazetteer", OSM + "r21293877 Vertedero Municipal")
VOLC = (-39.4210, -71.9395, "gazetteer", OSM + "n2702757050 Volcán Villarrica")
DOC = lambda a, b: (a, b, "document", "coordenadas impresas en el documento")
G = lambda a, b, n: (a, b, "gazetteer", OSM + n)
# event suffix, doc, hypothesis, phenomenon, point, documented start, covered until, reported ha, claim (paraphrase), strings that must be in the copy
R = [
 ("cef0c04d", "snmf_20240228", VF, "wildfire", DOC(-42.820839, -71.602114), "2024-01-25", "2024-02-28", 6924.0, "Incendio El Centinela, Chubut, iniciado 25/01/2024, controlado; 6.924 ha.", ["Centinela", "25/01/2024", "6924"]),
 ("cef0c04d", "apn_415848", VF, "wildfire", None, "2024-01-25", "2024-02-09", 8000.0, "El Centinela, PN Los Alerces, unas 8.000 ha a dos semanas del inicio.", ["Centinela", "8.000"]),
 ("6054757d", "snmf_20240131", VF, "wildfire", DOC(-41.991, -71.110), "2024-01-30", "2024-01-31", None, "Incendio Estancia El Maitén, Chubut, iniciado 30/01/2024, activo.", ["Estancia El", "30/01/2024"]),
 ("f1101203", "snmf_20240302", VF, "wildfire", DOC(-41.149, -71.699), "2024-02-05", "2024-03-02", 635.0, "Incendio Arroyo Cretón, Río Negro, iniciado 05/02/2024, contenido.", ["Creton", "05/02/2024"]),
 ("f1101203", "apn_415848", VF, "wildfire", None, "2024-02-05", "2024-02-09", 500.0, "Incendio Arroyo Cedrón-Brazo Tristeza, PN Nahuel Huapi, unas 500 ha.", ["Brazo Tristeza"]),
 ("51052303", "snmf_20240226", VF, "wildfire", DOC(-41.825, -71.224), "2024-02-25", "2024-02-26", None, "Incendio Antilef, Río Negro, iniciado 25/02/2024.", ["Antilef", "25/02/2024"]),
 ("a2269751", "snmf_20240410", VF, "wildfire", DOC(-43.402, -70.805), "2024-04-09", "2024-04-10", None, "Incendio Ea. El Pollo, Chubut, iniciado 09/04/2024, extinguido.", ["El Pollo", "09/04/2024"]),
 ("7b2b7dac", "snmf_20240101", VF, "wildfire", DOC(-42.172, -71.368), "2023-12-25", "2024-01-01", None, "Incendio Las Mercedes, Chubut, iniciado 25/12/2023, controlado.", ["Las Mercedes", "25/12/2023"]),
 ("3ade8e0a", "snmf_20240108", VF, "wildfire", DOC(-43.226, -70.851), "2024-01-08", "2024-01-08", None, "Incendio Ruta 40 Tecka, Chubut, iniciado 08/01/2024, extinguido.", ["Ruta 40", "08/01/2024"]),
 ("bfc18728", "snmf_2025_01", VF, "wildfire", G(-41.4434, -71.8037, "w478352323 Lago Los Manzanos"), "2024-12-25", "2025-01-10", 3420.0, "Incendio iniciado 25/12 en el PN Nahuel Huapi, activo, 3.420 ha.", ["Los\nManzanos|Los Manzanos|Manzanos", "3.420"]),
 ("bfc18728", "snmf_2025_03", VF, "wildfire", G(-41.4434, -71.8037, "w478352323 Lago Los Manzanos"), None, "2025-02-28", 12600.0, "Los Manzanos, PN Nahuel Huapi, 12.600 ha.", ["Los Manzanos", "12.600"]),
 ("bfc18728", "anb_97392", VF, "wildfire", G(-41.4434, -71.8037, "w478352323 Lago Los Manzanos"), "2024-12-25", "2025-03-03", 11475.0, "Los Manzanos, iniciado 25/12, 11.475 ha, detenido.", ["Los Manzanos", "11.475"]),
 ("ab947cc0", "snmf_2025_03", VF, "wildfire", G(-39.5519, -71.2405, "w844621001 Valle de la Magdalena"), None, "2025-02-28", 24100.0, "Magdalena, PN Lanín, 24.100 ha.", ["Magdalena", "24.100"]),
 ("ab947cc0", "nqn_312470", VF, "wildfire", G(-39.5519, -71.2405, "w844621001 Valle de la Magdalena"), "2025-01-22", "2025-04-23", 19380.0, "Valle Magdalena extinguido tras casi tres meses (inicio aproximado: 90 días antes del 22/04), 19.380 ha según SIG.", ["Magdalena", "19.380"]),
 ("64420528", "anb_96949", VF, "wildfire", G(-42.2277, -71.3645, "r4445873 Epuyén"), "2025-01-15", "2025-01-27", 3075.0, "Epuyén, iniciado 15/01, 3.075 ha según parte del SPMF.", ["3.075", "15 de enero"]),
 ("bdd48865", "rn_52689", VF, "wildfire", G(-41.8561, -71.5486, "n7797173517 Chacra Wharton (acceso al sector Confluencia)"), "2025-01-30", "2025-01-30", None, "Incendio Confluencia, inicio en la Confluencia, interfase, combate del SPLIF.", ["Confluencia", "30 de enero de 2025"]),
 ("bdd48865", "rn_53087", VF, "wildfire", G(-41.8561, -71.5486, "n7797173517 Chacra Wharton (acceso al sector Confluencia)"), "2025-01-30", "2025-03-05", 3892.0, "Incendio de El Bolsón controlado, 3.892 ha.", ["3.892"]),
 ("36dd5f06", "cho_2000ha", VF, "wildfire", None, "2025-02-16", "2025-02-18", 2000.0, "Incendio en cercanías de Piedra Holdich, Ruta 34, unas 2.000 ha.", ["Holdich", "2000"]),
 ("0cf79300", "jor_390137", VF, "wildfire", G(-42.8831, -71.6650, "n4433279732 Cerro Alto El Dedal"), "2025-02-19", "2025-03-14", 1046.0, "Ex población Bustamante, PN Los Alerces, iniciado 19/02, 1.046 ha, extinguido.", ["Bustamante", "1.046", "19 de febrero"]),
 ("0cf79300", "cho_bust", VF, "wildfire", G(-42.8831, -71.6650, "n4433279732 Cerro Alto El Dedal"), "2025-02-19", "2025-02-26", 320.0, "Bustamante, iniciado 19/02, faldeo del Alto El Dedal, cerca de 320 ha.", ["Bustamante", "320", "Alto el Dedal|Alto El Dedal"]),
 ("554ef591", "cho_nahuelpan", VF, "wildfire", G(-42.9577, -71.1760, "n1928292967 Nahuel Pan"), "2025-02-16", "2025-02-24", None, "Fuego en Nahuelpan con gran intensidad el domingo 23/02.", ["Nahuelpan", "domingo"]),
 ("823eb9a2", "rio_patr", VF, "wildfire", G(-42.1477, -71.5346, "n4527210781 Puerto Patriada"), "2026-01-05", "2026-01-11", 11970.0, "Puerto Patriada, iniciado 05/01/2026, 11.970 ha al 11/01.", ["Puerto Patriada", "11.970", "5 de enero"]),
 ("eda238b8", "apn_497937", VF, "wildfire", G(-42.6773, -71.8286, "r2432097 Lago Menéndez"), "2025-12-09", "2026-04-13", None, "Puerto Café, PN Los Alerces, detectado 9 de diciembre sobre el lago Menéndez, extinguido en abril.", ["Puerto Café", "9 de diciembre", "Menéndez"]),
 ("3c703888", "anb_101303", VF, "wildfire", G(-42.2529, -71.7003, "n5615850342 El Turbio"), "2025-12-01", "2025-12-10", 3000.0, "El Turbio, Loma de la Chancha, iniciado 01/12, unas 3.000 ha.", ["Turbio", "1 de diciembre", "3.000"]),
 ("b73fb200", "anb_100986", VF, "wildfire", G(-42.2209, -71.4189, "w314943438 Arroyo Pedregoso (Epuyén)"), "2025-11-17", "2025-11-19", 200.0, "El Pedregoso, jurisdicción de Epuyén, iniciado el lunes, cerca de 200 ha.", ["Pedregoso", "200", "lunes"]),
 ("0bb944cf", "nqn_325774", VF, "wildfire", G(-40.0410, -70.8852, "n4420544509 Cerro Chacayal"), "2025-12-28", "2025-12-29", 400.0, "Estancia Chacayal, entre La Rinconada y Junín de los Andes, más de 400 ha de pastizal y matorral.", ["Chacayal", "400"]),
 ("7d8454ec", "anb_101678", VF, "wildfire", G(-42.5154, -71.4332, "w923494239 Cholila"), "2026-01-04", "2026-01-05", None, "Incendio del domingo 04/01 en cercanías de Cholila, ruta a Lago Rivadavia.", ["Cholila", "domingo"]),
 ("8d87360a", "anb_102294", VF, "wildfire", G(-42.4571, -71.6946, "r10815949 Lago Cholila"), None, "2026-02-09", None, "Desembocadura del río Tigre, lago Cholila, activo. El documento no da fecha de inicio.", ["Tigre", "Cholila"]),
 ("e9bdebdb", "cho_burgos", VF, "wildfire", G(-43.1830, -71.6419, "r9349753 Los Cipreses"), "2026-02-19", "2026-02-20", None, "Foco en Población Burgos, frente a Los Cipreses, iniciado el jueves 19/02.", ["Burgos", "Los Cipreses", "jueves"]),
 ("e9bdebdb", "anb_102547", VF, "wildfire", G(-43.1830, -71.6419, "r9349753 Los Cipreses"), "2026-02-19", "2026-02-24", None, "La Tapera, PN Los Alerces, activo con focos secundarios.", ["La Tapera"]),
 ("3885d4c4", "cho_cipreses", VF, "wildfire", G(-43.1830, -71.6419, "r9349753 Los Cipreses"), "2025-01-04", "2025-01-06", 100.0, "Los Cipreses, Arroyo Blanco, iniciado 04/01, unas 100 ha.", ["Los Cipreses", "4 de enero", "100"]),
 ("ff0a08b4", "rn_57593", VF, "wildfire", G(-41.1704, -71.3168, "r10107064 barrio Nahuel Hue"), "2026-01-22", "2026-01-23", 2.0, "Incendio forestal del 22/01 entre el barrio Nahuel Hue y Circunvalación, unas 2 ha.", ["Circunvalación", "dos hectáreas"]),
 ("e3013aac", "rn_57341", VF, "wildfire", G(-41.1604, -71.3043, "n13944283821 barrio Eva Perón"), "2026-01-05", "2026-01-06", None, "Foco del 05/01 en la cantera Eva Perón, en liquidación.", ["Eva Perón"]),
 ("e3013aac", "anb_101693", VF, "wildfire", G(-41.1604, -71.3043, "n13944283821 barrio Eva Perón"), "2026-01-05", "2026-01-05", None, "Dos incendios forestales la tarde del 05/01; uno en la cantera del barrio Eva Perón, denunciado a las 16:06.", ["Eva Perón", "16:06"]),
 ("7a8fe6bb", "cho_26306", VF, "wildfire", G(-42.6763, -71.4907, "w192358506 Laguna Villarino"), "2026-01-21", "2026-04-02", 26306.0, "Incendio iniciado 21/01 en Laguna Villarino, dado por extinguido el 02/04.", ["Villarino", "26.306"]),
 ("5a394264", "cho_26306", VF, "wildfire", G(-42.6763, -71.4907, "w192358506 Laguna Villarino"), "2026-01-21", "2026-04-02", 26306.0, "Incendio iniciado 21/01 en Laguna Villarino, dado por extinguido el 02/04.", ["Villarino", "26.306"]),
 ("520d9e26", "cho_26306", VF, "wildfire", G(-42.6763, -71.4907, "w192358506 Laguna Villarino"), "2026-01-21", "2026-04-02", 26306.0, "Incendio iniciado 21/01 en Laguna Villarino, dado por extinguido el 02/04.", ["Villarino", "26.306"]),
 ("ee7543ca", "anb_96446", NW, "landfill_urban", LANDFILL, "2024-12-10", "2024-12-11", None, "Focos en distintos puntos del vertedero en la noche del 10 al 11/12; el municipio dice que hubo incendios todos los días.", ["vertedero", "23 horas"]),
 ("242f3664", "anb_96698", NW, "landfill_urban", LANDFILL, "2024-12-31", "2025-01-06", None, "El 31/12 por la tarde se originó un incendio en el vertedero.", ["31 de diciembre", "vertedero"]),
 ("242f3664", "anb_96698", VF, "wildfire", LANDFILL, "2024-12-31", "2025-01-06", None, "El mismo incendio fue de interfase y se extendió fuera del predio, a 50 m de viviendas.", ["interfase", "50 metros"]),
 ("abdb8535", "anb_101723", NW, "landfill_urban", LANDFILL, "2026-01-06", "2026-01-07", None, "Fuego iniciado el martes 06/01 en el sector de residuos forestales del vertedero.", ["residuos forestales", "martes"]),
 ("689269a9", "rn_58055", NW, "landfill_urban", LANDFILL, "2026-02-26", "2026-02-27", None, "Incendio en el vertedero de Bariloche activo; el día 26 hubo descarga de agua desde helicóptero.", ["vertedero", "Ayer"]),
 ("e01d719f", "eu_villarrica", NW, "volcanic", VOLC, "2023-11-01", "2023-11-04", None, "Actividad explosiva a inicios de noviembre de 2023 y anomalía térmica en la cumbre el 04/11.", ["November 2023", "4 November", "thermal anomaly"]),
 ("2fd892d7", "ddc_naranja", NW, "volcanic", VOLC, "2023-12-18", "2023-12-25", None, "Alerta naranja por incandescencia y tremor, con actividad desde una semana antes del 25/12/2023.", ["Villarrica", "naranja", "incandescencia"]),
 ("8ec5f229", "rav13_2024", NW, "volcanic", VOLC, "2024-07-01", "2024-07-15", None, "Lago de lava y anomalías térmicas VIIRS del 1 al 15 de julio de 2024; no cubre el 23/07.", ["Julio de 2024", "VIIRS"]),
]


COVERED_FROM = {"snmf_2025_03": "2025-02-01"}  # the March bulletin describes February


def km(a, b, c, d):
    p = np.pi / 180
    return 12742 * np.arcsin(np.sqrt(np.sin((c - a) * p / 2) ** 2 + np.cos(a * p) * np.cos(c * p) * np.sin((d - b) * p / 2) ** 2))


def text_of(path):
    raw = path.read_bytes()
    if raw[:4] == b"%PDF":
        return subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    t = re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", raw.decode("utf-8", "replace"))
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))


E, D = events().set_index("event_id"), detections()
texts, docs = {}, {}
for k, (f, cls, body, pub, title, url, date) in DOCS.items():
    p = SRC / f; sha = hashlib.sha256(p.read_bytes()).hexdigest(); texts[k] = text_of(p)
    is_gov = cls == P
    ext = "pdf" if p.read_bytes()[:4] == b"%PDF" else "html"
    if is_gov:
        shutil.copyfile(p, ARCH / f"{k}.{ext}")
    docs[k] = dict(document_key=k, source_agency=body, publisher=pub, document_title=title, source_url=url, published_date=date, archive_sha256=sha, bytes=p.stat().st_size,
                   archive_path=f"{ARCH.as_posix()}/{k}.{ext}" if is_gov else None, source_class=cls,
                   document_id=None if k != "rav13_2024" else "RAV N°13/2024")
records = []
for suf, k, hyp, phen, pt, start, until, ha, claim, must in R:
    eid = next(x for x in E.index if x.endswith(suf)); ev = E.loc[eid]; d = docs[k]; dd = D[D.event_id == eid]
    found = all(any(a in texts[k] for a in m.split("|")) for m in must)
    first, last = ev.first_seen_utc, ev.last_seen_utc
    t1 = pd.Timestamp(until, tz="UTC") + pd.Timedelta(days=1, hours=3)            # end of the last covered day, local time
    if start:
        t0 = pd.Timestamp(start, tz="UTC") - pd.Timedelta(days=1)
        # A fire cannot be detected before it starts; a volcano or landfill may be active before the documented episode.
        tm = bool(first <= t1 and last >= t0 and (hyp == NW or first >= t0))
    else:                                                                          # start not stated: compare the period the document covers
        t0 = pd.Timestamp(COVERED_FROM[k], tz="UTC") if k in COVERED_FROM else pd.Timestamp(until, tz="UTC") - pd.Timedelta(days=1)
        tm = bool(first <= t1 and last >= t0)
    if pt is None:
        dist, sm, prec = None, False, "none"
    else:
        dist = float(km(pt[0], pt[1], dd.latitude.values, dd.longitude.values).min()); prec = pt[2]; sm = dist <= (3.0 if prec == "document" else 5.0)
    ok = found and tm and sm
    records.append(dict(event_id=eid, source_agency=d["source_agency"], record_id=f"{k}#{hyp}", document_id=d["document_id"], document_title=d["document_title"], publisher=d["publisher"],
        source_url=d["source_url"], published_date=d["published_date"], event_date_reported=start, covered_until=until, evidence_type="official_document" if d["source_class"] == P else "press_quoting_agency",
        evidence_domain="documentary", hypothesis=hyp, claim=claim, phenomenon_label=phen, reported_burned_ha=ha, verification_class=d["source_class"],
        stance="supports" if ok else "inconclusive", content_verified=found, temporal_match=tm, spatial_match=sm, spatial_precision=prec, spatial_distance_km=None if dist is None else round(dist, 2),
        location_reference=None if pt is None else {"lat": pt[0], "lon": pt[1], "source": pt[3]},
        coverage_share_of_event=round(float(np.clip((min(last, t1) - first) / (last - first), 0, 1)), 3) if last > first else 1.0,
        verification_method="Copia descargada; cadenas clave buscadas por código; distancia al punto documentado y fechas comparadas con las detecciones.",
        consulted_at_utc=CONSULTED, verified_at_utc=CONSULTED, archive_path=d["archive_path"], archive_sha256=d["archive_sha256"], derived_from_satellite_only=False,
        independence_group=re.sub(r"\W+", "_", d["source_agency"].split(" - ")[0].split("(")[0].strip().lower())))
json.dump(dict(documents=docs, records=records), open(OUT / "institutional_evidence_register.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
sens = {}
for lim in (3, 5, 10):
    good = [r for r in records if r["content_verified"] and r["temporal_match"] and r["spatial_distance_km"] is not None
            and r["spatial_distance_km"] <= (3 if r["spatial_precision"] == "document" else lim)]
    sens[f"gazetteer_{lim}_km"] = {h: sorted({r["event_id"] for r in good if r["hypothesis"] == h}) for h in (VF, NW)}
json.dump(sens, open("audit/phase_1_3_1/outputs/evidence_spatial_tolerance_sensitivity.json", "w"), indent=1)
print({k: {h: len(v) for h, v in x.items()} for k, x in sens.items()})
for r in records:
    print(r["event_id"][4:12], r["event_id"][-8:], r["record_id"], r["stance"], "txt", r["content_verified"], "t", r["temporal_match"], "s", r["spatial_match"], r["spatial_distance_km"], r["coverage_share_of_event"])
