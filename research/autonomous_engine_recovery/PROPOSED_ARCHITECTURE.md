# Arquitectura propuesta

> **Sin validación científica independiente.** Son resultados de desarrollo, obtenidos por quien construyó el prototipo, con datos de 2012 a 2022. La auditoría independiente de Phase 1.3 sigue en **FAIL** y la de esta investigación no se hizo. No usar estas cifras como desempeño de HUMO.

**Una frase:** HUMO deja de poner una etiqueta por evento y pasa a contestar cinco preguntas por separado, cada una con su evidencia, su incertidumbre y la posibilidad de decir "no sé".

```
L0  Ingesta            FIRMS SP/NRT · Sentinel-2 · Landsat · MCD64A1 · documentos      (se conserva)
      │                normalización, deduplicación, linaje, hash
L1  Agrupamiento       componentes conexas: evento 3,5 km / 5 d  ⊃  frente 2 km / 5 d   (se simplifica)
      │
L2  Motores, uno por pregunta. Ninguno lee la salida de otro
      ├─ Contexto del sitio     ¿el lugar emite calor seguido?          marca; nunca descarta
      ├─ Señal térmica          P(incendio mapeado ≥ 10 ha)             solo dentro de su dominio
      ├─ Superficie quemada     cicatriz Sentinel-2 / Landsat, MCD64A1  "sin cicatriz" no refuta
      └─ Evidencia documental   evidence_policy actual                  única vía a "documentado"
      │
L3  Resolutor          junta afirmaciones, conserva contradicciones, explica y se abstiene
      │
L4  Producto           conclusión + qué la sostiene + qué falta

En paralelo:  Búsqueda de cicatrices SIN partir de focos → encuentra incendios omitidos y mide omisión
              Territorio y atmósfera → contexto; no cambian ninguna conclusión
```

## 1. Comparación con lo actual

| Aspecto | v1.3.1 | Propuesta | Respaldo |
|---|---|---|---|
| Salida | Una etiqueta (`evidence_tier`) | Cinco afirmaciones y una conclusión | P3 de la auditoría |
| "Incendio probable" | 2 pasadas y 2 detecciones | Probabilidad calibrada con referencia independiente | E4 |
| Fuentes persistentes | Catálogo de volcanes | Historia del sitio + `type` + catálogo | E3 |
| Vertedero | Puede salir como incendio probable | "Fuente recurrente, a verificar" | E3 |
| Superficie | Envolvente térmica | Solo imágenes | E5 |
| Asociador | 569 líneas, 11 s | Componentes conexas, 0,2–0,5 s, mismo resultado | E2 |
| Omisión | Desconocida | Medida por tamaño y publicada con el producto | E1 |
| Fuera de dominio | Clasifica igual | Se abstiene | E4 en Chile |

**Quién sostiene la conclusión:** sin imagen, el prototipo deja sin resolver 17 de 29 eventos de incendio; con Sentinel-2, 4 (E6 y E8). La señal térmica ordena la cola de trabajo; la imagen concluye.

**Mejora sugerida para la prueba de cicatriz:** exigir confirmación con la siguiente imagen posterior cuando el resultado cambia con la fecha. Quitó la única falsa cicatriz, pero también 6 aciertos; hay que probarla con datos nuevos antes de adoptarla.

## 2. Reglas del resolutor

Implementadas en [lab/engine.py](lab/engine.py), con tests.

1. Documentos en conflicto, o cicatriz contra refutación documental → **evidencia contradictoria**. No se elige.
2. Documento trazable a favor → **incendio documentado**. En contra → **otro origen documentado**.
3. Cicatriz observada → **superficie quemada observada**. No dice si fue incendio o quema controlada.
4. Sitio recurrente sin lo anterior → **fuente recurrente a verificar**, sin probabilidad: la calibración no vale ahí.
5. Probabilidad ≥ 0,5 (≈ 12 focos) dentro del dominio → **señal compatible con un incendio de 10 ha o más**.
6. En cualquier otro caso → **anomalía térmica, información insuficiente**. Es la salida más frecuente, y es correcta.

Un incendio sobre un vertedero o un volcán **no se pierde**: con cicatriz o documento sube a 2 o 3 y queda anotada la contradicción con la historia del sitio.

**El umbral 0,5 es una convención de presentación,** no un resultado optimizado. La probabilidad siempre se muestra.

## 3. Correspondencia con los siete niveles epistémicos

| Nivel | Quién lo produce |
|---|---|
| `observation` | Temperatura de brillo, reflectancia |
| `detection` | Foco de FIRMS |
| `inference` | Agrupamiento, recurrencia, P(mapeado), cicatriz, conclusión del resolutor |
| `estimate` | FRP, superficie quemada por imagen |
| `simulation`, `forecast` | Nadie, por ahora. Humo y propagación irán acá y no podrán alimentar al resolutor |
| `external_confirmation` | Solo documentos trazables |

El prototipo emite únicamente `inference`. Usa los estados del núcleo epistémico (`value`, `insufficient_data`) y dos tipos de incertidumbre: probabilidad calibrada con su referencia, o no cuantificada con su motivo.

## 4. Escalabilidad

- **Histórico:** 22.823 focos en menos de 1 s con las componentes. Diez veces más región no es problema.
- **Tiempo casi real:** al llegar focos, las componentes solo se unen, nunca se parten. Los identificadores se conservan con el linaje actual.
- **Imágenes:** son el costo dominante. Se piden por prioridad: señal alta, sitios recurrentes con señal fuera de lo normal, y una **muestra al azar** del resto. Sin la muestra al azar no hay forma de medir precisión.
- **Otra región:** cada una necesita su propia calibración. Hasta tenerla, el motor de señal se abstiene y los demás siguen funcionando.

## 5. Qué no resuelve

- Incendios de menos de 10 ha: no hay referencia para medirlos.
- La causa del fuego.
- Alerta temprana confiable: con los focos de las primeras 24 h, la señal alcanza el umbral en 9 de 30 eventos de incendio (análisis posterior, no planificado).
- La calibración usa archivo de calidad estándar. Con datos NRT falta medirla.
