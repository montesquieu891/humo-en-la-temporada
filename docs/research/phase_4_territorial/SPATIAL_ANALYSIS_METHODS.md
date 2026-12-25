# Métodos de análisis espacial — propuesta

**Objetivo:** definir cómo relacionar eventos térmicos con el territorio sin afirmar más de lo que los datos permiten.
**Estado:** propuesta metodológica. Los umbrales marcados con † son valores iniciales a justificar, no resultados.

## 1. Cuatro conceptos que no son intercambiables

| Concepto | Pregunta | Qué requiere | Redacción permitida | Redacción prohibida |
|---|---|---|---|---|
| **Proximidad** | ¿A qué distancia está? | Dos geometrías y su incertidumbre | "A 300 m (entre 0 y 600) de un vertedero mapeado" | "Asociado al vertedero" |
| **Intersección** | ¿Se superponen? | Geometrías comparables | "La envolvente térmica se superpone en 40 % con el parque" | "Se quemó el 40 % del parque" |
| **Exposición** | ¿Qué elementos quedan dentro de una zona de peligro definida? | Un peligro delimitado, un elemento y un criterio escrito | "1.200 residentes a menos de 5 km de la envolvente" | "1.200 personas afectadas" |
| **Causalidad** | ¿Lo originó? | Investigación de causa o evidencia fechada independiente | "Según el parte [organismo, fecha, enlace], se inició en el predio" (fórmula, no un caso real) | "Causado por el vertedero, por su cercanía" |

El paso de un nivel al siguiente **exige datos nuevos**, no un umbral más estricto.

**Caso que lo demuestra (31/12/2024, Bariloche).** El evento estaba dentro del vertedero (intersección). El fuego salió hacia pastizales y llegó a menos de 50 m de viviendas (exposición real). La nota de prensa lo describe como reactivación de un foco anterior y no establece la causa. Ver [RESEARCH_REPORT.md](RESEARCH_REPORT.md) §3.2.

## 2. Incertidumbre de posición

### 2.1 Fuentes de error

| Origen | Magnitud | Tratamiento |
|---|---|---|
| Huella del sensor VIIRS | ~375 m en el nadir, mayor hacia los bordes | Usar `footprint_radius_km` de cada detección |
| Ubicación dentro del píxel | El fuego puede estar en cualquier parte de la huella | La huella es una zona de posibilidad, no un punto |
| Digitalización de la capa | Raramente declarada | Medirla por contraste entre fuentes |
| Actualización | De 2010 a 2026 según la capa | `temporal_validity` |

Ejemplo medido: los dos polígonos del vertedero de Bariloche solo comparten 42,7 ha de unas 72 ha totales (IoU ≈ 0,59). La duda sobre el borde es del mismo orden que la huella del sensor.

### 2.2 Regla

- **Distancia:** informar valor central e intervalo. El mínimo se calcula desde el borde de la huella; el máximo, desde el extremo opuesto.
- **Superposición:** usar la fracción de la huella dentro del polígono. Un punto dentro o fuera da una falsa sensación de certeza.
- **Centroide del evento:** solo para eventos chicos. En el evento más extenso del catálogo, cuya envolvente mide unos 60 km de diagonal, no describe nada: usar las detecciones.

## 3. Cálculo de distancias y áreas

| Operación | Método propuesto | Motivo |
|---|---|---|
| Distancia | Tipo `geography` de PostGIS (elipsoide) | El AOI cruza el límite entre UTM 18S y 19S (−72°) |
| Preselección | `ST_DWithin` con índice GiST | Rendimiento |
| Áreas y fracciones | Proyección de igual área, por ejemplo EPSG:6933 | Comparabilidad entre eventos |
| Pendiente | Sobre el DEM en proyección métrica local | Los grados no son unidades de distancia |

El motor actual usa haversine con radio de 6.371 km y UTM dinámica por evento. Es adecuado para lo que hace. La diferencia con el elipsoide debe medirse y documentarse, sin cambiar el motor.

## 4. Métodos por pregunta

### 4.1 Sitios térmicos antropogénicos

1. Construir la unión de IGN y OSM, agrupada por predio y revisada a mano.
2. Calcular solape, distancia con intervalo y recurrencia por satélite.
3. Mostrar el contexto como **dato adjunto**, por ejemplo: "coincide con vertedero mapeado; 9 eventos previos o posteriores en el sitio".
4. No cambiar `evidence_tier`. Si un operador busca confirmar, crea un `ExternalEvidenceRecord` con documento fechado.

**Se rechaza la máscara de exclusión.** Eliminaría incendios que nacen en el predio y se propagan, que son los de mayor interés en la interfaz.

### 4.2 Áreas protegidas

- Informar la fracción de envolvente por unidad, sin sumar categorías superpuestas (parque, reserva, biosfera, patrimonio mundial).
- Calcular con IGN y con Ambiente. Si el resultado cambia de "dentro" a "fuera", marcar `boundary_sensitive`.
- La envolvente térmica excede a la cicatriz entre 1,4 y 33,6 veces según Phase 1.3. **No convertir fracciones en hectáreas.**

### 4.3 Exposición de localidades e infraestructura

