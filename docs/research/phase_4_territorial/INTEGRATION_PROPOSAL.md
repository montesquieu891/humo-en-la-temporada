# Propuesta de integración — PostGIS, GeoParquet y motor HUMO

**Estado:** diseño. No se implementó nada.
**Base:** PostgreSQL 16 con PostGIS 3.4, GeoParquet 1.1 con manifiesto y hashes, y las decisiones RM-009 y RM-010 de [DECISION_LOG.md](../../roadmap/DECISION_LOG.md).

## 1. Ubicación en la arquitectura

```mermaid
flowchart LR
    F["Fuentes: WFS, CKAN, Overpass, COG"] --> R["Crudo inmutable + SHA-256"]
    R --> N["Normalizado: EPSG:4326, UTF-8, válido"]
    N --> C["Curado: sitios agrupados, revisión humana"]
    C --> G["GeoParquet versionado"]
    G --> P["PostGIS: esquema territorial"]
    O["COG ráster + STAC"] --> X
    P --> X["Cruce territorial (lectura de eventos)"]
    E["fire_events y detections v1.1.1"] -->|solo lectura| X
    X --> T["event_territorial_exposure"]
    T --> A["API / explorador"]
    H["Persona con documento fechado"] --> V["external_evidence"]
    T -. "sugiere revisar" .-> H
```

La única flecha hacia `external_evidence` pasa por una persona con un documento. El cruce territorial no escribe allí.

## 2. Contrato con el motor

| Regla | Detalle |
|---|---|
| Lectura solamente | Phase 4 lee `fire_events` y `detections`; no las modifica |
| Sin efecto en la asociación | `base_assoc_km` y las reglas de `classifier.py` no cambian |
| Versión fija | Cada corrida declara `engine_version` y las capas usadas |
| Independencia | Si falla la capa territorial, el motor sigue funcionando |
| `nearest_locality_name` | Se conserva. La nueva distancia se publica aparte, con método declarado |

El motor calcula hoy la localidad más cercana contra 12 puntos fijos en [geo.py](../../../humo_platform/engine/geo.py). Con 50 localidades censales en el AOI, los resultados pueden diferir. Conviene informar ambos durante una transición.

## 3. PostGIS

- **Esquemas:** `territorial` (capas), `territorial_odbl` (OSM y derivados) y `territorial_ctx` (resultados).
- **Índices:** GiST en `geom`; índice funcional sobre `geom::geography` para distancias; B-tree en `layer_version_id` y vigencias.
- **Polígonos grandes:** guardar la geometría completa y una versión subdividida (`ST_Subdivide`) para acelerar cruces. La completa es la referencia.
- **Orden de cruce:** preselección con `ST_DWithin`, luego cálculo exacto.
- **Prohibido:** `ST_Simplify` en geometrías analíticas. Solo para visualización y en otra columna.

La meta de `<30 s` de `PHASE_04.md` parece razonable con 142 eventos, pero **no se midió**. La capa más pesada es la cobertura de bosque: unos 441.600 polígonos en las tres provincias. Debe probarse allí.

## 4. GeoParquet y ráster

```
data/platform/territorial/
  raw/<layer_key>/<fecha>/            archivo original + metadatos de descarga
  normalized/<layer_key>/<version>/   layer.parquet + manifest.json
  context/<context_run_id>/           resultados + manifest.json
```

- Reutilizar el criterio de `content_sha256` de [geoparquet.py](../../../humo_platform/storage/geoparquet.py), que excluye marcas de tiempo.
- Ampliar el manifiesto con licencia, fecha de referencia, conteo esperado y zona de cobertura.
- Los crudos no van a Git, como ya ocurre con `data/raw/`. Los manifiestos sí.
- **Antes de publicar un GeoParquet, revisar la licencia.** COPADE y CONAE no declaran condiciones: no redistribuir.

**Ráster.** Leer ventanas de COG remotos y guardar solo el resumen por evento. Para WorldCover ya se comprobó que se puede leer directamente desde AWS. Para reproducibilidad, conservar una copia local recortada al AOI con su hash, porque una URL remota puede cambiar.

## 5. Requisitos de los conectores

| Requisito | Caso que lo motiva |
|---|---|
| Paginar y comparar con `numberMatched` | Ambiente corta en 28.000 sin avisar |
| Probar un punto conocido por capa | Una consulta vacía parecía "sin datos" y era un problema de la consulta |
| No depender de `GetCapabilities` | El de IGN no respondió, pero `GetFeature` sí |
| Tiempos de espera, reintentos con pausa y copia local | Servicios oficiales inestables |
| Respetar límites de uso | Overpass respondió 429: usar extractos de Geofabrik |
| Mantener la verificación TLS | Transporte tiene el certificado vencido: usar otra vía, no desactivar el control |
| Detectar cambios de esquema | Los nombres de capa incluyen fechas y versiones |
| Rechazar cargas con caída brusca de registros | Evita reemplazar una capa buena por una parcial |

**Frecuencia propuesta:**

| Capa | Frecuencia | Criterio |
|---|---|---|
| OSM | Mensual, y congelada para cada análisis | Cambio continuo |
| Energía, IGN, Ambiente, INDEC | Trimestral, por comparación de hash | Cambio esporádico |
| Cobertura anual | Con cada colección nueva | Publicación anual |
| Relieve | Solo ante una edición nueva | Estático |

## 6. Presentación en API y explorador

Ejemplo de respuesta (contrato propuesto, identificadores, nivel y distancia son reales; el resto es ilustrativo):

```json
{
  "event_id": "EVT-20241231-4117S-7135W-242f3664",
  "evidence_tier": "suspected_wildfire",
  "territorial_context": {
    "epistemic_level": "inference",
    "thermal_sites": [{
      "name": "Vertedero Municipal",
      "site_type": "landfill",
      "relation": "intersection",
      "centroid_distance_m": 0,
      "sources": [
        {"id": "OSM relation/21293877", "temporal_validity": "layer_newer"},
        {"id": "IGN gid 647", "temporal_validity": "layer_older"}
      ],
      "statement": "La envolvente térmica se superpone con un vertedero mapeado. No establece origen ni tipo de fuego."
    }],
    "not_evaluated": ["distribucion_electrica", "combustibles"]
  }
}
```

- `statement` se arma con las redacciones permitidas de [SPATIAL_ANALYSIS_METHODS.md](SPATIAL_ANALYSIS_METHODS.md) §1.
- `not_evaluated` se muestra siempre.
- La interfaz no debe usar un ícono de "falsa alarma" por contexto territorial.

## 7. Conexión con otras fases

| Fase | Phase 4 entrega | Phase 4 recibe |
|---|---|---|
| 1.x | Contexto para revisión humana | Eventos y detecciones |
| 1.3 | Lista de eventos coincidentes con sitios, para buscar evidencia | Etiquetas auditadas |
| 2 | Localidades y relieve | Humo, para exposición real |
| 3 | Cobertura previa y límites | Perímetros, que reemplazan la envolvente |
| 5 | Covariables versionadas | — |
| 6A | Capas para medir pérdida | — |
| 7 | Contrato de contexto | Requisitos de visualización |
| 8 | Reglas de licencia por capa | Activos privados, en un esquema aparte |

**Punto que excede a Phase 4:** `phenomenon_label` no admite fenómenos mixtos, como residuos que pasan a pastizal. Resolverlo corresponde al modelo de evidencia de Phase 1.3.
