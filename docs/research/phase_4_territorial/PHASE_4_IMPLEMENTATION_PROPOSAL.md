# Propuesta de implementación — HUMO Phase 4

**Estado:** D1 a D6 decididas el 25/12/2026. No autoriza ninguna implementación.
**Respaldo:** [RESEARCH_REPORT.md](RESEARCH_REPORT.md), [DATA_SOURCE_CATALOG.md](DATA_SOURCE_CATALOG.md) y [RISKS_AND_LIMITATIONS.md](RISKS_AND_LIMITATIONS.md).

## 1. Recomendación

**Avanzar con alcance reducido, como capa de contexto y exposición.** No incluir clasificación automática, máscaras ni combustibilidad.

Primero, los sitios térmicos: es la pieza con evidencia más fuerte de utilidad y la que el dictamen de Phase 1.3 y RM-011 dejaron como condición obligatoria.

## 2. Decisiones

### Decisiones tomadas

**D1 (25/12/2026, aprobada por el usuario): el contexto territorial solo informa. No cambia `evidence_tier`.**

- **Motivo:** una regla por ubicación habría descartado el incendio de interfaz del 31/12/2024.
- **Alcance:** vale para todas las capas que incorpore Phase 4, incluidos los vertederos. En consecuencia, no se usan como máscara ni para subir, bajar o excluir eventos.
- **Lo que no cambia:** la regla volcánica que el motor ya aplica con su propio catálogo. Tampoco la vía de confirmación: un evento se confirma o refuta solo con evidencia externa fechada, cargada por una persona en `external_evidence`.

**D2 (25/12/2026, aprobada por el usuario): se usa OpenStreetMap, en un esquema separado.**

- **Motivo:** sin OSM faltan 6 de los 10 sitios de vertederos conocidos en el AOI.
- **Alcance:** las capas de OSM y las capas derivadas de ellas van en `territorial_odbl`, aparte de las demás fuentes, y se cruzan por vista ([INTEGRATION_PROPOSAL.md](INTEGRATION_PROPOSAL.md) §3).
- **Obligaciones:** la licencia ODbL exige atribución y compartir bajo la misma licencia las bases derivadas que se publiquen.
- **Queda sin resolver:** si una vista pública que combine OSM con otras fuentes es una base derivada. Lo mismo vale para los resultados del cruce, que se guardan en `territorial_ctx` y pueden usar datos de OSM; cada fila conserva la capa de origen por `feature_uid`. Ambos requieren revisión legal antes de publicarse.

**D3 (25/12/2026, aprobada por el usuario): la primera entrega se limita a Argentina.**

- **Motivo:** no se evaluaron fuentes chilenas.
- **Alcance:** el AOI y el catálogo de eventos no cambian. Los eventos en territorio chileno, como los del volcán Villarrica, se conservan y su contexto se informa como `outside_coverage`, nunca como "sin elementos cercanos".
- **Obligación:** el producto declara este límite.

**D4 (25/12/2026, aprobada por el usuario): los rásters se guardan como COG fuera de PostgreSQL.**

- **Motivo:** es lo que ya establece RM-009. En la base quedan solo el catálogo de archivos y los resúmenes por evento.
- **Queda sin resolver:** el Engineering Gate de `PHASE_04.md` todavía pide rásters en PostGIS. No se modificó; corresponde a quien mantiene el roadmap.

**D5 (25/12/2026, aprobada por el usuario): antes de cerrar la auditoría de Phase 1.3 solo pueden hacerse las etapas 4.0 y 4.1.**

- **Motivo:** no dependen de las etiquetas en auditoría.
- **Alcance:** fija el orden de trabajo, no da permiso de inicio. Implementar la etapa 4.1 requiere una autorización explícita. Las etapas 4.2 a 4.4 esperan el cierre de la auditoría.

**D6 (25/12/2026, asumida por el usuario): Andres gestiona las consultas a organismos.**

- **Alcance:** las consultas del §6.
- **Estado:** ninguna enviada al 25/12/2026.

**Registro:** D1 a D6 constan solo en este documento. No se incorporaron a `DECISION_LOG.md`.

## 3. Etapas

El tamaño es relativo (S, M, L). El roadmap estima 2–3 semanas para toda la fase; esta investigación no midió esfuerzo, así que no lo confirma.

### Etapa 4.0 — Preparación (S)

- Enviar consultas de licencia y datos (§6). Responsable: Andres (D6).
- Pre-registrar hipótesis, distancias y capas.

**Salida:** consultas enviadas y documento de pre-registro. Las decisiones ya están registradas (§2).

### Etapa 4.1 — Capas de base (M)

| Capa | Fuente principal | Contraste |
|---|---|---|
| Áreas protegidas | Ambiente (AP-01) para nacionales; IGN (AP-02) para provinciales | Entre sí |
| Límites administrativos | INDEC (ADM-02) | IGN |
| Localidades | INDEC (POB-03) | BAHRA |
| Rutas | IGN (INF-04) | OSM |
| Alta tensión | Energía (INF-07) | IGN |

**Salida:** GeoParquet versionado, manifiestos y pruebas de integridad.

### Etapa 4.2 — Sitios térmicos (M, con trabajo manual)

