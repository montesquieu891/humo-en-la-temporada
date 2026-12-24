# Auditoría Integral Independiente — *Humo en la temporada*

**Repositorio auditado:** `montesquieu891/humo-en-la-temporada`  
**Fecha de auditoría:** 24 de diciembre de 2026  
**Documentos complementarios:**  
- Inventario de datos y fuentes externas: [`DATA_INVENTORY.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/DATA_INVENTORY.md)  
- Auditoría científica, estadística y de teledetección: [`METHODOLOGY_AUDIT.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/METHODOLOGY_AUDIT.md)  
- Análisis de usuarios, reformulaciones y arquitectura: [`PRODUCT_OPPORTUNITIES.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/PRODUCT_OPPORTUNITIES.md)  
- Plan de validación y roadmap 30/60/90 días: [`VALIDATION_ROADMAP.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/VALIDATION_ROADMAP.md)  
- Script de verificación y reproducción no destructiva: [`audit/audit_reproduce.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/audit_reproduce.py)

---

## 1. Resumen Ejecutivo

**Veredicto general:** *Humo en la temporada* es un proyecto técnicamente prolijo y metodológicamente honesto en su autocrítica, pero **científicamente inconcluso en su hipótesis causal original y comercialmente inviable bajo su diseño actual de reseñas turísticas**.

El equipo documentó y ejecutó con rigor pruebas pre-registradas que invalidaron sus propios modelos preliminares (placebo fallido en Booking; rechazo de tendencias previas con $p < 0,001$ y nulo estadístico en Google Maps). La auditoría independiente confirma que **todos los resultados clave reportados en `data/processed/` son reproducibles al $10^{-13}$** a partir de los datos locales, pero revela que el cuello de botella no es un problema de código ni de presupuesto de scraping: es un **problema estructural de validez de constructo y de identificación causal**.

Las reseñas de plataformas (Booking/Google Maps) no miden reservas ni ocupación; la distancia haversine a focos térmicos FIRMS no mide exposición al humo ni cierres de rutas; y los destinos patagónicos comparados tienen calendarios estacionales ortogonales (pico de octubre–noviembre en Esquel/Trevelin vs. pico de enero en Villa La Angostura) junto con incendios recurrentes en 2024, 2025 y 2026 que impiden construir un contrafactual limpio.

**Recomendación central:** Abandonar la estimación causal vía scraping de reseñas y el Actor comercial de Apify. Conservar la infraestructura de ingesta satelital (FIRMS), el rigor de validación y la lógica de alertas, y **reformular el proyecto** hacia monitoreo físico de fuego/humo/accesos (combinando FIRMS multi-sensor + WRF-SMN + Copernicus CAMS) o evaluación post-incendio con Sentinel-2 (dNBR), validando demanda real antes de escribir nuevo código.

---

## 2. Reconstrucción del Proyecto

El proyecto evolucionó en **cuatro fases claramente diferenciadas** (las fases 1–3 están versionadas en `origin/main`; la fase 4 existe solo como archivos *untracked* en el workspace local):

1. **Fase 1 — MVP Booking + FIRMS (06–07/11):** Capstone de 3 personas (Samsung Innovation Campus 2026) con consigna estricta de máximo 2 fuentes (FIRMS + Booking vía Apify) y 700–2.000 filas por dataset. Se descargaron 12.843 focos VIIRS S-NPP, 834 alojamientos y 2.231 reseñas de 42 alojamientos (29 completos en `panel.csv`). El DiD 2×2 dio `-35%`, pero el placebo falló (`+2,43`), y el modelo con efectos fijos (`fe_preliminar.py`) dio un nulo (`-10%`, IC `[-53%, +71%]`). Se creó un escenario diario en Make (`mvp_firms_nrt.json`) y un tablero en Looker Studio.
2. **Fase 2 — Reformulación Comarca de los Alerces / Google Maps (`test_alerces.py`):** Se reemplazó Booking por Google Maps (`compass/crawler-google-places` y `google-maps-reviews-scraper`), con un pre-registro formal (`docs/preregistro_alerces.md`, v1→v3). Con el saldo restante de Apify se bajaron 100 fichas en orden creciente de tamaño (corte en 352 reseñas totales), quedando **75 fichas elegibles** (51 media, 6 alta, 18 comparación en Villa La Angostura). El test principal dio `-16%` ($p=0,218$, $p_{\text{perm}}=0,567$) y **rechazó tendencias previas** ($\text{Wald}=216$, $p<0,001$).
3. **Fase 3 — Validación con Fuentes Abiertas (`fuentes_abiertas.py`):** Intento de validar el episodio 2025 con visitas a Parques Nacionales (Yvera), empleo CEP XXI (CLAE 55/56) y empleo OEDE. Parques resultó no ejecutable (agregado por región), CEP terminó en nov-2023 y OEDE dio nulo bajo permutación.
4. **Fase 4 — Estudio Descriptivo Local (*untracked*, `estudio_turismo.py`, `proximidad_turismo.py`, `brecha_ingresos_esquel.py`):** Transcripción de anuarios municipales de Esquel (2016–2026), informes de El Hoyo / Puerto Patriada y tablero de Bariloche para calcular brechas descriptivas de ocupación y escenarios de ingresos en ene–feb 2026, junto con borradores de pedidos de datos oficiales (`docs/pedidos_datos_impacto_turistico.md`).

**Qué falta en el repositorio público (`origin/main`):** Los 155 archivos de `data/raw/` (crudos FIRMS, JSONs de Booking y Maps, CEP XXI, Parques) están excluidos por `.gitignore`, y los 49 archivos de Fase 4 no fueron commiteados. Quien clone GitHub hoy **no puede re-ejecutar** `build_panel.py`, `test_alerces.py`, `exposicion_alerces.py` ni los scripts de Fase 4 sin esos archivos locales.

---

## 3. Auditoría de Implementación

Se auditó el código completo mediante [`audit/audit_reproduce.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/audit_reproduce.py) verificando hashes SHA-256 antes y después (`integrity_zero_overwrites: true`).

