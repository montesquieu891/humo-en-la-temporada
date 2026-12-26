# HUMO: informe consolidado del swarm

Actualizado el 26/12/2026. Reemplaza la versión de `175a222`, que tenía resultados equivocados (ver "Correcciones").

**Lo esencial**

- HUMO quedó más confiable como software. **No quedó validado como instrumento científico**: la auditoría independiente de la fase 1.3
  dio FAIL y sigue así. Los 64 eventos reservados no se abrieron.
- El motor da los mismos eventos y las mismas etiquetas que antes de este trabajo: 22.823 detecciones de 2012–2022, 2.008 eventos,
  0 cambios de etiqueta. Mejoró lo que pasa cuando los datos fallan, no la capacidad de detectar.
- Ninguna de las dos mejoras de detección probadas (T1 y T4) se adoptó: ninguna mostró una ventaja que supere su incertidumbre.
- PostGIS se probó por primera vez en la CI de los PRs, con datos sintéticos. No se probó con la base completa ni en uso real.

Clasificación: **VERIFIED** (probado, y repetido por alguien que no lo escribió), **PARTIALLY VERIFIED**, **EXPERIMENTAL** (existe y no
está conectado al motor), **NOT VERIFIED**, **BLOCKED**.

## 1. Diagnóstico

El red team encontró 33 defectos (`RT-01` a `RT-33`). Los que cambiaban una conclusión o perdían datos:

| Problema | Consecuencia | Estado |
|---|---|---|
| Al unir eventos se perdía su evidencia documental | Un incendio documentado podía figurar sin confirmar | Corregido, VERIFIED |
| Un documento de otro lugar u otra fecha confirmaba un evento | Confirmaciones falsas | Corregido, VERIFIED |
| Una corrección de FIRMS podía partir un evento | Primero se perdía una detección; el primer arreglo bloqueaba toda corrida posterior | Corregido tras cinco rondas de verificación, PARTIALLY VERIFIED: queda un caso raro (sección 9) |
| Una potencia ausente se guardaba como 0 MW y un código de confianza desconocido, como "baja" | Datos faltantes leídos como mediciones | Corregido, VERIFIED en SQLite |
| Un texto de error de FIRMS en un CSV local contaba como "cero focos" | Una falla leída como ausencia de fuego | Corregido, VERIFIED en SQLite |
| Una imagen con nubes y una sin cicatriz daban las dos 0 ha | Falta de observación leída como superficie no quemada | Corregido, PARTIALLY VERIFIED |
| Releer los mismos archivos cambiaba los valores en cada corrida | Resultados no reproducibles | Corregido, VERIFIED en SQLite |
| El respaldo omitía archivos modificados y seguía enlaces hacia afuera | Pérdida de datos o copia de secretos | Corregido, VERIFIED en SQLite |

## 2. Arquitectura

Descripta en [`TARGET_ARCHITECTURE.md`](../architecture/TARGET_ARCHITECTURE.md). Cada fuente emite conclusiones separadas y un resolutor
las combina, conserva las contradicciones y se abstiene cuando no alcanza. No hay ciclos de importación, y un test impide que el
pipeline dependa de los paquetes experimentales. **EXPERIMENTAL:** esos paquetes (`intelligence`, `epistemic`, `evidence`, `product`,
`burn`, `validation/protocol`) son bibliotecas probadas, y ningún comando los usa todavía.

## 3. Cambios

- **Datos:** lectura estricta de FIRMS, archivo de los bytes originales, filas malas rechazadas con registro, corridas fallidas
  anotadas, migración 005 (valores ausentes).
- **Asociador:** identidad por detecciones y no por identificador; índice espacial con el mismo resultado que el anterior. Un evento separado por una corrección conserva su identidad en
  la parte con más detecciones y lo declara en todas (`event_split_after_data_change`).
- **Evidencia (política v1.3.3):** distancia, fecha, etiqueta y cadenas de corrección. En los 78 eventos ya analizados, 0 cambios de estado.
- **Fuentes:** marca `source_label_by_proximity_only` en los 35 eventos rotulados como volcánicos solo por cercanía. La etiqueta no cambia.
- **Cicatrices:** paginación, radiometría, errores de acceso distinguidos de nubes, meses faltantes de MCD64A1 nunca leídos como "no quemado".
- **Producto:** fichas en español, sin hectáreas a partir de focos.
- **Operación:** barrera de los datos reservados reforzada, chequeo del repositorio, dependencias fijadas, CI con PostGIS y runbook.

## 4. Experimentos

Todos usan 2012–2022, datos **ya inspeccionados**: sirven para desarrollar, no para validar.

| Experimento | Resultado (IC 95 %) | Decisión |
|---|---|---|
| T1: recalibrar eventos abiertos según el tiempo | Error de Brier −0,011 [−0,025; +0,005], 30 eventos de referencia | No se adopta: mejora no demostrada |
| T3: por qué falla en Chile | Un ajuste de nivel saca el 97 % del exceso de error. La regla de emparejamiento explica cerca del 11 % de la diferencia | Descriptivo |
| T3: incendios de referencia para una región nueva | Con Argentina alcanzan 75 a 100; con Chile no alcanzan 300 | No hay un mínimo seguro conocido |
| T4: eventos inusuales en sitios recurrentes | AUC +0,065 [−0,099; +0,213], 32 eventos de referencia en 4 zonas | No se adopta: ventaja no demostrada |
| S1: quitar la regla de cercanía a volcanes | 11 focos débiles sobre el Villarrica pasan a "incendio probable" o "sospechado" | No se activa: no es una mejora por sí sola |
| B1–B4: cicatrices con imágenes reales; S4: sitios recurrentes | No se corrieron | NOT VERIFIED |

## 5. Tests y rendimiento

