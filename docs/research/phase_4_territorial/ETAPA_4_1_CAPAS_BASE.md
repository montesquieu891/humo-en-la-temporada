# Etapa 4.1 — Capas de base

**Fecha:** 25/12/2026. **Autorización:** del usuario, el 25/12/2026.
**Estado:** capas descargadas, validadas y congeladas. No se cruzaron con eventos.
**Respaldo:** [propuesta](PHASE_4_IMPLEMENTATION_PROPOSAL.md) §3, [pre-registro](PREREGISTRO_PHASE_4.md) §4 y [catálogo](DATA_SOURCE_CATALOG.md).

## 1. Qué se hizo

- Un módulo nuevo, [humo_platform/territory/](../../../humo_platform/territory/), que descarga, normaliza, versiona y contrasta las capas.
- 16 capas de fuente y una derivada, en GeoParquet con manifiesto.
- 29 pruebas en [tests/test_territory.py](../../../tests/test_territory.py).

**No se tocó** ningún archivo existente del motor, la base de datos ni el roadmap. Una prueba verifica que el motor no importa este módulo ni al revés (D1).

## 2. Capas congeladas

"Área" es el AOI. Las capas incluyen unos 20 km más alrededor, para medir distancias de hasta 10 km a eventos cercanos al borde.

| Tema | Capa | Rol | Registros | En el área | Versión |
|---|---|---|---:|---:|---|
| Áreas protegidas | `ambiente_areas_protegidas` | Principal, nacionales | 5 | 5 | `8b6ee7d4` |
| | `ign_area_protegida` | Principal, provinciales; contraste, nacionales | 23 | 21 | `950447ae` |
| Límites | `indec_departamentos` | Principal | 13 | 12 | `eabe16f8` |
| | `indec_gobiernos_locales` | Principal | 33 | 26 | `f6e9f8ea` |
| | `ign_provincia` | Contraste | 3 | 3 | `1c8f3e92` |
| | `ign_departamento` | Contraste | 13 | 12 | `68884028` |
| | `ign_municipio` | Contraste | 26 | 20 | `d92bdefc` |
| Localidades | `indec_localidades` | Principal | 58 | 50 | `92e8ad46` |
| | `ign_localidad_bahra` | Contraste | 46 | 40 | `a143ab58` |
| Rutas | `ign_vial_nacional` | Principal | 113 | 111 | `6466305a` |
| | `ign_vial_provincial` | Principal | 245 | 224 | `ed616992` |
| | `ign_vial_terciaria` | Principal | 3.636 | 3.460 | `f627e6e7` |
| | `osm_rutas` (ODbL) | Contraste | 38.127 | 25.501 | `027fadea` |
| Alta tensión | `energia_at_lineas` | Principal | 9 | 9 | `abef5aca` |
| | `energia_at_lineas_b` | Contraste | 10 | 10 | `525a9219` |
| | `ign_lineas_energia` | Contraste | 1.781 | 1.734 | `e9faf3db` |
| Cobertura | `cobertura_argentina` | Derivada del INDEC | 1 | 1 | `78e3025e` |

La versión es el comienzo de `content_sha256`. OSM está en `data/platform/territorial_odbl/` y el resto en `data/platform/territorial/` (D2).

**Cobertura de Argentina:** el 75,1 % del área. El resto es territorio chileno, salvo desajustes del límite, y su contexto será `outside_coverage` (D3).

## 3. Controles

| Control | Resultado |
|---|---|
| Registros recibidos frente a los que declara el servicio | Coinciden en las 14 capas que declaran un total. Los dos CSV de Energía no lo publican |
| Geometrías válidas | Todas. No hizo falta reparar ninguna de las conservadas |
| Puntos de respuesta conocida | 40 de 40, tras corregir uno (abajo) |
| Reconstrucción desde los mismos crudos | Mismo `content_sha256` en las 17 |
| Segunda descarga independiente, el mismo día | Mismo `content_sha256` en las 17 |
| Pruebas propias | 29 pasan |
| Resto de las pruebas del proyecto | 104 pasan y 9 se omiten porque necesitan PostGIS |

