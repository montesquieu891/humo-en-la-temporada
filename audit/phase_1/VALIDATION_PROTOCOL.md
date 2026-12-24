# Protocolo de Validación Externa — HUMO Phase 1 (`VALIDATION_PROTOCOL.md`)

**Propósito:** Definir un protocolo verificable y reproducible para contrastar las detecciones y eventos de HUMO Phase 1 contra fuentes independientes de incendios reales, superficie quemada y severidad.  
**Principio rector:** Ninguna etiqueta algorítmica (`confirmed_wildfire`) ni métrica de anomalía térmica (`thermal_envelope_km2`, `frp_total_mw`) constituye evidencia de incendio confirmado o superficie quemada sin corroboración externa independiente.

---

## 1. Inventario de Fuentes Independientes y Limitaciones de Acceso

| Fuente | Qué mide realmente | Resolución / Cobertura | Limitaciones y descalces esperados respecto a FIRMS | Estado de acceso en esta auditoría |
|---|---|---|---|---|
| **SNMF (Servicio Nacional de Manejo del Fuego — Argentina)** | Reportes diarios/históricos de incendios forestales (fecha inicio/control/extinción, jurisdicción, hectáreas estimadas). | Nacional (Argentina), agregación por incendio reportado o jurisdicción. | No publica polígonos vectoriales sistemáticos de todos los focos; fechas administrativas pueden diferir ±1–3 días de la detección satelital; no cubre Chile (Villarrica). | **No accesible localmente** (requiere descarga/solicitud manual o portal oficial externo). No simulado. |
| **APN (Administración de Parques Nacionales — SIFAP / PN Los Alerces / PN Nahuel Huapi / PN Lago Puelo)** | Perímetros y partes operativos de incendios dentro de Parques Nacionales patagónicos. | Local (áreas protegidas nacionales). | Cobertura limitada a jurisdicción de APN; excluye incendios en tierras provinciales o privadas (ej. Epuyén, Cholila fuera de PN, El Hoyo, Trevelin). | **No accesible localmente** en `data/raw/` (solo existen series turísticas mensuales en `data/raw/serie-tiempo-parques-nacionales-mensual.csv`). |
| **CONAE (Comisión Nacional de Actividades Espaciales — Focos de Calor / Áreas Quemadas)** | Productos nacionales de áreas quemadas y focos activos en Argentina. | Regional/Nacional (basado en MODIS/VIIRS/SAOCOM/Landsat/Sentinel-2). | Latencia variable; cobertura parcial por nubosidad en Patagonia andina. | **No accesible localmente.** |
| **SERNAGEOMIN / CONAF (Chile)** | Boletines de actividad volcánica (Volcán Villarrica — OVDAS) y estadísticas/perímetros de incendios forestales en La Araucanía/Los Lagos. | Puntual / Regional (Chile). | Indispensable para validar la zona de Villarrica (`-39.42°S, -71.94°W`) y la franja fronteriza oeste de `-72.0°W`. | **No accesible localmente.** |
| **Sentinel-2 L2A (Copernicus — dNBR / RdNBR)** | Cambio espectral pre/post incendio en bandas SWIR/NIR (índice dNBR / NBR). | **10–20 m** cada 5 días (S2A+S2B). | Nubosidad persistente en cordillera patagónica; requiere ventanas pre-fuego y post-fuego libres de nubes; quemas muy pequeñas (`< 0.25 ha`) o bajo dosel denso pueden atenuarse. | **No accesible localmente** (no hay escenas Sentinel-2 descargadas en el repo). |
| **MODIS MCD64A1 v6.1 / VIIRS VNP64A1** | Producto global mensual de área quemada y fecha aproximada de quema. | **500 m** (MCD64A1) / **500 m** (VNP64A1). | Omite sistemáticamente incendios pequeños (`< 25–50 ha`) o de rápida extinción; útil solo para mega-incendios y eventos medianos. | **No accesible localmente.** |

> [!IMPORTANT]
> En cumplimiento estricto de las restricciones de auditoría, **no se simularon validaciones externas**. El presente documento establece el protocolo operativo y la muestra estratificada lista para ejecutar cuando se disponga de acceso a Sentinel-2 / SNMF / APN / SERNAGEOMIN.

---

## 2. Separación Estricta de Niveles de Evidencia

Todo protocolo de validación de HUMO debe evaluar y registrar por separado cinco dimensiones independientes:

