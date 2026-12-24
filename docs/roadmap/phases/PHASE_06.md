# Phase 6 — Impact Intelligence (`6A` Físico / `6B` Socioeconómico)

| Gate | Estado objetivo | Criterio clave |
|---|---|---|
| **Engineering Gate** | Bloqueante | Cómputo trazable y reproducible de métricas de impacto por evento y jurisdicción. |
| **Scientific Gate** | **Crítico / Bloqueante** | Distinción estricta observado vs estimado vs asociación vs causal; prohibido usar proxies débiles. |
| **Product Gate** | Institucional | Utilidad verificada con municipios/APN/aseguradoras. |

---

## 1. Objetivo
Cuantificar impactos ambientales y territoriales observados/estimados (`6A`), y evaluar impactos socioeconómicos únicamente cuando existan datos administrativos válidos (`6B`).

## 2. Problema que resuelve
Tras cada incendio se difunden cifras inconsistentes de daño ecológico y pérdidas económicas (como quedó demostrado en `AUDITORIA_INTEGRAL.md` respecto a reseñas turísticas).

## 3. Justificación científica
Separa mediciones biofísicas directas/estimadas (`6A`: hectáreas de bosque nativo o plantación afectadas por clase dNBR) de análisis económicos (`6B`), evitando inferir pérdidas monetarias a partir de reseñas o proxies sin validez de constructo.

## 4. Justificación de producto
Provee reportes post-evento auditables para restauración ecológica (APN), reclamos paramétricos (aseguradoras) y gestión pública.

## 5. Alcance
- **6A (Impacto Físico/Ecológico):** Hectáreas quemadas por cobertura (bosque nativo, matorral, forestación, interfase), severidad dNBR, tramos de rutas y longitud de infraestructura expuesta.
- **6B (Impacto Socioeconómico Administrativo):** Análisis descriptivo/cuasi-experimental (solo si hay datos reales) con pasajeros ANAC, visitas por portada APN y ocupación administrativa municipal.

## 6. Fuera de alcance
Scraping de Booking/Google Maps o estimación de pérdidas monetarias en dólares sin datos contables reales.

## 7. Dependencias
**Phase 3** y **Phase 4** aprobadas (`6A`); **Phase 6A** + **Phase 2** + datos administrativos (`6B`).

## 8. Fuentes de datos
Cicatrices dNBR (Phase 3), cobertura/bosques/infraestructura (Phase 4), exposición humo (Phase 2), ANAC (`datos.transporte.gob.ar`), registros administrativos APN/municipios (cuando respondan pedidos oficiales).

## 9. Disponibilidad y licencias
`6A`: 100% abierto. `6B`: sujeto a disponibilidad efectiva de series administrativas locales (cuello de botella institucional).

## 10. Arquitectura
Módulo analítico `humo_platform/impact/` que cruza polígonos de cicatriz (Phase 3) con capas territoriales (Phase 4) y series temporales administrativas (`6B`).

## 11. Modelo de datos
Tablas `event_physical_impacts` (`burned_ha_by_landcover_json`, `severity_breakdown_json`, `roads_affected_km`, `epistemic_level='estimation'`) y `regional_admin_series` (`epistemic_level='observation'`).

## 12. Componentes que deben desarrollarse
`physical_impact_aggregator.py` (`6A`) y `admin_series_analyzer.py` (`6B`, condicional a acceso a datos).

## 13. Riesgos
Confundir correlación temporal con efecto causal en `6B`; falta de respuesta de organismos provinciales/municipales; errores de clasificación en mapas base de cobertura.

## 14. Hipótesis que deben validarse
- H1 (`6A`): La agregación automatizada por clase de cobertura coincide dentro del `±15%` con reportes oficiales de APN/bosques en incendios validados.
- H2 (`6B`): Solo si existen series semanales/mensuales continuas de ≥2 fuentes administrativas sin quiebres de capacidad, evaluar asociación con episodios de humo/cierres.

## 15. Experimentos
Balance físico post-fuego en episodios 2024–2026 (`6A`) y prueba de completitud/potencia estadística sobre series ANAC/APN (`6B`) antes de modelar.

## 16. Tests
Tests de conservación de área (`sum(ha por cobertura) == burned_ha_total`), consistencia de unidades y etiquetado epistémico obligatorio.

## 17. Métricas
Completitud de series (`%`), error de superficie por tipo de bosque vs reportes oficiales, MDE (*Minimum Detectable Effect*) en `6B`.

## 18. Criterios de aceptación
`6A`: 100% trazable y reproducible. `6B`: prohibido reportar efectos causales si `MDE` es insuficiente o tendencias previas fallan (`p < 0,05`).

## 19. Entregables
Módulo `humo_platform/impact/`, reportes `PHYSICAL_IMPACT_REPORT.md` y (si aplica) `SOCIOECONOMIC_IMPACT_REPORT.md`.

## 20. Criterios de detención
Si los organismos no entregan datos administrativos continuos para `6B`, cerrar `6B` en estado descriptivo y avanzar `Phase 7B` únicamente con `6A`.

## 21. Estimación de esfuerzo
`6A`: 2 semanas; `6B`: 2–3 semanas (dependiente de datos).

## 22. Dependencias de fases posteriores
Alimenta **Phase 7B**.
