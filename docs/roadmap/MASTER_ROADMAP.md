# HUMO — Master Roadmap (`MASTER_ROADMAP.md`)

**Principio rector:** *Primero evidencia. Después inferencia. Después producto.*  
**Alcance:** Patagonia argentina (inicio) → expansión nacional y Cono Sur.  
**Modelo de acceso:** Híbrido (evidencia, metodología y explorador público abiertos + herramientas profesionales B2B/institucionales en fases posteriores tras validar demanda real).

---

## 1. Arquitectura de Fases y Justificación de Ordenamiento

El roadmap reorganiza el ciclo completo en **10 fases secuenciales y paralelizables**, separando explícitamente verificación técnica, validación científica, dominios físicos/territoriales, modelado y producto:

1. **[Phase 1.2 — Independent Verification](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_01_2.md):** Auditoría adversaria independiente de `v1.1.0` (intentar refutar correcciones, detectar regresiones y evaluar sesgos paramétricos) antes de construir encima.
2. **[Phase 1.3 — External Scientific Validation](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_01_3.md):** Contraste de eventos `v1.1.0` contra SNMF, APN, CONAE, SERNAGEOMIN/CONAF, Sentinel-2 y MCD64A1; creación de conjunto de referencia con procedencia documentada.
3. **Bloque de Dominios Físicos y Territoriales (paralelizable tras 1.3):**
   - **[Phase 2 — Atmospheric Intelligence](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_02.md):** WRF-SMN, CAMS, ERA5, GFS, HYSPLIT y contraste obligatorio (*kill-test* S1) contra visibilidad METAR (`SAZS`, `SAVE`).
   - **[Phase 3 — Burn Assessment](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_03.md):** Superficie quemada y severidad real (Sentinel-2 dNBR/RdNBR, MCD64A1/VNP64A1, Sentinel-1/SAOCOM ante nubes, *kill-test* S2).
   - **[Phase 4 — Territorial Intelligence](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_04.md):** Localidades, rutas, APN, cobertura de suelo, infraestructura energética, activos forestales y demografía INDEC (retroalimenta clasificación térmica).
4. **Bloque de Inteligencia Analítica (subdividido por rigor científico):**
   - **[Phase 5 — Risk Intelligence (5A Descriptivo / 5B Predictivo)](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_05.md):** `5A` caracteriza recurrencia histórica y exposición física; `5B` solo habilita modelos predictivos calibrados si superan baselines climatológicos/de persistencia en validación espacio-temporal.
   - **[Phase 6 — Impact Intelligence (6A Físico / 6B Socioeconómico)](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_06.md):** `6A` mide pérdida de cobertura/bosque nativo e infraestructura afectada; `6B` analiza impactos administrativos (ANAC, parques, energía) descartando proxies débiles como reseñas turísticas.
5. **Bloque de Producto y Operación:**
   - **[Phase 7 — Platform Engineering (7A Explorador Público / 7B Plataforma Multi-Dominio)](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_07.md):** API FastAPI + MapLibre + Next.js mostrando solo capas que hayan aprobado su *Scientific Gate*.
   - **[Phase 8 — Professional Intelligence](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_08.md):** AOIs privados, alertas, reportes y API profesional — **bloqueado en Product Gate hasta validar demanda real (`C1/C2`)**.
   - **[Phase 9 — Operational Readiness](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_09.md):** Automatización programada, observabilidad, SRE, seguridad, backups, control de costos y piloto real.

---

## 2. Matriz Maestra de Estado, Dependencias y Gates

