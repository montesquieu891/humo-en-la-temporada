# Propuesta de migración

**Estado:** los pasos 1 a 4 están implementados en la rama `fix/low-risk-corrections` (motor `1.3.2`), sin reprocesar el catálogo publicado. El resto es propuesta. No se declara aprobación científica. Cada paso requiere decisión del equipo.

## Principios

- Convivencia: la salida nueva se agrega al lado de `evidence_tier`. Nada se pisa.
- Versión nueva del motor con directorio propio; las versiones publicadas quedan intactas.
- Cada paso se puede revertir solo.

## Pasos

| # | Cambio | Riesgo | Criterio para aceptarlo |
|---|---|---|---|
| 1 | **Corregir afirmaciones públicas:** dejar de mostrar "incendio probable" y las hectáreas de la envolvente. Publicar la omisión por tamaño | Ninguno en datos | Revisión de textos |
| 2 | **Respaldar datos crudos** con manifiesto y hash, fuera de Git. Marcar como omitidos los 3 tests que dependen de ellos | Bajo | Suite verde desde un clon limpio |
| 3 | **Agregar el punto emisor de Cordón Caulle** (−40,521 / −72,148) en una lista aparte del catálogo de volcanes, que solo marca | Bajo | Marca, no descarta; revisión en imagen |
| 4 | **Recurrencia del sitio** como campo nuevo (3 meses distintos en 36, a ≤ 1 km) | Bajo | Ningún incendio de referencia pierde visibilidad |
| 5 | **Auditoría independiente** con los 64 reservados y configuración congelada | — | La hace un tercero |
| 6 | **P(mapeado ≥ 10 ha)** como campo nuevo, solo en su dominio | Medio | Paso 5 sin fallo de calibración |
| 7 | **Resolutor** y su conclusión como salida principal; `evidence_tier` queda como campo histórico | Medio | Paso 5 y encaje con el núcleo epistémico (IE-1, IE-2) |
| 8 | **Asociador por componentes conexas** | Bajo | Mismos grupos que v1.3.1 en todo el histórico; diferencias explicadas una por una |
| 9 | **Búsqueda de cicatrices sin partir de focos** | Alto en trabajo | Recupera incendios omitidos de la referencia sin exceso de falsas cicatrices |

**Los pasos 1 a 4 se pueden hacer ya.** Del 6 al 8 no conviene avanzar sin el 5. El 8 no es urgente: no mejora resultados, solo simplifica.

## Qué se conserva, qué se reemplaza, qué se retira

| Conservar | Reemplazar | Retirar |
|---|---|---|
| Ingesta y normalización FIRMS | `evidence_tier` como salida principal → afirmaciones separadas | Envolvente como superficie |
| Política de evidencia | Regla R6 → probabilidad calibrada | MODIS del camino crítico |
| Prueba Sentinel-2 v1.3.1 | Catálogo solo de volcanes → historia del sitio + catálogo | MCD64A1 como prueba en incendios < 100 ha |
| Lector MCD64A1 (≥ 100 ha) | Asociador → componentes conexas | Precisión global de "incendio" como métrica |
| Linaje, GeoParquet, PostGIS | Tests atados a archivos locales | |

## Reversión

Las salidas nuevas son columnas y archivos nuevos. Volver atrás es dejar de leerlos.
