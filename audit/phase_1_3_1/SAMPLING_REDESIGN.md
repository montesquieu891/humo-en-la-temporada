# Rediseño muestral (`v1.3.1`)

**Hallazgos:** IA-005 (High), IA-009 (Medium) · **Código:** `humo_platform/validation/sampling.py`

## 1. Dos muestras, dos usos

| | `original_sample` | `prospective_validation_sample` |
|---|---|---|
| Eventos | 38, sin cambios | 40 |
| Selección | a mano en Phase 1.3 | aleatoria estratificada, sin reposición, semilla 20261225 |
| Marco | — | 104 eventos canónicos fuera de los 38 |
| Sitios independientes a 2 / 5 / 10 km | 30 / 28 / 23 | 33 / 29 / 23 |
| Ponderación | ninguna | inversa de la probabilidad de inclusión |
| Lectura | **exploratoria** | descriptiva del marco de 104 |

Los 64 eventos restantes no se analizaron: quedan **reservados para la segunda auditoría**.

## 2. Estratos

| Estrato | Elegidos | Probabilidad |
|---|---|---|
| probable, > 5 km | 7 | 0,4375 |
| probable, ≤ 5 km | 2 | 1,0000 |
| suspected, > 5 km | 6 | 0,3750 |
| suspected, ≤ 5 km | 3 | 0,7500 |
| thermal_detection, > 5 km | 17 | 0,2982 |
| thermal_detection, ≤ 5 km | 5 | 0,5556 |

Un test reconstruye la muestra desde el catálogo y comprueba que es idéntica y no se cruza con las otras dos.

## 3. Unidad de independencia

**Sitio:** eventos unidos por centroides a 5 km o menos. Villarrica aporta 5 eventos y **1 sitio**; el vertedero de Bariloche está en un sitio con 13 eventos entre ambas muestras. Los intervalos se calculan por sitio, no por evento.

## 4. Limitaciones

- "Prospectiva" significa que el resultado satelital se calculó después de fijar el protocolo. **Son incendios pasados**, no futuros.
- El protocolo lo escribió quien ya conocía los resultados de los 38 originales, y el sello es un hash local sin tercero.
- 5 sitios aparecen en ambas muestras y concentran 12 eventos prospectivos: no son muestras del todo independientes.
- El marco excluye los 38 originales, que eran los eventos más grandes. La muestra prospectiva describe el **resto** del catálogo; no debe leerse como todo el catálogo.
- Solo hay eventos que HUMO detectó. No hay incendios omitidos ni zonas sin fuego.
- Diversidad insuficiente: una región, tres temporadas, sin MODIS, 28 y 29 sitios. No se agregaron casos ni etiquetas para compensarlo.

## 5. Vertedero de Bariloche (IA-009)

Se documentó con fuentes por fecha: 3 eventos con origen no forestal, 1 en conflicto y 1 sin documento. No se agregó una regla de "vertedero" al motor: sería ajustar el clasificador con los casos de prueba. El registro territorial corresponde a Phase 4 y sigue pendiente.

## 6. Propuesta para medir omisiones (no ejecutada)

Los reportes diarios del SNMF listan incendios de la región sin depender de HUMO. Podrían ser el universo de referencia para estimar sensibilidad. Requiere protocolo propio, sellado antes de cruzar los datos.
