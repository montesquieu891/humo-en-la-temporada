# Análisis de Usuarios, Reformulaciones y Arquitectura (`PRODUCT_OPPORTUNITIES.md`)

**Proyecto:** Humo en la temporada  
**Enfoque:** Evaluación independiente de demanda real, sustitutos gratuitos existentes, alternativas de producto y diseño arquitectónico modular.

---

## 1. Evaluación de Segmentos de Usuarios (11 Segmentos)

| Segmento | Problema concreto | Decisión que mejora | Información necesaria | Frecuencia | Valor económico / institucional | Limitaciones para adoptar | Modelo realista de distribución / monetización |
|---|---|---|---|---|---|---|---|
| **1. Organismos públicos nacionales (SNMF, Min. Ambiente)** | Coordinar recursos federales interjurisdiccionales. | Despliegue de brigadistas y medios aéreos. | Focos en tiempo real + meteorología + severidad. | Horaria / diaria en temporada | Muy alto (operativo), pero **ya operan sistemas propios** (CONAE, SMN, SNMF). | Alta redundancia con CONAE/SMN; burocracia de contratación; exigencia de SLA 24/7. | No es cliente viable para un MVP externo; eventual consultoría o API complementaria de datos turísticos. |
| **2. Protección civil / Brigadas provinciales (SPLIF Río Negro, SPMF Chubut)** | Anticipar dirección de propagación y humaredas hacia poblaciones/rutas. | Evacuación preventiva, cortes de ruta, alertas a vecinos. | Focos multi-sensor + **viento horario 4 km (WRF-SMN)** + pluma HYSPLIT + mapa de interfase urbano-forestal. | Diaria / sub-diaria (verano) | Alto valor institucional y de seguridad pública. | Presupuestos restringidos; desconfianza hacia herramientas sin validación oficial. | Convenio público/universitario o licencia municipal/provincial de bajo costo (`USD 100–300/mes` en temporada). |
| **3. Gobiernos provinciales y municipales (Turismo / Economía)** | Dimensionar afectación territorial y justificar declaraciones de emergencia / alivio fiscal. | Asignación de subsidios, prórrogas impositivas, pauta de reactivación. | Superficie quemada oficial + series administrativas de ocupación/ingresos + conectividad vial. | Mensual / post-evento | Alto valor político-presupuestario. | Falta de capacidad técnica interna; ciclos de gestión lentos. | Servicio de reportes post-evento o tablero territorial llave en mano por temporada. |
| **4. Parques Nacionales (APN — Los Alerces, Nahuel Huapi, Lanín)** | Gestionar cierres de portadas/senderos y comunicar estado real al visitante; evaluar daño ecológico post-fuego. | Apertura/cierre seguro de áreas y restauración post-incendio. | Severidad **dNBR (Sentinel-2)**, puntos de calor en senderos, pronóstico de humo y conteo por portada. | Diaria (operación) / post-evento | Alto valor de gestión y conservación. | Normativa rígida de compras públicas; ya interactúan con CONAE. | Uso abierto / convenio académico-institucional (difícil monetización directa). |
| **5. Cámaras hoteleras y asociaciones turísticas** | Responder a noticias alarmistas con datos reales y gestionar compensaciones o campañas. | Comunicación de crisis ("zona abierta y sin humo") y gestión gremial ante Estado. | **Estado actual y pronóstico 72h de humo/accesos** + impacto económico agregado con datos propios de socios. | Semanal en crisis / mensual | Moderado: **baja disposición a pagar en Argentina** si depende de scraping impreciso. | Desconfianza a compartir datos propios de facturación/reservas; presupuestos gremiales acotados. | Modelo asociativo (la cámara aporta datos anónimos de ocupación y recibe tablero/reporte de comunicación). |
| **6. Empresas turísticas individuales (hoteles, cabañas, agencias)** | Cancelaciones por miedo/desinformación cuando el fuego está lejos o el viento lleva el humo hacia otro lado. | Política de cancelación flexible, reprogramación, mensajes directos a huéspedes con reservas. | Widget/boletín simple: "¿Hay humo hoy en X? ¿Está abierta la ruta Y?" (pronóstico 72h). | Diaria en episodio | Bajo por establecimiento individual (~USD 5–15/mes máximo si existiera). | Fragmentación extrema; el dueño mira el pronóstico gratuito del SMN o portales locales. | Freemium / boletín patrocinado por cámara o municipio (no viable como SaaS B2C puro). |
| **7. Aseguradoras y reaseguradoras (forestal, agro, propiedad)** | Evaluar riesgo de exposición en pólizas y verificar siniestros sin peritaje inmediato. | Suscripción de riesgo (pricing) y disparo de coberturas paramétricas. | Recurrencia histórica (MODIS 2001–2026), distancia a interfase, **severidad dNBR Sentinel-2** sobre polígonos asegurados. | Continua / post-evento | **Alto valor económico directo** y capacidad de pago real. | Exigen precisión auditada, SLA, trazabilidad histórica y cobertura nacional. | SaaS B2B / API por cartera de pólizas o perímetros monitoreados (`USD 500–2.000+/mes`). |
| **8. Productores forestales (forestaciones Patagonia / Corrientes / Misiones)** | Protección de activos madereros de alto valor y evaluación rápida de daño. | Despacho de cuadrillas propias, cortafuegos, reclamo de seguros. | Alerta temprana multi-sensor (<3h) + viento local + delimitación de área afectada (Sentinel-2/SAOCOM). | Diaria (verano) / post-evento | **Alto valor económico directo** (protegen activos de millones de USD). | En Patagonia las forestaciones privadas están concentradas en pocos actores medianos/grandes. | SaaS B2B por hectárea monitoreada o paquete anual por establecimiento. |
| **9. Empresas energéticas y de infraestructura (líneas AT, gasoductos, telecom)** | Riesgo de corte de líneas de alta tensión por fuego/humo ionizado o caída de postes. | Despacho preventivo de mantenimiento y maniobras de red. | Proximidad de focos a corredores georreferenciados + viento + alertas en tiempo real. | Tiempo real / horaria | **Muy alto valor económico** (evitar multas regulatorias y cortes). | Procesos de homologación de proveedores largos; muchas ya usan sistemas SCADA/GIS propios. | Licencia B2B por km de traza monitoreada (escalable a todo el país). |
| **10. Investigadores y academia (ecología, economía regional)** | Faltan series integradas limpias (fuego + humo + clima + actividad económica). | Publicaciones, evaluación de políticas públicas. | Datasets reproducibles y estandarizados (GeoParquet/CSV) con metadatos rigurosos. | Por proyecto | Alto valor científico, **WTP cercano a cero**. | Sin presupuesto para licencias comerciales. | Open-source / dataset abierto para ganar legitimidad técnica y validar metodología. |
| **11. Organizaciones ambientales / periodismo de datos** | Monitorear pérdida de bosque nativo y respuesta estatal. | Incidencia pública, reportajes basados en evidencia. | Hectáreas quemadas por tipo de cobertura boscosa, severidad y recurrencia. | Post-evento / anual | Alto valor de impacto público. | Presupuestos limitados (grants). | Reportes abiertos / financiamiento por grants o alianzas editoriales. |

