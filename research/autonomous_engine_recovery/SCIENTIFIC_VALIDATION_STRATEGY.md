# Estrategia de validación con pocas etiquetas

## 1. Qué se puede medir legítimamente y qué no

| Métrica | ¿Se puede? | Con qué |
|---|---|---|
| Detección de incendios ≥ 10 ha, por tamaño | **Sí** | Perímetros independientes que no parten de focos |
| Calidad del agrupamiento | **Sí**, en incendios mapeados | Los mismos |
| Calibración de P(mapeado ≥ 10 ha) | **Sí**, por región | Los mismos |
| Falsa cicatriz de la prueba Sentinel-2 | **Sí** | Misma zona un año antes |
| Precisión de "documentado" | **Sí**, revisando documentos | Doble lectura ciega |
| Precisión de "incendio" sobre todos los eventos | **No**, solo **cotas** | Los no resueltos no se pueden repartir |
| Omisión de incendios < 10 ha | **No** hasta tener registros completos | Pedir SNMF, APN, SPLIF |
| Exactitud global, F1 de "incendio" | **No.** No publicarlas | No hay clase negativa |

**Regla:** ausencia de documento, de cicatriz o de perímetro es "sin información", nunca un negativo.

## 2. Métodos evaluados

| Método | Decisión | Motivo |
|---|---|---|
| **Referencia histórica independiente** | **Adoptado, central** | Da calibración y omisión sin tocar los reservados |
| **Muestreo estratificado al azar** | **Adoptado** | Única vía a estimaciones que representen al catálogo |
| **Controles negativos** (año corrido, misma zona un año antes) | **Adoptado** | Miden el azar sin necesitar etiquetas |
| **Validación temporal y espacial** | **Adoptado** | La transferencia a Chile mostró un fallo que una validación al azar habría ocultado |
| **Aprendizaje activo** | Solo para elegir qué revisar | Sesga cualquier métrica si se mezcla con la muestra al azar |
| Aprendizaje PU | Rechazado | La proporción de positivos no es identificable y el etiquetado no es al azar |
| Supervisión débil | Rechazada como verdad | Las reglas comparten la misma señal; sirve para priorizar |
| Caso-control | Solo para asociaciones | No da precisión ni prevalencia |

## 3. Los 64 eventos reservados: protocolo para la instancia independiente

Quien audite **no debe ser esta sesión ni haber participado del desarrollo**.

1. **Congelar antes de abrir.** Parámetros en [results/frozen_config.json](results/frozen_config.json), con su hash. No se reajusta nada después.
2. **Etiquetar a ciegas.** Dos personas, sin ver la salida del motor. Fuentes en orden: perímetros 2023–2025 de Barberá et al., registro oficial completo, Sentinel-2/Landsat.
3. **Hipótesis principal:** calibración de P(mapeado ≥ 10 ha), con Brier contra la tasa base y contra la etiqueta v1.3.1.
4. **Hipótesis secundaria:** ningún incendio de referencia termina como fuente recurrente sin otra evidencia.
5. **Informar los no resueltos** como cotas, no excluirlos en silencio.
6. **Una sola pasada.** Si falla, se informa como fallo.

### Qué precisión puede dar esa auditoría

| Situación | IC 95 % para una proporción observada |
|---|---|
| 64 de 64 resueltos, observado 70 % | 58 – 80 % |
| 64 de 64 resueltos, observado 90 % | 81 – 96 % |
| Solo 16 resueltos, observado 50 % | 28 – 72 % |
| 16 resueltos con 8 positivos, sin supuestos sobre el resto | **13 – 88 %** |

**Conclusión: 64 eventos alcanzan para detectar un fallo grande, no para certificar un buen desempeño.** Para ±10 puntos hacen falta unos 97 resueltos; para ±5 puntos cerca del 90 %, unos 139. El problema no es solo cuántos eventos hay, sino cuántos se pueden **resolver**: por eso conviene primero la referencia 2023–2025.

## 4. Benchmark permanente propuesto

| Conjunto | Contenido | Uso |
|---|---|---|
| A. Omisión | Perímetros independientes, 2012 en adelante | Publicar detección por tamaño cada año |
| B. Agrupamiento | Complejos con ≥ 2 focos | Test de regresión del asociador |
| C. Fuentes recurrentes | Vertedero, Cordón Caulle, Villarrica y sitios de la Araucanía, **verificados con imagen** | Hoy son candidatos, no etiquetas |
| D. Cicatriz | Incendios y sus controles un año antes | Sensibilidad y falsa cicatriz |
| E. Muestra al azar anual | ≥ 100 eventos con doble lectura | Precisión y cotas |

Todo se versiona. El conjunto usado para ajustar nunca se usa para informar.

## 5. Amenazas a la validez de los resultados actuales

- **La referencia omite.** Un perímetro que falta baja la frecuencia observada.
- **Fechas aproximadas.** Una ventana mediana de 30 días permite coincidencias por azar: 3,2 % en el control corrido.
- **TEST es chico:** 46 incendios, 30 eventos positivos, 20 complejos para agrupamiento. Varias diferencias no son concluyentes.
- **DEV y TEST son la misma región.** La calibración es temporal, no espacial.
- **2023–2026 puede ser distinto:** más satélites y temporadas más severas.
