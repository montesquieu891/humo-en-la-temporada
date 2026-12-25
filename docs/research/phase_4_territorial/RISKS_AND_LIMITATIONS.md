# Riesgos y limitaciones — HUMO Phase 4

**Escala:** severidad por su efecto en una afirmación pública o en una decisión. La probabilidad es un juicio del equipo de investigación, salvo donde dice "observado".

## 1. Riesgos prioritarios

| ID | Riesgo | Severidad | Probabilidad | Mitigación | Señal de alarma |
|---|---|---|---|---|---|
| R-01 | **Ocultar un incendio real** por usar vertederos como máscara | Crítica | Observado: el evento del 31/12/2024 combinó ambos | Contexto adjunto; nunca excluir ni bajar el nivel | Un filtro elimina eventos por ubicación |
| R-02 | **Validación circular:** evaluar la capa con etiquetas hechas por cercanía | Crítica | Observado en las etiquetas `landfill_urban` de 1.3 | Exigir evidencia fechada e independiente | Exactitud cercana a 100 % en vertederos |
| R-03 | **Capa incompleta leída como ausencia** | Alta | Observado: IGN tiene 4 de 10 sitios | Unir fuentes; estado `outside_coverage`; muestreo de completitud | Mensajes del tipo "sin fuentes cercanas" |
| R-04 | **Descarga truncada sin error** | Alta | Observado: 28.000 de 233.918 | Comparar conteos y paginar | Totales redondos |
| R-05 | **Confundir envolvente con área quemada** en parques o bosques | Alta | Alta | Informar fracciones, no hectáreas, hasta Phase 3 | Texto con "hectáreas afectadas" |
| R-06 | **Licencia incompatible** con el producto comercial | Alta | Media | Matriz de licencias, esquema ODbL separado, consultas a organismos | Capa con `license_status` distinto de `clear` en Phase 8 |
| R-07 | **Desfase temporal** | Alta | Observado: polígonos OSM posteriores a los eventos | `temporal_validity`; cobertura previa al evento | Capa sin fecha de referencia |
| R-08 | **Generalizar desde un sitio** | Alta | Alta | Analizar por sitio; sin clasificador | Métricas por evento sin agrupar |

## 2. Riesgos de datos

| ID | Riesgo | Detalle | Mitigación |
|---|---|---|---|
| D-01 | Exactitud temática desconocida | El mapa de bosque 2017 declara no tenerla; MapBiomas Argentina no la publicó para Patagonia | Validación local con muestra de puntos |
| D-02 | Matorral mal representado | WorldCover informa baja exactitud en arbustos. El matorral es central en el fuego patagónico | Dos productos y desacuerdo informado |
| D-03 | Población sin turistas | El censo cuenta residentes; el pico de incendios coincide con el verano | Llamarla "residente"; no presentarla como afectados |
| D-04 | Viviendas bajo dosel | Las huellas automáticas pueden omitirlas, justo en la interfaz | Contrastar con radios censales |
| D-05 | Distribución eléctrica ausente | Solo hay alta tensión en Energía | Declarar la capa como parcial |
| D-06 | DEM de superficie | Copernicus incluye el dosel; altera la pendiente en bosque | Contrastar con MDE-Ar |
| D-07 | Límites en disputa o desactualizados | IGN y Ambiente difieren hasta un 2 % en Lago Puelo | Marca `boundary_sensitive` |
| D-08 | Franja chilena sin capas argentinas | El AOI llega a −72,3° | Definir si se recorta o se suman fuentes chilenas |
| D-09 | Saltos en límites provinciales | Neuquén tiene capas propias; Chubut y Río Negro no fueron accesibles | Priorizar capas regionales homogéneas |
| D-10 | OSM refleja interés de los voluntarios | Más detalle en zonas turísticas. Un incendio notorio puede motivar una edición | Congelar versión y registrar fecha de creación |

## 3. Riesgos operativos

| ID | Riesgo | Mitigación |
|---|---|---|
| O-01 | Servicios oficiales inestables: IGN no entregó capacidades, Transporte tiene el certificado vencido | Copia local versionada; el producto nunca consulta en vivo |
| O-02 | Cambio de URL o de nombre de capa | Prueba automática mensual con alerta |
| O-03 | Reorganización de organismos públicos | Guardar documentación junto con el dato |
| O-04 | Trabajo manual de curación subestimado | Limitar la revisión inicial a sitios térmicos del AOI |
| O-05 | Dependencia de una persona para etiquetar | Doble revisión en una submuestra y acuerdo informado |
| O-06 | Fin de S-NPP (02/11/2026) | Recurrencia por sensor; no mezclar series sin calibrar |

## 4. Riesgos de interpretación y uso

- **Responsabilidad y reputación.** Decir que un evento "proviene" de un predio atribuye un hecho a su operador. Solo puede afirmarse citando a la autoridad que lo determinó.
- **Falsa tranquilidad.** Un usuario puede leer "coincide con vertedero" como "no es grave". El humo del incendio de febrero de 2026 en el vertedero cubrió amplios sectores de Bariloche y llegó a Dina Huapi, según la [prensa](https://www.anbariloche.com.ar/noticias/2026/02/28/102634-tres-dias-de-operativo-para-controlar-el-incendio-en-el-vertedero-que-cubrio-de-humo-a-bariloche).
- **Infraestructura sensible.** Aunque los datos eléctricos sean públicos, combinarlos con exposición al fuego crea información nueva. Evaluar el nivel de detalle público con los operadores.
- **Comunidades.** Existen capas de pueblos originarios en los servicios consultados. No se propone usarlas sin una necesidad definida y consulta previa.
- **Jurisdicción.** `fire_authority_presumed` es orientativa. En una emergencia no reemplaza a las autoridades.

## 5. Límites de esta investigación

1. Relevamiento de escritorio de un día, sin contacto con organismos.
2. Las fuentes con marca **S** se conocen solo por un buscador. Las **P** tienen datos sin confirmar.
3. El cruce con vertederos es exploratorio y no pre-registrado.
4. La evidencia de prensa proviene de un solo medio.
5. No se midió rendimiento.
6. No se evaluaron fuentes chilenas ni las de pago.
7. Las licencias requieren revisión legal antes de Phase 8.

## 6. Qué no debe afirmar HUMO al terminar Phase 4

- Que un evento es o no un incendio forestal por su ubicación.
- Cuántas hectáreas de un parque se quemaron.
- Cuántas personas fueron afectadas.
- Que una zona sin elementos mapeados está libre de fuentes térmicas.
- Que una zona de interfaz tiene más riesgo, sin un modelo validado.
- Que un predio originó un incendio.
