# Evaluación de fuentes

> **Sin validación científica independiente.** Son resultados de desarrollo, obtenidos por quien construyó el prototipo, con datos de 2012 a 2022. La auditoría independiente de Phase 1.3 sigue en **FAIL** y la de esta investigación no se hizo. No usar estas cifras como desempeño de HUMO.

"Utilidad" responde a los experimentos cuando dice **[M]** (medido). Latencias y resoluciones son las nominales de cada producto, no medidas acá.

## 1. Decisión por fuente

| Fuente | Historia | Resolución y latencia | Costo y licencia | Qué se midió | Decisión |
|---|---|---|---|---|---|
| **FIRMS VIIRS S-NPP** | 2012 → | 375 m; ≈ 3 h en NRT | Gratis, abierta, requiere clave | Ve 75 de 118 incendios ≥ 10 ha [M] | **Base del sistema** |
| **FIRMS VIIRS NOAA-20 / 21** | 2018 / 2024 → | Igual | Igual | Suma 1 incendio de 41 [M] | Mantener por **redundancia y frecuencia**, no por cobertura |
| **FIRMS MODIS** | 2000 → | 1 km; ≈ 3 h | Igual | Suma 2 de 118 [M] | **Sacar del camino crítico.** Útil solo como historia previa a 2012. Sus satélites están al final de su vida |
| **Campo `type` de FIRMS** | Solo calidad estándar | Meses de demora | Igual | 0 de 84 incendios mal marcados; ve la mitad de los sitios recurrentes; no ve el vertedero [M] | Usar como evidencia; **no existe en NRT** |
| **Sentinel-2 L2A** | 2015 → (L2A confiable desde fines de 2018) | 20 m; revisita de 5 días o menos | Gratis, abierta | Cicatriz en 24 de 29 eventos de incendio, 1 falsa de 28; y en 12 de 40 eventos sin referencia [M] | **Fuente principal de superficie quemada** |
| **Landsat 8/9** | 2013 → (serie desde 1984) | 30 m; ≈ 8 días | Gratis, dominio público | Es la base de la referencia A | **Agregar** como respaldo por nubes. No usarla para validar contra Barberá: es el mismo sensor |
| **MCD64A1** | 2000 → | 500 m; mensual, con demora | Gratis | 31 de 40 en ≥ 100 ha; **2 de 78 por debajo** [M] | Solo corrobora incendios ≥ 100 ha. **Su ausencia no significa nada.** Reemplazo futuro: VNP64A1 |
| **Perímetros de Barberá et al.** | 1998 → 2022 (y actualización 2023–2025) | 30 m | Sin licencia explícita | Referencia A | **Referencia de validación.** Pedir permiso por escrito a quienes la publicaron |
| **CONAF / Miranda** | 1985 → 2018 | Punto | CC-BY-4.0 | Referencia B | Validación en Chile |
| **MapBiomas Fuego Argentina** | 1999 → 2025 | 30 m, mensual y anual | Descarga no confirmada | No probada | **Próxima a evaluar**, como segunda referencia |
| **SNMF, APN, SPLIF, provincias** | Variable | Partes y registros | Públicos en parte; SIDCO pide usuario | No medido | Evidencia documental. **Hay que pedir el registro completo**, no recolectar notas |
| **Territorio (IGN, OSM, cobertura)** | — | — | Abiertas | No medido | Contexto. No cambia ninguna conclusión por sí solo |
| **Meteorología (ERA5 y otras)** | 1940 → | ≈ 0,1–0,25° | Gratis | No probada | Para riesgo y humo. No identifica incendios |
| **Geoestacionarios (GOES)** | 2018 → | ≈ 2 km o más a esta latitud; 10 min | Gratis | No probada | Posible mejora de latencia en incendios grandes. No prioritaria |

## 2. Independencia entre fuentes

- VIIRS y MODIS de FIRMS **no se confirman entre sí** como evidencia de incendio: miden lo mismo. Suman observaciones de calor.
- MCD64A1 usa focos MODIS en su algoritmo: es **parcialmente dependiente** de FIRMS MODIS.
- Sentinel-2 y Landsat miden reflectancia: son independientes de la señal térmica. La *búsqueda* sigue siendo dependiente si solo se mira donde hubo focos.
- Un parte oficial que cita focos satelitales no es independiente. La política de evidencia debe registrar el origen.

## 3. Aporte de cada sensor (incendios argentinos ≥ 10 ha con al menos un foco) [M]

| Tamaño | S-NPP | MODIS | Cualquiera de los dos | MCD64A1 |
|---|---|---|---|---|
| 10–25 ha | 15/38 (39 %) | 9/38 (24 %) | 17/38 (45 %) | 1/38 (3 %) |
| 25–100 ha | 24/40 (60 %) | 18/40 (45 %) | 24/40 (60 %) | 1/40 (3 %) |
| 100–1.000 ha | 22/25 (88 %) | 21/25 (84 %) | 22/25 (88 %) | 17/25 (68 %) |
| ≥ 1.000 ha | 14/15 (93 %) | 14/15 (93 %) | 14/15 (93 %) | 14/15 (93 %) |

**El techo no se mueve sumando satélites térmicos de órbita polar.** Los incendios que faltan se encuentran buscando la cicatriz en imágenes ópticas.
