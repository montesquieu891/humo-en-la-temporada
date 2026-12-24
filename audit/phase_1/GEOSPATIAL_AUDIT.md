# Auditoría Geoespacial — HUMO Phase 1 (`GEOSPATIAL_AUDIT.md`)

**Alcance:** Sistemas de referencia (CRS), transformaciones proyectivas, métricas de distancia, construcción y validez de geometrías, consistencia PostGIS ↔ GeoParquet y semántica de `thermal_envelope_geom`.  
**Evidencia primaria:** [`humo_platform/engine/geo.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/geo.py), [`humo_platform/storage/geoparquet.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/storage/geoparquet.py), [`humo_platform/models/orm.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/models/orm.py), [`migrations/001_init_postgis.sql`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/migrations/001_init_postgis.sql), y salidas reproducibles en [`geospatial_audit.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/geospatial_audit.json) y [`geospatial_envelope_discrepancies.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/outputs/geospatial_envelope_discrepancies.csv).

---

## 1. Sistemas de Referencia (CRS) y Transformaciones

| Capa / Operación | CRS Declarado / Usado | Implementación | Evaluación |
|---|---|---|---|
| Ingesta FIRMS | `EPSG:4326` (WGS84 lat/lon) | [`normalizer.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/ingestion/normalizer.py#L100-L101) | Correcto para FIRMS estándar. |
| Almacenamiento PostGIS | `EPSG:4326` (`GEOMETRY(Point/Polygon, 4326)`) | [`001_init_postgis.sql`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/migrations/001_init_postgis.sql#L34-L92) | Correcto. |
| Exportación GeoParquet 1.1 | `EPSG:4326` | [`geoparquet.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/storage/geoparquet.py#L52-L64) | Correcto. |
| Proyección métrica de huellas | `EPSG:32719` (UTM Zona 19S, fija) | [`geo.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/geo.py#L14-L16) | **Limitado / Frágil:** Hardcodeado a UTM 19S (`-72°W` a `-66°W`). |

### Hallazgos sobre UTM 19S fija
1. **Cruce del meridiano `-72.0°W` (UTM 18S ↔ 19S):** El bbox por defecto (`-72.3,-43.4,-70.5,-39.4`) incluye franja al oeste de `-72.0°W` (que pertenece a **UTM Zona 18S / `EPSG:32718`**). En `v1.0.0` existen **8 detecciones** y **7 eventos** con `centroid_lon < -72.0°W`. Por estar a menos de `0.3°` del meridiano límite, la diferencia relativa de área entre `EPSG:32719` y `EPSG:32718` en esos 7 eventos es despreciable (`0.0159%` a `0.0575%`, ver `geospatial_audit.json`).
2. **Falta de portabilidad geográfica:** Si HUMO se extiende fuera de Patagonia (norte de Argentina, Chile central, o cualquier otra región), `EPSG:32719` introduce distorsión proyectiva severa (o falla en latitudes polares/antimeridiano). Incluso en simulaciones en California (`40°N, -120°W`) o Australia (`-35°S, 148°E`), un círculo de radio `0.5 km` (`π·0.5² = 0.7854 km²`) resulta en `0.7804 km²` (`-0.64%` solo por `quad_segs=8`, y con distorsión de escala creciente lejos del meridiano central `-69°W`).

---

## 2. Cálculo de Distancias

- **Implementación:** [`haversine_km`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/geo.py#L44-L48) y [`haversine_min_vec`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/geo.py#L51-L58) sobre esfera de radio `EARTH_RADIUS_KM = 6371.0 km`.
- **Comparación contra elipsoide WGS84 (`pyproj.Geod`):**
  - `0.5 km` N-S: Haversine `0.50000 km` vs WGS84 `0.49950 km` (`+0.1008%`).
  - `3.5 km` N-S: Haversine `3.50000 km` vs WGS84 `3.49647 km` (`+0.1010%`).
  - `3.5 km` E-W (a `-42.5°`): Haversine `3.50000 km` vs WGS84 `3.50928 km` (`-0.2646%`).
  - `100 km` N-S: Haversine `100.07543 km` vs WGS84 `99.97383 km` (`+0.1016%`).
- **Dictamen sobre distancias:** En Patagonia, el error esférico frente al elipsoide WGS84 es inferior a `0.3%` (~9 m en el umbral de `3.5 km`), aceptable para asociación espacio-temporal. No hay mezcla de unidades grados/metros.

---

## 3. Falla Crítica: Contradicción entre `thermal_envelope_geom` y `thermal_envelope_km2` (`AUD-002`)

En [`ADR.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/platform/ADR.md#L15-L17) (ADR-004) se afirma que el sistema calcula la unión de huellas *"en lugar de usar un convex hull inflado como área"*. Sin embargo, [`compute_thermal_envelope()`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/geo.py#L89-L95) contiene un fallback contradictorio:

```python
    merged_utm = unary_union(utm_buffers)
    if merged_utm.geom_type == "MultiPolygon":
        ...
        hull_utm = MultiPoint(pts_utm).convex_hull.buffer(avg_r_m, quad_segs=8)
        area_km2 = merged_utm.area / 1_000_000.0  # Report actual union footprint area, not inflated hull!
        poly_wgs84 = shapely_transform(hull_utm, _proj_wgs84)
```

Cuando las huellas circulares no se solapan (`MultiPolygon`), el sistema:
1. **Reemplaza la geometría almacenada** (`thermal_envelope_geom` en PostGIS y `geometry` en `fire_events.parquet`) por un **Convex Hull inflado** que cubre vastas zonas no quemadas ni detectadas entre focos disjuntos.
2. **Reporta en `thermal_envelope_km2` el área de la unión original (`merged_utm.area`)**, generando una inconsistencia directa entre la geometría exportada/consultada y el atributo numérico de superficie.

### Impacto cuantificado en `v1.0.0` (158 eventos)

- **20 eventos canónicos no fusionados (12,66% del total)** activaron el fallback `MultiPolygon → ConvexHull`, más **6 eventos con estado `merged`** (cuyas detecciones ya fueron reasignadas al canónico en `event_detection_links`) que también presentan `inflation_ratio > 1.05×`, totalizando **26 eventos** con geometría inflada respecto a `thermal_envelope_km2` (mediana entre los 20 canónicos: `1,728×`; máximo global: `5,864×` en `EVT-20260107-4265S-7170W-e3dfb45c`).

| `event_id` | Detecciones | `thermal_envelope_km2` (reportado) | Área real polígono almacenado (UTM 19S km²) | Área geodésica WGS84 (km²) | Ratio de inflación |
|---|---:|---:|---:|---:|---:|
| `EVT-20260107-4265S-7170W-e3dfb45c` (merged) | 4 | 1.8387 | 10.7816 | 10.7772 | **5.864×** |
| `EVT-20251126-4116S-7132W-e680c379` | 4 | 1.2758 | 4.0928 | 4.0922 | **3.208×** |
| `EVT-20260106-4216S-7157W-60b2ae8a` (merged) | 2 | 0.8779 | 2.6361 | 2.6353 | **3.003×** |
| `EVT-20241209-4117S-7136W-d4335a75` | 4 | 1.1330 | 3.2002 | 3.1997 | **2.824×** |
| `EVT-20260212-4114S-7127W-ddfdbf7b` | 2 | 0.8779 | 2.0689 | 2.0687 | **2.357×** |
| `EVT-20250131-4187S-7156W-4940d10a` (El Bolsón) | 335 | 34.1549 | 74.3735 | 74.3510 | **2.178×** |
| `EVT-20260104-4270S-7190W-0b5a1b37` (Cholila/Alerces) | 4.991 | 518.2855 | 1.121.8370 | 1.121.4556 | **2.165×** |
| `EVT-20240126-4280S-7161W-58df10a5` (Futalaufquen) | 721 | 76.0769 | 158.1364 | 158.0961 | **2.079×** |
| `EVT-20260105-4213S-7153W-af236d9d` (Epuyén) | 3.456 | 384.2758 | 758.1734 | 758.0268 | **1.973×** |
| `EVT-20250216-4307S-7131W-e63311f6` (Esquel) | 229 | 34.7810 | 66.4071 | 66.4062 | **1.909×** |

Si un usuario o un futuro servicio SIG consulta `ST_Area(thermal_envelope_geom::geography) / 1e6` en PostGIS o abre `fire_events.parquet` en QGIS, observará **1.121,8 km²** para Cholila cuando la tabla declara **518,3 km²** (diferencia de `+603,5 km²`).  
*Nota técnica:* La solución limpia en PostGIS/GeoParquet es permitir `MultiPolygon` (o `GeometryCollection` / `ST_Multi`) en la columna `thermal_envelope_geom` en lugar de forzar `Polygon` y rellenar el vacío con un Convex Hull.

---

## 4. Inflación Sistemática del Buffer por Piso `0.375 km` (`AUD-002b`)

En [`normalizer.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/ingestion/normalizer.py#L133), el radio equivalente de huella se calcula correctamente como:
`footprint_radius_km = 0.5 * math.sqrt(scan_km * track_km)` (semiancho: `0.1875 km` para VIIRS nadir `0.375 × 0.375 km`).

Sin embargo, [`geo.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/geo.py#L85) impone un piso:
```python
r_m = max(radius_km, 0.375) * 1000.0
```
Esto confunde el **diámetro nominal** del píxel VIIRS (`0.375 km`) con su **radio** (`0.1875 km`):
- **17.267 de 17.672 detecciones (`97,71%`)** en `v1.0.0` tienen `footprint_radius_km < 0.375` y ven su radio sobrescrito a `0.375 km`.
- Para 1 píxel VIIRS nadir (`0.375 × 0.375 km = 0.1406 km²`, círculo equivalente `0.1104 km²`), el sistema genera un polígono de **`0.4390 km²`**: una inflación de **3,12× respecto al píxel real** (y **3,97×** respecto al círculo sin piso). Todo evento de 1 detección en `v1.0.0` aparece con `0.4390 km²` (43,9 ha) en lugar de ~14 ha.

---

## 5. Centroides, Antimeridiano y Límites Geográficos

1. **Centroide aritmético simple (`np.mean(lat), np.mean(lon)`):** En [`associator.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/associator.py#L256-L257), el centroide del evento es la media aritmética no ponderada de las coordenadas de las detecciones activas. Esto:
   - Se sesga hacia las zonas con más sobrepasos repetidos o detecciones múltiples, en lugar de representar el centro geométrico de `thermal_envelope_geom`.
   - **Colapsa completamente en el antimeridiano (`±180°`):** En el experimento J (`-17.0°, 179.99°` y `-17.0°, -179.99°`, separadas `2.127 km`), `haversine_km` las asocia correctamente en 1 evento, pero `centroid_lon` resulta **`0.0°`** (en el océano Atlántico frente a África, a ~180° de distancia) y `compute_thermal_envelope` proyecta a UTM 19S con distorsión extrema.
2. **Borde del AOI:** Volcán Villarrica (`-39.420°, -71.939°`) se ubica a apenas `~2.2 km` del límite norte del bbox por defecto (`-39.4°S`), por lo que la mitad norte del edificio volcánico queda truncada fuera del AOI.

---

## 6. Validez Topológica, GeoParquet y Paridad PostGIS

| Aspecto | Resultado Verificado | Fuente |
|---|---|---|
| Validez topológica (`ST_IsValid` / Shapely) | **158/158** polígonos válidos, **0** vacíos, **158/158** `Polygon` | `geospatial_audit.json` |
| Paridad `fire_events.parquet` vs PostGIS `humo_postgis` | **158/158** eventos coinciden con diferencia máxima `0.0 km²`; `ST_IsValid` 100% `True` | `geospatial_audit.json` |
| GeoParquet 1.1 metadata | `version: "1.1.0"`, `primary_column: "geometry"` (`EPSG:4326`) | `geospatial_audit.json` |
| `covering` bbox en GeoParquet | `has_covering_bbox: false` (sin `write_covering_bbox=True`, degrada lecturas espaciales parciales) | `geoparquet.py` |
| `centroid_geom` en GeoParquet | Omitida como columna geométrica (solo quedan floats `centroid_lat`, `centroid_lon`) | `geoparquet.py` |
| Índices GiST en SQLAlchemy `init_schema()` | [`orm.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/models/orm.py#L18-L19) declara `spatial_index=False` y no crea los `CREATE INDEX ... USING GIST` de `001_init_postgis.sql`; solo existen si la BD se inicializó vía Docker entrypoint SQL. | `orm.py` vs `001_init_postgis.sql` |

---

## 7. Auditoría de `geometry_semantics = "thermal_detection_envelope_not_burned_area"`

- **Consistencia de etiquetado:** La cadena `"thermal_detection_envelope_not_burned_area"` se propaga de manera consistente en `domain.py`, `orm.py`, `001_init_postgis.sql`, `associator.py`, `geoparquet.py`, `manifest.json`, `repository.py` (`explain_event`), `VALIDATION_REPORT.md` y `ADR.md`.
- **Reserva crítica:** Aunque la etiqueta nominal advierte correctamente que la envolvente *no es área quemada*, el fallback a Convex Hull en `geo.py:89-94` provoca que la geometría almacenada **ni siquiera sea la envolvente de detecciones térmicas**, sino un polígono convexo sintético que incluye grandes áreas sin detección térmica alguna (hasta `5.86×` el área de la envolvente real en `v1.0.0`). Ninguna visualización ni producto público debe renderizar `thermal_envelope_geom` sin advertir esta distorsión o corregir el tipo a `MultiPolygon`.
