# Brecha de actividad e ingresos de alojamiento en Esquel

## Enero y febrero de 2026

La ocupación municipal fue del 45% en enero y del 38% en febrero. Se calculó la brecha de noches a partir de la mediana de ocupación del mismo mes en dos períodos históricos. Los resultados están normalizados a **100 unidades funcionales ofrecidas cada noche**.

| Mes | Mediana de referencia | Ocupación de referencia | Noches a la tasa observada | Noches a la tasa de referencia | Brecha en noches | Tarifa histórica comparable | Brecha en pesos |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| Enero | 2024–2025 | 57,5% | 1.395 | 1.782,5 | 387,5 | Sin dato verificable | Pendiente |
| Enero | 2022–2025 | 68,5% | 1.395 | 2.123,5 | 728,5 | Sin dato verificable | Pendiente |
| Febrero | 2024–2025 | 42% | 1.064 | 1.176 | 112 | Sin dato verificable | Pendiente |
| Febrero | 2022–2025 | 52% | 1.064 | 1.456 | 392 | Sin dato verificable | Pendiente |

En total, la brecha es de **499,5 o 1.120,5 noches por cada 100 unidades**, según la referencia. Las fracciones provienen del cálculo con tasas redondeadas. Los dos escenarios ilustran sensibilidad a los años elegidos. El universo cubre alojamientos de Esquel y cada unidad puede ser una habitación, una cabaña u otra unidad comercial, según la categoría. [Serie histórica y fuentes](comparacion_historica_turismo_esquel.md).

## Facturación, capacidad y tarifas

