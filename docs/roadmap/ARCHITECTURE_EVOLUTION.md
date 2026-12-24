# Evolución de Arquitectura — HUMO (`ARCHITECTURE_EVOLUTION.md`)

**Principio:** Evolucionar sin complejidad prematura. Cada componente tecnológico se adopta únicamente cuando el volumen, frecuencia o tipo de dato lo justifica.

---

## 1. Separación Estricta en 7 Capas de Datos

```mermaid
flowchart LR
    L1["1. Datos Originales (Inmutables: FIRMS CSV, WRF NetCDF, S2 L2A)"] --> L2["2. Datos Normalizados (detections, grillas calibradas)"]
    L2 --> L3["3. Datos Derivados (fire_events, dNBR COG, plumas)"]
    L3 --> L4["4. Resultados Científicos (exposición, riesgo, impacto)"]
    L3 --> L5["5. Evidencia de Validación (ground truth SNMF/APN/METAR)"]
    L6["6. Configuración y Versionado (config_hash, engine_version, manifest.json)"] --> L2
    L6 --> L3
    L6 --> L4
    L4 --> L7["7. Presentación (FastAPI + Tiles + Next.js/MapLibre)"]
    L5 --> L7
```

---

## 2. Selección Tecnológica Justificada por Etapa

| Capa / Necesidad | Tecnología elegida | Justificación técnica y económica | Qué NO se adopta (y por qué) |
|---|---|---|---|
| **Core analítico y ETL** (Fases 1–6) | **Python 3.13** (`pandas`, `geopandas`, `shapely`, `scipy`, `pyproj`) | Ecosistema maduro ya instalado; suficiente para decenas de miles de detecciones/día sin overhead distribuido. | Spark / Dask distribuido (sobreingeniería para <10⁶ filas/año). |
| **Registro operativo espacial** (Fases 1–9) | **PostgreSQL 16 + PostGIS 3.4** | Transaccionalidad ACID, índices `GiST`, consultas `ST_DWithin` / `ST_Intersects` y generación nativa de MVT (`ST_AsMVT`). | Bases NoSQL sin soporte topológico estricto. |
| **Snapshots analíticos vectoriales** (Fases 1–9) | **GeoParquet 1.1** + `manifest.json` | Lectura columnar rápida, portada directa a DuckDB/QGIS/Python y verificación determinista `content_sha256`. | Shapefiles (límite 2 GB, truncamiento de columnas, sin TZ). |
| **Rasters ópticos y severidad** (Fase 3) | **COG (Cloud Optimized GeoTIFF) + catálogo STAC** | Lectura por rango HTTP sin descargar escenas completas de Sentinel-2 (~800 MB/escena); estándar interoperable. | Almacenar rasters dentro de PostgreSQL (`raster2pgsql` infla backups). |
| **Campos atmosféricos 3D/4D** (Fase 2) | **Zarr / NetCDF4 (`xarray`)** | Solo para series temporales grilladas multidimensionales (WRF-SMN 4 km horario, CAMS, ERA5) donde el *slicing* por tiempo/nivel/bbox es indispensable. | Zarr para vectores tabulares (usar GeoParquet). |
| **Backend API** (Fases 7–8) | **FastAPI** (Python) | Tipado Pydantic v2 compartido directamente con `humo_platform/models/domain.py`; latencia baja y OpenAPI automático. | Microservicios separados en Go/Node (duplicarían modelos científicos). |
| **Frontend y mapas** (Fases 7–8) | **Next.js + TypeScript + MapLibre GL JS** | Renderizado vectorial fluido (MVT) y capas COG/raster sin licencias propietarias (Mapbox billing). | Leaflet puro para grandes volúmenes vectoriales o soluciones SaaS cerradas. |
| **Despliegue y automatización** (Fases 1–9) | **Docker Compose** + **GitHub Actions / cron** | Bajo costo (< USD 20–50/mes en fase piloto), reproducible localmente y en VPS/cloud estándar. | Kubernetes / Kafka (complejidad operativa injustificada hasta >10⁵ usuarios o ingestas en streaming continuo). |

---

## 3. Contrato de Trazabilidad End-to-End

Todo dato servido por la API (Fase 7+) debe incluir: `engine_version`, `dataset_version`, `config_hash`, `epistemic_level`, `external_confirmation_status` y referencia trazable hacia `event_id` → `event_detection_links` → `detection_uid` → `raw_file_or_url`.
