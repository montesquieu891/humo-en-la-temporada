# Cercanía al fuego y actividad turística en el verano de 2026

El piloto compara cuánto cambió la ocupación de cuatro ciudades respecto del mismo mes de 2025, según la distancia a las detecciones térmicas de Los Alerces y de Puerto Patriada. El Hoyo aporta un caso adicional de exposición directa con datos de ingresos vehiculares al balneario.

![Ocupación por distancia a Los Alerces e ingresos vehiculares en Puerto Patriada](figs/proximidad_turismo_2026.png)

## Ocupación en cuatro ciudades

| Ciudad | Distancia mínima a Los Alerces en enero | Enero, cambio de ocupación | Febrero, cambio de ocupación |
| --- | ---: | ---: | ---: |
| Esquel | 25,2 km | −15,0 pp | −5,0 pp |
| Bariloche | 157,4 km | −1,8 pp | −1,9 pp |
| Villa La Angostura | 197,9 km | −12,4 pp | +4,3 pp |
| San Martín de los Andes | 265,2 km | −4,0 pp | +8,1 pp |

En enero, la recta descriptiva da **+3,86 puntos de ocupación por cada 100 km de distancia** a Los Alerces. Al excluir Esquel, la pendiente pasa a **−0,61**. Si se usa el foco más cercano de los dos incendios, pasa de **+4,48** a **−0,62** al excluir Esquel. En febrero, la pendiente para los grupos originales de Los Alerces se mantiene positiva al excluir las ciudades de a una.