**Diagnóstico comercial honesto:** No existe evidencia de disposición a pagar (WTP) de cámaras hoteleras patagónicas por un estimador de reseñas de Booking/Maps. Los segmentos con verdadero incentivo económico y capacidad de pago ante incendios son **aseguradoras, productores forestales y empresas de energía/infraestructura**, seguidos por **defensa civil/municipios** en un esquema de bajo costo o convenio institucional.

---

## 2. Exploración de 6 Alternativas de Reformulación

### Alternativa 1: Monitor Operativo de Exposición Territorial al Humo y Accesos (Patagonia → Nacional)
1. **Problema:** Hoy nadie integra en un tablero liviano el estado real del humo (concentración y dirección) y la transitabilidad de rutas/parques para saber qué localidad está realmente afectada y cuál está operable.
2. **Usuarios:** Protección civil local, municipios turísticos, cámaras hoteleras, prestadores y turistas.
3. **Datos necesarios:** Focos multi-sensor + viento horario + PM2.5/AOD + estado oficial de rutas y parques.
4. **Reutiliza actuales:** Pipeline FIRMS (`firms_backfill.py`), lógica de alertas de Make, lista de localidades/alojamientos georreferenciados.
5. **Datos nuevos:** VIIRS NOAA-20/21, WRF-SMN (AWS S3 `smn-ar-wrf`), Copernicus CAMS ($\text{PM}_{2.5}$/AOD), feed de Vialidad/APN.
6. **Metodología:** Cómputo geoespacial horario de advección de pluma (sector a sotavento según vector de viento WRF) + índice de calidad de aire CAMS + semáforo de accesos viales.
7. **Resultados:** Mapa y API con estado actual y pronóstico 72h de exposición al humo por localidad y corredor turístico.
8. **Limitaciones:** Resolución espacial de CAMS (~40 km) suaviza valles estrechos; requiere calibración local contra estaciones/visibilidad METAR.
9. **Complejidad:** Media (Python geoespacial + xarray/NetCDF, sin scraping pago).
10. **Escalado:** Inmediato a toda Argentina (WRF-SMN y CAMS cubren todo el país gratis).

