# Plan de Validación y Roadmap (`VALIDATION_ROADMAP.md`)

**Proyecto:** Humo en la temporada  
**Principio rector:** Priorizar experimentos baratos y rápidos (*kill-tests*) capaces de invalidar una hipótesis antes de escribir pipelines complejos o pagar infraestructura.

---

## 1. Validación de Cierre de la Hipótesis Original (Reseñas + Causalidad Turística)

Antes de invertir un dólar adicional en Apify:
- **Regla de decisión:** Con los resultados ya reproducidos (`did_baseline` placebo `+2,43`, `fe_preliminar` `-10%`, `test_alerces` `-16%` con `Wald=216, p<0,001`), **se recomienda cerrar la línea de inferencia causal mediante scraping de reseñas**. No se requiere otro experimento pago para descartarla; los datos actuales ya demostraron invalidez de constructo (reseñas ≠ ocupación), ortogonalidad estacional entre destinos y falta de potencia.

---

## 2. Pruebas de Validación para las Alternativas Prometedoras

Se separan en **Validación Comercial (Demanda)**, **Validación Científica** y **Validación Técnica**, priorizando las Alternativas 1 (Monitor de Humo y Accesos), 2 (Post-Incendio dNBR) y 3 (Activos Críticos B2B).

### A. Validación Comercial (Demanda Real — Ejecutar PRIMERO, antes de programar)

#### Prueba C1 — Entrevistas *Mom Test* a Defensa Civil / SPLIF / Municipios (Alt 1 y Alt 5)
- **Hipótesis:** Los referentes locales de protección civil y turismo en la Comarca Andina sufren un vacío operativo concreto al cruzar focos satelitales con viento local (WRF) y accesos, que hoy no resuelven con CONAE/SMN/SNMF.
- **Datos necesarios:** Guion de 5 preguntas sobre el último incendio (ene–feb 2026): qué herramientas usaron, qué falló, cuánto tardaron en tener información confiable y si usarían un tablero integrado.
- **Metodología:** 8 a 10 entrevistas de 20 minutos (SPLIF El Bolsón, SPMF Chubut, Protección Civil Esquel/El Hoyo, Turismo Esquel/El Hoyo, Uso Público PN Los Alerces).
- **Métrica:** % de entrevistados que reportan un problema operativo no resuelto en 2026 y solicitan acceso a un piloto para la próxima temporada.
- **Criterio de éxito:** ≥5 de 8 confirman brecha real frente a CONAE/SMN y acuerdan probar el prototipo en un caso histórico o activo.
- **Criterio de descarte:** ≤2 de 8 perciben valor adicional respecto a lo que ya reciben gratis de SNMF/CONAE/SMN → **descartar Alt 1/Alt 5 para sector público**.
- **Costo estimado:** USD 0.
- **Tiempo estimado:** 2 semanas.

#### Prueba C2 — Validación B2B con Productores Forestales, Energéticas y Aseguradoras (Alt 2 y Alt 3)
- **Hipótesis:** Empresas forestales, distribuidoras/transportadoras eléctricas o aseguradoras en Argentina están dispuestas a pagar por alertas tempranas integradas con viento o evaluación rápida de severidad (dNBR) sobre sus polígonos/trazas privadas.
- **Datos necesarios:** Lista de 10 contactos (gerentes de riesgo, operaciones forestales o suscripción agro/forestal).
- **Metodología:** Presentar un mockup estático con datos reales del incendio Los Alerces / Epuyén 2026 (dNBR + trayectoria de viento) y sondear proceso de compra, presupuesto actual y SLA requerido.
- **Métrica:** Número de cartas de intención o pilotos acordados con polígonos reales del cliente.
- **Criterio de éxito:** ≥2 organizaciones entregan polígonos reales para prueba piloto y validan rango de precio viable (≥ USD 300/mes).
- **Criterio de descarte:** 0 pilotos o rechazo generalizado por existencia de proveedores internos/gratuitos → **descartar enfoque comercial B2B y reorientar a bien público abierto/académico**.
- **Costo estimado:** USD 0.
- **Tiempo estimado:** 3 semanas.