La revisión de los archivos originales aclara el corte del gráfico. El 10 de febrero fue la última fecha de los grupos grandes usados por el piloto. Entre el 11 y el 28, los archivos originales registran detecciones a menos de 40 km de Esquel en **cinco días**, incluida una concentración de **22 detecciones el 24 de febrero**, cuando Parques anunció nuevos focos. La auditoría identifica esos registros como exposición adicional de febrero, con su fecha y distancia. Tres días tienen detecciones aisladas, una de ellas en un día que también registra grupos. Los resultados de la recta corresponden a los grupos iniciales. [Auditoría de febrero](../data/processed/estudio_turismo/proximidad_auditoria_febrero.csv) · [Comunicado de Parques Nacionales](https://www.argentina.gob.ar/noticias/se-combaten-nuevos-focos-de-origen-intencional-en-el-parque-nacional-los-alerces)

Comparar el mismo mes ayuda a controlar la estacionalidad. La mediana de 2024–2025, donde se dispone de ambos años, conserva la caída de Esquel (−12,5 y −4,0 pp) y reduce la suba de febrero en San Martín de los Andes a +2,2 pp. Villa La Angostura solo tiene 2025 verificado como referencia. Los años de referencia pueden incluir otros incendios y las ciudades usan relevamientos con distinta cobertura. En Esquel, el anuncio de reapertura de la Ruta 71 para el 14 de febrero aporta información sobre el acceso al parque más allá de la distancia al fuego. Con cuatro ciudades y una sola temporada, las pendientes sirven para explorar el patrón, con evidencia insuficiente para estimar una pérdida por kilómetro. [Reapertura de la zona norte de Los Alerces](https://www.argentina.gob.ar/node/492439)

## El Hoyo y Puerto Patriada

En enero se registraron **10 días con detecciones a menos de 15 km** del punto de referencia del balneario. La mínima fue **0,25 km el 6 de enero**. Gendarmería informó el corte total de la A33 y la evacuación del paraje el 7 de enero. El intendente anunció el inicio de la reapertura turística para el 16. Son hitos documentados. Para reconstruir cuántos días estuvo cerrado el acceso y cómo se recuperó la afluencia hacen falta el estado de acceso y el conteo de cada día. [Corte y evacuación](https://www.argentina.gob.ar/node/489288) · [Anuncio de reapertura](https://www.adnsur.com.ar/turismo/tras-los-incendios--vuelven-a-reactivar-el-turismo-en-puerto-patriada---cuando-abren-los-campings-_a696a8d9f48685d2597377bd7)

Los ingresos vehiculares bajaron de **15.813 a 7.879 en enero** y de **5.992 a 5.018 en febrero**. En el acumulado de enero a abril hubo **11.077 ingresos menos (−44,4%)** frente a 2025. La magnitud corresponde al acceso al balneario. Para medir alojamiento en El Hoyo se necesita una serie compatible con las plazas ocupadas y los pernoctes que ya tenemos para 2025. La ocupación por plazas se analizaría con esa misma unidad en los demás destinos que la publiquen. [Fuentes y cobertura de El Hoyo](contraste_turistico_el_hoyo_bariloche.md) · [Borrador del pedido a Turismo de El Hoyo](pedidos_datos_impacto_turistico.md#turismo-de-el-hoyo)

### Cuánto pesa el cierre en la comparación de enero

El anexo municipal de 2025 tiene conteos para los 31 días de enero, que suman los 15.813 ingresos publicados. Según se tome el **5, 6 o 7 de enero** como inicio supuesto del cierre completo y el 15 como último día, las mismas fechas de 2025 concentraron **4.526–5.744 vehículos**. Si se descuentan esos ingresos de enero de 2025, queda una diferencia de **2.190–3.408 vehículos** frente al total de enero de 2026. Es una comparación de sensibilidad con un cierre completo supuesto y los mismos días del calendario. Los fines de semana caen en fechas distintas y en 2025 hubo actividad de la Fiesta de la Fruta Fina en esa ventana. Sin conteos diarios de 2026, la diferencia restante reúne los días previos y posteriores al cierre y posibles cambios de cobertura. [Anexo municipal de 2025, p. 12](../data/estadisticas%20sobre%20el%20hoyo/INFORME%20ESTADISTICOS%202025.pdf#page=13) · [Escenarios de cierre](../data/processed/estudio_turismo/el_hoyo_escenarios_cierre.csv)

Al trasladar al calendario de enero de 2026 el promedio de vehículos observado en cada día de la semana de 2025, la brecha restante es de **2.825–3.640 ingresos**. Si además se excluyen del promedio los días de la Fiesta de la Fruta Fina de 2025 (10 al 12 de enero), queda en **2.404–3.218**. El ajuste comprueba sensibilidad a dos decisiones de calendario y mantiene el supuesto de cierre completo. La edición de 2026 se reprogramó a raíz del incendio, de modo que excluir la edición anterior cambia la referencia y tampoco identifica el efecto específico de la fiesta. [Fechas de 2025](https://www.infoturchubut.ar/fruta-fina/) · [Reprogramación en 2026](https://www.infoturchubut.ar/solidaridad-por-el-hoyo-reprogramaron-la-fiesta-nacional-de-la-fruta-fina-para-ayudar-a-los-afectados/) · [Cálculo por día de la semana](../data/processed/estudio_turismo/el_hoyo_sensibilidad_calendario.csv)

### Qué representa la brecha vehicular en pesos

El municipio declaró **$58,08 millones** de recaudación por acceso en enero de 2025 y **$23,79 millones** en febrero. Dividir esos montos por los vehículos registrados da **$3.673** y **$3.971** de recaudación efectiva por ingreso vehicular, respectivamente. El cociente resume pasajeros por vehículo, categorías de visitantes y exenciones. Aplicarlo a la diferencia de vehículos da **$29,14 millones en pesos de enero de 2025** y **$3,87 millones en pesos de febrero de 2025**. La tabla incluye marzo y abril en los pesos de cada mes de 2025. Estos montos valorizan exclusivamente la brecha de volumen con el rendimiento histórico por vehículo.

El Concejo Deliberante anunció en noviembre de 2025 la aprobación de nuevos valores de **$4.000 y $2.000 según categoría**. Para medir la diferencia efectiva de recaudación en pesos constantes se necesita el monto cobrado en 2026 y su período de aplicación. La comparación de volúmenes por sí sola no determina siquiera el signo del cambio en recaudación si también cambia el valor efectivo por ingreso. [Anexo de recaudación municipal, p. 18](../data/estadisticas%20sobre%20el%20hoyo/INFORME%20ESTADISTICOS%202025.pdf#page=19) · [Concejo Deliberante de El Hoyo](https://concejoelhoyo.com.ar/eh/noticias_ver.php?id_apli_info=20251113123853) · [Escenario de recaudación](../data/processed/estudio_turismo/el_hoyo_recaudacion_a_valor_2025.csv)

### Referencia hotelera para El Hoyo

El anuario provincial aporta enero y febrero de **2015–2025**. Los pernoctes de 2025 coinciden con la planilla municipal. Para **2022–2025**, la mediana es **20.364 pernoctes en enero** y **16.680 en febrero**, frente a **16.896 y 8.896** en 2025. Esa diferencia hace que la elección de referencia importe, especialmente en febrero. La búsqueda en el anuario, las publicaciones de Turismo provincial y el informe municipal de 2026 dejó pendiente una serie comparable de alojamiento para enero y febrero de 2026. Catarata Corbata Blanca aporta otro registro de afluencia, con agregados publicados de temporadas que empiezan en meses distintos. [Anuario de Chubut, p. 140](https://chubutpatagonia.gob.ar/wp-content/uploads/2025/06/AET-Chubut-2024-25.pdf#page=140) · [Referencias calculadas](../data/processed/estudio_turismo/el_hoyo_referencias_alojamiento.csv)

## Datos y reproducción

La asignación a cada incendio es aproximada y se basa en ubicación y fechas de los grupos FIRMS del proyecto. Se usaron los grupos 31 y 40 para Los Alerces y 33 para Puerto Patriada, y se identificaron aparte los días con detecciones de otros grupos a 40 km. Los conteos son días con detecciones registradas y pueden omitir actividad. Las distancias son en línea recta desde cada punto de referencia a la detección más próxima de cada grupo y mes. El piloto usa el tramo del 1 de enero al 10 de febrero y el indicador turístico de cada mes completo. [Notas sobre las detecciones FIRMS](https://firms2.modaps.eosdis.nasa.gov/alerts/notes.php) · [Parte provincial sobre ambos incendios](https://noticias.chubut.gob.ar/notas/bosques/4164/tras-un-intenso-operativo-provincia-logro-controlar-el-incendio-en-puerto-patriada-y-contener-el-de-los-alerces.html)

```powershell
python src/estudio_turismo.py
python -X utf8 src/proximidad_turismo.py
```

[Actividad y referencias históricas](../data/processed/estudio_turismo/proximidad_actividad.csv) · [Exposición por destino, mes e incendio](../data/processed/estudio_turismo/proximidad_exposicion.csv) · [Pendientes y sensibilidad a la exclusión de cada ciudad](../data/processed/estudio_turismo/proximidad_pendientes.csv) · [Cronología de accesos y focos](../data/processed/estudio_turismo/cronologia_diaria.csv)
