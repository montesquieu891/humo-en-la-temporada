# Borradores de consultas a organismos — HUMO Phase 4

**Estado al 25/12/2026:** borradores. **No se envió ninguno.**
**Responsable del envío:** Andres (D6 de la [propuesta](PHASE_4_IMPLEMENTATION_PROPOSAL.md)).
**Origen:** §6 de la propuesta. Los datos citados salen del [catálogo](DATA_SOURCE_CATALOG.md) y del [informe](RESEARCH_REPORT.md).

## Antes de enviar

1. **Completar los corchetes.** El texto no afirma ninguna pertenencia institucional: agregala solo si corresponde.
2. **Revisar la frase sobre uso comercial.** Está en las consultas de licencia porque la respuesta depende de eso. No conviene omitirla.
3. **No adelantar las fechas de las detecciones** a Bariloche, SPLIF, SPMF ni Neuquén. Si las reciben, pueden buscar solo esas y la respuesta deja de ser independiente. Los correos piden el registro completo del período.
4. **Fijar la regla de comparación antes de leer las respuestas:** cuántas horas de diferencia se aceptan entre un parte y una detección. Va en el pre-registro (etapa 4.0).

## Destinatarios y canales

Revisados el 25/12/2026. Que una dirección esté publicada no garantiza que la atiendan.