- **Control corregido:** se esperaba que el IGN ubicara Isla Victoria en el "Parque Nacional Nahuel Huapi" y la ubica en la "Reserva Nacional". No había respaldo para exigir esa categoría, así que el control quedó a nivel de unidad. No se resolvió cuál es la correcta.
- **Descartes:** la capa principal de Energía trae en el país 2 líneas sin geometría y 3 de un solo punto. Por su nombre o ubicación, ninguna es de la zona.
- **Repetidos:** hay una ruta terciaria duplicada en el IGN. Se conserva y se marca con un sufijo en el identificador.

## 4. Contraste entre fuentes

El acuerdo no prueba exactitud: dos capas pueden compartir origen.

| Tema | Resultado | Consecuencia |
|---|---|---|
| Parques nacionales | IoU de 0,980 (Lago Puelo) a 1,000 (Los Alerces) | Diferencias chicas; H4-4 las evalúa sobre los eventos |
| Departamentos | Los mismos 12; IoU de 0,929 (Languiñeo) a 1,000 | Los límites de Chubut y Río Negro varían más que los de Neuquén |
| Gobiernos locales | 20 en común; IoU de 0,868 (Cushamen) a 1,000. **Al IGN le faltan 6** que tiene el INDEC, entre ellos Villa Mascardi y El Manso | Mantener INDEC como principal |
| Localidades | 37 en común; 13 solo en INDEC y 3 solo en BAHRA, todas de Bariloche | BAHRA sola omitiría lugares como Los Repollos o Lago Moreno |
| Rutas nacionales y provinciales | Más del 98 % de la longitud está a 25 m o menos de una vía de OSM | Buen acuerdo |
| **Rutas terciarias** | **Solo el 61 % está a 50 m o menos de OSM; el 72 %, a 100 m** | Las distancias a caminos secundarios son inciertas |
| Rutas principales de OSM | El 90 % está a 50 m o menos de alguna del IGN | |

### Alta tensión: dos archivos oficiales distintos

Energía publica dos CSV con el mismo nombre. Uno tiene 1.299 líneas en el país y el otro 733.

- **Donde coinciden, coinciden bien:** más del 99 % del archivo chico está a 100 m o menos del grande.
- **El chico omite tres líneas de 132 kV** que están en el principal: Pilcaniyeu–Alicurá, Pilcaniyeu–Bariloche y Pío Protto–Alicurá.
- **Dos de ellas tampoco están en el IGN:** Pilcaniyeu–Alicurá (87 km en el área) y Pilcaniyeu–Bariloche (37 km). Su trazado queda con una sola fuente.
- **Se mantiene el archivo grande como principal,** que es el evaluado en el catálogo. Todo análisis de exposición eléctrica cerca de Bariloche tiene que advertirlo.

El detalle completo está en [checks.json](../../../data/platform/territorial/checks.json).

## 5. Límites

- **Fechas:** ninguna capa declara vigencia por registro. Todas llevan `valid_time_basis = unknown`.
- **Exactitud posicional:** ninguna fuente la declara. Quedó nula; no se estimó.
- **Licencias:** solo Energía y OSM figuran como claras. IGN, INDEC y Ambiente quedan `ambiguous` hasta tener respuesta a las [consultas](BORRADORES_CONSULTAS.md). Mientras tanto, uso solo en investigación.
- **Categorías superpuestas:** en `ign_area_protegida` hay parque, reserva y biosfera en el mismo lugar. No se deben sumar superficies.
- **Códigos del IGN** (superficie, tipo y estado de rutas; tensión): se guardan sin traducir, porque no se verificó su diccionario.

## 6. Qué falta del congelamiento

El pre-registro pide congelar todas las capas antes de cruzar. Quedan para las etapas 4.2 y 4.3, que esperan el cierre de la auditoría de Phase 1.3 (D5): sitios térmicos, capas de control (cementerios, escuelas y plantas de aguas residuales), cobertura del suelo, relieve y población.

## 7. Cómo repetirlo

```powershell
python -m humo_platform.territory fetch
```

```powershell
python -m humo_platform.territory build
```

```powershell
python -m humo_platform.territory check
```

- Cada descarga va a una carpeta nueva. Solo se crea una versión si cambia el contenido, y las anteriores no se reemplazan.
- Si una capa pierde más del 10 % de sus registros, la carga se rechaza.
- Los crudos y los GeoParquet no van a Git; los manifiestos sí. **Si se pierden los archivos locales, una descarga futura puede no dar la misma versión:** OSM cambia a diario. Conviene respaldarlos.