- Suite: **611 pasan, 44 se omiten, 0 fallan y 1 falla conocida (`xfail`, sección 9)** (Windows, Python 3.13). Los omitidos necesitan PostGIS, las capas territoriales, datos crudos fuera de Git o la autorización de auditoría.
- `tests/verification/` guarda los casos con que los verificadores demostraron cada defecto. Todos fallaban antes del arreglo.
- Asociador: **no es más rápido que antes** en los casos medidos (1,01× con 20.000 detecciones; mediciones previas dieron entre 1,0× y
  1,6×), y usa más memoria. La salida es idéntica. Los casos medidos no incluyen uniones de eventos.
- Secuencias aleatorias (llegadas tardías, correcciones, documentos y cambios de parámetros): 588 secuencias con las reglas más estrictas; en 1 hubo una falla, ya corregida. Con el código final se corrieron 195, sin fallas. Estas secuencias no detectan el caso raro de la sección 9.

## 6. Validación científica

- Reanálisis de 12 afirmaciones anteriores: **2 se sostienen** (R3, solo en desarrollo, y R12), **9 se debilitan y 1 cae**. La que cae: el
  conjunto TEST no era independiente de DEV, porque 120 de sus 173 eventos están a menos de 5 km de uno de DEV.
- El intervalo de confianza ingenuo cubre hasta 35 % en lugar de 95 %. El intervalo por grupos cubre entre 91 % y 100 % en la simulación.
- El protocolo de evaluación existe. No está en uso: falta commitear el registro de conjuntos de datos.
- La precisión real del motor sigue **NOT VERIFIED**.
- Otra herramienta hizo en paralelo una auditoría de `2af06a0` (rama local `scientific-audit`, commit `20b108a`, sin publicar). Su veredicto
  es "evidencia insuficiente", y coincide con este informe. **No cuenta como auditoría independiente**: la misma herramienta escribió
  parte del código. Sus cifras no se repitieron acá. Señala un riesgo que conviene revisar: parte de los incendios de referencia se fechó
  con focos de calor, lo que infla la detección medida.

## 7. Documentación

[Runbook](../operations/RUNBOOK.md), [arquitectura](../architecture/TARGET_ARCHITECTURE.md), ejemplos de fichas en `docs/product/examples/`
y un reporte por track en `research/swarm/*/`. `docs/release_readiness/` describe el commit `2af06a0` y quedó superado.

## 8. PRs

Se apilan en orden y son todos borradores: #3, #4, #5 y #6 (separación del #2) y después los de este trabajo. El #2 tiene el mismo
contenido que #3–#6. Nada se unió a `main` ni se desplegó.

## 9. Riesgos y límites

| Riesgo | Gravedad | Qué hacer |
|---|---|---|
| **Auditoría a ciegas debilitada.** El repositorio es público y tiene archivos cuyo nombre contiene la fecha y el lugar de eventos reservados | Alta | Que el auditor externo decida si la muestra sigue sirviendo o hay que sortear otra |
| PostGIS solo se probó en la CI, con datos sintéticos | Media | Hacer una corrida completa de prueba antes de usarlo en producción |
| 14 de 17 capas territoriales tienen licencia ambigua; las copias de prensa y agencias en `evidence_archive/`, derechos dudosos; el repositorio no tiene licencia | Alta | Resolver antes de distribuir. Este trabajo no agrega capas ni copias |
| Una evaluación con incendios de referencia fechados por focos de calor sobreestima la detección | Media | Separar esos incendios en la próxima evaluación |
| Un documento puede terminar en el incendio equivocado si dos eventos estuvieron unidos un tiempo y una corrección los separa. Hay un test que lo demuestra (`xfail`). Requiere focos a pocos km de un volcán y correcciones de tipo | Media | Los dos eventos quedan marcados para revisión manual. Solución: atar cada documento a las detecciones que tenía el evento al adjuntarlo |
| 9 dominios del registro de fuentes no se pudieron comprobar, y el registro no tiene licencias ni citas | Media | Revisar a mano |
| La barrera de datos reservados solo protege a los tests y al chequeo del repositorio. Los scripts de investigación dependen de su propio límite de fechas | Media | Instalarla también en esos scripts; no tratarla como seguridad |
| El Dockerfile no usa las dependencias fijadas (sus hashes sí coinciden con PyPI) | Baja | Corregir junto con el despliegue |

## 10. Roadmap

1. Revisar y unir la pila de PRs, con la CI de PostGIS en verde.
2. Decidir, con un auditor externo, qué hacer con la muestra reservada. **Bloquea cualquier afirmación de precisión.**
3. Resolver licencias.
4. Atar cada documento a las detecciones que tenía el evento al adjuntarlo (cambia el esquema de la base).
5. Commitear el registro de conjuntos y correr B1–B4 y S4 según su plan.
6. Conectar `evidence`, `product` y el resolutor al motor, de a uno y con comparación contra el actual.
7. Recién después, probar mejoras de detección, con datos nuevos y más incendios de referencia.

## Correcciones a la versión anterior de este informe

- **T1, T3 y T4 se informaron con una corrida de ensayo de etiquetas barajadas.** Un verificador corrió los mismos scripts con las
  etiquetas reales el 25–26/12/2026. Eso usó la única mirada registrada para esos datos. Las decisiones no cambiaron.
- El plan de T1, T3 y T4 y sus resultados de ensayo entraron en el mismo commit: Git no prueba cuál fue primero.
- `RT-02` figuraba como verificado, y el arreglo bloqueaba el pipeline. 15 de los 20 defectos de datos figuraban resueltos y seguían abiertos.
- La suite `test_redteam_rt01_to_rt20.py` usa los números RT-01 a RT-20 para casos distintos de los del red team original.
- R10 pasa de "se sostiene" a "se debilita".
