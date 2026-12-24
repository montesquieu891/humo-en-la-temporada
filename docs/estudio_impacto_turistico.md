# Humo · Brecha de actividad e ingresos de alojamiento en Esquel

## Estimación principal

**En enero y febrero de 2026, Esquel registró una brecha equivalente a 605 noches de alojamiento por cada 100 unidades ofrecidas**, frente a los mismos meses de 2025 y a capacidad constante. Enero concentró el **77%** de esa brecha. Para un prestador o una cámara, este indicador permite dimensionar el cambio de actividad y valorizarlo con sus propias unidades ofrecidas y tarifas.

| Período | Ocupación observada 2025 → 2026 | Noches de brecha por 100 unidades | Valor por 100 unidades, en pesos de febrero de 2026 |
| --- | ---: | ---: | ---: |
| Enero | 60% → 45% | 465 | $43,1–47,9 millones |
| Febrero | 43% → 38% | 140 | $12,6–14,0 millones |
| **Enero y febrero** | | **605** | **$55,7–61,9 millones** |

**A escala de la ciudad**, la brecha equivale a **5.143–5.474 noches y $473–560 millones**, si se aplica la oferta mensual disponible de 2024 o 2025 y una tarifa de $90.000–100.000 por noche. Las tarifas publicadas corresponden a dos tipos de dormi de Bahía Rosales. El total de Esquel es un escenario que combina ambos supuestos. Quedan por verificar la capacidad ofrecida y la tarifa efectivamente cobrada en 2026. [Anuarios de Turismo de Esquel](https://www.esquel.tur.ar/extras/estadisticas-e-indicadores/blog/) · [Tarifario de Bahía Rosales](https://complejobahiarosales.com/alojamiento/) · [IPC Patagonia](https://www.indec.gob.ar/ftp/cuadros/publicaciones/indecinforma/indec_informa_05_26.pdf).

**Cómo usarlo.** Por mes, multiplicar los puntos de brecha expresados como proporción (0,15 en enero y 0,05 en febrero) por las unidades-noche ofrecidas del segmento que se quiere evaluar. Multiplicar el resultado por la tarifa por unidad-noche de ese segmento. Para sumar meses con tarifas nominales, expresar ambos valores en pesos del mismo mes. Cuando haya tasas propias de cada categoría, calcular la brecha por categoría y sumar los montos. Aplicar la tasa municipal a un grupo de prestadores da un escenario para ese grupo.

El script acepta insumos propios mediante `python src/brecha_ingresos_esquel.py --referencia 2025 --insumos insumos.csv --salida brecha_segmento.csv`. Completar una fila por mes con la capacidad ofrecida en unidades-noche, la tarifa por unidad ocupada y sus fuentes. Para sumar los resultados en pesos constantes, agregar los índices IPC de cada mes y de la base. El resultado usa la tasa municipal y la escala informada. [Columnas de entrada y convenciones](brecha_ingresos_esquel_2026.md#reproducir-la-tabla).

La referencia interanual obtuvo el menor error medio en los dos bloques de validación. Las pruebas también muestran que hubo brechas mayores en otras temporadas. La cifra dimensiona la caída de actividad durante el incendio. Su atribución queda abierta.

## Contexto regional y meses posteriores

| Lugar e indicador | Enero, 2025 → 2026 | Febrero, 2025 → 2026 | Marzo, 2025 → 2026 | Abril, 2025 → 2026 |
| --- | ---: | ---: | ---: | ---: |
| Esquel, ocupación de unidades | 60% → 45% | 43% → 38% | 38% → 26% | 32% → 22% |
| Puerto Patriada, ingresos vehiculares | 15.813 → 7.879 | 5.992 → 5.018 | 2.453 → 657 | 689 → 316 |
| Bariloche, unidades-noche ocupadas | 200.410 → 186.187 | 146.923 → 109.880 | 117.469 → 115.187 | 88.522 → 89.227 |
| Los Alerces, visitas Yvera | Pendiente | Pendiente | Pendiente | 1.347 → 1.076 |

En Esquel, la brecha frente al mismo mes de 2025 pasó de 15 puntos en enero a 5 en febrero y se amplió a 12 en marzo y 10 en abril. La serie mensual muestra que la ocupación siguió por debajo de 2025 durante la ventana de recuperación. En Puerto Patriada hubo **44,4% menos ingresos vehiculares** entre enero y abril. En Los Alerces, Yvera informó **61.709 visitas en enero–abril, frente a 66.751 en 2025 (−7,6%)**. El acumulado se mantiene como tal. La cobertura mensual por portada sigue sin verificarse para 2025 y 2026. Yvera documentó que en mayo de 2024 reportaron Centro e Intendencia, y que Norte y Sur carecían de registros. [Datos de Esquel y Los Alerces](comparacion_historica_turismo_esquel.md) · [El Hoyo y Bariloche](contraste_turistico_el_hoyo_bariloche.md) · [Yvera, abril 2026](https://tableros.yvera.tur.ar/areas_protegidas.html).

El [piloto de cercanía al fuego](proximidad_turismo_2026.md) compara la ocupación de cuatro ciudades y documenta la exposición directa y la caída de ingresos vehiculares en Puerto Patriada. En enero, la relación entre distancia a Los Alerces y ocupación cambia de signo al excluir Esquel.

## Sensibilidad de la estimación de ingresos

La ocupación implica una brecha de **499,5 noches por 100 unidades ofrecidas** en enero–febrero frente a la mediana de 2024–2025. Frente a 2022–2025, son **1.120,5 noches**. Al suponer la oferta efectiva de 2024 o 2025 y valorar cada unidad-noche con tarifas publicadas de $90.000 a $100.000 de Bahía Rosales, se obtienen estos escenarios:

| Referencia de ocupación | Brecha de noches bajo oferta histórica | Ingresos a tarifa constante, pesos de febrero 2026 |
| --- | ---: | ---: |
| Mismo mes de 2025 | 5.143–5.474 | $473–560 millones |
| Mediana 2024–2025 | 4.245–4.519 | $391–462 millones |
| Mediana 2022–2025 | 9.542–10.154 | $875–1.035 millones |

El mismo mes de 2025 se destaca por su menor error en la prueba temporal frente a la mediana de años anteriores. Como 2025 también tuvo incendios en la región, se usa como referencia descriptiva. La capacidad de enero y febrero de 2026 y la tarifa media efectivamente cobrada en Esquel siguen sin verificarse. Los extremos de la tabla combinan supuestos de capacidad y precio. El monto atribuible al incendio y el cambio en ganancia siguen pendientes.

La búsqueda fiscal identificó declaraciones municipales de Ingresos Brutos y un convenio de cruce con ARCA. La ejecución presupuestaria publica cobros agregados de la administración. El recurso nacional de la EOH ofrece facturación regional por categoría, incluidos servicios secundarios. En las fuentes consultadas no apareció una base imponible por mes fiscal y rubro de alojamiento para Esquel. Se prepararon [tres borradores de pedido](pedidos_datos_impacto_turistico.md) para Economía, prestadores y Parques. Si aparece facturación comparable, llevarla a pesos constantes. Si aparecen capacidad, noches y tarifas por categoría, calcular ingresos como capacidad en unidades-noche × ocupación × tarifa cobrada. Para descomponer la brecha, sustituir sucesivamente capacidad, ocupación y tarifa de referencia por sus valores observados y documentar el orden. [Convenio municipal](https://esquel.gob.ar/la-municipalidad-de-esquel-fortalece-los-controles-tributarios-con-un-nuevo-sistema-de-intercambio-de-informacion-con-arca/) · [Facturación regional EOH](https://datos.gob.ar/dataset/turismo-encuesta-ocupacion-hotelera-parahotelera-eoh/archivo/turismo_bae842e8-6555-4390-b854-7b533c4c6bdc) · [Cálculo económico](brecha_ingresos_esquel_2026.md).

### Cuánto cambia el cálculo si cambió la oferta

La sensibilidad conserva las tasas de referencia de 2025 y las dos tarifas de Bahía Rosales. Simula que en cada mes de 2026 se ofreció un 10% menos, lo mismo o un 10% más que la capacidad usada como referencia. El ±10% es una prueba de sensibilidad. Los anuarios sí documentan variación de la oferta. En enero, las unidades disponibles pasaron de 759 en 2023 a 847 en 2024 y 902 en 2025. El resumen de 2026 informa unidades registradas al cierre de junio. Sigue faltando el dato mensual de oferta de enero y febrero de 2026. [Anuario 2023, pp. 5–6](https://www.esquel.tur.ar/extras/estadisticas/secturesquel_anuario_2023.pdf) · [Anuarios y resumen 2026](https://www.esquel.tur.ar/extras/estadisticas-e-indicadores/blog/).

| Oferta supuesta en 2026 | Brecha de noches enero–febrero | Valor en pesos de febrero de 2026 |
| --- | ---: | ---: |
| 10% menor | 7.239–7.705 | $665–787 millones |
| Igual | 5.143–5.474 | $473–560 millones |
| 10% mayor | 3.046–3.243 | $282–333 millones |

La brecha en noches es la suma de la caída de tasa, valorada a capacidad de referencia, y el cambio de capacidad, valorado a tasa de 2026. El producto de la brecha con la tarifa constante se lleva a pesos de febrero. Los escenarios conservan signos y fuentes en el [CSV de sensibilidad](../data/processed/estudio_turismo/sensibilidad_oferta.csv).

Para verificar el método con cantidades observadas se aplicó la misma descomposición a Bariloche. En febrero, de unas **37.043 unidades-noche ocupadas menos**, unas **32.254** corresponden al componente de oferta y **4.789** al de tasa de ocupación, con ese orden de cálculo. Es una descomposición aritmética de Bariloche. La magnitud de su cambio de oferta queda fuera de los supuestos de Esquel. [Tablero municipal](https://www.bariloche.gov.ar/estadisticas_grafico.php?grafico=6) · [Descomposición mensual](../data/processed/estudio_turismo/descomposicion_bariloche.csv).

## Atribución

Se exigieron 24 meses previos y enero–abril de 2026, con medición comparable y exposición revisada. Bariloche tiene cobertura temporal completa en el panel, pero se usa como contexto regional. Su medición y mercado difieren, y la diferencia de cambios con Esquel de 2024 a 2025 ya varió entre meses. Villa La Angostura y San Martín de los Andes tienen cifras EOH de 2026 hasta marzo en este panel. Para Villa La Angostura, el INDEC no publicó enero ni febrero de 2024 por datos insuficientes. Los otros candidatos tienen cobertura insuficiente. Con ese conjunto no se ajustó un control sintético.

La validación temporal de la mediana 2022 en adelante, reservando cada año de 2024 y 2025 y usando solo años anteriores, dio un error absoluto medio de **19,6 puntos** para enero–abril. La mediana sobreestimó los ocho meses. Usar únicamente el mismo mes del año anterior redujo el error a **12,1 puntos** en esa prueba. Es una comparación de capacidad predictiva en dos temporadas con sus propios shocks. La amplitud de los escenarios monetarios debe leerse junto con este diagnóstico. Las reseñas de Maps aportan evidencia de publicaciones y contexto. El [test previo](resultado_test_alerces.md) falló el chequeo de tendencias previas y su coeficiente queda fuera de la estimación económica. [Diagnóstico reproducible](../data/processed/estudio_turismo/diagnostico.json) · [Requisitos del control sintético](https://www.aeaweb.org/articles?id=10.1257%2Fjel.20191450).

### Validación en enero y febrero

Se compararon las tres referencias económicas sobre los mismos meses de 2024 y 2025, usando solo la información anterior a cada año evaluado. El mismo mes del año anterior tuvo el menor error medio también en la ventana principal del estudio.

| Referencia | Error absoluto medio enero–febrero | Error absoluto medio enero–abril |
| --- | ---: | ---: |
| Mismo mes del año anterior | 12,25 pp | 12,13 pp |
| Mediana de los dos años anteriores | 18,75 pp | 14,94 pp |
| Mediana de todos los años desde 2022 | 24,00 pp | 19,63 pp |

Con la primera referencia y una oferta normalizada a 100 unidades cada noche, la brecha de enero–febrero fue de **605 noches en 2026**. El mismo procedimiento produjo **1.262 noches de brecha en 2024** y **211 noches por encima de la referencia en 2025**. Esos años incluyen incendios y diferencias de demanda. La comparación muestra que la brecha de 2026 está dentro de la variación observada en este ejercicio histórico. Los dos veranos reservados no alcanzan para estimar un intervalo de confianza ni para distinguir el efecto del incendio de otras diferencias entre temporadas. [Validación por mes y método](../data/processed/estudio_turismo/prueba_referencias_esquel.csv).

### Comprobación con veranos anteriores a la pandemia

Se incorporaron los datos municipales de enero a abril de 2016, 2017 y 2018. Con esos datos se pudo evaluar enero y febrero de **2018 y 2019** usando únicamente años previos dentro del mismo bloque. Se mantuvo el bloque reciente por separado para evitar entrenar a través de la interrupción de la pandemia.

| Referencia | Error absoluto medio enero–febrero, 2018–2019 | Error absoluto medio enero–febrero, 2024–2025 |
| --- | ---: | ---: |
| Mismo mes del año anterior | 12,50 pp | 12,25 pp |
| Mediana de los dos años anteriores | 12,88 pp | 18,75 pp |
| Mediana desde el inicio del bloque | 13,00 pp | 24,00 pp |

El mismo mes del año anterior tuvo el menor error medio en los dos bloques. En 2018 y 2019 su ventaja fue pequeña. La brecha normalizada con esa referencia fue de 282 noches en 2018 y 1.143 en 2019, frente a 605 en 2026. Parques Nacionales documentó que la alerta por hantavirus afectó la visitación de Los Alerces y Lago Puelo en el verano de 2019. El conjunto ampliado muestra que hubo brechas mayores durante temporadas con otras perturbaciones. Los cuatro veranos evaluados sustentan una comparación descriptiva. La atribución sigue dependiendo de conseguir un grupo comparable y datos de ingresos. [Anuario 2016](https://www.esquel.tur.ar/extras/estadisticas/sectur_anuario2016.pdf) · [Anuario 2017](https://www.esquel.tur.ar/extras/estadisticas/secturesquel_anuario2017.pdf) · [Anuario 2018](https://www.esquel.tur.ar/extras/estadisticas/secturesquel_anuario_%202018.pdf) · [Resolución de APN sobre la temporada 2019](https://www.argentina.gob.ar/normativa/nacional/norma-322494/texto).

### Comparación exploratoria con Puerto Madryn

Se incorporaron 28 meses de ocupación general a partir del relevamiento municipal de plazas. Para compararlos se usó la **ocupación de plazas** de Esquel. La serie de unidades comerciales sigue siendo la base de la valorización económica. El anuario de Madryn de 2025 muestra 15% y 16% para abril en dos gráficos. Se adoptó 15% de la serie histórica de la p. 12. Con 16%, las diferencias relativas de abril de 2025 y 2026 serían +5 y −11 puntos, respectivamente.

| Mes | Cambio en Esquel 2026 vs. 2025 | Cambio en Puerto Madryn 2026 vs. 2025 | Diferencia de cambios | Diferencia de cambios 2025 vs. 2024 |
| --- | ---: | ---: | ---: | ---: |
| Enero | −10 pp | −8 pp | −2 pp | −9 pp |
| Febrero | +1 pp | −3 pp | +4 pp | −9 pp |
| Marzo | −10 pp | −4 pp | −6 pp | +5 pp |
| Abril | −10 pp | +2 pp | −12 pp | +6 pp |

Las brechas ya cambiaban entre destinos antes de 2026. Puerto Madryn sirve para ver si las dos ciudades se movieron juntas, con resultados distintos según el mes. Su perfil costero y el cambio del muestreo municipal de complejos turísticos entre los informes de 2024 y 2025 limitan la comparabilidad. Se mantiene como contraste descriptivo, fuera de la atribución de pérdidas. [Estadísticas de Puerto Madryn](https://turismo.madryn.gob.ar/estadisticas/) · [Anuario 2024](https://turismo.madryn.gob.ar/download/anuario-estadistico-2024-2/) · [Anuario 2025](https://turismo.madryn.gob.ar/download/informe-estadistico-anual-2025-2/).

## Reproducción y aplicación

Ejecutar `python src/estudio_turismo.py` desde el repositorio. Produce el [panel mensual](../data/processed/estudio_turismo/panel_mensual.csv), la [cronología](../data/processed/estudio_turismo/cronologia_diaria.csv), la [cobertura por portada](../data/processed/estudio_turismo/cobertura_portadas.csv), los [escenarios](../data/processed/estudio_turismo/escenarios_ingresos.csv) y el diagnóstico. Los CSV de `data/insumos` conservan las transcripciones verificadas. En el panel, los campos vacíos indican falta de observación o que el indicador no aplica. Las unidades diarias de Esquel se conservan como tales. El registro FIRMS reúne detecciones de eventos de al menos 50 puntos dentro de 40 km de centros de referencia, con fecha local UTC−3. Cada día sin fila queda sin clasificación. El extracto filtrado tiene su última detección el 10 de febrero de 2026 y no cubre por sí solo el fin de la ventana. Los comunicados distinguen fecha de publicación, fecha del evento y reapertura anunciada.

La validación causal y de facturación queda pendiente. El [flujo FIRMS–Make existente](../make/README.md) queda como insumo del piloto cuando se cumpla esa condición. El reporte por destino incluirá fecha de detección y publicación, enlace oficial de accesos, indicador de actividad más reciente y cobertura. En el piloto se registrarán horas desde detección hasta aviso, proporción de avisos que derivaron en una acción y costo mensual por destino. El ROI se calculará con tiempo de trabajo ahorrado y reservas recuperadas verificables, descontando el costo de operación. El dossier es de investigación. Su uso en la entrega académica debe respetar el alcance de fuentes acordado.
