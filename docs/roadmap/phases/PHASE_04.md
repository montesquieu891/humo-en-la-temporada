# Phase 4 — Territorial Intelligence

| Gate | Estado objetivo | Criterio clave |
|---|---|---|
| **Engineering Gate** | Bloqueante | Capas vectoriales/raster normalizadas en PostGIS con índices `GiST` y CRS uniforme. |
| **Scientific Gate** | Bloqueante | Cobertura de suelo y máscaras estáticas verificadas contra falsos positivos térmicos. |
| **Product Gate** | Requerido | Capas base listas para cruce con activos privados (Phase 8). |

---

## 1. Objetivo
Integrar capas territoriales autoritativas (localidades, rutas, Parques Nacionales, áreas protegidas, infraestructura energética, activos forestales, cobertura/uso del suelo y demografía) para análisis espacial de exposición.

## 2. Problema que resuelve
Un evento térmico o área quemada sin contexto territorial no permite saber qué población, ruta, área protegida o infraestructura crítica está expuesta.

## 3. Justificación científica
La cobertura del suelo (bosque nativo, plantación, estepa, urbano, agua) permite contextualizar el comportamiento del fuego y retroalimentar el motor de detección para filtrar fuentes industriales/urbanas no forestales.

## 4. Justificación de producto
Es el puente indispensable entre física satelital y toma de decisiones para defensa civil, energéticas, forestales y municipios.

## 5. Alcance
Ingesta, limpieza, estandarización de CRS (`EPSG:4326` + cálculo métrico UTM) e indexación `GiST` en PostGIS de capas IGN, APN, OSM (rutas), ESA WorldCover / Bosques Nativos, infraestructura energética pública e INDEC.

## 6. Fuera de alcance
Cargar activos privados confidenciales de clientes (Phase 8) o calcular pérdidas monetarias (Phase 6B).

## 7. Dependencias
**Phase 1.3** aprobada.

## 8. Fuentes de datos
IGN Argentina, APN (límites de parques), OpenStreetMap (red vial), ESA WorldCover 10 m / MapBiomas / Inventario Nacional de Bosques Nativos, INDEC (radios censales), capas públicas de líneas eléctricas/gasoductos.

## 9. Disponibilidad y licencias
Abiertas y públicas (IGN, APN, ODbL, CC-BY, INDEC).

## 10. Arquitectura
Tablas espaciales de referencia en PostGIS (`territorial_*`) + servicio de cruce espacial (`ST_Intersects`, `ST_Distance` geodésico) con versión y fecha de corte por capa.

## 11. Modelo de datos
Tablas `territorial_layers_meta`, `territorial_protected_areas`, `territorial_localities`, `territorial_roads`, `territorial_energy_infra`, `event_territorial_exposure`.

## 12. Componentes que deben desarrollarse
Módulo `humo_platform/territory/` (`ingestors.py`, `exposure.py`, `landcover_sampler.py`).

## 13. Riesgos
Desactualización de caminos rurales en OSM o trazas eléctricas públicas; discrepancias de límites jurisdiccionales entre IGN y provincias; desajuste temporal de cobertura de suelo (ej. WorldCover 2021 vs 2026).

## 14. Hipótesis que deben validarse
- H1: Cruzar eventos `v1.1.0` con WorldCover + polígonos urbanos reduce la ambigüedad de eventos periurbanos (`AUD-010`).

## 15. Experimentos
Cruce retrospectivo de los `142` eventos canónicos `v1.1.0` contra cobertura de suelo, áreas protegidas APN y red vial para caracterizar exposición física histórica.

## 16. Tests
Tests de validez topológica (`ST_IsValid`), precisión de distancias geodésicas, y consistencia de conteo de píxeles por clase de cobertura.

## 17. Métricas
% de cobertura territorial del AOI patagónico, fecha de actualización de cada capa, % de eventos `v1.1.0` atribuidos a clase de cobertura.

## 18. Criterios de aceptación
100% de capas con metadatos completos (fuente, licencia, fecha, CRS), `ST_IsValid = true`, y cruce automatizado reproducible en `<30 s` para el catálogo histórico.

## 19. Entregables
Módulo `humo_platform/territory/`, catálogo de capas territoriales en PostGIS/GeoParquet y `TERRITORIAL_EXPOSURE_REPORT.md`.

## 20. Criterios de detención
Si una capa crítica (ej. red eléctrica) tiene cobertura `<50%` o licencia restrictiva, marcarla explícitamente como parcial y excluirla de métricas agregadas hasta completar fuente oficial.

## 21. Estimación de esfuerzo
2–3 semanas.

## 22. Dependencias de fases posteriores
Alimenta **Phases 5A/5B**, **6A/6B**, **7B** y **8** (y retroalimenta máscaras estáticas de Phase 1.x).