### Alternativa 2: Plataforma de Evaluación Post-Incendio (Superficie Quemada, Severidad dNBR y Recuperación)
1. **Problema:** Tras cada incendio hay cifras contradictorias de hectáreas y daño; faltan mapas rápidos de severidad para restauración y peritajes.
2. **Usuarios:** Parques Nacionales, gobiernos provinciales, aseguradoras, ONGs ambientales, investigadores.
3. **Datos necesarios:** Imágenes ópticas multiespectrales pre y post fuego + focos FIRMS para gatillar la búsqueda.
4. **Reutiliza actuales:** Clustering espacial de eventos FIRMS como disparador automático de AOI (*Area of Interest*).
5. **Datos nuevos:** Sentinel-2 L2A (Copernicus/GEE), MODIS MCD64A1 (histórico), capas de cobertura de suelo / áreas protegidas (CONAE/IGN).
6. **Metodología:** Cálculo automático de $\text{dNBR} = \text{NBR}_{\text{pre}} - \text{NBR}_{\text{post}}$ (enmascarando nubes) a los 15, 30, 90 y 365 días para medir severidad y rebrote (NDVI/NBR).
7. **Resultados:** Polígonos vectoriales (GeoJSON/SHP) de perímetro, hectáreas por clase de severidad y curvas de recuperación vegetal a 1–3 años.
8. **Limitaciones:** Cobertura nubosa persistente en Patagonia sur/oeste puede retrasar escenas ópticas limpias (mitigable con radar Sentinel-1/SAOCOM).
9. **Complejidad:** Media (procesamiento raster vía STAC/openEO o GEE, bajo costo de cómputo).
10. **Escalado:** Trivial a cualquier ecorregión argentina (Delta del Paraná, Córdoba, Corrientes).

### Alternativa 3: Inteligencia de Riesgo y Vulnerabilidad Territorial para Activos Críticos (B2B)
1. **Problema:** Empresas forestales, eléctricas y aseguradoras necesitan saber qué activos propios están expuestos históricamente y en tiempo real al fuego.
2. **Usuarios:** Aseguradoras, forestales, empresas de transmisión eléctrica/gas.
3. **Datos necesarios:** Polígonos/trazas de activos del cliente + histórico de fuego 2001–2026 + focos NRT + viento/sequía.
4. **Reutiliza actuales:** Ingesta FIRMS NRT, cálculo de distancias geoespaciales, arquitectura de alertas.
5. **Datos nuevos:** MCD64A1 (25 años de historia), WRF-SMN (índice de peligro meteorológico FWI/VPD), modelos digitales de elevación (pendiente/orientación).
6. **Metodología:** Score de vulnerabilidad estática (recurrencia histórica + pendiente + combustible) + alertas dinámicas de proximidad considerando dirección de viento hacia el activo.
7. **Resultados:** API/alertas por polígono o traza, reportes de riesgo para suscripción de pólizas.
8. **Limitaciones:** Requiere validación de campo y acuerdos B2B con SLA formal; ciclo de venta largo.
9. **Complejidad:** Media-Alta (requiere PostGIS, gestión multi-tenant de activos privados, autenticación).
10. **Escalado:** Nacional y regional (Cono Sur).