- Unir IGN y OSM, agrupar por predio y revisar.
- Muestreo de completitud **a ciegas** respecto de los eventos.
- Investigar los dos sitios recurrentes sin explicación (Bariloche este y Esquel).

**Salida:** catálogo de sitios con fuente, vigencia y base de emisión.

### Etapa 4.3 — Cobertura, relieve y población (M)

- Cobertura previa al evento con dos productos y su desacuerdo.
- Pendiente y orientación.
- Población residente por radio, repartida en zonas edificadas.
- Validación local de cobertura con muestra de puntos.

**Salida:** resúmenes por evento con incertidumbre.

### Etapa 4.4 — Cruce y evaluación (M)

- Tablas de contexto para los 142 eventos, con `outside_coverage` en los que están en Chile (D3).
- Prueba de hipótesis y modelo nulo.
- Informe `TERRITORIAL_EXPOSURE_REPORT.md`, previsto en el roadmap.

**Salida:** decisión de gate.

**Orden:** 4.0 → 4.1 → 4.4, con 4.2 y 4.3 en paralelo después de 4.1. **4.2 debe terminar antes de mirar resultados de 4.4.**

**Fuera de alcance:** interfaz propia calibrada, combustibles, fuentes chilenas, activos privados y clasificación automática.

## 4. Hipótesis a pre-registrar

| ID | Hipótesis | Prueba | Se rechaza si |
|---|---|---|---|
| H4-1 | Los eventos coinciden con sitios térmicos más de lo esperable según su cercanía a localidades | Nulo estratificado, por sitio | El intervalo incluye el valor esperado, o las capas de control dan un resultado similar |
| H4-2 | Una capa de sitios térmicos aporta información que WorldCover más zonas urbanas no dan | Comparar ambos contextos en eventos con evidencia fechada | WorldCover identifica los mismos casos |
| H4-3 | La unión IGN ∪ OSM es más completa que cada una | Muestreo a ciegas | No mejora la completitud en la muestra |
| H4-4 | La elección de fuente de límites no altera la pertenencia a un parque | Recalcular con ambas | Más del 5 % de los eventos cambia de estado (valor a discutir) |

H4-2 reemplaza la redacción de H1 en `PHASE_04.md`. El caso de Bariloche motivó H4-1 y H4-2, por lo que **no puede contarse como confirmación**: la prueba debe apoyarse en otros sitios. Si no hay evidencia externa en al menos cinco sitios distintos (valor a discutir), el resultado se declara no concluyente.

## 5. Gates propuestos

**Engineering**

- [ ] `retrieved_count` igual al total declarado por el servicio en todas las capas.
- [ ] Geometrías válidas, con reparaciones registradas.
- [ ] Puntos de control correctos por capa.
- [ ] Dos corridas idénticas producen el mismo `content_sha256`.
- [ ] El motor produce los mismos eventos, con el mismo `evidence_tier`, con y sin Phase 4 (D1).
- [ ] Tiempo de cruce medido, incluida la capa de bosque.

**Scientific**

- [ ] Metadatos completos, con fecha de referencia o `unknown` explícito.
- [ ] Completitud de sitios térmicos estimada con intervalo.
- [ ] Matriz de confusión local de cobertura publicada.
- [ ] Hipótesis evaluadas según el pre-registro, incluidos resultados negativos.
- [ ] Ningún texto de salida usa lenguaje causal.

**Product**

- [ ] Toda capa expuesta tiene licencia `clear` para ese uso.
- [ ] Una muestra de usuarios interpreta "coincide con vertedero" sin leerlo como "falsa alarma".

**Criterios de detención**

- Sin aclaración de licencia: la capa se usa solo en investigación.
- Completitud de sitios menor al 50 %: se muestra como parcial y no entra en agregados (criterio del roadmap).
- Si H4-1 no se sostiene con controles, el contexto se publica como descripción, sin valor diagnóstico.

## 6. Consultas a organismos

Responsable: Andres (D6). Al 25/12/2026 no se envió ninguna.

| Destinatario | Consulta |
|---|---|
| Subsecretaría de Ambiente | Variante de Creative Commons del geoservicio; exactitud del mapa 2017; fecha de las plantaciones; inventario de basurales |
| IGN | Alcance comercial de "libre uso" para capas sueltas; actualización de la capa de vertederos |
| APN | Capa oficial de límites y su fecha de corte |
| Municipalidad de Bariloche | Fechas de incendios del vertedero y perímetro operativo |
| SPLIF, SPMF y sistema provincial de Neuquén | Partes de intervención en basurales; jurisdicción cartográfica |
| COPADE y CONAE | Condiciones de uso de los servicios |
| CIEFAP | Mapa o modelos de combustibles |

La respuesta de Bariloche es la más valiosa: convertiría 10 coincidencias espaciales en casos con evidencia oficial, o las corregiría.

## 7. Antes de empezar

1. Que la auditoría de Phase 1.3 revise el origen de las etiquetas `landfill_urban` y el caso `EVT-20240211-4186S-7141W-7cead8ac`.
2. Enviar las consultas del §6: los plazos dependen de terceros.
3. Verificar la fuente satelital operativa tras el fin de S-NPP (informe §8).
