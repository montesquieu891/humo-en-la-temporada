# Modelo de datos territorial — propuesta conceptual

**Estado:** propuesta. El DDL es ilustrativo: **no es una migración y no debe ejecutarse**.
**Compatibilidad:** extiende el esquema de [DATA_MODEL.md](../../platform/DATA_MODEL.md) sin alterar `detections`, `fire_events` ni `external_evidence`. Conserva los nombres de tabla previstos en [PHASE_04.md](../../roadmap/phases/PHASE_04.md) §11 y agrega los que faltan.

## 1. Principios

1. **El territorio describe, no clasifica.** Ninguna tabla territorial escribe en `fire_events.evidence_tier`.
2. **Tres hechos separados:** qué dice la fuente, qué relación geométrica se calculó y qué se interpreta. No se mezclan en un mismo campo.
3. **Todo dato tiene tiempo.** Una capa de 2026 no prueba el estado del terreno en 2024.
4. **La ausencia es un valor.** "No hay vertedero cerca" y "la capa no cubre esta zona" se registran distinto.
5. **La fuente original se conserva** sin modificar; las correcciones son capas derivadas.

## 2. Vista general

```mermaid
erDiagram
    territorial_layers_meta ||--o{ territorial_thermal_sites : versiona
    territorial_layers_meta ||--o{ territorial_protected_areas : versiona
    territorial_layers_meta ||--o{ territorial_localities : versiona
    territorial_layers_meta ||--o{ territorial_roads : versiona
    territorial_layers_meta ||--o{ territorial_energy_infra : versiona
    territorial_layers_meta ||--o{ territorial_admin_units : versiona
    territorial_layers_meta ||--o{ territorial_raster_assets : versiona
    fire_events ||--o{ event_territorial_exposure : tiene
    detections ||--o{ detection_territorial_context : tiene
    territorial_context_runs ||--o{ event_territorial_exposure : produce
    territorial_context_runs ||--o{ detection_territorial_context : produce
    fire_events ||--o{ external_evidence : "confirma o refuta"
```

`external_evidence` queda como única vía de confirmación. No tiene relación directa con las tablas territoriales, a propósito.

## 3. Tablas

### 3.1 `territorial_layers_meta`: una fila por versión de capa

| Campo | Tipo | Contenido |
|---|---|---|
| `layer_version_id` | TEXT PK | `<capa>@<fecha de corte>#<hash corto>` |
| `layer_key` | TEXT | Identificador estable, por ejemplo `ign_vertedero` |
| `source_agency`, `source_url`, `source_layer_name` | TEXT | Origen exacto |
| `license_id`, `license_text`, `license_status` | TEXT | `license_status`: `clear`, `ambiguous`, `undeclared`, `restricted` |
| `redistribution_allowed`, `commercial_allowed` | BOOLEAN | Nulo cuando no está aclarado |
| `reference_date_start`, `reference_date_end` | DATE | Período que la capa **representa**, no el de descarga |
| `retrieved_at_utc` | TIMESTAMPTZ | Momento de descarga |
| `source_crs`, `stored_crs` | INTEGER | EPSG |
| `nominal_scale`, `positional_uncertainty_m` | TEXT, REAL | Nulo si la fuente no lo declara; no inventar |
| `expected_count`, `retrieved_count` | BIGINT | Control de truncamiento |
| `coverage_geom` | MULTIPOLYGON | Zona donde la capa afirma tener datos |
| `coverage_status` | TEXT | `complete`, `partial`, `unknown` |
| `thematic_accuracy` | JSONB | Métrica, valor, ámbito y cita, o nulo |
| `raw_sha256`, `content_sha256` | TEXT | Archivo original y contenido normalizado |
| `epistemic_level` | TEXT | Taxonomía de la gobernanza |
| `verification_level` | TEXT | V, P o S del catálogo |
| `supersedes` | TEXT FK | Versión anterior |

Incluye los 10 campos obligatorios de [SCIENTIFIC_GOVERNANCE.md](../../roadmap/SCIENTIFIC_GOVERNANCE.md) §2, directamente o por medio del registro del indicador (§6).

### 3.2 Campos comunes de las capas vectoriales

`feature_uid` (PK, determinístico), `layer_version_id` (FK), `source_feature_id`, `name`, `geom` (EPSG:4326 con índice GiST), `valid_from`, `valid_to`, `valid_time_basis`, `geom_was_repaired`, `source_attributes` (JSONB, atributos originales).

`valid_time_basis` indica de dónde sale la vigencia:

