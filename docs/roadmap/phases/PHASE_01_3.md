# Phase 1.3 — External Scientific Validation

| Gate | Estado objetivo | Criterio clave |
|---|---|---|
| **Engineering Gate** | Bloqueante | Pipeline reproducible de ingesta y almacenamiento de `ExternalEvidenceRecord`. |
| **Scientific Gate** | **Crítico / Bloqueante** | Conjunto de referencia etiquetado independientemente con procedencia documentada. |
| **Product Gate** | N/A (habilita `7A`) | Define qué afirmaciones pueden mostrarse públicamente. |

---

## 1. Objetivo
Validar las detecciones y eventos de `v1.1.0` frente a evidencia independiente (SNMF, APN, CONAE, SERNAGEOMIN/CONAF, Sentinel-2 L2A y MODIS MCD64A1) para establecer qué afirmaciones son científicamente defendibles.

## 2. Problema que resuelve
Actualmente `0/142` eventos de `v1.1.0` tienen confirmación externa; sin ground truth no es posible calcular precisión, tasa de falsos positivos ni confirmar incendios reales.

## 3. Justificación científica
Separa la detección térmica satelital de la existencia real de un incendio de vegetación y cuantifica los sesgos de FIRMS en Patagonia (omisión por nubes, falsos positivos periurbanos/volcánicos).

## 4. Justificación de producto
Habilita el estado `externally_confirmed_wildfire` en la plataforma y evita publicar falsas alarmas como incendios confirmados.

## 5. Alcance
Construcción del dataset de referencia sobre la muestra estratificada definida en [`VALIDATION_PROTOCOL.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/VALIDATION_PROTOCOL.md) (16+ eventos + muestra aleatoria de `thermal_detection` y `probable_wildfire`), ingesta de `ExternalEvidenceRecord` y cálculo de métricas de validación.

## 6. Fuera de alcance
Automatización masiva de dNBR para toda Argentina (Phase 3) o construcción de modelos predictivos (Phase 5B).

## 7. Dependencias
**Phase 1.2** aprobada (`GO`).

## 8. Fuentes de datos
SNMF, APN (SIFAP), CONAE, SERNAGEOMIN/CONAF (Chile/Villarrica), Copernicus Sentinel-2 L2A (manual/STAC), MODIS MCD64A1 v6.1 / VIIRS VNP64A1.

## 9. Disponibilidad y licencias
Sentinel-2 y MCD64A1 abiertos (Copernicus/NASA); partes SNMF/APN/CONAF requieren consulta de portales públicos o solicitud institucional formal.

## 10. Arquitectura
Módulo de carga/validación de evidencia externa (`ExternalEvidenceRecord`) acoplado al repositorio PostGIS y exportación de tabla/archivo versionado de referencia (`data/platform/validation/`).

## 11. Modelo de datos
Tabla o extensión `external_evidence` vinculada a `fire_events.event_id` con `source_agency`, `record_id`, `evidence_type`, `verified_at_utc`, `status`, `s2_scar_observed`, `notes`.

## 12. Componentes que deben desarrollarse
Cargador validado de evidencia externa (`humo_platform/validation/`), CLI `attach-external-evidence`, y scripts de evaluación estadística sobre el conjunto de referencia.

## 13. Riesgos
Falta de respuesta institucional de SNMF/APN; nubosidad persistente en escenas Sentinel-2 para incendios breves de verano; desajuste temporal entre parte administrativo y pasada satelital.

## 14. Hipótesis que deben validarse
- H1: `>= 85%` de los clusters `probable_wildfire` de `>=10` detecciones corresponden a incendios reales confirmados en S2/partes.
- H2: Todos los eventos `volcanic_or_persistent_source` de Villarrica corresponden a actividad volcánica SERNAGEOMIN y no a incendios forestales.
- H3: Eventos de 1–2 detecciones cercanos a localidades tienen una tasa significativa de falsos positivos/quemas no forestales, justificando su estado `unverified`.

## 15. Experimentos
Protocolo de validación manual en 5 capas (detección térmica, incendio real, identidad de evento, superficie quemada, severidad) sobre la muestra estratificada + análisis de errores de comisión y omisión.

## 16. Tests
Tests de integridad de carga de `ExternalEvidenceRecord`, prohibición de confirmación sin `record_id` válido, y reproducibilidad de métricas sobre el benchmark.

## 17. Métricas
Matriz de confusión por estrato (`probable_wildfire` vs `suspected_wildfire` vs `thermal_detection`), tasa de falsos positivos por causa (volcán, urbano, agrícola), cobertura de fuentes externas (% eventos verificables).

## 18. Criterios de aceptación
Benchmark documentado con `>=30` eventos etiquetados con procedencia verificable; cálculo honesto de métricas por estrato (declarando casos `unverifiable` por nubes); actualización de umbrales si la evidencia lo exige.

## 19. Entregables
Dataset de referencia en `data/platform/validation/v1_3/`, reporte `SCIENTIFIC_VALIDATION_REPORT.md` y actualización de `DATA_SOURCE_REGISTRY.md`.

## 20. Criterios de detención
Si ni Sentinel-2 ni partes oficiales permiten verificar al menos el 50% de la muestra estratificada, documentar la brecha y restringir las afirmaciones públicas de Phase 7A a "anomalías térmicas persistentes".

## 21. Estimación de esfuerzo
2–3 semanas (incluyendo tiempos de consulta documental/institucional).

## 22. Dependencias de fases posteriores
Habilita **Phase 2**, **Phase 3**, **Phase 4** y **Phase 7A**.