---

### B. Validación Científica (Exactitud Física y Metodológica)

#### Prueba S1 — Validación de Exposición al Humo (CAMS $\text{PM}_{2.5}$/AOD + WRF vs. Visibilidad Aeroportuaria) (Alt 1)
- **Hipótesis:** La combinación de CAMS $\text{PM}_{2.5}$/AOD y viento WRF-SMN discrimina días reales de humo en localidades patagónicas significativamente mejor que la distancia haversine a FIRMS.
- **Datos necesarios:** FIRMS `2025-01` a `2026-03` + Copernicus CAMS diario/horario + WRF-SMN AWS + reportes METAR públicos (visibilidad / fenómeno `FU` humo) de aeropuertos Bariloche (`SAZS`) y Esquel (`SAVE`) y partes locales.
- **Metodología:** Comparar el AUC-ROC / F1 de clasificar días con reducción de visibilidad por humo en SAZS/SAVE usando: (a) distancia mínima FIRMS ≤25 km vs (b) CAMS $\text{PM}_{2.5}$ + indicador de sotavento WRF.
- **Métrica:** AUC-ROC y tasa de falsos positivos en días con fuego cercano pero viento contrario.
- **Criterio de éxito:** Modelo CAMS+WRF supera al baseline de distancia en ≥0,15 puntos de AUC y alcanza AUC ≥0,75.
- **Criterio de descarte:** CAMS+WRF no supera a distancia simple (AUC <0,65 por baja resolución de CAMS en valles estrechos) → **abandonar proxy de humo regional y usar solo trayectoria de viento HYSPLIT + visibilidad**.
- **Costo estimado:** USD 0 (todos los datos son abiertos).
- **Tiempo estimado:** 1–2 semanas.

#### Prueba S2 — Validación de Perímetros y Severidad Sentinel-2 dNBR (Alt 2)
- **Hipótesis:** Un pipeline automatizado con Sentinel-2 L2A (disparado por clustering FIRMS) reproduce el perímetro y las clases de severidad de los incendios de Mallín Ahogado (2025) y Puerto Patriada / Los Alerces (2026).
- **Datos necesarios:** Escenas Sentinel-2 L2A pre/post evento vía Copernicus Data Space / GEE + mapas/cifras oficiales de hectáreas quemadas (SPLIF/APN/CONAE) como referencia.
- **Metodología:** Calcular dNBR con máscara de nubes SCL en 2 incendios reales y comparar hectáreas totales y solapamiento espacial (IoU) contra cifras/polígonos oficiales publicados.
- **Métrica:** Error porcentual en hectáreas quemadas e índice IoU contra perímetro oficial.
- **Criterio de éxito:** Error de superficie ≤15% e IoU ≥0,75 sin intervención manual por escena.
- **Criterio de descarte:** Nubosidad impide obtener escenas limpias dentro de 30 días post-fuego en ambos casos → **requiere integrar radar Sentinel-1/SAOCOM antes de productivizar Alt 2**.
- **Costo estimado:** USD 0.
- **Tiempo estimado:** 1 semana.

#### Prueba S3 — Contraste de Fuentes Administrativas en Turismo (ANAC + Datos Municipales) (Alt 4)
- **Hipótesis:** Los datos diarios de pasajeros de ANAC (`EQS` y `BRC`) y registros semanales de ocupación de cámaras permiten medir variaciones de flujo turístico sin los sesgos de reseñas.
- **Datos necesarios:** CSV abiertos de ANAC 2023–2026 + respuesta positiva a al menos 1 pedido de `docs/pedidos_datos_impacto_turistico.md` (ocupación semanal El Hoyo 2026 o visitas por portada APN).
- **Metodología:** Cruzar serie diaria/semanal de vuelos EQS/BRC y ocupación municipal contra cronología verificada de cierres de rutas/parques y humo validado (S1).
- **Métrica:** Correlación temporal y disponibilidad efectiva de series continuas (tasa de completitud semanal).
- **Criterio de éxito:** Recepción de datos administrativos continuos de ≥2 fuentes locales y concordancia temporal con hitos de cierre.
- **Criterio de descarte:** Rechazo o silencio de los 4 organismos solicitados en 30 días → **descartar Alt 4 por inviabilidad de acceso a datos**.
- **Costo estimado:** USD 0.
- **Tiempo estimado:** 3–4 semanas (dependiente de respuesta institucional).