| Valor | Significado |
|---|---|
| `declared` | La fuente da la fecha |
| `document` | Surge de una norma o documento citado |
| `inferred` | Deducida por HUMO, con nota |
| `unknown` | Sin fecha. Es el caso esperable de la mayoría |

### 3.3 Tablas temáticas

| Tabla | Geometría | Atributos propios |
|---|---|---|
| `territorial_thermal_sites` | Polígono; punto si no hay más | `site_type`, `operational_status`, `emission_basis`, `site_group_id`, `review_status` |
| `territorial_protected_areas` | Multipolígono | `category`, `iucn_category`, `jurisdiction_level`, `managing_authority`, `legal_instrument`, `overlaps_with` |
| `territorial_localities` | Punto y polígono | `indec_code`, `locality_type`, `population`, `population_year`, `population_source` |
| `territorial_roads` | Multilínea | `network_level`, `route_code`, `surface`, `road_status` |
| `territorial_energy_infra` | Línea o punto | `infra_type`, `voltage_kv`, `technology`, `operator`, `is_thermal_emitter` |
| `territorial_admin_units` | Multipolígono | `unit_type`, `indec_code`, `parent_uid`, `fire_authority`, `fire_authority_basis` |
| `territorial_raster_assets` | Huella del archivo | `asset_uri`, `variable`, `resolution_m`, `nodata`, `class_table` |

**Sobre `territorial_thermal_sites`:**

- `site_type`: `landfill`, `waste_transfer`, `industrial`, `quarry`, `power_thermal`, `gas_flare`, `volcano`, `other`.
- `emission_basis` separa la función del sitio de su emisión: `documented_emission` (hay evidencia de calor o fuego), `land_use_only` (solo se sabe qué es) y `satellite_recurrence` (solo hay detecciones repetidas). Una cantera entra como `land_use_only`.
- `site_group_id` agrupa los polígonos de IGN y OSM que representan el mismo predio. **Ambas geometrías se guardan**; no se elige una en silencio.
- Un sitio derivado solo de detecciones de HUMO lleva `satellite_recurrence` y no puede usarse para validar HUMO: sería circular.

El catálogo volcánico de [reference_sources.py](../../../humo_platform/engine/reference_sources.py) no se migra en esta fase. Se puede cargar una copia en esta tabla para consultas, con el motor como referencia.

## 4. Relaciones con eventos y detecciones

### 4.1 `territorial_context_runs`

Una fila por corrida: `context_run_id`, `engine_version` (de los eventos), `context_method_version`, `config_hash`, lista exacta de `layer_version_id` usadas, `created_at_utc`.

Permite recalcular con capas nuevas sin borrar lo anterior y saber por qué cambió un resultado.

### 4.2 `event_territorial_exposure`

Una fila por evento, elemento y tipo de relación.

```sql
-- ILUSTRATIVO. No ejecutar: no es una migración.
CREATE TABLE event_territorial_exposure (
    context_run_id        TEXT NOT NULL,
    event_id              TEXT NOT NULL,
    feature_uid           TEXT NOT NULL,
    relation_type         TEXT NOT NULL CHECK (relation_type IN
                            ('proximity', 'intersection', 'containment')),
    event_geometry_basis  TEXT NOT NULL CHECK (event_geometry_basis IN
                            ('thermal_envelope', 'centroid', 'verified_perimeter')),
    distance_m            DOUBLE PRECISION,
    distance_min_m        DOUBLE PRECISION,
    distance_max_m        DOUBLE PRECISION,
    overlap_fraction      DOUBLE PRECISION,
    temporal_validity     TEXT NOT NULL CHECK (temporal_validity IN
                            ('valid_at_event', 'layer_older', 'layer_newer', 'unknown')),
    epistemic_level       TEXT NOT NULL DEFAULT 'inference',
    uncertainty_flags     JSONB NOT NULL,
    PRIMARY KEY (context_run_id, event_id, feature_uid,
                 relation_type, event_geometry_basis)
);
```

- `distance_min_m` y `distance_max_m` propagan la incertidumbre de posición.
- `event_geometry_basis = verified_perimeter` queda reservado para Phase 3.
- **No hay valor `causality`.** Es deliberado: no es una relación espacial.
- `temporal_validity = layer_newer` cubre el caso real del polígono OSM de Bariloche, creado en agosto de 2026 y cruzado con eventos de 2024.
- Los eventos `merged` tienen geometría vacía y se excluyen. La relación se registra sobre el canónico.

### 4.3 `detection_territorial_context`

