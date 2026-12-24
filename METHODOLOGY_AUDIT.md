# Auditoría Científica y Metodológica (`METHODOLOGY_AUDIT.md`)

**Proyecto:** Humo en la temporada  
**Perspectiva:** Inferencia causal, econometría aplicada, teledetección satelital y estadística.  
**Principio:** Ningún resultado negativo fue descartado ni maquillado. Todas las cifras reproducidas provienen de [`audit/outputs/reproduction_report.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/outputs/reproduction_report.json).

---

## 1. Teledetección Satelital y Representación de Incendios (FIRMS)

1. **Focos de calor ≠ superficie quemada ≠ severidad:** Los puntos de NASA FIRMS VIIRS representan anomalías térmicas activas al momento de la pasada satelital (píxel nominal de ~375 m en nadir, que se ensancha hacia los bordes de barrido). Un incendio intenso bajo humo denso o nubes queda sub-detectado, mientras un incendio de copa rápido genera menos detecciones acumuladas que un fuego de rescoldo lento.
2. **Sensor único (`VIIRS_SNPP_SP`):** El proyecto descargó únicamente Suomi-NPP, omitiendo NOAA-20 y NOAA-21 (disponibles en FIRMS con la misma API gratuita), lo que reduce la frecuencia temporal y aumenta la vulnerabilidad a nubosidad.
3. **Inestabilidad del clustering DBSCAN (`eps = 2 km ≈ 3 días, min_samples = 3`):**
   - Al correr `firms_backfill.py` solo sobre `firms_crudo_sp.csv` (12.089 detecciones limpias) se obtienen **61 eventos** y **20 eventos ≥50**.
   - Al correr `exposicion_alerces.py` sobre los 5 CSVs combinados (16.382 detecciones limpias) se obtienen **85 eventos** y **22 eventos ≥50**.
   - El umbral de **≥50 detecciones** es un corte operativo arbitrario: en febrero de 2026 ocultó un rebrote real de **22 detecciones el 24/02/2026** a <40 km de Esquel (confirmado por comunicado de Parques Nacionales y detectado en `proximidad_auditoria_febrero.csv`).
4. **Error de aproximación en Make (`make/mvp_firms_nrt.json`):** La fórmula equirrectangular implementada en Make tiene un error máximo de **0,49 km** (p95: **0,33 km**) respecto a haversine sobre las 12.089 detecciones reales, pero genera **32 falsos negativos** en el umbral de 40 km (y 0 falsos positivos).

---

## 2. Proximidad Geométrica vs. Exposición Física al Humo

- El proyecto usa **distancia haversine mínima** desde el alojamiento/localidad al foco térmico más cercano como proxy único de exposición.
- En la cordillera patagónica dominan vientos del oeste/noroeste canalizados por valles glaciarios. Un establecimiento a 12 km **a barlovento** puede tener aire limpio, mientras uno a 45–80 km **a sotavento** sufre visibilidad reducida y $\text{PM}_{2.5}$ crítico.
- **Sin datos meteorológicos (viento, capa límite) ni concentración de aerosoles/humo (CAMS $\text{PM}_{2.5}$/AOD, HYSPLIT), la distancia euclidiana/haversine NO mide exposición al humo**, sino cercanía geométrica al frente térmico.
- Además, la proximidad al fuego no captura el mecanismo económico principal documentado en los propios informes del proyecto: **cierres de rutas y parques** (ej. Ruta 71 en Los Alerces, Ruta A33 en Puerto Patriada). Esquel en 2026 quedó a 24,8 km de los focos, pero su atractivo principal estuvo cerrado.

---

## 3. Validez de Constructo: Matriz de Distinciones Críticas

| Afirmación / Proxy del proyecto | Qué mide realmente el dato | Por qué NO son equivalentes |
|---|---|---|
| **Focos FIRMS → Magnitud del incendio** | Anomalías térmicas puntuales en pasadas S-NPP. | No mide hectáreas quemadas (dNBR/perímetro), ni duración real bajo nubes, ni severidad ecológica. |
| **Distancia haversine → Exposición al humo** | Distancia en línea recta al píxel térmico más cercano. | Ignora dirección del viento, orografía, dispersión atmosférica y cortes de rutas. |
| **Volumen de reseñas → Reservas / Demanda** | Reseñas publicadas (Maps) o de estadías completadas (Booking). | Quien cancela o no viaja no deja reseña; la tasa de propensión a reseñar varía por tipo de viajero, tamaño y estacionalidad. |
| **Volumen de reseñas → Ocupación** | Muestra no aleatoria de huéspedes que reseñan en una plataforma. | En Booking, 35,5% de listings no tenían precio; en Maps, se excluyeron las 51 fichas >356 reseñas (71,2% del volumen del catálogo). |
| **Brecha de ocupación × tarifa dormi → Pérdida de ingresos** | Escenario aritmético sobre 100 unidades a precio constante de un prestador. | Omite cambios de tarifa efectiva (descuentos por crisis), variación de capacidad ofrecida, cancelaciones cobradas y costos evitados. |
| **Correlación / DiD sin pre-tendencias → Causalidad** | Asociación descriptiva en muestra pequeña con estacionalidades distintas. | Rechazo severo de tendencias paralelas en ambos diseños (Booking placebo `+2,43`; Maps `Wald = 216, p < 0,001`). |
| **Gradient Boosting + SHAP (planificado) → Impacto causal** | Predicción condicional en datos observacionales. | Un modelo predictivo no identifica efectos causales contrafactuales si los predictores (localidad, tamaño, distancia) están confundidos. |

---

## 4. Sesgos de las Plataformas de Reseñas

### 4.1 Booking (`voyager/booking-scraper` y `booking-reviews-scraper`)
- **Subcobertura severa del universo:** Con fechas a 14 meses (`2027-01-15`), Booking devolvió solo ~50% de la oferta. Incluso combinando con búsquedas sin fechas, se obtuvieron **136 de 1.386** alojamientos en Bariloche y **155 de 209** en El Bolsón.
- **Truncamiento técnico no aleatorio:** 9 de 42 alojamientos pedidos (21,4%) fallaron por bloqueos HTTP 202 o tope de 400 reviews. Sin excluirlos, el $\beta$ apilado saltaba artificialmente de `-2,3` a `-7,5`.
- **Centinelas y selección de outcome:** 10 reseñas tenían fecha `1999-12-26`. En el panel de 29 alojamientos, el **34,27%** de las celdas son ceros (`media = 2,64`, `varianza = 18,40`, sobredispersión `6,97`). En `did_baseline.py` para `nota_media`, al filtrar `n_reviews > 0`, se pierden unidades tratadas/control (de 32 a 28 tratadas apiladas y de 22 a 19 controles).
- **Menciones al humo:** Solo **1 mención válida** en **1.481 reseñas** limpias (`0,07%`), confirmando sesgo de supervivencia: quien cancela por humo no reseña.

### 4.2 Google Maps (`compass/crawler-google-places` y `google-maps-reviews-scraper`)
- **`visitedIn` vacío en el 100%:** Solo se dispone de `publishedAtDate`. El rezago entre visita y publicación en Maps es desconocido (en Booking la mediana fue `2,7 días`, p95 `31,8 días`, pero en Maps un turista puede reseñar semanas o meses después).
- **Sesgo de truncamiento por tamaño (pre-registro v3):** Por restricción de USD 3,58 de crédito, se descargaron fichas en orden creciente hasta **352 reseñas totales**, excluyendo las **51 fichas más grandes** (≥357 reseñas), que concentran el **71,18%** de todas las reseñas del catálogo elegible. El resultado no es generalizable a los atractivos y hoteles ancla.
- **Extrema escasez semanal:** En el panel de 75 fichas (5.400 ficha-semanas), el **73,13%** son ceros (`media = 0,507` reseñas/semana, sobredispersión `2,94`).

---

## 5. Auditoría Causal y Estadística por Fase

### Fase 1 — Booking MVP (`did_baseline.py`, `fe_preliminar.py`, `sensibilidad_esquel.py`)
- **DiD 2×2 inválido:** Aunque el apilado da $\beta = -2,249$ (`-35%`, IC95% `[-4,28; -0,42]`), el **placebo en el mes previo (`rel_t = -1`) da $\beta = +2,433$ (IC95% `[+0,67; +4,52]`)**, rechazando frontalmente las tendencias paralelas.
- **FE alojamiento × mes calendario (`fe_preliminar.py`):** Con 29 alojamientos (228 obs. en Poisson), el efecto es **$-10\%$ (`coef = -0,111`, IC95% `[-53%, +71%]`)** en volumen y **$-0,11$ pts** (`IC95% [-0,55; +0,32]`) en nota. Nulo estadístico por falta total de potencia.
- **Riesgo de *specification search* (`sensibilidad_esquel.py`):** Al probar 7 variantes, bajar el umbral a 10 km produce `-49% [-63%, -31%]`, pero deja solo **12 alojamientos tratados (11 de El Bolsón)**, donde el error estándar clusterizado CRV1 subestima la varianza por correlación espacial intra-localidad.
- **Violación de SUTVA (desplazamiento):** En `analisis_secundario.py`, los controles lejanos (>40 km, Bariloche, $n=4$) muestran `+253% [-11%, +1.293%]` en meses de fuego respecto a la banda 15–40 km. Si los turistas se desplazan de la Comarca a Bariloche, el grupo de control se contamina hacia arriba.

### Fase 2 — Comarca de los Alerces / Google Maps (`test_alerces.py`)
El proyecto implementó un **pre-registro ejemplar** (`docs/preregistro_alerces.md`) y reportó con honestidad que el **test principal NO fue superado** (reproducido exactamente al `1e-13`):
- **Estimación principal 2025 ($N=75$ fichas: 51 media, 6 alta, 18 comparación):** $\beta = -0,1718$ (**$-16\%$**, IC95% `[-45%, +30%]`), $p_{\text{CRV1 (1 cola)}} = 0,218$, $p_{\text{permutación}} = 0,567$ (60 pares placebo).
- **Falla severa de tendencias previas:** El test conjunto de los 25 coeficientes previos del *event study* da **$\text{Wald} = 216,0$ ($gl=25$, $p < 0,001$)**. Empíricamente (verificado en los datos mensuales), las fichas expuestas de Esquel/Trevelin tienen un **pico estacional propio en octubre–noviembre** (207 reseñas en oct-2024 en grupo `media`, 185 en oct-2025) vinculado a la temporada de tulipanes/primavera, mientras el grupo de comparación (100% Villa La Angostura, 18 fichas) tiene su pico en **enero** (156 en ene-2025 vs 26 en oct-2025). El efecto fijo `rubro × semana` no puede absorber calendarios estacionales ortogonales entre destinos.
- **Problema de Moulton / Clustering geográfico ($G=2$):** Los errores se clusterizaron por `place_id` ($N=75$), pero el tratamiento ocurre a nivel de **zona/episodio** (solo 2 regiones efectivas: Comarca de los Alerces vs Villa La Angostura). Con 2 macro-clusters, los errores estándar por `place_id` ignoran la correlación de shocks locales y subestiman la incertidumbre real.
- **Contaminación crónica:** Los Alerces tuvo incendios en **2024** (`26/01–07/02`), **2025** (`16/02–01/03`) y **2026** (`07/01–02/02`). No existe un año limpio reciente dentro de la ventana de Maps para identificar estacionalidad por ficha × semana calendario.
- **Multiplicidad en pruebas secundarias:** De 16 especificaciones secundarias, solo el episodio corrido +2 semanas (`-29%`, $p=0,025$) y la ventana de 4 semanas (`-23%`, $p=0,048$) caen bajo 0,05, lo cual es compatible con error Tipo I por múltiples pruebas y hereda la invalidez de tendencias previas.

### Fase 3 — Fuentes Abiertas (`fuentes_abiertas.py`)
- **Parques Nacionales:** No ejecutable por parque (los CSV de Yvera solo traen totales regionales). La exploración Patagonia vs otras 5 regiones da `+5,3%` ($p=0,57$) en feb-2025.
- **CEP XXI (CLAE 55/56):** No ejecutable (termina en `2023-11-01`).
- **OEDE (reproducido en vivo):** Ningún resultado es significativo bajo permutación (ej. Cushamen Servicios ene–feb 2025: `-9,7%`, $p=0,125$).

### Fase 4 — Estudio Descriptivo Local (*untracked*: `estudio_turismo.py`, `proximidad_turismo.py`, `brecha_ingresos_esquel.py`)
- **Correlación de 4 ciudades:** La recta de enero 2026 (`+3,86 pp` por 100 km) depende totalmente de 1 observación (Esquel): al excluir Esquel, la pendiente cambia de signo a **$-0,61$**.
- **Validación temporal de Esquel:** Usar la mediana 2022–2025 tiene un **MAE de 19,63 pp** en ene–abr; usar el mismo mes del año anterior reduce el MAE a **12,13 pp** (y **12,50 pp** en 2018–2019). Una brecha de `-15 pp` en ene-2026 cae dentro del ruido histórico interanual (en 2024 la brecha fue de 1.262 noches/100 UF y en 2019 de 1.143 por hantavirus, frente a 605 en 2026). Con 4 años previos, un test de rangos tiene resolución mínima matemática de **$1/5 = 0,20$** (imposible alcanzar $\alpha = 0,05$).
- **Descomposición de Bariloche:** En feb-2026, de `37.043` unidades-noche ocupadas menos, **32.254 (87,1%)** se explican por caída en la capacidad disponible declarada y solo **4.789 (12,9%)** por caída en la tasa de ocupación (`58,3% → 56,4%`). Esto demuestra que confundir variación de noches ocupadas con caída de demanda por fuego sin controlar capacidad es metodológicamente erróneo.

---

## 6. Balance Probatorio: Qué Sigue Siendo Defendible y Qué No

| Conclusión | Estado | Sustento |
|---|---|---|
| **Es posible monitorear focos térmicos VIIRS en la Patagonia en <24h vía API FIRMS + Make a costo mínimo.** | **Defendible** | Verificado en `firms_backfill.py` y `make/mvp_firms_nrt.json` (con corrección recomendada a haversine). |
| **En ene–abr 2026, los ingresos vehiculares a Puerto Patriada cayeron 44,4% (24.947 → 13.870), coincidiendo con evacuación y corte de Ruta A33 el 07/01.** | **Defendible (descriptivo)** | Verificado en informes municipales de El Hoyo (`INFORME ESTADISTICO El Hoyo_2026.pdf`) y comunicados oficiales. |
| **En ene–feb 2026, Esquel registró una brecha descriptiva de ocupación de 605 noches/100 UF vs 2025 (45% vs 60% en ene; 38% vs 43% en feb).** | **Defendible (descriptivo, sin atribución causal)** | Verificado en anuarios de Esquel; la atribución causal al incendio y el monto exacto en pesos quedan abiertos. |
| **Con los datos de Booking y Google Maps recolectados, no se detecta un impacto causal estadísticamente creíble ni identificable en volumen o nota.** | **Defendible** | Nulos en FE Booking (`-10%`, IC `[-53%, +71%]`) y Maps (`-16%`, $p=0,22$, $p_{\text{perm}}=0,57$), con rechazo de tendencias previas en ambos. |
| **"Los incendios redujeron el turismo/ingresos en X% o $Y millones".** | **NO defendible** | Falla de identificación causal, ausencia de datos de reservas/tarifas reales y MAE histórico de ~12 pp. |
| **"No hubo impacto del incendio en el turismo".** | **NO defendible** | Ausencia de evidencia ≠ evidencia de ausencia; el MDE de Maps era `-43%` y el de Booking `-50% a -59%`. |
