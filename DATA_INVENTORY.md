# Auditoría e Inventario de Datos (`DATA_INVENTORY.md`)

**Proyecto:** Humo en la temporada (`montesquieu891/humo-en-la-temporada`)  
**Alcance:** Inventario completo de datasets crudos, procesados, insumos locales y fuentes externas evaluadas.  
**Regla probatoria:** Se distingue explícitamente entre archivos versionados en el repositorio público (`origin/main`), archivos excluidos por `.gitignore` (`data/raw/`) y archivos locales no versionados (*untracked* de Fase 4). Todos los conteos, tasas de nulos, rangos temporales y gastos fueron verificados mediante [`audit/audit_reproduce.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/audit_reproduce.py).

---

## 1. Resumen de Disponibilidad en el Repositorio

| Categoría Git | Cantidad de archivos | Qué contiene | Reproducibilidad pública desde `origin/main` |
|---|---:|---|---|
| **Tracked (`origin/main`)** | 86 | Código Fase 1–3, `data/processed/` principal, `docs/` Fase 1–3, `make/`, `notebooks/` | Total para inspección de resultados procesados; **parcial para re-ejecución** porque faltan los crudos. |
| **Gitignored (`data/raw/*`, excl. `.env`)** | 155 | Crudos NASA FIRMS (5 CSV), Booking listings/reviews (20 JSON), Maps catálogos (4 JSON) y reseñas (114 JSON), CEP XXI, Parques, huérfanos (`catalog.xlsx`, `Fichas-Sectoriales-FINAL.csv`) | **No disponible en GitHub.** Requerido para reproducir desde cero `build_panel.py`, `test_alerces.py` y `exposicion_alerces.py`. |
| **Untracked local (Fase 4)** | 49 | Scripts `estudio_turismo.py`, `proximidad_turismo.py`, `brecha_ingresos_esquel.py`, `data/insumos/` (7 CSV), `data/processed/estudio_turismo/` (16 archivos), PDFs/ODT municipales (Bariloche, El Hoyo) | **No disponible en GitHub.** Solo presente en el workspace local auditado. |

---

## 2. Inventario Detallado de Datasets Disponibles

### 2.1 Datasets Procesados (Principales, Fase 1–3)

| Dataset | Fuente | Variables clave | Registros × Cols | Cobertura temporal | Cobertura geográfica | Granularidad | Calidad / % Nulos global | Sesgos y restricciones |
|---|---|---|---:|---|---|---|---|---|
| [`firms_detecciones.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/processed/firms_detecciones.csv) | NASA FIRMS (`VIIRS_SNPP_SP`) | `latitude, longitude, frp, bright_ti4, acq_date, acq_time, confidence, daynight, evento` | 12.089 × 17 | `2024-12-02` a `2026-03-03` | Lat `-43.39` a `-40.82`, Lon `-72.30` a `-70.81` | Píxel VIIRS (~375 m) × pasada | 0,0% nulos. 79 puntos de ruido (`evento=-1`); 155 det. `type=3` (sobre agua). | Solo S-NPP (omite NOAA-20/21). Licencia abierta NASA; actualización diaria vía API (gratis con `MAP_KEY`). |
| [`firms_celda_dia.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/processed/firms_celda_dia.csv) | Derivado de `firms_detecciones_eventos50.csv` | `evento, acq_date, celda_lat, celda_lon, detecciones, frp_total_mw, frp_max_mw, share_noche` | 1.669 × 9 | `2024-12-02` a `2026-03-03` | Ídem (eventos ≥50 det.) | Grilla 0,025° (~2,8 km) × día | 0,0% nulos. | Descarta eventos <50 detecciones (oculta quemas/rebrotes chicos). |
| [`firms_alerces/detecciones_eventos50.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/processed/firms_alerces/detecciones_eventos50.csv) | 5 crudos `firms_crudo_sp*.csv` | Mismas de FIRMS + `evento50` | 15.478 × 18 | `2023-11-08` a `2026-03-03` | Bbox sur + norte (`-43.4` a `-39.4`) | Píxel VIIRS × pasada | 0,0% nulos. Excluye 329 det. `type` 1/2 (volcán Villarrica). | Re-agrupamiento DBSCAN sobre el conjunto completo produce 22 eventos ≥50 (vs 20 en Fase 1). |
| [`alojamientos.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/processed/alojamientos.csv) | Booking vía Apify (`voyager/booking-scraper`) | `aloj_id, nombre, tipo, precio_ref, moneda, rating, n_reviews_total, lat, lng, localidad, dist_2025_km, dist_2026_km, banda_*` | 834 × 16 | Snapshot `2026-11-07` (`precio_ref` para `2027-01-15/17`) | 9 localidades (Bariloche 136, Esquel, El Bolsón, etc.) | Establecimiento | 4,44% global; **`precio_ref` y `moneda` 35,49% nulos** (búsquedas sin fechas). | ToS scraping Booking; universo incompleto en Bariloche (136 de 1.386) y El Bolsón (155 de 209). Costo Apify: USD 5,40. |
| [`reviews_dataset.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/processed/reviews_dataset.csv) | Booking (`voyager/booking-reviews-scraper`) | `review_id, aloj_id, localidad, lat, lng, fecha_checkin, mes_estadia, noches, nota, tipo_viajero, menciona_humo, dist_*` | 1.789 × 13 | Estadías `2024-11` a `2026-04` | Muestra de 42 alojamientos pedidos (39 con ≥1 review) | Reseña individual | 0,0% nulos tras limpiar 10 centinelas `1999-12-26`. | 9 alojamientos truncados por fallas HTTP 202 / tope 400. Costo Apify: USD 4,46. |
| [`panel.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/processed/panel.csv) | Derivado de `alojamientos` + `reviews_clean` | `aloj_id, mes_estadia, n_reviews, nota_media, pct_humo, noches_total, noches_media, pct_familia, ...` | 464 × 27 | `2024-11` a `2026-04` (18 meses max) | 29 alojamientos completos | Alojamiento × mes | 9,7% global (esperado en `nota_media` cuando `n_reviews=0`). **34,27% ceros.** | Muestra muy pequeña; `hosteria-lp-grupo` marcado completo en cobertura no aparece en panel (sin estadías en ventana). |
| [`maps_catalogo.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/processed/maps_catalogo.csv) | Google Maps vía Apify (`compass/crawler-google-places`) | `place_id, nombre, zona_busqueda, rubro, lat, lng, rating, n_resenas, exposicion, dist_episodio_km` | 314 × 18 | Snapshot `2026-11-07` | Esquel, Trevelin, PN Los Alerces, Villa La Angostura | Ficha de Google Maps | 2,7% global. | Tope 15 fichas × 6 búsquedas × 4 zonas: sobrerrepresenta fichas populares/visibles. Costo: USD 1,29. |
| [`maps_completitud.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/processed/maps_completitud.csv) | Google Maps (`compass/google-maps-reviews-scraper`) | `lote, place_id, nombre, exposicion, rubro, n_total, bajadas, previas, estado` | 100 × 10 | Reseñas `2024-08-19` a `2026-11-07` | 4 zonas del catálogo piloto | Ficha de Google Maps | 0,0% nulos. 85 completas, 7 no empezadas, 5 sin señal, 3 truncadas. | **Sesgo de corte por tamaño:** se bajaron en orden creciente hasta agotar USD 3,58 (corte en 352 reseñas). Las 51 fichas >356 reseñas (71,18% de reseñas del catálogo elegible) quedaron fuera. |
| [`apify_gastos.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/processed/apify_gastos.csv) | Logs de Apify API | `fecha_utc, cuenta, actor, etiqueta, run_id, status, items, usd_estimado, usd, usage_total_usd` | 51 × 11 | `2026-11-07` | N/A | Corrida de actor | 0,0% nulos. | Total registrado `usd`: **USD 14,7313** (`usage_total_usd`: USD 12,8421) repartido en 3 cuentas FREE. |

### 2.2 Datasets Crudos y Locales (`data/raw/` gitignored y Fase 4 untracked)

- **FIRMS crudos (`data/raw/firms_crudo_sp*.csv`):** 5 archivos, 17.676 filas brutas combinadas (`2023-11-09` a `2026-03-03`, `satellite='N'`).
- **Booking crudos (`data/raw/listings_*.json`, `reviews*.json`):** 16 archivos JSON de listings (entre 6 y 155 registros c/u) y 4 JSON de reviews (`2.231` registros brutos totales).
- **Google Maps crudos (`data/raw/maps/`):** 4 catálogos JSON (322 registros totales con solapamiento → 314 únicos); `resenas_piloto/` (14 JSON, 3.136 reseñas, `2024-01-01` a `2026-11-06`, 100% `reviewOrigin == "Google"`, `visitedIn` vacío); `resenas_full/` (100 JSON, 5.079 reseñas, `2024-08-19` a `2026-11-07`, 100% Google).
- **Fuentes abiertas descargadas (`data/raw/`):**
  - `serie-tiempo-parques-nacionales-mensual.csv` (220 × 22, `2008-01` a `2026-04`): **solo por región** (no desagregado por parque).
  - `puestos_depto_priv_por_clae2.csv` (3.592.707 × 5, CEP XXI): **termina en `2023-11-01`**, anterior a los tres incendios 2024–2026.
- **Archivos huérfanos / no documentados en `data/raw/`:**
  - `catalog.xlsx` (catálogo de metadatos de "Datos Abiertos de Desarrollo Productivo", 84 datasets; sin uso en ningún script).
  - `Fichas-Sectoriales-FINAL.csv` (125.259 × 14, años `2002–2021`, `latin-1`, 47,75% nulos; sin uso en ningún script).
  - `visitas-residentes-y-no-residentes.csv` (660 × 4, `2008-01` a `2026-04`, 23,6% nulos; agregado nacional/regional, sin uso en scripts).
- **Insumos y salidas locales Fase 4 (*untracked*):**
  - `data/insumos/` (7 CSVs: `cronologia_turistica.csv`, `el_hoyo_alojamiento_historico.csv`, `esquel_ocupacion_2016_2018.csv`, `puerto_madryn_ocupacion.csv`, `puerto_patriada_enero_2025.csv`, `puerto_patriada_recaudacion_2025.csv`, `turismo_fuentes_mensuales.csv`).
  - `data/processed/esquel_ocupacion_historica.csv` (78 × 4, `2019`–`2026-06`, sin 2020) y `data/processed/estudio_turismo/` (16 archivos derivados).
  - PDFs/ODT municipales locales: Bariloche (`Informe-Octubre-26.pdf`, `informe-Septiembre-2026-2.pdf`) y El Hoyo (`INFORME ESTADISTICOS 2025.pdf`, `INFORME ESTADISTICO El Hoyo_2026.pdf`, `Ocupación 2025.odt`).

---

## 3. Qué Información Falta para Responder Preguntas Relevantes

1. **Exposición real al humo y meteorología:** No existe ninguna variable de viento (dirección/velocidad), humedad, temperatura, PM2.5 ni AOD. El proyecto asume que estar a ≤15 km de un foco térmico equivale a sufrir humo o afectación turística.
2. **Superficie quemada, severidad y perímetros:** FIRMS mide anomalías térmicas de 375 m, no hectáreas quemadas ni severidad vegetal.
3. **Demanda y ventas reales de alojamiento:** No hay reservas, cancelaciones, tarifas efectivamente cobradas (ADR), ingresos netos ni facturación mensual por rubro/localidad.
4. **Capacidad efectiva y cierre de establecimientos:** Faltan unidades disponibles mensuales en Esquel para ene–feb 2026 y ocupación 2026 de El Hoyo.
5. **Visitas diarias/mensuales por portada del PN Los Alerces y estado oficial de rutas/accesos:** Yvera solo publicó acumulados ene–abr 2026 (`61.709`) y el portal bloqueó descargas automatizadas.

---

## 4. Evaluación de Nuevas Fuentes de Datos Incorporables

| Fuente | Disponibilidad real y acceso | Cobertura histórica y resolución | Licencia y costo | Variable concreta a construir | Problema metodológico que resuelve |
|---|---|---|---|---|---|
| **1. NASA FIRMS Multi-Sensor (VIIRS NOAA-20 + NOAA-21 + S-NPP + GOES-16)** | API REST gratuita con `MAP_KEY` (5.000 tx / 10 min). | VIIRS desde 2012/2018/2024 (~375 m, 2–6 pasadas/día); GOES cada ~10 min (~2–4 km). | Abierta NASA (USD 0). | Cobertura continua sub-diaria de focos activos y FRP acumulado sin huecos por pasadas únicas de S-NPP. | Reduce falsos negativos por cobertura nubosa/pasada única de S-NPP. |
| **2. Sentinel-2 L2A (Copernicus Data Space / GEE / openEO)** | API STAC/OData y Google Earth Engine. | Desde 2015, cada 5 días, **10–20 m** (bandas B8 NIR y B12 SWIR2). | Abierta UE/ESA (USD 0 para uso comercial/investigación dentro de cuotas). | **dNBR** (severidad de quema) y polígonos reales de área quemada (`ha` por cuenca/sector). | Resuelve la confusión **foco térmico ≠ superficie quemada ni severidad**. |
| **3. MODIS MCD64A1 + GWIS/EFFIS** | GEE / NASA LP DAAC / Copernicus GWIS. | 2000–presente, **500 m**, fecha exacta de quema por píxel. | Abierta (USD 0). | Serie histórica homogénea de área quemada mensual/anual desde 2001. | Permite línea base histórica de recurrencia de fuego (imposible con 2 años de FIRMS). |
| **4. CONAE (Geoportal, Focos de Calor, Áreas Quemadas, SAOCOM)** | Geoservicios OGC **WMS / WFS** y descargas SHP/CSV en `geoportal.conae.gov.ar`. | Cobertura nacional Argentina; actualización operativa en emergencias. | Abierta pública argentina (USD 0). | Perímetros oficiales nacionales y validación cruzada de cicatrices de fuego (incluyendo SAR SAOCOM bajo humo/nubes). | Supera la limitación óptica de nubes/humo y aporta referencia institucional local. |
| **5. SMN WRF-SMN en AWS Open Data (`s3://smn-ar-wrf`)** | Bucket público S3 `us-west-2` sin credenciales (`s3fs` / AWS CLI), formato NetCDF. | Operativo/pronóstico horario hasta 72 h, **4 km** de resolución sobre toda la Patagonia. | Abierta AWS Open Data / SMN (USD 0). | Viento a 10 m (vector u/v), temperatura 2 m, humedad relativa y precipitación horaria por localidad. | Permite modelar **dirección del viento respecto al foco** (sotavento vs barlovento) y riesgo meteorológico de propagación. |
| **6. Copernicus CAMS (Atmosphere Data Store) & ERA5** | API gratuita (`ads.atmosphere.copernicus.eu` / `cds`). | Global horario/diario desde 1979 (ERA5) y 2003/pronóstico (CAMS), ~40 km (CAMS) / 9–28 km (ERA5-Land). | Abierta UE/ECMWF (USD 0, comercial permitido con atribución). | Concentración de **$\text{PM}_{2.5}$**, carbono orgánico de humo y **AOD (550 nm)** por localidad y día. | Mide **exposición física real al humo**, resolviendo la confusión proximidad ≠ humo. |
| **7. NOAA HYSPLIT + GFS ARL (`noaa-arl-hysplit` AWS)** | Binarios open-source / Docker + datos ARL gratuitos en AWS Open Data. | Global horario/3h; trayectorias forward/backward desde fuentes puntuales FIRMS. | Dominio público NOAA (USD 0). | Huella diaria de pluma de humo (horas de impacto de pluma por coordenada). | Vincula causalmente cada incendio específico con localidades receptoras a 50–200 km. |
| **8. ANAC (`datos.transporte.gob.ar`)** | CSV abiertos descargables por año (aterrizajes y despegues). | Mensual/diario por aeropuerto (`BRC` Bariloche, `EQS` Esquel). | Abierta Datos Argentina (USD 0). | Pasajeros arribados y vuelos regulares/no regulares diarios o mensuales. | Proxy objetivo y continuo de flujo turístico real de media/larga distancia (sin sesgo de reseñas). |
| **9. SINTA / Yvera (`datos.yvera.gob.ar`) + APN por portada** | CSV abiertos (EOH, EVyTH, Parques) + pedido institucional a APN. | EOH desde 2005 (regional/algunos destinos); Parques desde 2008. | Abierta (USD 0). | Serie de pernoctes EOH donde exista cobertura + ingresos diarios por portada (vía convenio APN). | Separa el efecto de **cierre de atractivo/ruta** del efecto de fuego o humo. |
| **10. Vialidad Nacional / Partes provinciales de rutas** | Comunicados estructurados / scraping controlado de estado de rutas (RN 40, RN 71, RP 70). | Diario/evento en temporada. | Pública (USD 0). | Variable binaria/categórica diaria de **conectividad vial y cortes** por tramo. | Controla el canal de disrupción física de acceso que confunde distancia con cierre. |
| **11. Datos administrativos de cámaras / PMS / tarjetas o billeteras** | Convenio B2B/institucional (datos anonimizados agregados por semana y localidad). | Histórica + semanal según PMS/cámara. | Privada / convenio (costo de gestión o intercambio). | **Noches vendidas, cancelaciones netas y ADR efectivo** semanal. | Único camino válido para medir **pérdida económica y causalidad turística**. |