### Alternativa 4: Observatorio de Impacto Económico Regional con Datos Administrativos (Sin Scraping)
1. **Problema:** La discusión económica del impacto turístico en crisis se basa en estimaciones anecdóticas o reseñas sesgadas.
2. **Usuarios:** Secretarías de Turismo, Ministerios de Economía provinciales, cámaras hoteleras.
3. **Datos necesarios:** Ocupación, pernoctes, facturación/IIBB, vuelos ANAC, ingresos a parques por portada.
4. **Reutiliza actuales:** Motor de descomposición oferta/tasa (`descomposicion_bariloche`), cálculo de brechas (`brecha_ingresos_esquel.py`), insumos de Esquel/El Hoyo/Bariloche.
5. **Datos nuevos:** ANAC (`datos.transporte.gob.ar`), convenios con cámaras/municipios para datos semanales de PMS y tarifas cobradas, Yvera/APN por portada.
6. **Metodología:** Control sintético / DiD con series administrativas homogéneas y descomposición contable (capacidad × tasa × tarifa real).
7. **Resultados:** Informes trimestrales y post-crisis auditables para gestión de emergencia económica.
8. **Limitaciones:** **Cuello de botella institucional:** depende 100% de que municipios, cámaras o Economía entreguen datos que hoy no publican.
9. **Complejidad:** Baja técnicamente, **Muy Alta institucionalmente**.
10. **Escalado:** Lento, requiere convenios municipio por municipio.

### Alternativa 5: Sistema Liviano de Alerta Temprana y Comunicación Turística ("Destino Abierto")
1. **Problema:** Durante un incendio en el PN Los Alerces o Epuyén, turistas en todo el país cancelan reservas en destinos que están a 50–100 km sin fuego ni humo por falta de información clara.
2. **Usuarios:** Secretarías de Turismo municipales, cámaras hoteleras, agencias receptivas.
3. **Datos necesarios:** Focos NRT + viento/humo CAMS + estado oficial de rutas y atractivos.
4. **Reutiliza actuales:** Lógica de alertas por localidad de Make (`alerta_40km`), listado de localidades.
5. **Datos nuevos:** CAMS/SMN WRF + carga manual simple (1 clic) del estado de rutas/portadas por un referente local.
6. **Metodología:** Tablero público embebible (widget web) que muestra semáforo transparente por localidad: Fuego cercano / Calidad del aire (humo) / Accesos.
7. **Resultados:** Herramienta de comunicación verificada con fuentes NASA/SMN que reduce incertidumbre del viajero.
8. **Limitaciones:** Riesgo reputacional si un semáforo muestra "verde" y el humo cambia de dirección en horas; depende de actualización vial.
9. **Complejidad:** Baja.
10. **Escalado:** Rápido a corredores turísticos (Comarca Andina, Lagos del Sur, Sierras de Córdoba).

### Alternativa 6: Idea Original (Estimación Causal y Predictiva de Impacto Turístico vía Reseñas + Apify Actor)
1. **Problema:** Cuantificar caída de demanda y reputación de alojamientos por distancia al fuego usando reseñas de Booking/Google Maps.
2. **Usuarios:** Cámaras hoteleras o usuarios de Apify Store.
3. **Datos necesarios:** Catálogos y reseñas históricas de Booking/Maps + FIRMS.
4. **Reutiliza actuales:** Todo el código actual (`run_booking.py`, `run_maps.py`, `test_alerces.py`).
5. **Datos nuevos:** Requeriría cientos de dólares en scraping de destinos con estacionalidad idéntica sin fuego + clima + cierres.
6. **Metodología:** Poisson FE / Event Study / Gradient Boosting.
7. **Resultados:** **Inválidos para causalidad y sesgados como proxy de ocupación** (ver `METHODOLOGY_AUDIT.md`).
8. **Limitaciones:** Falla de constructo (reseñas ≠ demanda), tendencias previas rechazadas (`p<0,001`), violación de ToS de plataformas, costo de scraping prohibitivo para muestras con potencia.
9. **Complejidad:** Media-Alta en mantenimiento de scrapers frágiles.
10. **Escalado:** Inviable comercial y científicamente.

### Matriz Comparativa de Alternativas

