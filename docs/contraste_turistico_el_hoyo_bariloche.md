# Actividad turística en El Hoyo y Bariloche durante la temporada de incendios de 2026

## Puerto Patriada, El Hoyo

Entre enero y abril de 2026 se registraron **13.870 ingresos vehiculares**, frente a **24.947** en los mismos meses de 2025, una caída del **44,4%**. Enero concentró 7.934 de los 11.077 ingresos menos del período.

| Mes | Ingresos en 2025 | Ingresos en 2026 | Variación interanual |
| --- | ---: | ---: | ---: |
| Enero | 15.813 | 7.879 | −50,2% |
| Febrero | 5.992 | 5.018 | −16,3% |
| Marzo | 2.453 | 657 | −73,2% |
| Abril | 689 | 316 | −54,1% |
| **Enero–abril** | **24.947** | **13.870** | **−44,4%** |

Se compararon los mismos meses porque los informes incluyen distintos meses de inicio. La unidad es el ingreso de un vehículo a Puerto Patriada. Puede incluir visitas sin pernocte y reingresos. El 7 de enero de 2026, Gendarmería publicó que se había evacuado el paraje y que se había interrumpido por completo la Ruta A33. El total mensual de enero combina los días con distintas condiciones de acceso. Para estudiar la recuperación conviene identificar qué días hubo cierre, acceso parcial y conteo efectivo.

El archivo de ocupación de El Hoyo sí aporta una medición del alojamiento. En enero de 2025 registró **62,8% de ocupación de plazas y 16.896 pernoctes**. En febrero registró **33,5% y 8.896 pernoctes**. Esta diferencia compara meses de una misma temporada y puede recoger estacionalidad y cambios en la cobertura del relevamiento. Entre los archivos recibidos falta la serie equivalente de 2026.

Fuentes: [Informe El Hoyo 2025, p. 8](../data/estadisticas%20sobre%20el%20hoyo/INFORME%20ESTADISTICOS%202025.pdf#page=9), [Informe El Hoyo 2026, p. 9](../data/estadisticas%20sobre%20el%20hoyo/INFORME%20ESTADISTICO%20El%20Hoyo_2026.pdf#page=10), [Ocupación 2025](../data/estadisticas%20sobre%20el%20hoyo/Ocupación%202025.odt), [comunicado de Gendarmería del 7 de enero](https://www.argentina.gob.ar/node/489288).

## Bariloche

En el tablero municipal, las unidades de alojamiento ocupadas cayeron **7,1% en enero** y **25,2% en febrero** de 2026 frente a los mismos meses de 2025. También cayó la capacidad disponible, especialmente en febrero, cuando bajó **22,7%** y la tasa de ocupación pasó de **58,3% a 56,4%**. El volumen de noches ocupadas fue sensiblemente menor aunque la proporción de la capacidad disponible que se ocupó cambió menos.

| Mes | Unidades-noche ocupadas 2025 | Unidades-noche ocupadas 2026 | Variación interanual | Unidades-noche disponibles 2025 | Unidades-noche disponibles 2026 | Tasa 2025 → 2026 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Enero | 200.410 | 186.187 | −7,1% | 295.682 | 282.007 | 67,8% → 66,0% |
| Febrero | 146.923 | 109.880 | −25,2% | 252.157 | 194.936 | 58,3% → 56,4% |
| Marzo | 117.469 | 115.187 | −1,9% | 228.827 | 224.037 | 51,3% → 51,4% |
| Abril | 88.522 | 89.227 | +0,8% | 204.750 | 189.510 | 43,2% → 47,1% |
| Mayo | 66.097 | 71.939 | +8,8% | 167.352 | 163.091 | 39,5% → 44,1% |
| Junio | 106.963 | 114.586 | +7,1% | 205.950 | 222.000 | 51,9% → 51,6% |
| Julio | 205.583 | 220.626 | +7,3% | 297.706 | 303.707 | 69,1% → 72,6% |
| Agosto | 188.612 | 209.653 | +11,2% | 297.163 | 300.204 | 63,5% → 69,8% |

Se reprodujo la fórmula del tablero usando el extracto de Tableau Public enlazado por el municipio. Se sumaron las unidades ocupadas por estrato y origen, y la capacidad disponible se contó una vez por estrato y mes porque se repite en los tres orígenes. Los ocho pares de meses tienen siete estratos y tres orígenes. Se calculó la tasa como unidades ocupadas sobre disponibles y las variaciones interanuales con los valores sin redondear.

Como contexto, la Asociación Empresaria Hotelero Gastronómica de Bariloche estimó para enero y febrero variaciones interanuales de **−5,7% y −1,8%** en el gasto turístico total real. Sus pernoctes estimados para febrero crecieron **1,9%**, mientras el tablero municipal registra una caída en plazas-noche ocupadas. Como las mediciones tienen metodologías distintas y el informe de la Asociación combina varias fuentes, corresponde mantener sus cifras separadas. El gasto total incluye el consumo turístico del destino. El municipio aclaró por correo que su relevamiento carece de ventas, facturación y cancelaciones.

Fuentes: [tablero municipal de tasas](https://www.bariloche.gov.ar/estadisticas_grafico.php?grafico=6), [extracto público del tablero](https://public.tableau.com/workbooks/Tablero-TurismoBarilocheAjustadoB6-B7.twb), [AEHGB, datos de enero](https://hotelesdebariloche.com.ar/wp-content/uploads/2026/03/Informe-Febrero-2026.pdf), [AEHGB, datos de febrero](https://hotelesdebariloche.com.ar/wp-content/uploads/2026/03/Informe-marzo-.pdf).

## Implicancias para el proyecto

- **Para la entrega**, mostrar por separado la serie de accesos a Puerto Patriada, con el cierre fechado en enero, y la serie de unidades ocupadas y disponibles de Bariloche. Ambas son comparaciones descriptivas. Bariloche funciona como contexto regional porque su exposición y los indicadores disponibles difieren de los de El Hoyo. La diferencia entre 2025 y 2026 puede recoger otros cambios además de los incendios.
- **Para el test de hipótesis**, pedir a Turismo de El Hoyo la ocupación, las plazas ofrecidas y los pernoctes semanales del verano de 2026, con la misma cobertura que en 2025, más el conteo diario de Puerto Patriada con los días de cierre y de falta de medición identificados. El informe de 2025 ya tiene un anexo de conteos diarios. La hipótesis de alojamiento sería una caída de la ocupación semanal respecto de su nivel esperado en la ventana del incendio, con ajuste por estacionalidad y revisión de las semanas previas. Los cuatro meses agregados de Puerto Patriada alcanzan para describir la caída y dejan pendiente un test defendible alrededor del cierre.
- **Para medir ventas**, pedir a una cámara o a un grupo fijo de alojamientos noches vendidas e ingresos netos de alojamiento agregados por semana y, si cuentan con el dato, cancelaciones. Las fuentes revisadas permiten medir utilización de capacidad, accesos y gasto turístico agregado. La rentabilidad requiere además costos.