Misma lógica a nivel de detección, con `footprint_overlap_fraction` según `footprint_radius_km`. Se calcula solo para sitios térmicos y cobertura del suelo, porque para el resto alcanza el evento.

### 4.4 Ausencia de relación

Se registra por evento y capa en una tabla resumen (`event_layer_coverage`) con tres estados: `checked_none_found`, `outside_coverage` y `layer_unavailable`. Así, "sin vertederos cerca" nunca se confunde con "no se sabe".

## 5. Capas vectoriales y ráster

| Tipo | Almacenamiento | Motivo |
|---|---|---|
| Vectoriales de consulta | PostGIS con GiST | Cruces interactivos |
| Vectoriales versionadas | GeoParquet, un archivo por versión | Archivo inmutable y reproducible |
| Ráster | COG con metadatos STAC; solo el catálogo en la base | RM-009 descarta rásters dentro de PostgreSQL |
| Resúmenes de ráster por evento | Tabla `event_landcover_summary` | Resultado pequeño y consultable |

`event_landcover_summary`: `context_run_id`, `event_id`, `layer_version_id`, `class_code`, `pixel_count`, `fraction`, `valid_fraction`, `reference_year`, `years_before_event`.

**Regla temporal:** usar el estado **anterior** al evento. Una cobertura posterior puede registrar la cicatriz y describir el efecto como si fuera la condición previa.

## 6. Indicadores derivados

Todos llevan ficha con los 10 campos de la gobernanza. Nivel máximo: `inference` o `estimate`.

| Indicador | Definición | Unidad | Nivel | No significa |
|---|---|---|---|---|
| `thermal_site_overlap` | Fracción de la envolvente dentro de un sitio térmico | 0–1 | `inference` | Que el sitio sea el origen |
| `thermal_site_distance` | Distancia mínima, con intervalo, y tipo de sitio | m | `inference` | Causa |
| `site_event_recurrence` | Eventos previos en el mismo sitio, por satélite y año | conteo | `inference` | Actividad del predio |
| `protected_area_fraction` | Fracción de la envolvente en cada unidad | 0–1 | `inference` | Superficie quemada |
| `landcover_composition` | Distribución de clases previas al evento | fracciones | `estimate` | Combustible consumido |
| `landcover_disagreement` | Desacuerdo entre dos productos de cobertura | 0–1 | `estimate` | Error de uno en particular |
| `terrain_profile` | Percentiles de elevación, pendiente y orientación | m, ° | `estimate` | Velocidad de propagación |
| `resident_population_near` | Población residente en distancias declaradas | personas | `estimate` | Personas afectadas o presentes |
| `linear_infra_near` | Longitud de rutas y líneas en distancias declaradas | km | `inference` | Corte o daño |
| `wui_class_share` | Fracción de clases de interfaz | 0–1 | `estimate` | Riesgo |
| `fire_authority_presumed` | Jurisdicción derivada de límites y Ley 26.815 | texto | `inference` | Determinación legal |

**Indicadores descartados por ahora:**

- Índice único de "contexto antropogénico": ocultaría qué dato lo mueve.
- Combustibilidad por clase de cobertura: sin fuente validada.
- Probabilidad de incendio forestal: es Phase 5B y requiere calibración.

## 7. Normalización y versionado

1. **Capa cruda:** archivo tal como llegó, con `raw_sha256`, URL, encabezados y fecha.
2. **Capa normalizada:** codificación UTF-8, CRS único EPSG:4326, geometrías válidas, nombres en snake_case, atributos originales preservados.
3. **Capa curada:** agrupación de sitios, revisión humana y vigencias. Cada cambio registra autor, motivo y evidencia.

**Identificadores.** `feature_uid` = SHA-256 de `layer_key` más el identificador de origen. Si la fuente no tiene identificador estable, se usa la geometría redondeada y se marca. Los `gid` y `fid` de los WFS pueden cambiar entre publicaciones, por lo que no alcanzan solos.

**Reparación de geometrías.** `ST_MakeValid` puede cambiar la forma. Se registra `geom_was_repaired` y la diferencia de área; si supera el 0,1 % (valor inicial a discutir), pasa a revisión.

**Versiones.** Se crea una versión solo si cambia `content_sha256`. Las anteriores no se borran. Las capas continuas como OSM se toman como foto con fecha.

**Separación por licencia.** Los datos ODbL se guardan en un esquema propio (`territorial_odbl`) y se cruzan por vista. Así se puede publicar o excluir ese bloque sin arrastrar el resto. Si una vista pública combinada constituye una base derivada debe definirse con asesoramiento.
