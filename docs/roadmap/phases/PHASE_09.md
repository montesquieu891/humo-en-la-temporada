# Phase 9 — Operational Readiness

| Gate | Estado objetivo | Criterio clave |
|---|---|---|
| **Engineering Gate** | **Crítico / Bloqueante** | Ingesta programada >=99% éxito, backups probados con restore, monitoreo y seguridad. |
| **Scientific Gate** | Bloqueante | Monitoreo continuo de deriva de datos, cobertura de sensores y calidad NRT→SP. |
| **Product Gate** | **Crítico / Bloqueante** | Piloto operativo completo con usuarios reales durante ventana activa. |

---

## 1. Objetivo
Preparar la plataforma HUMO para operación continua, segura, observable y costo-eficiente en producción con usuarios reales.

## 2. Problema que resuelve
Un sistema científico que funciona manualmente en entorno local falla en temporada de incendios por caídas de APIs, discos llenos, ausencia de backups, costos descontrolados o falta de alertas ante fallos de ingesta.

## 3. Justificación científica
La continuidad temporal de ingesta NRT→SP y meteorología sin huecos silenciosos es indispensable para que los historiales y métricas de temporada no tengan sesgos de muestreo operativo.

## 4. Justificación de producto
Garantiza confiabilidad (SLO/SLA) para organismos de gestión territorial, investigadores y usuarios profesionales.

## 5. Alcance
Orquestación programada (cron/Actions/worker), observabilidad (logs JSON, métricas, alertas de fallo), control de calidad automático en cada corrida, backups automatizados y prueba de *restore*, seguridad/rotación de secretos, gestión de costos y piloto en temporada real.

## 6. Fuera de alcance
Nuevas capacidades científicas no validadas en Phases 1–6.

## 7. Dependencias
**Phase 7B** (y **Phase 8** si superó su *Product Gate*).

## 8. Fuentes de datos
Todas las fuentes aprobadas en producción (FIRMS NRT/SP, WRF-SMN, CAMS, S2 STAC, etc.).

## 9. Disponibilidad y licencias
Infraestructura cloud/VPS estándar; cumplimiento estricto de términos de APIs NASA/Copernicus/SMN.

## 10. Arquitectura
Contenedores `docker-compose` / servicio gestionado + scheduler con reintentos exponenciales + almacenamiento de backups en object storage + stack liviano de métricas/healthchecks.

## 11. Modelo de datos
Extensión de `ingestion_runs` con métricas de latencia, SLA y alertas de calidad de datos (*data quality checks*).

## 12. Componentes que deben desarrollarse
Scripts/workflows de ingesta programada, `healthcheck` de endpoints y frescura de datos, automatización de `pg_dump` + verificación de checksums GeoParquet, runbooks operativos (`OPERATIONS.md` prod).

## 13. Riesgos
Cambios sin aviso en APIs externas (NASA FIRMS / SMN S3); crecimiento de almacenamiento raster COG/Zarr; costos inesperados de egreso cloud.

## 14. Hipótesis que deben validarse
- H1: El sistema completo opera de forma autónoma >=30 días consecutivos con intervención manual mínima y dentro del presupuesto objetivo.

## 15. Experimentos
Simulacro de caída y recuperación (*disaster recovery drill*) desde backup; prueba de carga sobre API/tiles; corrida continua de 30 días en modo sombra/piloto real.

## 16. Tests
Tests de *smoke* post-despliegue, verificación automática de restore de PostGIS, validación de expiración/redacción de secretos y alertas de frescura.

## 17. Métricas
Uptime (`>=99%`), tasa de éxito de corridas programadas (`>=98%`), RTO/RPO de backup (`<1h / <24h`), costo mensual real (`USD/mes`).

## 18. Criterios de aceptación
`>=98%` corridas exitosas durante 30 días; 1 prueba exitosa de *restore* completo; presupuesto verificado; piloto con usuarios reales documentado sin incidentes críticos.

## 19. Entregables
Runbooks de producción, dashboards de monitoreo, reporte `OPERATIONAL_READINESS_REPORT.md` y cierre de piloto.

## 20. Criterios de detención
Si el costo operativo excede la capacidad de sostenibilidad o la tasa de fallos de fuentes externas supera el umbral sin mitigación, pausar apertura pública masiva y operar en modo restringido.

## 21. Estimación de esfuerzo
2–3 semanas + 30 días de piloto operativo en vivo.

## 22. Dependencias de fases posteriores
Cierra el ciclo hacia operación continua y mantenimiento evolutivo.
