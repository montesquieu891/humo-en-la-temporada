# Arquitectura Técnica — HUMO Phase 1.1 (Data Foundation & Fire Detection Engine)

**Versión del motor:** `1.1.0` (actualización controlada sobre `1.0.0`)  
**Alcance:** Exclusivamente Fase 1 / 1.1 (*Data Foundation* + *Fire Detection Engine*). No incluye frontend, dashboard, modelos predictivos, motor de humo, sistema comercial ni alertas a usuarios finales.

---

## 1. Principios de Diseño

1. **Motor basado en evidencia, no en interfaz:** Cada evento de incendio conserva trazabilidad completa hacia las observaciones satelitales que lo originaron, su linaje de fusiones y sus banderas explícitas de incertidumbre.
2. **Idempotencia estricta y equivalencia incremental:** Re-ingestar un rango ya procesado produce `0` inserciones nuevas y los mismos `event_id`. Procesar detecciones en lotes diarios produce los mismos eventos que procesarlas en un único lote histórico.
3. **Aislamiento total del código histórico:** Los análisis originales (`src/`, `firms_backfill.py`, `data/raw/`, `data/processed/`, `docs/*.md`) permanecen intactos y solo se leen en modo *read-only* durante la reconstrucción histórica.

---

## 2. Diagrama de Componentes

```text
[NASA FIRMS API (VIIRS SNPP / NOAA-20 / NOAA-21 / MODIS)]   [CSVs históricos read-only]
                        │                                                 │
                        ▼                                                 ▼
      FirmsClient (ventanas ≤5d, reintentos tenacity, redacción de secretos)
                        │
                        ▼
      Normalizer (VIIRS/MODIS -> DetectionRecord, alias canónicos, área equivalente sqrt(scan*track/pi), confianza por sensor)
                        │
                        ▼
      Deduplicator (UID SHA-256 + matching bipartito 1:1 simétrico NRT<->SP + detección de correcciones)
                        │
                        ▼
      Spatiotemporal Associator (gating por detección <=120h, cierre transitivo, reconciliación tardía, MultiPolygon)
                        │
                        ▼
      Evidence Classifier (persistencia térmica vs atribución semántica + compuerta externa + catálogo volcánico)
                        │
           ┌────────────┴────────────┐
           ▼                         ▼
   PostgreSQL + PostGIS       GeoParquet 1.1 + manifest.json
   (6 tablas, GiST nativo)    (data/platform/derived/v1.1.0/, content_sha256)
```

---

## 3. Estructura del Paquete

- [`humo_platform/config.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/config.py): Configuración centralizada con `pydantic-settings` (`HUMO_*` y `FIRMS_KEY`).
- [`humo_platform/logging_utils.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/logging_utils.py): Logs JSON estructurados con redacción automática de `FIRMS_KEY` y credenciales de base de datos.
- [`humo_platform/ingestion/`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/ingestion/firms_client.py): `firms_client.py`, `normalizer.py`, `deduplicator.py`.
- [`humo_platform/engine/`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/associator.py): `geo.py`, `associator.py`, `classifier.py`, `comparison.py`.
- [`humo_platform/storage/`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/storage/repository.py): `repository.py` (PostgreSQL+PostGIS / SQLite) y `geoparquet.py`.
- [`humo_platform/pipeline.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/pipeline.py) & [`cli.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/cli.py): Orquestación y CLI (`humo-engine`).
- [`migrations/001_init_postgis.sql`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/migrations/001_init_postgis.sql): DDL PostGIS de 6 tablas con índices `GIST`.
- [`Dockerfile`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/Dockerfile) & [`docker-compose.yml`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docker-compose.yml): Contenedorización con `postgis/postgis:16-3.4` y `humo-engine`.