| Fase | Estado actual | Dependencias | Engineering Gate | Scientific Gate | Product Gate | Riesgos principales | Próxima acción |
|---|---|---|---|---|---|---|---|
| **Phase 1 (`v1.0.0`)** | **Archivada (NO-GO)** | — | Fallado (`AUD-002..009`) | Fallado (`AUD-001, 004, 010`) | N/A | Conservada solo para comparación histórica | Ninguna (inmutable) |
| **Phase 1.1 (`v1.1.0`)** | **Completada (CONDITIONAL GO)** | Phase 1 | **Aprobado** (`26 passed`, PostGIS/Parquet íntegros) | **Pendiente** (sin ground truth externo) | N/A | Falta auditoría externa de `v1.1.0` | Congelar baseline en Git (`RM-001`) |
| **[Phase 1.2](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_01_2.md)** | **Completada ([`NO-GO`](../../audit/phase_1_2/FINAL_VERDICT.md) para `v1.1.0`; remediada en [`v1.1.1`](../../audit/phase_1_1_1/FINAL_VERDICT.md))** | Phase 1.1 | [`FAIL`](../../audit/phase_1_2/FINAL_VERDICT.md) en `v1.1.0`; [`PASS`](../../audit/phase_1_1_1/FINAL_VERDICT.md) en `v1.1.1` | [**Condicional**](../../audit/phase_1_2/FINAL_VERDICT.md): dependía de Phase 1.3, que tiene dictamen [`FAIL`](../../audit/phase_1_3_independent/FINAL_VERDICT.md) | N/A | Cadenas y eventos periurbanos sin resolver ([`VER-006`, diferido a Phases 1.3 y 4](../../audit/phase_1_1_1/FINAL_VERDICT.md)) | Ninguna propia; depende de Phase 1.3 |
| **[Phase 1.3](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_01_3.md)** | **Ejecutada, no aprobada: [`FAIL`](../../audit/phase_1_3_independent/FINAL_VERDICT.md).** Remediación `1.3.1` reproducible, en [`READY_FOR_INDEPENDENT_AUDIT`](../../audit/phase_1_3_status/FINAL_STATUS.md) | Phase 1.2 | [`CONDITIONAL`](../../audit/phase_1_3_status/GATE_ASSESSMENT.md) (`1.3.1`) | **[`FAIL`](../../audit/phase_1_3_independent/FINAL_VERDICT.md)** (crítico / bloqueante) | [`NOT EVALUATED`](../../audit/phase_1_3_status/GATE_ASSESSMENT.md) | [Sin precisión validada](../../audit/phase_1_3_1/FINAL_VERDICT.md); [criterios §18 (29 de 30 eventos con documento) y §20 (24,6 % resuelto en la muestra aleatoria) sin cumplir](../../audit/phase_1_3_status/GATE_ASSESSMENT.md); acceso incompleto a SNMF/APN; nubosidad S2 | **Segunda auditoría independiente de `1.3.1`** |
| **[Phase 2](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_02.md)** | No iniciada | Phase 1.3 | Pendiente | **Crítico** (*kill-test* METAR) | Piloto `C1` | Baja resolución CAMS (~40 km) en valles andinos | Esperar 1.3; ejecutar *kill-test* S1 |
| **[Phase 3](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_03.md)** | No iniciada | Phase 1.3 | Pendiente | **Crítico** (dNBR vs oficial) | Piloto `C2` | Oclusión por nubes >30 días en Patagonia | Esperar 1.3; evaluar S2 + SAR |
| **[Phase 4](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_04.md)** | No iniciada | Phase 1.3 | Pendiente | Moderado (calidad capas) | Alto | Capas privadas/energéticas desactualizadas | Inventariar capas IGN/Bosques/OSM |
| **[Phase 5 (5A/5B)](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_05.md)** | No iniciada | Phases 2, 3, 4 | Pendiente | **Crítico** (calibración `5B`) | Moderado | Sobreajuste espacial; confundir score con prob. | Separar `5A` descriptivo antes de `5B` |
| **[Phase 6 (6A/6B)](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_06.md)** | No iniciada | Phases 3, 4 (+2) | Pendiente | **Crítico** (no causalidad débil) | Institucional | Cuello de botella en datos administrativos `6B` | Priorizar `6A` físico; `6B` sujeto a datos |
| **[Phase 7 (7A/7B)](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_07.md)** | No iniciada | 1.3 (`7A`); 2–6 (`7B`) | Pendiente | Hereda gates de datos | **Crítico** (claridad epistémica) | Mostrar envolventes/humo como hechos observados | Definir contratos API en `7A` tras 1.3 |
| **[Phase 8](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_08.md)** | No iniciada | Phase 7A/4 (+2,3) | Pendiente | Hereda gates | **Crítico** (`C1/C2` WTP) | Construir B2B sin demanda pagadora real | No iniciar sin ≥2 cartas/pilotos `C2` |
| **[Phase 9](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/phases/PHASE_09.md)** | No iniciada | Phase 7 (+8) | **Crítico** (SLA/backups) | Monitoreo deriva | Piloto real | Costos cloud, caídas de APIs externas | Definir SLOs tras Phase 7 |

---

## 3. Documentos Transversales del Programa

- [`PROJECT_STATE.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/PROJECT_STATE.md) — Diagnóstico completo de código, datos, BD, tests y Git.
- [`ARCHITECTURE_EVOLUTION.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/ARCHITECTURE_EVOLUTION.md) — Evolución tecnológica pragmática y separación de 7 capas.
- [`SCIENTIFIC_GOVERNANCE.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/SCIENTIFIC_GOVERNANCE.md) — Estándar de metadatos (10 campos) y taxonomía epistémica (6 niveles).
- [`DATA_SOURCE_REGISTRY.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/DATA_SOURCE_REGISTRY.md) — Catálogo oficial de fuentes, licencias, resoluciones y límites.
- [`VALIDATION_FRAMEWORK.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/VALIDATION_FRAMEWORK.md) — Sistema de 3 Gates y protocolo pre/post fase.
- [`DEPENDENCY_GRAPH.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/DEPENDENCY_GRAPH.md) — Grafo de dependencias y ruta crítica.
- [`DECISION_LOG.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/docs/roadmap/DECISION_LOG.md) — Registro de decisiones estratégicas (`RM-001` a `RM-010`).