- **Esquel.** El anuario 2025 informa 902 y 914 unidades funcionales disponibles en enero y febrero. El resumen de 2026 informa 907 unidades registradas al 30 de junio. Hace falta la oferta efectiva de cada mes de 2026 para proyectar el resultado a la ciudad. El cálculo a capacidad constante aísla el componente de ocupación. Para medir también el efecto de cierres en la oferta se necesitan capacidades efectiva y esperada por separado. [Anuario 2025, pp. 6–7 y 12](https://drive.google.com/file/d/1TpzOYTT4L2ijlXuZpDo4TQBA7sywZqyE/view) · [Resumen semestral 2026](https://drive.google.com/file/d/1v6YMdT6eOEXYbzoT1TzEndEIPQmOzIHZ/view).
- **Facturación oficial.** El catálogo de la EOH identifica un recurso por región y categoría, que suma alojamiento y servicios secundarios. La ficha marca como último cambio septiembre de 2023. Su cobertura geográfica y económica impide usarlo como facturación de alojamiento de Esquel. [Ficha de facturación regional](https://datos.gob.ar/dataset/turismo-encuesta-ocupacion-hotelera-parahotelera-eoh/archivo/turismo_bae842e8-6555-4390-b854-7b533c4c6bdc).
- **Tarifa oficial.** Se intentó descargar la tarifa media diaria regional en pesos y el enlace devolvió un error. Los boletines de ocupación de Neuquén de enero y febrero de 2026 publican volumen y ocupación. Quedó pendiente una tarifa media efectivamente cobrada en Esquel para el verano de 2026. [Catálogo de la EOH](https://datos.gob.ar/dataset/turismo-encuesta-ocupacion-hotelera-parahotelera-eoh) · [EOH Neuquén, enero 2026](https://estadisticaneuquen.gob.ar/static/archivos/Publicaciones/informes_tecnicos/informe_tecnico_eoh_enero2026.pdf) · [EOH Neuquén, febrero 2026](https://www.estadisticaneuquen.gob.ar/static/archivos/Publicaciones/informes_tecnicos/informe_tecnico_eoh_febrero2026.pdf).

## Escenarios en pesos con tarifas de la temporada 2025/26

El Complejo Bahía Rosales, dentro del Parque Nacional Los Alerces, publicó para la temporada 2025/26 tarifas de **$90.000** por noche para un dormi de hasta cuatro personas con baño compartido y **$100.000** para uno con baño privado. Se tomó cada tarifa publicada como supuesto constante en pesos nominales de enero y febrero. Se valorizaron con ella las brechas de ocupación de Esquel por 100 unidades ofrecidas y se expresaron los montos en pesos de febrero con el IPC Patagonia nivel general. Los índices usados fueron 10.554,0 para enero y 10.868,6 para febrero. La fuente de precios corresponde a un prestador dentro del parque y a dos productos concretos. El cálculo es una sensibilidad de precios y conserva como pendiente el total de facturación de la ciudad. [Tarifario del Complejo Bahía Rosales](https://complejobahiarosales.com/alojamiento/) · [INDEC Informa, mayo de 2026](https://www.indec.gob.ar/ftp/cuadros/publicaciones/indecinforma/indec_informa_05_26.pdf).

| Referencia de ocupación | Tarifa publicada por unidad-noche | Enero | Febrero | Total enero–febrero |
| --- | ---: | ---: | ---: | ---: |
| 2024–2025 | $90.000 | $35,91 M | $10,08 M | $45,99 M |
| 2024–2025 | $100.000 | $39,91 M | $11,20 M | $51,11 M |
| 2022–2025 | $90.000 | $67,52 M | $35,28 M | $102,80 M |
| 2022–2025 | $100.000 | $75,02 M | $39,20 M | $114,22 M |

Los cuatro resultados son escenarios, sin interpretación de intervalo de confianza. En este ejercicio la elección de los años de referencia pesa más en el resultado que la diferencia entre los dos precios publicados. El [CSV de escenarios](../data/processed/esquel_escenarios_tarifa_bahia_rosales.csv) conserva los montos sin redondearlos a millones, los índices y las fuentes.

En el mismo sector del parque, un prestador entrevistado el 6 de febrero reportó cancelaciones, reprogramaciones y suspensión de reservas. El testimonio documenta el mecanismo en el lugar. Para cuantificarlo en ese establecimiento haría falta el número de noches canceladas, descontando las recuperadas por reprogramación o reventa y el importe retenido por penalidades. [Entrevista al prestador de Bahía Rosales](https://canal4esquel.com.ar/incendio-en-los-alerces-fuerte-impacto-en-el-turismo-y-alta-incertidumbre-para-lo-que-resta-del-verano/).

## Proyección con la capacidad histórica de Esquel

El anuario registra **847 y 860 unidades disponibles** en enero y febrero de 2024, y **902 y 914** en 2025. Se usó cada par como supuesto de oferta diaria para enero y febrero de 2026, con 31 y 28 noches respectivamente. La capacidad es igual para la tasa observada y para la de referencia dentro de cada escenario. Las cifras de oferta mensual de 2026 siguen pendientes. [Anuario 2024, p. 5](https://drive.google.com/file/d/1CZvogQQH_KsKjrMYLlL2pn-ToVc-3Moi/view) · [Anuario 2025, p. 6](https://drive.google.com/file/d/1TpzOYTT4L2ijlXuZpDo4TQBA7sywZqyE/view).

| Oferta supuesta | Referencia de ocupación | Brecha de noches enero–febrero | Valor a $90.000 por noche | Valor a $100.000 por noche |
| --- | --- | ---: | ---: | ---: |
| 2024 | 2024–2025 | ≈4.245 | $391 M | $434 M |
| 2025 | 2024–2025 | ≈4.519 | $416 M | $462 M |
| 2024 | 2022–2025 | ≈9.542 | $875 M | $973 M |
| 2025 | 2022–2025 | ≈10.154 | $931 M | $1.035 M |

Totales en pesos de febrero de 2026. Las dos tarifas son de dormis de Bahía Rosales y se aplican a todas las unidades del escenario para medir sensibilidad. El supuesto omite las diferencias de precio entre tipos de alojamiento y cualquier cambio en la capacidad de 2026. El [CSV de escenarios a escala de ciudad](../data/processed/esquel_escenarios_escala_ciudad.csv) contiene las 16 combinaciones por mes. Para reproducir una fila con el script del proyecto, se pasan las unidades diarias multiplicadas por los días del mes, la tarifa y los índices de la sección anterior.

## Cobros municipales vinculados al parque

La partida municipal 3339, Servicios vinculados al PNLA, registra **$32.657.865,52** cobrados acumulados al cierre de enero de 2026 y **$78.030.619,52** al cierre de febrero. La diferencia aritmética de **$45.372.754** corresponde al cambio del acumulado informado en febrero. En ambos cortes de 2025 el renglón figura en cero. El Boletín Municipal documenta que el municipio registraba y rendía cobros por acceso durante 2025, por lo que el cero de esa partida no identifica cero ventas de entradas y puede reflejar el tratamiento contable o el momento de registración. Estos montos corresponden a ingresos de la administración y quedan fuera de la proyección de alojamiento. [Ejecución presupuestaria de Esquel](https://esquel.gob.ar/gobierno-abierto/ejecucion-presupuestaria/) · [Boletín municipal 04/2025](https://www.esquel.gov.ar/sites/default/files/boletin_ndeg_04_febrero_segunda_parte_2025.pdf).

## Diagnóstico de atribución

Villa La Angostura y San Martín de los Andes tienen datos publicados para enero y febrero de 2026. La EOH no publicó tasas de Villa La Angostura para esos meses de 2024 por insuficiencia de datos. Para San Martín se hizo una comparación previa simple usando la variación de 2024 a 2025. En enero, Esquel subió 5 puntos y San Martín bajó 2,3. En febrero, Esquel subió 2 y San Martín bajó 11,9. Las diferencias previas son **7,3 y 13,9 puntos**, y el proyecto documenta incendios en esos veranos. Se trata de un diagnóstico de comparabilidad, con una encuesta nacional para San Martín y una serie municipal para Esquel. Con estas referencias no se validó un contrafactual y no se ajustó un control sintético. Puerto Patriada y la cronología de Los Alerces documentan el contexto y los accesos. [INDEC enero 2024](https://www.indec.gob.ar/uploads/informesdeprensa/eoh_03_24B5B87440EF.pdf) · [INDEC febrero 2024](https://www.indec.gob.ar/uploads/informesdeprensa/eoh_04_248D627D9751.pdf) · [INDEC enero 2025](https://www.indec.gob.ar/uploads/informesdeprensa/eoh_03_2594ED34AA44.pdf) · [INDEC febrero 2025](https://www.indec.gob.ar/uploads/informesdeprensa/eoh_04_251AEA767F0D.pdf) · [Requisitos de control sintético](https://www.aeaweb.org/articles?id=10.1257%2Fjel.20191450).

## Reproducir la tabla

Ejecutar `python src/brecha_ingresos_esquel.py` desde el proyecto. La salida es el [CSV de resultados](../data/processed/brecha_ingresos_esquel_2026.csv). Las celdas vacías indican insumos o resultados pendientes.

El parámetro `--insumos` acepta un CSV con una fila por mes y estas columnas opcionales:

- `unidades_noche_disponibles` y `fuente_capacidad` para proyectar el cálculo a la capacidad efectiva de la ciudad.
- `tarifa_ref_ars_mes` para valorizar la brecha de volumen a tarifa constante, o el par `tarifa_observada_ars_mes` y `tarifa_esperada_ars_mes` para calcular la diferencia entre los ingresos esperados y observados a capacidad constante. En ambos casos se requiere `fuente_tarifa`. Usar pesos nominales del mes por unidad ocupada y la misma definición de unidad que en la ocupación.
- `ipc_patagonia_mes`, `ipc_patagonia_base` y `mes_base` para expresar cada monto en pesos de un mismo mes. Si el insumo de tarifas corresponde a otra fecha, convertirlo primero a pesos del mes analizado y documentar la conversión. [IPC del INDEC](https://www.indec.gob.ar/Nivel4/Tema/3/5/31).

La interpretación actual es **brecha de ocupación durante el período del incendio**. La pérdida de ingresos atribuible al incendio queda sin cuantificar. Para estimar pérdida de ganancia se requieren además costos ahorrados y gastos adicionales. [Manual de evaluación de desastres de CEPAL](https://repositorio.cepal.org/handle/11362/35894/).