1. **Evidencia de detección térmica (nivel sensor):** Confirmación de que la anomalía infrarroja (VIIRS I4/M13 o MODIS 4 µm) existió en la pasada satelital (descartando artefactos de sensor o reflejo solar/agua `type=3`).
2. **Evidencia de incendio real (nivel fenómeno):** Confirmación mediante parte oficial (SNMF/APN/CONAF), imagen óptica de alta resolución (Sentinel-2 falso color SWIR/NIR) o cicatriz espectral (dNBR) de que existió combustión de biomasa vegetal (y no volcán, industria, basural o reflejo).
3. **Evidencia de identidad del evento (nivel clustering):** Verificación de que las detecciones agrupadas en un `event_id` corresponden físicamente al mismo frente/incendio continuo y no a dos igniciones independientes fusionadas por puente (`single-linkage`) o a un mismo incendio fragmentado por nubes (`>120 h`).
4. **Evidencia de superficie quemada (nivel área):** Medición de hectáreas quemadas reales mediante polígono de campo (APN/SNMF) o máscara dNBR Sentinel-2 (`10–20 m`), **nunca** mediante `thermal_envelope_km2`.
5. **Evidencia de severidad (nivel impacto ecológico):** Clasificación de severidad (baja/moderada/alta) derivada de dNBR calibrado en campo (CBI) o índice RdNBR, **nunca** mediante `frp_total_mw`.

---

## 3. Muestra Estratificada para Validación Manual (16 Eventos de `v1.0.0`)

Se seleccionan 16 eventos reales del catálogo `v1.0.0` cubriendo los 6 estratos críticos de riesgo identificados en esta auditoría:

| Estrato | `event_id` | Fechas (UTC) | Det. | FRP total (MW) | Localidad ref. | Objetivo de validación |
|---|---|---|---:|---:|---|---|
| **Mega-incendios** | `EVT-20260104-4270S-7190W-0b5a1b37` | `2026-01-04` → `2026-02-10` | 4.991 | 135.483,13 | Cholila (22,1 km) | Verificar si es 1 incendio continuo o múltiples incendios fusionados (11 fusiones registradas) y comparar envolvente (`518,3 km²` / hull `1.121,8 km²`) vs dNBR Sentinel-2. |
| **Mega-incendios** | `EVT-20260105-4213S-7153W-af236d9d` | `2026-01-05` → `2026-02-10` | 3.456 | 77.854,86 | Epuyén (8,2 km) | Verificar separación real respecto a Cholila y cicatriz dNBR real vs `384,3 km²` / hull `758,2 km²`. |
| **Mega-incendios** | `EVT-20241226-4145S-7176W-d0079569` | `2024-12-26` → `2025-02-22` | 2.399 | 46.800,55 | Bariloche (49,6 km) | Contrastar consolidación de PN Nahuel Huapi (Manzanas/Los Manzanos) contra partes oficiales de APN. |
| **Caso Esquel/Trevelin** | `EVT-20260220-4317S-7166W-b38d2321` | `2026-02-20` → `2026-02-25` | 26 | 167,80 | Trevelin (17,0 km) | Verificar con Sentinel-2 (20–28 feb 2026) y partes de Chubut si fue rebrote/incendio independiente o quema rural. |
| **Pequeño alto FRP** | `EVT-20260110-4234S-7180W-2743effc` | `2026-01-10` → `2026-01-14` | 14 | 1.801,85 | Lago Puelo (34,4 km) | Validar si fue foco intenso independiente o frente periférico del incendio de Epuyén/Cholila. |
| **Pequeño alto FRP** | `EVT-20240130-4200S-7107W-ca31f844` | `2024-01-30` → `2024-01-30` | 48 | 1.831,75 | Epuyén (35,9 km) | Verificar duración de 1 solo día (~100% misma jornada) y cicatriz en Sentinel-2. |
| **Pequeño alto FRP** | `EVT-20251228-4003S-7094W-7251d5d9` | `2025-12-28` → `2025-12-28` | 3 | 438,51 | V. La Angostura (100,2 km) | Verificar 3 detecciones en 1 sola pasada con FRP máx `152,75 MW`. |
| **Fuga Volcán Villarrica** | `EVT-20240110-3942S-7192W-8496eaf1` | `2024-01-10` → `2024-02-04` | 20 | 340,70 | Cráter Villarrica (0,5 km) | Confirmar con boletín OVDAS/SERNAGEOMIN que es actividad cratérica (`type=0` falso positivo de incendio). |
| **Fuga Volcán Villarrica** | `EVT-20231219-3942S-7195W-39bf76cf` | `2023-12-19` → `2023-12-30` | 9 | 198,58 | Cráter Villarrica (0,3 km) | Idem; confirmar falso positivo `confirmed_wildfire`. |
| **Periurbano / bajo FRP** | `EVT-20260212-4114S-7127W-ddfdbf7b` | `2026-02-12` → `2026-02-13` | 2 | 4,67 | Bariloche (2,8 km) | Verificar si es quema/basural/fuente urbana a 2,8 km de Bariloche (clasificado `confirmed_wildfire` con solo 2 det.). |
| **Periurbano / bajo FRP** | `EVT-20260104-4250S-7147W-b1028a1c` | `2026-01-04` → `2026-01-04` | 2 | 10,41 | Cholila (2,3 km) | Verificar posible anomalía urbana/rural (clasificado `probable_wildfire`). |
| **Artefacto bucket 10 min** | `EVT-20250126-4292S-7095W-7300c676` | `2025-01-26` → `2025-01-26` | 9 | 336,10 | Esquel (29,7 km) | Verificar si corresponde a 1 sola pasada satelital dividida en frontera de 10 min o incendio real de estepa. |
| **Detección única (alto FRP)** | `EVT-20250301-4195S-7148W-541f271a` (u otra `single` con FRP > 50 MW) | — | 1 | — | — | Confirmar tasa de incendios reales fugaces entre `single_detection_unconfirmed`. |
| **Piloto multisensor** | `EVT-20250216-4308S-7131W-22f62b78` | `2025-02-16` → `2025-02-26` | 797 | 24.621,79 | Esquel / PN Los Alerces | Contrastar corroboración 4-sensores contra parte oficial y dNBR. |
| **Piloto multisensor (`type=2`)** | `EVT-20250220-4291S-7162W-d2f8caca` | `2025-02-20` → `2025-02-24` | 4 | 175,70 | Villa Futalaufquen | Verificar en campo/Sentinel-2 si las 4 detecciones MODIS `type=2` coinciden con frente real de `EVT-20250220-4291S-7161W-b175b998` o con infraestructura. |
| **Frontera oeste `-72°W`** | `EVT-20241030-4302S-7208W-b785ad24` | `2024-10-30` → `2024-10-30` | 2 | — | Futaleufú (Chile) | Verificar en Sentinel-2/CONAF en zona UTM 18S. |