| Criterio (1=Bajo/Malo, 5=Alto/Bueno) | Alt 1: Monitor Humo & Accesos | Alt 2: Post-Incendio dNBR | Alt 3: Activos Críticos B2B | Alt 4: Observatorio Admin. | Alt 5: Widget "Destino Abierto" | Alt 6: Original (Reseñas) |
|---|---:|---:|---:|---:|---:|---:|
| **Validez científica/física** | 4 | **5** | **5** | 4 | 4 | **1** |
| **Disponibilidad datos abiertos (USD 0)** | **5** | **5** | 4 | **2** | 4 | **2** |
| **Diferenciación vs portales estatales** | 4 | 3 | **5** | 4 | 4 | 2 |
| **Viabilidad técnica y costo operativo** | **5** | 4 | 3 | 4 | **5** | 2 |
| **Viabilidad comercial / adopción** | 3 | 3 | **5** | 2 | 3 | **1** |
| **Total (sobre 25)** | **21** | **20** | **22** | **16** | **20** | **8** |

---

## 3. Arquitectura Conceptual Modular (Patagonia → Argentina)

### Comparación: Arquitectura Actual vs. Propuesta (Alt 1 + Alt 2)

- **Arquitectura actual:** Scripts locales Python ejecutados manualmente + Apify (USD 14,73 en 3 cuentas FREE) + Make (`mvp_firms_nrt.json` con fórmula equirrectangular con 32 falsos negativos) + Google Sheets (`humo_mvp.xlsx`) + Looker Studio. **Frágil para producción**, acoplada a scrapers pagos de terceros y sin base geoespacial real.
- **Arquitectura propuesta (modular, sin sobreingeniería, costo inicial < USD 20/mes):**

```text
[INGESTA PROGRAMADA (GitHub Actions / Cron Container)]
  ├── NASA FIRMS API (VIIRS SNPP + NOAA-20 + NOAA-21)  [cada 3-6h]
  ├── AWS S3 SMN (s3://smn-ar-wrf) -> viento/humedad 4km [cada 12h]
  ├── Copernicus ADS (CAMS PM2.5 / AOD)               [cada 12h]
  ├── Copernicus STAC / openEO (Sentinel-2 L2A dNBR)    [post-evento / semanal]
  └── ANAC / Yvera / Vialidad (CSV/JSON)                [semanal / evento]
          │
          ▼
[PROCESAMIENTO GEOESPACIAL Y MODELADO (Python: geopandas, xarray, rasterio, shapely)]
  ├── Clustering espacio-temporal multi-sensor (eventos de fuego)
  ├── Cálculo haversine / buffers reales + cruce con vector de viento WRF (barlovento/sotavento)
  └── Generación automática de AOI -> dNBR pre/post fuego (máscara de nubes SCL)
          │
          ▼
[ALMACENAMIENTO HÍBRIDO LIVIANO]
  ├── GeoParquet en Object Storage (Cloudflare R2 / S3) para series históricas y grillas
  └── PostgreSQL + PostGIS (Supabase / Neon / VPS) para eventos activos, localidades y activos
          │
          ▼
[CAPA DE SERVICIO Y OBSERVABILIDAD]
  ├── API REST liviana (FastAPI en Fly.io / Cloud Run / Render)
  ├── Visualización: MapLibre GL + frontend estático / Streamlit (mapa vivo + descarga GeoJSON/CSV)
  └── Observabilidad: logs estructurados + alertas de fallo de ingesta + métricas de latencia
```

### Costos Estimados Mensuales (Operación Real sin Scraping Pago)
- **Datos (FIRMS, SMN S3, CAMS, Sentinel-2, ANAC, CONAE):** **USD 0/mes** (licencias abiertas).
- **Orquestación ETL (GitHub Actions o cron en VPS único 2 vCPU / 4 GB RAM):** **USD 0–12/mes**.
- **Base de datos PostGIS + Object Storage + API:** **USD 0–15/mes** (tiers gratuitos/básicos de Neon/Supabase + Cloudflare R2 + Fly.io/Cloud Run).
- **Costo total operativo MVP productivo:** **USD 10–30/mes** (escalable a nivel nacional simplemente parametrizando las grillas/regiones de `bbox` sin cambiar código).