| Componente | Estado real | Reproducción | Hallazgos técnicos |
|---|---|---|---|
| **FIRMS Backfill (`firms_backfill.py`)** | Implementado y ejecutado | **Reproducido exacto** (12.843 → 12.089 → 61 eventos → 1.669 celdas×día) | Solo usa S-NPP; el límite real de la API fue 5 días (`--dias 5`) aunque el default del script dice 10. |
| **Exposición Alerces (`exposicion_alerces.py`)** | Implementado y ejecutado | **Reproducido exacto** (16.382 limpias, 22 eventos ≥50, 30 filas apiladas) | Descarta correctamente `type` 1 y 2 (329 det. volcán Villarrica), pero re-agrupar DBSCAN cambia cantidad de eventos respecto a Fase 1. |
| **Panel Booking (`build_panel.py`)** | Implementado y ejecutado | **Reproducido exacto** (834 aloj., 1.789 rev. dataset, 464 filas panel) | `reviews_cobertura.csv` marca 30 completos, pero `panel.csv` tiene **29**: `hosteria-lp-grupo.es.html` queda fuera al no tener estadías en `2024-11..2026-04`. |
| **Modelos Booking (`did_baseline.py`, `fe_preliminar.py`)** | Implementado y ejecutado | **Reproducido exacto** ($\Delta\beta = 0,0$ y $<10^{-16}$) | Limpio y reproducible. |
| **Test Alerces Maps (`test_alerces.py`)** | Implementado y ejecutado | **Reproducido exacto** ($\Delta\beta = 2,7\times 10^{-13}$) | Nota menor: `R7 agregado por quincena` (`-0,171784`) coincide casi idénticamente con el test semanal (`-0,171784`) por cómo `fepois` colapsa las 2 semanas exactas del episodio. |
| **Fuentes abiertas (`fuentes_abiertas.py`)** | Implementado y ejecutado | **Reproducido exacto** (incl. descarga en vivo de OEDE, $\Delta\beta < 10^{-16}$) | Parques/CEP bloqueados por limitaciones reales de los archivos fuentes. |
| **Estudio Fase 4 (`estudio_turismo.py`, `proximidad_turismo.py`, `brecha_ingresos_esquel.py`)** | Implementado localmente (*untracked*) | **Reproducido exacto** (16/16 archivos idénticos) | Código robusto con `Decimal` y validaciones de consistencia interna. |
| **Make (`mvp_firms_nrt.json`, `mvp_booking.json`)** | Blueprints exportados | **Auditado estáticamente** (no ejecutado en vivo en Make) | La fórmula equirrectangular de Make tiene error máx. **0,49 km** vs haversine y produce **32 falsos negativos** en el umbral de 40 km sobre las 12.089 detecciones reales. |
| **Modelo Predictivo (GBM + SHAP), FastAPI y Actor en Apify Store** | **Solo documentado** (`IMPLEMENTATION.md`, `CLAUDE.md`) | **No implementado** | No existe código de ML, API ni Actor publicado. |
| **Pedidos de datos oficiales (`docs/pedidos_datos_impacto_turistico.md`)** | **Solo documentado** | **Sin respuesta / no enviados** | Los borradores listan los datos faltantes reales. |