| N.º | Destinatario | Canal | Dónde figura |
|---|---|---|---|
| 1 | Municipalidad de Bariloche | Formulario de acceso a la información | [Sitio municipal](https://www.bariloche.gov.ar/infopublica/) |
| 2 | Subsecretaría de Ambiente (IDE Ambiental) | ideambiental@jefatura.gob.ar | [Contacto del geoservicio](https://geo.ambiente.gob.ar/geoserver/ows?service=wfs&version=2.0.0&request=GetCapabilities) |
| 3 | SPLIF, Río Negro | splifcentralbariloche@gmail.com y splif@elbolson.com | [Sitio del SPLIF](https://splif.rionegro.gov.ar/contacto) |
| 4 | SPMF, Chubut | bosques@chubut.gov.ar (Secretaría de Bosques, de la que depende) | [Manejo del fuego](https://bosques.chubut.gov.ar/manejo-del-fuego/) |
| 5 | Manejo del Fuego, Neuquén | **Correo no encontrado.** Bases: Paimún y Chimehuín (Junín de los Andes); Av. Mirador y Pasaje Quila Quina (San Martín de los Andes) | Capa "Manejo del fuego" del [WFS de COPADE](https://giscopade.neuquen.gov.ar/geoserver/ows?service=wfs&request=GetCapabilities), actualizada el 29/08/2025 |
| 6 | IGN | bdgi@ign.gob.ar, con copia a infogeo@ign.gob.ar | Metadatos de [vertederos](https://www.ign.gob.ar/capas-sig/metadata/areas_de_gestion_de_residuos_AB000.pdf) y de [áreas protegidas](https://www.ign.gob.ar/capas-sig/metadata/area_protegida.pdf) |
| 7 | APN | sib@apn.gob.ar, con copia a mentrada@apn.gob.ar | [Contactos del SIB](https://sib.gob.ar/institucional/contactos) y [sitio de APN](https://www.argentina.gob.ar/parquesnacionales) |
| 8 | COPADE, Neuquén | sigcopade@neuquen.gov.ar | Descripción de una capa de su WFS |
| 9 | CONAE | atencion.usuario@conae.gob.ar | [Contacto](https://www.argentina.gob.ar/ciencia/conae/institucional/contacto) |
| 10 | CIEFAP | info@ciefap.org.ar | [Sitio del CIEFAP](https://www.ciefap.org.ar/) |

**Orden sugerido:** 1 y 2 primero. Después 3, 4 y 5, que también aportan evidencia fechada. El resto puede salir en cualquier momento.

**Si no responden:** los organismos nacionales (2, 6, 7 y 9) están alcanzados por la [Ley 27.275](https://www.argentina.gob.ar/normativa/nacional/265949/texto): 15 días hábiles, prorrogables de forma excepcional por otros 15. Se puede iniciar un pedido formal desde la [página de la Agencia](https://www.argentina.gob.ar/aaip/accesoalainformacion). No se verificaron los plazos municipales y provinciales, ni si la ley alcanza al CIEFAP.

---

## 1. Municipalidad de Bariloche

El formulario pide sector, área y tema. Opciones posibles: "Ambiente y Desarrollo Urbano" o "Servicios Públicos" como área, y "Medio Ambiente" como tema. No se verificó qué área administra hoy el vertedero. El envío tiene reCAPTCHA y lo completás vos.

**Asunto:** Registro de incendios en el vertedero municipal, noviembre de 2023 a marzo de 2026

Buenos días:

Mi nombre es [nombre] y trabajo en HUMO, un proyecto que estudia incendios en la cordillera a partir de focos de calor satelitales. El satélite detecta calor, pero no distingue un incendio forestal de uno en un predio de residuos. Para no confundirlos necesitamos registros locales.

Solicito la siguiente información sobre el vertedero municipal:

1. El listado de incendios, focos o reactivaciones entre el 01/11/2023 y el 31/03/2026, con fecha y, si consta, hora de inicio y de extinción.
2. En cada caso, si el fuego quedó dentro del predio o salió de él, y qué se quemó (residuos, pastizal u otra vegetación).
3. El perímetro operativo del predio en formato digital (KML, SHP o similar), con su fecha.
4. Si en ese período hubo quemas autorizadas u otras fuentes de calor habituales en el predio.
5. Si el registro es completo o hay meses sin datos.

Si solo existen partes sueltos o planillas, también nos sirven. No necesitamos datos personales. Si corresponde pedirlo a otra área, agradezco que me lo indiquen.

Podemos compartir con ustedes el resultado de la comparación.

Saludos,
[nombre]
[contacto]

---

## 2. Subsecretaría de Ambiente (IDE Ambiental)

**Asunto:** Licencia y datos de las capas de bosque, plantaciones y áreas protegidas del geoservicio

Buenos días:

Mi nombre es [nombre] y trabajo en HUMO, un proyecto que estudia incendios en la cordillera de Neuquén, Río Negro y Chubut. Hoy lo usamos para investigación y evaluamos ofrecer más adelante un servicio, que podría ser pago. Antes de usar sus capas queremos respetar las condiciones correctas.

**Licencia**

1. El geoservicio declara "Creative Commons. Esta licencia es una licencia libre", sin indicar la variante. ¿Cuál es (por ejemplo, CC BY, CC BY-SA o CC BY-NC)? ¿Rige para todas las capas?
2. ¿Qué cita debemos usar?

**Datos**

3. El informe de cobertura de bosque andino patagónico 2017 indica que los datos aún no contaban con una evaluación de exactitud. ¿Se hizo después? ¿Hay una versión más reciente del mapa?
4. ¿A qué fecha corresponden las capas `forestacion_macizos` y `forestacion_cortinas`? No encontramos ese dato en los atributos.
5. ¿Existe un inventario georreferenciado de basurales y vertederos que incluya la región andina? Si existe, ¿cómo se puede consultar?

Si alguna pregunta corresponde a otra dirección, agradezco que la deriven o me indiquen el contacto.

Saludos,
[nombre]
[contacto]

---

## 3. SPLIF, Río Negro (centrales Bariloche y El Bolsón)

**Asunto:** Consulta sobre intervenciones en basurales y dos zonas puntuales, noviembre de 2023 a marzo de 2026

Buenos días:

Mi nombre es [nombre] y trabajo en HUMO, un proyecto que estudia incendios en la cordillera a partir de focos de calor satelitales. Necesitamos registros de campo para saber qué ocurrió en algunos lugares donde el satélite detecta calor.

Les consulto si pueden compartir, para el período del 01/11/2023 al 31/03/2026:

1. Las intervenciones en estos lugares, con fecha, hora aproximada, qué se quemó y superficie estimada:
   - vertedero municipal de Bariloche (−41,173; −71,353);
   - predio de residuos al noreste de El Bolsón (−41,858; −71,416);
   - alrededor de 1 km de un punto al este de Bariloche (−41,160; −71,315).
2. Si en esos lugares hubo quemas autorizadas.
3. Si conocen alguna fuente de calor habitual en la tercera zona. No logramos identificarla.
4. Si existe un mapa que delimite qué áreas atiende el SPLIF y cuáles corresponden a Parques Nacionales.

No les anticipamos las fechas de las detecciones para no condicionar la respuesta. Podemos enviárselas después.

Sabemos que están en plena temporada. Si no pueden responder ahora, díganme cuándo conviene volver a escribir. Si el pedido debe ir por otra vía, agradezco que me la indiquen.

Saludos,
[nombre]
[contacto]

---

## 4. Servicio Provincial de Manejo del Fuego, Chubut

**Asunto:** Consulta para el SPMF: intervenciones en basurales y una zona de Esquel, noviembre de 2023 a marzo de 2026

Buenos días:

Mi nombre es [nombre] y trabajo en HUMO, un proyecto que estudia incendios en la cordillera a partir de focos de calor satelitales. Necesitamos registros de campo para saber qué ocurrió en algunos lugares donde el satélite detecta calor. Les pido que deriven esta consulta al Servicio Provincial de Manejo del Fuego.

Para el período del 01/11/2023 al 31/03/2026, ¿pueden compartir?:

1. Las intervenciones en estos lugares, con fecha, hora aproximada, qué se quemó y superficie estimada:
   - basurero de la zona de Lago Puelo (−42,025; −71,550);
   - basurero de la zona de El Hoyo (−42,063; −71,492);
   - predio de residuos de la zona de Esquel (−42,937; −71,167);
   - alrededor de 1 km de un punto cercano al aeropuerto de Esquel (−42,906; −71,146).
2. Si en esos lugares hubo quemas autorizadas.
3. Si conocen alguna fuente de calor habitual en la última zona. No logramos identificarla.
4. Si existe un mapa que delimite qué áreas atiende el SPMF y cuáles corresponden a Parques Nacionales.

No les anticipamos las fechas de las detecciones para no condicionar la respuesta. Podemos enviárselas después.

Sabemos que están en plena temporada. Si no pueden responder ahora, díganme cuándo conviene volver a escribir.

Saludos,
[nombre]
[contacto]

---

## 5. Manejo del Fuego, Neuquén

Falta el correo. Antes de enviarlo, pedirlo en una de las bases o en la Secretaría de Emergencias y Gestión de Riesgos.

**Asunto:** Consulta sobre intervenciones en basurales de la zona sur, noviembre de 2023 a marzo de 2026

Buenos días:

Mi nombre es [nombre] y trabajo en HUMO, un proyecto que estudia incendios en la cordillera a partir de focos de calor satelitales. Necesitamos registros de campo para saber qué ocurrió en algunos lugares donde el satélite puede detectar calor.

Para el período del 01/11/2023 al 31/03/2026, ¿pueden compartir?:

1. Las intervenciones en estos lugares, con fecha, hora aproximada, qué se quemó y superficie estimada:
   - basurero de Junín de los Andes (−39,982; −71,080);
   - basurero municipal de San Martín de los Andes (−40,130; −71,218);
   - basurero de Las Coloradas (−39,560; −70,591).
2. Si en esos lugares hubo quemas autorizadas.
3. Si alguno de los tres predios está cerrado o cambió de lugar, y desde cuándo.
4. Si existe un mapa que delimite qué áreas atiende la Provincia y cuáles corresponden a Parques Nacionales.

No les anticipamos si hubo detecciones ni sus fechas, para no condicionar la respuesta. Podemos enviárselas después.

Sabemos que están en plena temporada. Si no pueden responder ahora, díganme cuándo conviene volver a escribir.

Saludos,
[nombre]
[contacto]

---

## 6. Instituto Geográfico Nacional

**Asunto:** Condiciones de uso de las capas SIG y actualización de la capa de vertederos

Buenos días:

Mi nombre es [nombre] y trabajo en HUMO, un proyecto que estudia incendios en la cordillera de Neuquén, Río Negro y Chubut. Hoy lo usamos para investigación y evaluamos ofrecer más adelante un servicio, que podría ser pago.

**Condiciones de uso**

1. Los metadatos de las capas SIG indican "Libre uso de la información, cumpliendo con la cita adecuada". ¿Ese texto permite usar las capas en un servicio pago?
2. ¿Permite publicar capas derivadas, por ejemplo recortadas o combinadas con otras fuentes?
3. Las condiciones del paquete cartográfico para QGIS limitan el uso comercial a obras derivadas y prohíben alterar la información. ¿Rigen también para las capas que se descargan sueltas?

**Capa de vertederos (`areas_de_gestion_de_residuos_AB000`)**

4. El metadato es del 24/10/2021 y varios polígonos citan imágenes de 2010. ¿Hay una actualización prevista?
5. ¿Se puede saber si cada sitio está activo o cerrado?
6. En OpenStreetMap encontramos sitios en las zonas de El Bolsón, Lago Puelo, El Hoyo y Esquel que no figuran en la capa. ¿Les sirve que enviemos el listado para revisarlo?

Saludos,
[nombre]
[contacto]

---

## 7. Administración de Parques Nacionales

**Asunto:** Capa oficial de límites de parques y reservas nacionales, y fecha de corte

Buenos días:

Mi nombre es [nombre] y trabajo en HUMO, un proyecto que estudia incendios en la cordillera de Neuquén, Río Negro y Chubut. Queremos indicar correctamente qué parte de un evento ocurre dentro de Lanín, Nahuel Huapi, Los Arrayanes, Lago Puelo y Los Alerces.

1. ¿Cuál es la capa oficial vigente de límites, con separación entre parque y reserva nacional? ¿Dónde se descarga?
2. ¿A qué fecha corresponde y cada cuánto se actualiza?
3. En el geoservicio de Ambiente hay varias capas, entre ellas `APN_limite_areas_wgs84` y `ParquesNacionale_limites_marzo2022`. ¿Alguna es la oficial? La segunda nos devolvió solo dos objetos.
4. Al comparar la capa de Ambiente con la del IGN, la mayor diferencia relativa está en Lago Puelo: 275,9 y 272,3 km². ¿Cuál deberíamos usar?
5. ¿Qué licencia y qué cita corresponden? Hoy el uso es de investigación y evaluamos ofrecer más adelante un servicio, que podría ser pago.

Si la consulta corresponde a otra área, agradezco que la deriven.

Saludos,
[nombre]
[contacto]

---

## 8. COPADE, Neuquén

**Asunto:** Condiciones de uso de las capas de GIS COPADE

Buenos días:

Mi nombre es [nombre] y trabajo en HUMO, un proyecto que estudia incendios en la cordillera. Nos interesan estas capas de su servicio WFS:

- `copade:cobertura_bosque_2021`
- `copade:tipo_forestal_cob_suelo`
- `copade:areas_naturales_protegidas_provinciales`

El servicio declara "NONE" en restricciones de acceso y no encontramos una licencia. Les consulto:

1. ¿Bajo qué condiciones se pueden usar? Hoy el uso es de investigación y evaluamos ofrecer más adelante un servicio, que podría ser pago.
2. ¿Se pueden redistribuir, completas o como capas derivadas? ¿Con qué cita?
3. ¿Qué escala y qué exactitud tiene la cobertura de bosque 2021? ¿Hay un documento metodológico?
4. ¿Cuál es la fecha de la capa de áreas protegidas provinciales?

Saludos,
[nombre]
[contacto]

---

## 9. CONAE

**Asunto:** Condiciones de uso de los geoservicios y fecha de la capa de ejidos urbanos

Buenos días:

Mi nombre es [nombre] y trabajo en HUMO, un proyecto que estudia incendios en la cordillera de Neuquén, Río Negro y Chubut. Consultamos el servicio WFS de geoservicios.conae.gov.ar, que declara "NONE" en restricciones de acceso. No encontramos una licencia.

1. ¿Bajo qué condiciones se pueden usar y redistribuir las capas vectoriales? Hoy el uso es de investigación y evaluamos ofrecer más adelante un servicio, que podría ser pago.
2. ¿Qué cita corresponde?
3. Sobre `FocosDeCalor:ejidos_urbanos`: ¿a qué fecha corresponden los límites y a qué año el dato de habitantes?

Saludos,
[nombre]
[contacto]

---

## 10. CIEFAP

**Asunto:** Consulta sobre mapas o modelos de combustibles y sobre el mapa de bosque andino patagónico 2017

Buenos días:

Mi nombre es [nombre] y trabajo en HUMO, un proyecto que estudia incendios en la cordillera de Neuquén, Río Negro y Chubut. Buscamos información de combustibles vegetales y no queremos asignar valores a clases de cobertura sin validación.

1. ¿Existe un mapa de combustibles de la región o de alguna zona, aunque sea parcial? Si no es público, ¿se puede solicitar?
2. Encontramos la referencia de Bianchi y otros (2012) sobre modelos de combustible del ecotono bosque-estepa, pero no pudimos leer el texto completo. ¿Nos lo pueden compartir? ¿Hay trabajos posteriores?
3. ¿Se puede relacionar esos modelos con las clases del mapa de cobertura de bosque 2017? ¿Con qué límites?
4. ¿Se hizo una evaluación de exactitud de ese mapa después de su publicación?
5. ¿Qué condiciones de uso y qué cita corresponden? Hoy el uso es de investigación y evaluamos ofrecer más adelante un servicio, que podría ser pago.

Saludos,
[nombre]
[contacto]

---

## Registro de envíos

Completar a mano. Guardar cada respuesta con su fecha y remitente: una respuesta sobre licencias solo sirve si queda por escrito.

| N.º | Destinatario | Enviada | Respondida | Resultado |
|---|---|---|---|---|
| 1 | Municipalidad de Bariloche | | | |
| 2 | Subsecretaría de Ambiente | | | |
| 3 | SPLIF | | | |
| 4 | SPMF Chubut | | | |
| 5 | Manejo del Fuego, Neuquén | | | |
| 6 | IGN | | | |
| 7 | APN | | | |
| 8 | COPADE | | | |
| 9 | CONAE | | | |
| 10 | CIEFAP | | | |

Una respuesta que confirme o refute un evento no cambia `evidence_tier` por sí sola: una persona debe cargarla en `external_evidence`, con su fecha y su fuente (D1).
