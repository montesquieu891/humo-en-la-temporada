# Registro Maestro de Fuentes de Datos — HUMO (`DATA_SOURCE_REGISTRY.md`)

**Criterio:** Todas las fuentes priorizan acceso abierto y verificable (`USD 0`). No se incorporan scrapers de plataformas privadas ni fuentes sin licencia clara.

---

| Fuente / Producto | Dominio | Res. Espacial | Res. Temporal | Latencia | Costo / Licencia | Acceso programático | Nivel epistémico | Limitaciones principales | Fase objetivo |
|---|---|---|---|---|---|---|---|---|---|
| **NASA FIRMS VIIRS** (`SNPP`, `NOAA-20`, `NOAA-21`) `SP` / `NRT` | Fuego activo | ~375 m (nadir) | ~12h/sat (~4–6h constelación) | <3h (`NRT`) / ~2–3m (`SP`) | Gratis (`MAP_KEY`) / NASA Open | API REST CSV (`<=5d/call`) | `observation` | Oclusión por nubes densas; `NRT` omite `type`; no mide área quemada | Phase 1 / 1.1 |
| **NASA FIRMS MODIS** (`Terra`, `Aqua`) `SP` / `NRT` | Fuego activo | ~1 km (nadir) | ~4 pasadas/día | <3h / ~2–3m | Gratis (`MAP_KEY`) / NASA Open | API REST CSV | `observation` | Baja sensibilidad a focos pequeños; crecimiento píxel off-nadir (`>4 km`) | Phase 1.1 |
| **SNMF / APN (SIFAP) / CONAE** | Confirmación oficial | Polígono / Jurisdicción | Por incidente / diario | Variable (días–meses) | Pública / Institucional | Portales / WMS-WFS / Solicitud | `external_confirmation` | Cobertura heterogénea entre jurisdicciones; sin API REST unificada | Phase 1.3 / 3 |
| **SERNAGEOMIN / CONAF / GVP** | Volcanes y fuego Chile | Puntual / Polígono | Por episodio / boletín | Variable | Pública | Web / Catálogo GVP | `external_confirmation` | Necesario para Villarrica y franja oeste `-72°W` | Phase 1.1 / 1.3 |
| **Copernicus Sentinel-2 L2A** | Óptico / Severidad | 10–20 m | 5 días (S2A+S2B) | ~horas–1 día | Gratis / Copernicus Open | STAC (`earth-search.aws` + `rasterio`) | `observation` → `estimation` (dNBR) | Oclusión por nubes en cordillera patagónica (`3/38` en Phase 1.3) | **Operativo Phase 1.3** / Phase 3 |
| **MODIS MCD64A1 / VIIRS VNP64A1** | Área quemada histórica | 500 m | Mensual | ~1–2 meses | Gratis / NASA LP DAAC | Planetary Computer STAC / AppEEARS | `estimation` | Omite incendios pequeños `<25–50 ha`; lectura COG sinusoidal requiere reproyección dedicada (`0` tiles en Phase 1.3) | Phase 3 / 5A |
| **Sentinel-1 / SAOCOM** | Radar (SAR) | 10–30 m | 6–16 días | ~horas–días | Gratis (S1) / CONAE (SAOCOM) | CDSE / CONAE | `observation` → `estimation` | Mayor complejidad de interpretación en relieve abrupto | Phase 3 (contingencia nubes) |
| **SMN WRF-SMN** (`s3://smn-ar-wrf`) | Meteorología / Viento | 4 km | Horaria (pronóstico 72h) | Sub-diaria | Gratis / AWS Open Data | S3 anónimo (`xarray`/NetCDF) | `simulation` | Cambios eventuales de esquema; requiere validación local en valles | Phase 2 |
| **Copernicus CAMS** (Global/NRT) | Aerosoles / $\text{PM}_{2.5}$ / AOD | ~40 km | 3h / horaria | ~6–12h | Gratis / Copernicus ADS | `cdsapi` | `estimation` / `simulation` | Resolución gruesa (~40 km) suaviza valles andinos estrechos | Phase 2 |
| **ERA5 / ERA5-Land** | Reanálisis climático | ~9–31 km | Horaria (1950–pres.) | ~5 días | Gratis / Copernicus CDS | `cdsapi` | `estimation` | No es dato en tiempo real | Phase 2 / 5 |
| **NOAA GFS + HYSPLIT** | Trayectorias de humo | ~0.25° (GFS) | 3–6h | ~4–6h | Gratis / NOAA Open | ARL / `pysplit` | `simulation` | Sensible a altura de inyección de pluma y topografía | Phase 2 |
| **METAR (`SAZS`, `SAVE`)** | Visibilidad / Humo in situ | Puntual (aeropuerto) | Horaria | Tiempo real | Gratis / SMN / IEM | HTTP CSV | `observation` | Solo cubre aeropuertos (Bariloche, Esquel), no valles intermedios | Phase 2 (*kill-test* S1) |
| **IGN / OSM / Bosques Nativos / WorldCover** | Territorio e infraestructura | Vector / 10 m | Estática / Anual | N/A | Gratis / ODbL / CC-BY | WFS / GeoPackage / COG | `observation` / `estimation` | Desactualización en trazas privadas o caminos rurales | Phase 4 |
| **INDEC / ANAC / CAMMESA** | Demografía y flujo admin. | Radio censal / Aeropuerto | Decenal / Mensual-diaria | Variable | Pública / Solicitud | CSV / Portal datos abiertos | `observation` | Sin datos semanales hoteleros abiertos (cuello de botella en `6B`) | Phase 4 / 6B |