---

## 4. Auditoría de Datos

*(Detalle completo por dataset y evaluación de 11 fuentes externas en [`DATA_INVENTORY.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/DATA_INVENTORY.md)).*

- **Gasto real medido en Apify (`apify_gastos.csv`):** 51 corridas registradas en 3 cuentas FREE por **USD 14,7313** (`usage_total_usd` = USD 12,8421): USD 9,86 en Booking (`alojamientos` USD 5,40 + `reviews` USD 4,46) y USD 4,87 en Google Maps (`catalogo` USD 1,29 + `resenas` USD 3,58).
- **Calidad y sesgos críticos:**
  - `alojamientos.csv` (834 filas): `precio_ref` tiene **35,49% nulos** (búsquedas sin fechas) y refiere a una tarifa futura (`2027-01-15`), inútil como *outcome*.
  - `reviews_clean.csv` (1.481 filas): 9 de 42 alojamientos truncados por fallas HTTP 202 / tope; 10 fechas centinela `1999-12-26`; solo **1 mención válida a humo** en 1.481 reseñas.
  - `maps_completitud.csv` (100 fichas): por límite de saldo se excluyeron las **51 fichas más grandes** (≥357 reseñas), que concentran el **71,18% de las reseñas del catálogo elegible**.
  - Archivos huérfanos no documentados en `data/raw/`: `catalog.xlsx`, `Fichas-Sectoriales-FINAL.csv` (125.259 filas, `latin-1`, 47,75% nulos) y `visitas-residentes-y-no-residentes.csv`.
- **Fuentes externas prioritarias a incorporar (todas USD 0):** SMN WRF-SMN en AWS Open Data (`s3://smn-ar-wrf`, 4 km horario), Copernicus CAMS ($\text{PM}_{2.5}$/AOD), Sentinel-2 L2A (dNBR 10–20 m), MODIS MCD64A1 (histórico 2000–2026), CONAE WMS/WFS, ANAC (`datos.transporte.gob.ar`, pasajeros BRC/EQS).

---

## 5. Auditoría Científica

*(Desarrollo completo en [`METHODOLOGY_AUDIT.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/METHODOLOGY_AUDIT.md)).*

1. **Teledetección:** FIRMS VIIRS S-NPP detecta anomalías térmicas puntuales (~375 m), no hectáreas quemadas ni severidad. El filtro de eventos ≥50 detecciones ocultó rebrotes reales (22 detecciones el 24/02/2026 cerca de Esquel).
2. **Exposición física:** La distancia haversine ignora el viento (en Patagonia, vientos del oeste determinan qué valle recibe el humo) y los cortes de rutas/parques (ej. Ruta 71 en Los Alerces en 2026, Ruta A33 en Puerto Patriada).
3. **Validez de constructo:** Se confunden sistemáticamente reseñas con reservas/ocupación. Además, en Bariloche (feb-2026), el **87,1% de la caída de noches ocupadas** (`32.254` de `37.043`) provino de reducción de capacidad disponible declarada y no de tasa de ocupación.
4. **Identificación causal:** Ni Booking ni Google Maps cumplen el supuesto de tendencias paralelas. Esquel/Trevelin tienen estacionalidad primaveral (oct–nov) y Villa La Angostura estacionalidad de enero. Por otro lado, la región entera tuvo incendios en 2024, 2025 y 2026, eliminando la posibilidad de usar años previos limpios.

---

## 6. Auditoría Estadística

- **Sobredispersión y ceros:** El panel mensual de Booking tiene **34,27% ceros** (sobredispersión `6,97`); el panel semanal de Google Maps tiene **73,13% ceros** (sobredispersión `2,94`).
- **Potencia y MDE:** El MDE del MVP de Booking es **−50% a −59%**; el de la muestra final de Maps es **≈−43%** (ambos insuficientes para efectos realistas del 10–20%).
- **Error de clustering (Moulton):** En `test_alerces.py`, los errores estándar CRV1 se clusterizaron por ficha ($N=75$), pero el tratamiento opera a nivel de **2 macro-clusters geográficos** (Comarca vs. Villa La Angostura). Incluso los intervalos anchos actuales (`[-45%, +30%]`) subestiman la incertidumbre espacial.
- **Límites en series municipales:** Con 4 años recientes de referencia (2022–2025), un test no paramétrico de rangos tiene resolución mínima matemática de $1/5 = 0,20$ (imposible alcanzar $p < 0,05$), y el MAE histórico del mejor pronosticador ingenuo (mismo mes del año anterior) es de **12,13–12,50 pp**.

---

## 7. Viabilidad Integral (6 Dimensiones)

| Dimensión | Evaluación | Evidencia y limitaciones | Condiciones necesarias para ser viable |
|---|---|---|---|
| **A. Viabilidad Científica** | **Baja (diseño actual) / Alta (reformulado)** | El diseño actual falla tendencias previas ($p<0,001$) y confunde proximidad con humo y reseñas con demanda. | Reemplazar reseñas por flujo real (ANAC/PMS/parques) y distancia por humo/viento (CAMS + WRF) + área quemada (Sentinel-2 dNBR). |
| **B. Viabilidad Estadística** | **Inviable (diseño actual)** | MDE de −43% a −59%, $G=2$ macro-clusters y sin año limpio en 2024–2026. | Contar con series semanales administrativas de múltiples destinos sin fuego o cambiar a monitoreo descriptivo/físico (sin inferencia causal). |
| **C. Viabilidad Técnica** | **Alta (core FIRMS) / Frágil (Apify+Make)** | Python + `pyfixest` + API FIRMS funcionan de forma reproducible. Make equirrectangular pierde focos en el borde y Apify sufre HTTP 202. | Migrar de Make/Sheets/Apify a ETL Python contenedorizado (GitHub Actions + PostGIS/GeoParquet). |
| **D. Viabilidad Operativa** | **Alta (datos abiertos) / Nula (scraping)** | FIRMS, SMN AWS S3, CAMS y Sentinel-2 son estables y gratuitos. Booking/Maps bloquean, truncan y cambian schemas. | Eliminar dependencia de scraping de plataformas privadas y operar 100% sobre APIs satelitales/meteorológicas oficiales. |
| **E. Viabilidad Económica** | **Inviable (scraping masivo) / Muy Alta (abiertos)** | Cubrir el universo de Maps/Booking con potencia exige USD 30–60+ por corrida única y multi-cuentas FREE. Datos abiertos cuestan **USD 0**. | Presupuesto de USD 10–30/mes en infraestructura cloud básica con datos abiertos. |
| **F. Viabilidad Comercial** | **Nula (producto original) / Media-Alta (B2B activos)** | Cámaras hoteleras argentinas tienen baja WTP y existen datos gratis en SMN/CONAE. Forestales, energéticas y aseguradoras sí protegen activos de alto valor. | Validar WTP mediante entrevistas B2B antes de construir UI/API comercial. |

---

## 8. Análisis de Usuarios

*(Análisis detallado de los 11 segmentos en [`PRODUCT_OPPORTUNITIES.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/PRODUCT_OPPORTUNITIES.md)).*

- **Menor potencial comercial:** Organismos nacionales (ya tienen CONAE/SMN/SNMF), investigadores (WTP ~0) y hoteles individuales (WTP marginal).
- **Mayor potencial de impacto institucional sin fines de lucro:** Protección civil local (SPLIF/SPMF), Parques Nacionales y municipios turísticos, si se resuelve el cruce **fuego + viento 4 km + humo + accesos** que hoy aparece fragmentado.
- **Mayor potencial comercial B2B:** Productores forestales, empresas de energía/transmisión y aseguradoras/reaseguradoras agro-forestales, que necesitan alertas de exposición sobre sus propios polígonos/trazas y evaluación rápida post-siniestro (dNBR).

---

## 9. Evaluación Comercial

1. **Sustitutos gratuitos fuertes:** CONAE publica focos y áreas quemadas (WMS/WFS), SMN publica el modelo WRF a 4 km y SNMF emite reportes diarios. Un producto que solo grafique puntos FIRMS no tiene ventaja competitiva.
2. **Riesgos legales y de ToS:** El producto original planeaba empaquetar scrapers de Booking/Google Maps en un Actor comercial de Apify Store. Escalar scraping comercial expone a bloqueos técnicos inmediatos y violación de términos de servicio.
3. **Ausencia de evidencia de demanda:** Ninguna cámara ni organismo confirmó disposición a pagar en el repositorio.

---

## 10. Alternativas de Reformulación

*(Desarrollo de los 10 puntos por alternativa en [`PRODUCT_OPPORTUNITIES.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/PRODUCT_OPPORTUNITIES.md)).*

| Alternativa | Problema que resuelve | Datos clave | Puntaje (/25) | Veredicto |
|---|---|---|---:|---|
| **Alt 3: Inteligencia de riesgo para activos críticos (B2B)** | Exposición histórica y en tiempo real de forestaciones, líneas AT y pólizas | FIRMS multi-sensor + MCD64A1 + WRF-SMN + polígonos cliente | **22** | **Mayor potencial comercial** |
| **Alt 1: Monitor operativo de humo y accesos** | Saber qué localidad tiene humo real y qué rutas están abiertas | FIRMS + WRF-SMN 4km + CAMS $\text{PM}_{2.5}$ + Vialidad/APN | **21** | **Mayor utilidad operativa inmediata** |
| **Alt 2: Plataforma post-incendio (dNBR y recuperación)** | Cuantificar ha quemadas, severidad y rebrote sin esperar meses | Sentinel-2 L2A + FIRMS (disparador) + CONAE | **20** | **Alta solidez científica** |
| **Alt 5: Widget "Destino Abierto" para turismo** | Evitar cancelaciones por pánico en zonas sin humo ni cortes | CAMS + WRF + estado de rutas/parques | **20** | **MVP más barato y comunicacional** |
| **Alt 4: Observatorio económico con datos admin.** | Medir impacto económico real sin sesgo de reseñas | ANAC + EOH + datos semanales PMS/IIBB por convenio | **16** | Bloqueado por acceso a datos |
| **Alt 6: Idea original (Reseñas + Apify Actor)** | Estimar caída de demanda vía Booking/Maps | Booking/Maps + FIRMS | **8** | **Recomendar descarte** |

---

## 11. Comparación de Arquitecturas

- **Actual:** Scripts locales + Apify (3 cuentas FREE) + Make (`mvp_firms_nrt.json`) + Google Sheets + Looker Studio. Acoplada, manual en el análisis y con error geométrico de distancia en Make.
- **Propuesta modular (Patagonia → Argentina):** Orquestación en GitHub Actions / cron Docker (Python `geopandas`, `xarray`, `rasterio`) → Almacenamiento híbrido **GeoParquet** (Object Storage) + **PostgreSQL/PostGIS** → API **FastAPI** → Visor **MapLibre GL**. Costo operativo estimado: **USD 10–30/mes** (USD 0 en datos).

---

## 12. Plan de Validación

*(Fichas completas con los 8 campos por experimento en [`VALIDATION_ROADMAP.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/VALIDATION_ROADMAP.md)).*

Se proponen **6 experimentos de bajo costo** antes de cualquier desarrollo mayor:
- **Comerciales (USD 0):** `C1` (8–10 entrevistas *Mom Test* con SPLIF/defensa civil/municipios) y `C2` (10 sondeos B2B con mockup dNBR+viento a forestales/energéticas/aseguradoras).
- **Científicos (USD 0):** `S1` (validar CAMS $\text{PM}_{2.5}$ + viento WRF contra visibilidad METAR de aeropuertos SAZS/SAVE) y `S2` (validar pipeline dNBR Sentinel-2 en 2 incendios reales de 2025–2026 contra cifras oficiales). `S3` (solicitar datos administrativos ANAC/municipales).
- **Técnico (USD 0–5):** `T1` (correr ETL multi-sensor FIRMS + WRF-SMN durante 14 días consecutivos sin Make).

---

## 13. Roadmap (30 / 60 / 90 Días)

- **Días 1–30:** Archivar scraping de reseñas; ejecutar pruebas comerciales `C1`/`C2` y científicas `S1`/`S2` (costo USD 0). **Gate día 30:** si no hay validación de demanda ni mejora física sobre distancia simple, detener el proyecto.
- **Días 31–60:** Implementar ETL modular multi-sensor (FIRMS + WRF-SMN + CAMS) y módulo Sentinel-2 dNBR en PostGIS/GeoParquet (`T1`).
- **Días 61–90:** Desplegar API FastAPI + visor MapLibre piloto para 2–3 usuarios reales (B2B o protección civil) y definir modelo de continuidad (contrato B2B, convenio o *open source*).

---

## 14. Riesgos

1. **Riesgo científico:** Pretender inferencia causal donde no hay contrafactual válido (destruye credibilidad ante organismos técnicos).
2. **Riesgo de adopción:** Duplicar lo que CONAE y SMN ya entregan gratis sin agregar una capa de decisión clara (humo en superficie, accesos o activos privados).
3. **Riesgo de nubosidad (óptico):** En Patagonia oeste, las nubes pueden tapar Sentinel-2 durante semanas post-incendio (requiere respaldo radar Sentinel-1/SAOCOM).
4. **Riesgo legal/operativo:** Seguir dependiendo de scrapers pagos de Booking/Google Maps (bloqueos, ToS, costos).

---

## 15. Conclusiones — Respuestas Explícitas a la Sección 12

1. **¿Qué puede hacer realmente el proyecto hoy?**
   Puede descargar, limpiar y agrupar espacialmente focos de calor NASA FIRMS VIIRS S-NPP en la Patagonia (`firms_backfill.py`, `exposicion_alerces.py`), monitorearlos diariamente en Make hacia Google Sheets (`mvp_firms_nrt.json`), calcular brechas descriptivas de ocupación municipal de Esquel y Puerto Patriada (`estudio_turismo.py`, `brecha_ingresos_esquel.py`), y ejecutar paneles econométricos reproducibles sobre muestras pequeñas y truncadas de Booking/Maps que arrojan resultados nulos o inválidos.

2. **¿Qué afirmaciones están científicamente respaldadas?**
   - Que con los datos recolectados de Booking ($N=29$) y Google Maps ($N=75$) **no se detecta** un impacto causal significativo en volumen de reseñas ni en puntuación.
   - Que los diseños DiD planteados violan tendencias paralelas (`placebo = +2,43` en Booking; `Wald = 216, p < 0,001` en Maps) por estacionalidad diferencial entre localidades.
   - Que las menciones al humo en reseñas completadas son prácticamente inexistentes (`1` en `1.481` en Booking) debido al sesgo de supervivencia.
   - Que en Puerto Patriada los ingresos vehiculares cayeron `44,4%` interanual en ene–abr 2026 coincidiendo con evacuación y corte de ruta, y que en Esquel la ocupación cayó descriptivamente en `605` noches por 100 UF respecto a 2025.

3. **¿Qué afirmaciones no pueden sostenerse?**
   - Que la distancia haversine a FIRMS mida exposición real al humo o afectación turística.
   - Que las reseñas de Booking o Google Maps midan reservas, ocupación real o ingresos.
   - Que los incendios causaron una pérdida económica cuantificada de `$473–560 millones` en Esquel (es un escenario aritmético a capacidad y tarifa constante de un prestador, sin atribución causal y dentro del MAE histórico de `12,1 pp`).
   - Que "no hubo impacto" del incendio sobre el turismo (los MDE de −43% a −59% impiden descartar efectos reales moderados).

4. **¿Cuál es el principal cuello de botella?**
   No es el presupuesto de Apify ni el código: es la **ausencia simultánea de un proxy válido de exposición física (viento/humo/accesos) y de una medición válida y continua de actividad económica (reservas/pernoctes/tarifas reales)**, agravada por la falta de un grupo de control con estacionalidad comparable y libre de incendios en 2024–2026.

5. **¿Qué información adicional cambiaría sustancialmente la viabilidad?**
   - **Para monitoreo físico/operativo:** viento horario WRF-SMN (`s3://smn-ar-wrf`), $\text{PM}_{2.5}$/AOD de Copernicus CAMS, imágenes Sentinel-2 (dNBR) y estado oficial de rutas/portadas.
   - **Para impacto económico real:** series semanales administrativas de noches vendidas, cancelaciones y ADR neto provenientes de cámaras hoteleras/PMS o recaudación fiscal, junto con datos diarios de pasajeros ANAC (`EQS`, `BRC`) e ingresos por portada de APN.

6. **¿Qué funcionalidades conviene conservar?**
   - El pipeline FIRMS (`firms_backfill.py`) y el filtrado de fuentes fijas/volcanes (`type` 1/2 en `exposicion_alerces.py`).
   - La lógica de descomposición oferta vs. tasa (`descomposicion_bariloche`) y cálculo de brechas normalizadas (`brecha_ingresos_esquel.py`).
   - La disciplina metodológica del equipo: pre-registros, tests placebo, chequeos de cobertura y reporte transparente de resultados nulos.

7. **¿Qué funcionalidades conviene abandonar?**
   - El scraping de Booking y Google Maps vía Apify (`run_booking.py`, `run_maps.py`) y el plan de publicar un Actor comercial en Apify Store.
   - El entrenamiento de un modelo predictivo (Gradient Boosting + SHAP) sobre reseñas.
   - La fórmula equirrectangular en Make (reemplazar por cálculo exacto en Python).

8. **¿Qué reformulación tiene mayor fundamento?**
   - **Por utilidad pública y viabilidad técnica inmediata:** **Monitor Operativo de Exposición Territorial al Humo y Accesos (Alt 1)** complementado con **Evaluación Post-Incendio Sentinel-2 dNBR (Alt 2)**.
   - **Por viabilidad comercial B2B:** **Inteligencia de Riesgo y Vulnerabilidad Territorial para Activos Críticos (Alt 3)** sobre polígonos forestales, líneas eléctricas y carteras aseguradoras.

9. **¿Quién sería el usuario principal?**
   - En un esquema de **servicio público / institucional**: brigadas y protección civil regional (SPLIF Río Negro, SPMF Chubut, municipios y Parques Nacionales).
   - En un esquema **comercial rentable**: productores forestales medianos/grandes, empresas de energía/transmisión y aseguradoras con activos expuestos en Patagonia y el resto de Argentina.

10. **¿Qué construirías durante los próximos 30, 60 y 90 días?**
    - **Días 1–30:** **Cero desarrollo de producto nuevo.** Archivar el scraping de reseñas, ejecutar 18–20 entrevistas de validación (`C1` público/local y `C2` B2B) y correr en notebook los dos *kill-tests* científicos gratuitos (`S1` CAMS+WRF vs METAR y `S2` Sentinel-2 dNBR en Los Alerces/Mallín Ahogado).
    - **Días 31–60 (solo si pasa el Gate del día 30):** Construir un ETL Python automatizado (GitHub Actions/Docker) que ingiera FIRMS multi-sensor + WRF-SMN + CAMS + Sentinel-2 hacia PostgreSQL/PostGIS y GeoParquet.
    - **Días 61–90:** Desplegar una API FastAPI y un visor web MapLibre liviano para 2–3 usuarios piloto reales, midiendo uso efectivo y cerrando un convenio institucional o contrato B2B antes de escalar al resto del país.
