# Phase 7 — Platform Engineering (`7A` Explorador Público / `7B` Plataforma Multi-Dominio)

| Gate | Estado objetivo | Criterio clave |
|---|---|---|
| **Engineering Gate** | Bloqueante | API FastAPI tipada + tiles MVT + Next.js/MapLibre con tests E2E y latencia `<500 ms`. |
| **Scientific Gate** | Bloqueante | Hereda gates previos; **0** capas mostradas sin nivel epistémico e incertidumbre explícitos. |
| **Product Gate** | **Crítico / Bloqueante** | Validación de comprensión de usuario (no confunde envolvente con área quemada). |

---

## 1. Objetivo
Construir la plataforma web pública y API abierta (`7A`: Explorador de evidencia de eventos; `7B`: Visualización multi-dominio de atmósfera, área quemada, territorio, riesgo `5A` e impacto `6A`).

## 2. Problema que resuelve
Permite a público general, investigadores y organismos explorar los eventos, su trazabilidad hasta cada detección satelital, la incertidumbre asociada y la metodología de forma transparente.

## 3. Justificación científica
Obliga a que la interfaz respete la taxonomía epistémica de 6 niveles, evitando que un mapa interactivo comunique falsas certezas.

## 4. Justificación de producto
Materializa el pilar público e institucional de HUMO y sirve de base técnica para herramientas profesionales (Phase 8).

## 5. Alcance
- **7A (MVP Público):** Backend FastAPI (`/events`, `/events/{id}`, `/events/{id}/explain`, `/tiles/{z}/{x}/{y}.mvt`, `/downloads`), Frontend Next.js + TypeScript + MapLibre con mapa, fichas auditables, descargas GeoParquet/CSV y página de metodología/procedencia.
- **7B (Multi-Dominio):** Integración visual de capas de humo/viento (Phase 2), cicatrices dNBR COG (Phase 3), capas territoriales (Phase 4), recurrencia `5A` e impacto `6A`.

## 6. Fuera de alcance
Autenticación multi-tenant privada, alertas por AOI privado o facturación (Phase 8).

## 7. Dependencias
- `7A` depende de **Phase 1.3**.
- `7B` depende de **Phases 2, 3, 4, 5A y 6A** (cada capa se habilita solo tras aprobar su propio *Scientific Gate*).

## 8. Fuentes de datos
PostgreSQL/PostGIS (`humo_v1_1_0`+), GeoParquet, COG/STAC (Phase 3), Zarr (Phase 2).

## 9. Disponibilidad y licencias
Stack 100% open-source (FastAPI, Next.js, MapLibre GL JS, TiTiler/COG).

## 10. Arquitectura
`PostGIS + COG/Zarr` → `FastAPI (Pydantic v2 + MVT)` → `Next.js + TypeScript + MapLibre GL JS` (contenedorizados en `docker-compose`).

## 11. Modelo de datos
Contratos Pydantic compartidos con `humo_platform/models/domain.py` + esquemas OpenAPI enriquecidos con `epistemic_level`, `external_confirmation_status` y `uncertainty_flags`.

## 12. Componentes que deben desarrollarse
`humo_api/` (FastAPI + MVT + endpoints de descarga), `humo_web/` (Next.js + MapLibre: mapa, explorador de eventos, fichas, series temporales, metodología).

## 13. Riesgos
Sobrecarga visual en mapas con miles de detecciones; confusión del usuario entre `thermal_envelope_geom` (anomalía térmica) y `burned_area` (dNBR); acoplar UI a capas no validadas.

## 14. Hipótesis que deben validarse
- H1: Los usuarios distinguen correctamente entre evento `unverified` vs `externally_confirmed_wildfire` y entre envolvente térmica vs área quemada en pruebas de usabilidad.

## 15. Experimentos
Pruebas de usabilidad con 5–8 usuarios (investigadores, defensa civil, público) sobre prototipo `7A` verificando comprensión de incertidumbre y leyendas epistémicas.

## 16. Tests
Tests de integración FastAPI (`pytest` + `httpx`), tests de contrato OpenAPI, validación de tiles MVT y pruebas E2E de interfaz (`Playwright`).

## 17. Métricas
Latencia p95 API (`<300 ms`), tiempo de carga inicial del mapa (`<2 s`), tasa de comprensión epistémica en prueba de usabilidad (`>=85%`).

## 18. Criterios de aceptación
100% de endpoints exponen procedencia e incertidumbre; `0` capas no validadas en producción; `7A` usable de punta a punta con eventos `v1.1.0`/`v1.3`.

## 19. Entregables
Servicios `humo_api/` y `humo_web/`, especificación OpenAPI y reporte `USABILITY_EPISTEMIC_TEST.md`.

## 20. Criterios de detención
Si pruebas de usabilidad muestran que los usuarios confunden `thermal_envelope_geom` con perímetro real o `simulation` con observación, rediseñar simbología/etiquetas antes del lanzamiento público.

## 21. Estimación de esfuerzo
`7A`: 3–4 semanas; `7B`: 3–4 semanas adicionales.

## 22. Dependencias de fases posteriores
Habilita **Phase 8** y **Phase 9**.