- Distancias fijadas antes de mirar resultados: 1, 5 y 10 km†, informadas siempre juntas.
- Población: asignar a zonas edificadas dentro del radio censal (método dasimétrico), no de modo uniforme. En un radio rural extenso el reparto uniforme ubica personas donde no hay casas.
- Informar el año del censo y advertir que excluye turistas.
- Infraestructura lineal: longitud por distancia. Una traza cercana no implica daño.
- La exposición al **humo** no se deriva de la distancia; corresponde a Phase 2.

### 4.4 Interfaz urbano-forestal

Comparar dos definiciones y reportar el desacuerdo:

| Definición | Criterio | Uso |
|---|---|---|
| Schug et al. (2023) | Mapa global de 10 m, clases de mezcla y contacto | Referencia homogénea |
| Sanucci et al. (2022) | Viviendas que bordean o están a < 500 m de parches de vegetación ≥ 20 ha, con ajuste por pendiente | Referencia regional |

La interfaz describe una configuración, **no un nivel de riesgo**.

### 4.5 Cobertura, topografía y ecología

- Usar la clase previa al evento, con al menos dos productos.
- Resumir por fracciones de la huella, nunca por el píxel del centroide.
- Comparar contra un fondo adecuado: el terreno disponible en la región, no solo el quemado. Sin eso, "el 70 % de los eventos está en bosque" no informa nada.

## 5. Cómo evitar asociaciones engañosas

| Riesgo | Cómo aparece | Control |
|---|---|---|
| Siempre hay un vecino más cercano | Todo evento tiene "una cantera más próxima" | Informar solo dentro de un máximo fijado; si no, `checked_none_found` |
| Densidad de elementos | Cerca de ciudades todo está cerca de todo | Comparar con un nulo que respete la distancia a poblaciones |
| Repetición | 10 eventos en un predio se cuentan como 10 pruebas | Analizar por **sitio**; agrupar errores por sitio |
| Muchas pruebas | Cruzar 20 capas produce coincidencias | Declarar capas e hipótesis antes; corregir por comparaciones múltiples |
| Umbral elegido después | Ajustar el radio hasta captar los casos conocidos | Fijar radio por física del sensor y mostrar sensibilidad |
| Circularidad | Validar vertederos con etiquetas creadas por cercanía a vertederos | Exigir evidencia fechada independiente |
| Desfase temporal | Polígono dibujado tras el evento | `temporal_validity` y análisis solo con capas anteriores |
| Unidad espacial modificable | El resultado depende de usar radio, departamento o grilla | Repetir con dos unidades |
| Capa incompleta | "No hay vertedero cerca" en una zona sin relevar | Zona de cobertura explícita |
| Sesgo de detección | VIIRS no ve bajo nubes; el catálogo no es la población de incendios | Declarar que se describen **detecciones** |
| Cambio de satélite | S-NPP dejó de entregar datos el 02/11/2026 | Calcular recurrencia por sensor |

El radio de 1,2 km usado en Phase 1.3 ilustra el quinto riesgo: su justificación no está documentada. El resultado, sin embargo, es estable: con OSM hay 16 eventos a 0,75 km y los mismos 16 a 1,2 km.

## 6. Modelo nulo para coincidencias

El azar uniforme es un contraste demasiado fácil. Se propone:

1. Estratificar el AOI por distancia a localidades y por accesibilidad.
2. Reubicar los eventos al azar **dentro de su estrato**, al menos 999 veces.
3. Comparar la cantidad de **sitios** con coincidencia, no de eventos.
4. Repetir con capas de control sin emisión térmica esperable, como cementerios o escuelas.

Si las capas de control también dan positivo, el método mide cercanía a la ciudad y no fuentes térmicas.

## 7. Evidencia mínima para reconsiderar un clasificador

Hoy no están dadas las condiciones. Se propone exigir **todas**:

| Requisito | Situación actual |
|---|---|
| Etiquetas independientes de la distancia | 7 eventos con prensa fechada, todos en un sitio |
| Al menos 20 sitios antropogénicos distintos† | 1 con evidencia; 10 mapeados |
| Clase para fenómenos mixtos | No existe en `phenomenon_label` |
| Validación dejando sitios completos afuera | Imposible con un sitio |
| Costo de error definido por usuarios | No definido. Omitir un incendio de interfaz es más grave que mostrar una falsa alarma |
| Superar una regla simple | Regla de referencia no definida |

El valor de 20 es un punto de partida para la discusión. Debe reemplazarse por un cálculo de precisión estadística.

## 8. Validación de las capas

| Prueba | Método | Criterio inicial† |
|---|---|---|
| Integridad de descarga | `retrieved_count = numberMatched` | 100 % |
| Validez geométrica | `ST_IsValid` tras reparación registrada | 100 % |
| Punto de control | Consultas con respuesta conocida por capa | 100 % |
| Concordancia entre fuentes | IoU y diferencia simétrica | Informar; sin umbral de aprobación |
| Completitud de sitios | Muestra de zonas revisada en imagen de alta resolución, a ciegas respecto de los eventos | Informar con intervalo de confianza |
| Exactitud de cobertura local | Muestra estratificada de puntos interpretados en Patagonia | Informar matriz de confusión |
| Reproducibilidad | Dos corridas con las mismas versiones | `content_sha256` idéntico |

La completitud se revisa **sin mirar dónde están los eventos**. Si se buscan vertederos solo donde hay detecciones, la coincidencia queda garantizada.
