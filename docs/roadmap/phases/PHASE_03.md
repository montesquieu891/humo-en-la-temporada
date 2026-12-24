# Phase 3 — Burn Assessment

| Gate | Estado objetivo | Criterio clave |
|---|---|---|
| **Engineering Gate** | Bloqueante | Pipeline reproducible STAC → COG (dNBR/RdNBR) + polígonos vectorizados en PostGIS. |
| **Scientific Gate** | **Crítico / Bloqueante** | Superar *Kill-Test S2* (`error superficie <= 15%`, `IoU >= 0,75` vs perímetros oficiales). |
| **Product Gate** | Requerido | Validación de utilidad con APN / aseguradoras (`C2`). |

---

## 1. Objetivo
Cuantificar superficie quemada real (hectáreas) y severidad ecológica mediante imágenes satelitales ópticas/radar (Sentinel-2 dNBR/RdNBR, MODIS MCD64A1, Sentinel-1/SAOCOM) y perímetros oficiales.

## 2. Problema que resuelve
Las detecciones FIRMS y `thermal_envelope_km2` miden anomalías térmicas puntuales (~375 m), no hectáreas quemadas ni daño vegetal.

## 3. Justificación científica
El índice $\Delta\text{NBR} = \text{NBR}_{\text{pre}} - \text{NBR}_{\text{post}}$ a 10–20 m es el estándar internacional (USGS/Copernicus) para cartografía de áreas quemadas y severidad post-incendio.

## 4. Justificación de producto
Aporta la métrica de daño real que demandan Parques Nacionales, gobiernos provinciales, aseguradoras y productores forestales.

## 5. Alcance
Búsqueda automática vía STAC disparada por `fire_events` (`v1.1.0`), enmascaramiento de nubes (SCL), cálculo de dNBR/RdNBR en COG, vectorización de cicatrices y cruce histórico con MCD64A1/VNP64A1.

## 6. Fuera de alcance
Integración económica de pérdidas (Phase 6B) o monitoreo de humo (Phase 2).

## 7. Dependencias
**Phase 1.3** aprobada. Se enriquece con **Phase 4** (máscaras de agua/bosque/cobertura).

## 8. Fuentes de datos
Copernicus Sentinel-2 L2A (STAC/CDSE), MODIS MCD64A1 v6.1, VIIRS VNP64A1, Sentinel-1 / SAOCOM (respaldo ante nubosidad), perímetros oficiales APN/CONAE.

## 9. Disponibilidad y licencias
100% gratuito y abierto (Copernicus Open / NASA LP DAAC).

## 10. Arquitectura
Consulta STAC (`pystac-client`) → procesamiento raster en ventana de evento → exportación COG (`data/platform/rasters/dnbr/`) + polígonos de cicatriz en PostGIS (`burned_area_assessments`) manteniendo separación estricta respecto a `thermal_envelope_geom`.

## 11. Modelo de datos
Tabla `burn_assessments` (`assessment_id`, `event_id` FK, `sensor`, `pre_date`, `post_date`, `cloud_pct`, `burned_ha_est`, `severity_classes_json`, `cog_uri`, `epistemic_level='estimation'`).

## 12. Componentes que deben desarrollarse
Módulo `humo_platform/burn/` (`stac_fetcher.py`, `dnbr_processor.py`, `scar_vectorizer.py`, `mcd64_crosswalk.py`).

## 13. Riesgos
Nubosidad persistente >30 días en Patagonia sur/oeste impidiendo escenas S2 limpias; sombras topográficas de montaña confundidas con cicatriz quemada; incendios pequeños (<0,5 ha) bajo dosel.

## 14. Hipótesis que deben validarse
- H1 (*Kill-Test S2*): El pipeline automatizado S2 dNBR reproduce perímetros oficiales con error de área `<= 15%` e `IoU >= 0,75` sin ajuste manual por escena.

## 15. Experimentos
Experimento S2 sobre episodios históricos reales (Mallín Ahogado 2025, Los Alerces/Cholila/Epuyén 2026) comparando dNBR vs RdNBR y máscara topográfica/agua contra perímetros oficiales APN/CONAE y MCD64A1.

## 16. Tests
Tests unitarios de cálculo NBR/dNBR con matrices sintéticas, enmascaramiento SCL, validez topológica de polígonos vectorizados y no-confusión con `thermal_envelope_km2`.

## 17. Métricas
Error porcentual de hectáreas quemadas, `IoU` espacial frente a perímetro oficial, % de eventos cubiertos con escena limpia `<30 días`.

## 18. Criterios de aceptación
`Error <= 15%` e `IoU >= 0,75` en episodios de validación; `100%` de outputs etiquetados como `estimation` (nunca `observation` directa).

## 19. Entregables
Módulo `humo_platform/burn/`, catálogo COG/GeoParquet de áreas quemadas históricas `v1.x`, reporte `BURN_ASSESSMENT_VALIDATION_S2.md`.

## 20. Criterios de detención
Si la nubosidad impide obtener escenas S2 limpias en `<30 días` en `>50%` de los incendios críticos → exigir integración SAR (Sentinel-1/SAOCOM) antes de productivizar.

## 21. Estimación de esfuerzo
3–4 semanas.

## 22. Dependencias de fases posteriores
Habilita **Phase 5A/5B**, **Phase 6A** y **Phase 7B**.