---

### C. Validación Técnica (Arquitectura y Operación)

#### Prueba T1 — Pipeline Multi-Sensor FIRMS + WRF-SMN Sin Scraping (Alt 1 y Alt 3)
- **Hipótesis:** Es posible ejecutar un ETL automatizado cada 12 horas en GitHub Actions / Docker que descargue FIRMS (S-NPP + NOAA-20 + NOAA-21) y NetCDF WRF-SMN desde AWS S3, calcule distancias haversine exactas y cruce con vector de viento en <5 minutos y USD 0 de cómputo.
- **Datos necesarios:** `FIRMS_KEY` gratuita + acceso anónimo a `s3://smn-ar-wrf`.
- **Metodología:** Script contenedorizado ejecutado durante 14 días consecutivos escribiendo en GeoParquet/PostGIS con alertas simuladas y monitoreo de fallos.
- **Métrica:** Tasa de corridas exitosas (uptime), tiempo de ejecución por corrida y errores de parsing NetCDF.
- **Criterio de éxito:** ≥95% de corridas exitosas en 14 días, latencia <5 min, 0 discrepancias vs haversine (eliminando el error de Make).
- **Criterio de descarte:** Cambios de estructura frecuentes en `s3://smn-ar-wrf` o tiempos de descarga >20 min → **migrar ingesta meteorológica a Open-Meteo / GFS ARL**.
- **Costo estimado:** USD 0–5.
- **Tiempo estimado:** 2 semanas.

---

## 3. Roadmap 30 / 60 / 90 Días

| Horizonte | Foco principal | Actividades concretas | Puerta de decisión (Gate) |
|---|---|---|---|
| **Días 1–30 (Validación barata y archivo de lo fallido)** | Descartar lo inviable y validar demanda real + física. | 1. Archivar formalmente el scraping de reseñas Booking/Maps.<br>2. Ejecutar **Pruebas C1 y C2** (entrevistas a SPLIF/Turismo y B2B forestal/seguros/energía).<br>3. Ejecutar **Pruebas S1 y S2** (validación de humo CAMS/WRF vs METAR y dNBR Sentinel-2 en 2 incendios). | **Gate día 30:** ¿Hay demanda validada en C1 o C2 **Y** precisión física en S1/S2? Si ambos fallan → **detener el proyecto**. Si gana B2B → priorizar Alt 3/Alt 2. Si gana público/local → priorizar Alt 1/Alt 2. |
| **Días 31–60 (Prototipo técnico modular)** | Construir el core geoespacial sin scraping pago. | 1. Ejecutar **Prueba T1**: ETL automatizado multi-sensor (FIRMS SNPP+NOAA20/21 + WRF-SMN + CAMS) reemplazando Make/Sheets.<br>2. Implementar cálculo automático de dNBR Sentinel-2 disparado por eventos FIRMS.<br>3. Enviar pedidos formales de datos administrativos (**Prueba S3**). | **Gate día 60:** Pipeline corriendo estable 14 días en PostGIS/GeoParquet con costo < USD 20/mes y datos validados por 2 usuarios piloto. |
| **Días 61–90 (Piloto con usuarios reales y decisión de producto)** | Despliegue piloto y evaluación comercial/institucional. | 1. Desplegar API FastAPI + visor MapLibre liviano para los 2–3 usuarios piloto (carteras de activos B2B o defensa civil/parques).<br>2. Medir uso real, falsas alertas y tiempo ahorrado en campo/gestión.<br>3. Decidir modelo de sostenibilidad (contrato B2B, convenio institucional o liberación open-source). | **Gate día 90:** Acuerdo pago/convenio firmado o liberación como herramienta abierta de referencia patagónica. |
