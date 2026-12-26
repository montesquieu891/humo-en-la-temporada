# Recomendación final

> **Sin validación científica independiente.** Son resultados de desarrollo, obtenidos por quien construyó el prototipo, con datos de 2012 a 2022. La auditoría independiente de Phase 1.3 sigue en **FAIL** y la de esta investigación no se hizo. No usar estas cifras como desempeño de HUMO.

## La recomendación

**HUMO es viable si deja de contestar "¿es un incendio?" y contesta por separado cinco preguntas con evidencia propia.** El corazón pasa a ser la **imagen óptica (Sentinel-2 / Landsat)**; los focos avisan dónde mirar, la historia del lugar previene confusiones y los documentos confirman.

El motor de agrupamiento no era el problema: ningún algoritmo lo superó. El problema era la etiqueta que se ponía después.

## Las diez preguntas

**1. ¿Qué puede detectar HUMO realmente?**
Calor. Con eso ve alrededor de 9 de cada 10 incendios de 100 ha o más, 6 de cada 10 de 25 a 100 ha y 4 de cada 10 de 10 a 25 ha.

**2. ¿Qué puede identificar con evidencia suficiente?**
- Superficie quemada bajo un evento: la prueba Sentinel-2 la encontró en 24 de 29 eventos de incendio, con 1 falsa cicatriz en 28 controles.
- Señal compatible con un incendio de 10 ha o más: 13 de 15 en evaluación, en los Andes patagónicos argentinos.
- Lugares que emiten calor en forma recurrente, como candidatos a verificar.
- Incendios documentados por una fuente trazable.

**3. ¿Qué no puede identificar todavía?**
Incendios de menos de 10 ha, la causa, si fue quema controlada, la superficie a partir de focos, ni un incendio en sus primeras horas (6 de 30 eventos a las 12 h). Tampoco nada de lo anterior con probabilidades fuera de la región calibrada.

**4. ¿Qué errores son sistemáticos?**
- Omite incendios chicos: 61 % de los de 10 a 25 ha.
- Llama incendio al vertedero de Bariloche (18 de 41 eventos) y a veces al Cordón Caulle (9 de 61), que el catálogo ubica a 8 km de donde emite.
- "Incendio probable" coincide con un incendio mapeado en menos de la mitad de los casos.
- La envolvente de focos no es superficie: va de 0,4 a 7,4 veces la real.

**5. ¿Qué fuentes son útiles?**
VIIRS y Sentinel-2, imprescindibles. Landsat y los perímetros independientes, para respaldo y validación. Los documentos, para confirmar. MCD64A1, solo en incendios de 100 ha o más. MODIS casi no aporta: 2 incendios de 118.

**6. ¿Qué algoritmo es mejor y cuándo?**
Componentes conexas espacio-tiempo a 3,5 km y 5 días, equivalentes al actual y más simples. A 2 km, para separar frentes. Para la señal, un modelo de una variable. Los métodos complejos no se justificaron.

**7. ¿Qué evidencia falta para estimar el desempeño?**
Una referencia de 2023 en adelante que no parta de focos. Los 64 eventos reservados alcanzan para detectar un fallo grande, no para certificar: ±10 puntos exigen unos 97 eventos **resueltos**. La actualización 2023–2025 de Barberá et al. es la mejor candidata y no se abrió.

**8. ¿Qué arquitectura es más viable para escalar?**
Motores chicos por pregunta y un resolutor que explica, conserva contradicciones y se abstiene ([PROPOSED_ARCHITECTURE.md](PROPOSED_ARCHITECTURE.md)). Cada región nueva necesita su calibración.

**9. ¿Qué conservar?**
Ingesta y normalización, política de evidencia, prueba Sentinel-2 v1.3.1, linaje, GeoParquet/PostGIS y MCD64A1 para incendios grandes.

**10. ¿Qué reemplazar?**
La etiqueta única, la regla de "incendio probable", el catálogo solo de volcanes, la envolvente como superficie y, sin apuro, el código del asociador.

## Hipótesis abandonadas

| Hipótesis | Por qué |
|---|---|
| Un mejor algoritmo de agrupamiento arregla el motor | Ninguno superó al actual en TEST |
| Se pueden estimar hectáreas con focos | Cobertura de 68 % en lugar de 90 % |
| Un modelo complejo clasifica mejor | No mejoró de forma concluyente a una variable |
| La calibración sirve en toda la Patagonia | Falla en Chile |
| Sumar satélites térmicos reduce la omisión | 2 incendios más de 118 |
| Aprendizaje con positivos y no etiquetados | Sus supuestos no se cumplen acá |

## Qué cambia en la práctica

| Con los mismos eventos de 2018–2022 | Solo focos | Focos + Sentinel-2 |
|---|---|---|
| Eventos de incendio (29) que quedan en "información insuficiente" | 17 | **4** |
| Eventos sin referencia (muestra de 40) que quedan en "información insuficiente" | 28 | **17** |

En esa muestra, 12 de 40 eventos sin incendio mapeado tenían superficie quemada, casi siempre de menos de 10 ha. Ninguno de los 11 en sitios recurrentes la tenía. El prototipo separa esos casos y dice cuándo no sabe. Es exploratorio y con muestras chicas.

## Limitaciones

- Muestras chicas en evaluación: 46 incendios, 30 eventos positivos.
- La referencia no tiene incendios menores de 10 ha y sus fechas son aproximadas.
- El resolutor se probó con señal, contexto y cicatriz, **no con documentos reales**; esa parte solo tiene tests.
- Todo usa datos de calidad estándar. En tiempo casi real falta medirlo.
- Los sitios recurrentes no se verificaron en terreno.

## Próximos pasos

1. **Sin riesgo:** corregir los textos del producto, respaldar los datos crudos y agregar el punto de Cordón Caulle.
2. **Bloqueante:** auditoría independiente con la configuración congelada (`results/frozen_config.json`) y la referencia 2023–2025.
3. **Pedidos externos:** permiso de uso a quienes publicaron los perímetros; registro completo al SNMF, a Parques Nacionales y a las provincias.
4. **Desarrollo:** búsqueda de cicatrices que no dependa de focos. Es la única vía para bajar la omisión.
5. **Después de la auditoría:** integrar el resolutor ([MIGRATION_PROPOSAL.md](MIGRATION_PROPOSAL.md)).
