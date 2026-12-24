# Phase 2 — Atmospheric Intelligence

| Gate | Estado objetivo | Criterio clave |
|---|---|---|
| **Engineering Gate** | Bloqueante | Ingesta estable WRF-SMN/CAMS/ERA5/METAR en Zarr/NetCDF + PostGIS. |
| **Scientific Gate** | **Crítico / Bloqueante** | Superar *Kill-Test S1* frente a METAR (`AUC >= 0,75`, `+0,15` vs distancia). |
| **Product Gate** | Requerido | Piloto `C1` con Protección Civil/SPLIF confirma utilidad operativa. |

---

## 1. Objetivo
Integrar datos meteorológicos y de dispersión de aerosoles (WRF-SMN, CAMS, ERA5, GFS, HYSPLIT, METAR) para estimar y simular la exposición al humo en localidades y corredores patagónicos.

## 2. Problema que resuelve
La distancia geográfica a un foco FIRMS no indica si una localidad recibe humo: en Patagonia los vientos del oeste determinan qué valle queda afectado y cuál permanece despejado.

## 3. Justificación científica
Combina transporte advectivo de viento (WRF 4 km) y concentración/AOD de aerosoles (CAMS) con observaciones reales de visibilidad en aeropuertos (METAR), separando estrictamente observación, estimación y simulación.

## 4. Justificación de producto
Responde a la necesidad operativa de Protección Civil (SPLIF/SPMF) y destinos turísticos: distinguir si el humo se dirige hacia poblaciones y rutas.

## 5. Alcance
Ingesta de `s3://smn-ar-wrf`, CAMS $\text{PM}_{2.5}$/AOD, ERA5 (histórico), GFS/HYSPLIT (trayectorias) y METAR (`SAZS`, `SAVE`); ejecución del *Kill-Test S1*; almacenamiento en Zarr/NetCDF + resúmenes por localidad.

## 6. Fuera de alcance
Modelado químico atmosférico propio (WRF-Chem local), pronóstico de propagación del fuego en terreno, o interfaz pública final (Phase 7B).

## 7. Dependencias
**Phase 1.3** aprobada (eventos de fuego validados). Se enriquece con **Phase 4** (localidades/rutas).

## 8. Fuentes de datos
WRF-SMN (`s3://smn-ar-wrf`), Copernicus CAMS, ERA5/ERA5-Land, NOAA GFS + HYSPLIT, METAR (`SAZS` Bariloche, `SAVE` Esquel).

## 9. Disponibilidad y licencias
100% fuentes abiertas gratuitas (`USD 0`); CAMS/ERA5 requieren cuenta gratuita Copernicus ADS/CDS.

## 10. Arquitectura
Pipeline Python con `xarray`/`zarr` para campos grillados 3D/4D; resúmenes horarios por localidad persistidos en PostGIS (`epistemic_level` explícito: `observation` para METAR, `estimation` para CAMS, `simulation` para WRF/HYSPLIT).

## 11. Modelo de datos
Tablas `atmospheric_runs`, `locality_smoke_exposure` (con `epistemic_level`, `pm25_cams_est`, `wind_advection_sim`, `metar_visibility_obs`) + catálogo Zarr/NetCDF por fecha.

## 12. Componentes que deben desarrollarse
Conectores `wrf_smn_client`, `cams_client`, `metar_client`, motor de advección/trayectoria (`hysplit_runner`) y evaluador estadístico `S1`.

## 13. Riesgos
Resolución de CAMS (~40 km) insuficiente para valles andinos estrechos; cambios de esquema en `s3://smn-ar-wrf`; latencia de CAMS (~6–12h).

## 14. Hipótesis que deben validarse
- H1 (*Kill-Test S1*): CAMS $\text{PM}_{2.5}$/AOD + vector de viento WRF-SMN discrimina días reales de humo (`FU` / visibilidad reducida en METAR) significativamente mejor que distancia Haversine a FIRMS.

## 15. Experimentos
Experimento S1 sobre temporada 2025–2026 comparando: (a) baseline distancia `<=25 km`, (b) CAMS solo, (c) WRF sotavento solo, (d) CAMS + WRF, (e) trayectorias HYSPLIT contra METAR `SAZS`/`SAVE`.

## 16. Tests
Tests de parsing NetCDF/GRIB, invariancia horaria UTC, separación epistémica (`simulation` nunca etiquetada como `observation`), y latencia de ingesta (<5 min).

## 17. Métricas
AUC-ROC, Brier Score, tasa de falsos positivos en días con fuego cercano pero viento contrario, tasa de éxito de corridas ETL (`>=95%` en 14 días).

## 18. Criterios de aceptación
`AUC >= 0,75` y ganancia `>= +0,15` sobre baseline de distancia; `0` simulaciones etiquetadas como observaciones; validación piloto `C1` positiva.

## 19. Entregables
Módulo `humo_platform/atmosphere/`, dataset histórico atmosférico Zarr, informe `ATMOSPHERIC_VALIDATION_S1.md` y metadatos de 10 campos.

## 20. Criterios de detención
Si CAMS+WRF obtiene `AUC < 0,65` frente a METAR → descartar proxy CAMS regional y limitarse a trayectorias HYSPLIT + observaciones METAR directas.

## 21. Estimación de esfuerzo
3–4 semanas.

## 22. Dependencias de fases posteriores
Alimenta **Phase 5A/5B**, **Phase 6B** y **Phase 7B**.