---

## 4. Procedimiento Paso a Paso de Validación Manual

1. **Preparación espacial:** Exportar los centroides y las uniones de huellas (sin Convex Hull) de los 16 eventos a GeoJSON/GPKG en `EPSG:4326`.
2. **Consulta de partes oficiales (SNMF / APN / CONAF / OVDAS):**
   - Buscar coincidencia por departamento/parque nacional y ventana `[first_seen - 3 días, last_seen + 3 días]`.
   - Registrar: `official_incident_id`, `source_agency`, `reported_cause`, `reported_burned_ha`, `start_date`, `containment_date`.
3. **Verificación óptica Sentinel-2 L2A (Copernicus Browser / Google Earth Engine):**
   - Seleccionar imagen **pre-fuego** libre de nubes (`<= 30 días` antes de `first_seen`) e imagen **post-fuego** libre de nubes (`<= 30 días` después de `last_seen`).
   - Calcular $\text{NBR} = (\text{B8A} - \text{B12}) / (\text{B8A} + \text{B12})$ y $\Delta\text{NBR} = \text{NBR}_{\text{pre}} - \text{NBR}_{\text{post}}$.
   - Inspeccionar visualmente falso color SWIR (`B12-B8A-B4`) para confirmar cicatriz o humo activo y descartar nubes, agua o techos industriales/volcán.
   - Vectorizar cicatriz ($\Delta\text{NBR} \ge 0.10$ / $0.27$) dentro de un buffer de 5 km alrededor de las detecciones y registrar `s2_burned_area_ha`.
4. **Dictamen por evento en matriz estructurada:** Asignar etiquetas independientes para cada una de las 5 dimensiones de la Sección 2 (`confirmed_wildfire_external`, `volcanic`, `urban_industrial`, `agricultural_burn`, `false_positive`, `cloud_occluded_unverifiable`).

---

## 5. Métricas que NO Pueden Calcularse sin Ground Truth

Sin completar este protocolo sobre una muestra probabilística o censo etiquetado independientemente:
- **No es científicamente válido calcular** *precision*, *recall*, *F1-score*, *accuracy*, tasa de falsos positivos (FPR) ni tasa de omisión de Phase 1.
- Toda afirmación actual sobre "54 incendios reales recuperados" debe reformularse como **"54 clusters térmicos de <50 detecciones retenidos para verificación"** hasta que exista etiquetado externo.
