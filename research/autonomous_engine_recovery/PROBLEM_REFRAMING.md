# Reformulación del problema

## 1. La pregunta actual no tiene respuesta medible

"¿Este evento térmico es un incendio forestal?" falla por tres motivos:

1. **No hay verdad de terreno para la clase negativa.** Que nadie haya documentado un incendio no prueba que no existió.
2. **"Incendio forestal" mezcla cosas distintas:** calor, superficie quemada, vegetación, causa y control. Ningún sensor mide las cinco.
3. **La unidad está condicionada por el sensor.** Si el satélite no pasó, o había nubes, no hay evento que clasificar: la omisión no aparece en el catálogo.

Con esa pregunta, más eventos etiquetados a mano no alcanzan: siempre queda una mayoría sin resolver y sesgada hacia lo que llega a la prensa.

## 2. Preguntas que reemplazan a la anterior

| # | Pregunta | Quién la contesta | ¿Medible hoy? |
|---|---|---|---|
| 1 | ¿Hubo calor acá, y qué detecciones van juntas? | FIRMS + agrupamiento | Sí |
| 2 | ¿Este lugar emite calor de forma recurrente? | Historia del sitio, `type`, catálogos | Sí, como candidato a verificar |
| 3 | ¿El evento corresponde a un incendio mapeado de **10 ha o más**? | Señal térmica calibrada contra perímetros Landsat | Sí, con probabilidad, en los Andes patagónicos argentinos |
| 4 | ¿Se quemó la superficie? | Sentinel-2 / Landsat, MCD64A1 en incendios grandes | Sí, con las limitaciones de E6 y E7 |
| 5 | ¿Un organismo lo documentó como incendio de vegetación? | Partes, registros, prensa trazable | Sí, con cobertura desigual |
| 6 | ¿Cuántos incendios se nos escapan? | Perímetros independientes, **sin partir de los eventos térmicos** | Sí, para ≥ 10 ha |
| 7 | ¿Fue intencional, controlado, agrícola? | Investigación oficial | **No.** HUMO no debe contestarla |

"Incendio identificado" deja de ser una etiqueta y pasa a ser la conjunción de 4 o 5 con su respaldo.

## 3. ¿Es la detección térmica la unidad correcta?

**Para vigilar, sí. Para estimar totales, no.** La detección es la unidad de observación y el evento la de seguimiento. Para superficie y conteo de incendios la unidad tiene que ser el **perímetro quemado**, que existe aunque el satélite térmico no lo haya visto.

## 4. ¿Un motor o varios?

Varios motores chicos, uno por pregunta, y un resolutor que junta sus respuestas **sin promediarlas**. Un puntaje único escondería que uno dice "no sé".

**Reglas, modelos o híbrido:** híbrido, con límites.
- Reglas donde hay definición o evidencia documental.
- Probabilidad solo donde hay calibración con referencia independiente. Hoy es una sola pregunta (la 3).
- Aprendizaje automático complejo: probado y descartado por ahora. No mejoró a un modelo de una variable.

## 5. Dónde estaba la salida al problema de pocas etiquetas

El catálogo de HUMO empieza en noviembre de 2023, pero FIRMS y Landsat tienen archivo desde 2012. Hay perímetros independientes para 118 incendios de la misma región **anteriores al catálogo**. Permiten desarrollar, calibrar y medir omisión **sin tocar ninguno de los 64 eventos reservados**.

## 6. Lenguaje del producto

| Hoy | Propuesto |
|---|---|
| Incendio probable | Señal compatible con un incendio de 10 ha o más (probabilidad X) |
| Incendio sospechado / detección térmica | Anomalía térmica, información insuficiente |
| — | Fuente de calor recurrente, a verificar |
| Fuente volcánica | Fuente de calor recurrente, tipo volcánico según FIRMS o catálogo |
| Incendio confirmado | Incendio documentado por [fuente] |
| Hectáreas de la envolvente | No se informa como superficie |
