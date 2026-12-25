# Diagnóstico Integral del Estado del Proyecto — HUMO (`PROJECT_STATE.md`)

**Fecha de diagnóstico:** 24 de diciembre de 2026  
**Rama Git:** `main` (último commit: `d216d8f` — *"Informe con gráficos: lo hecho, resultados, conclusiones y apuestas"*; **38** entradas *untracked*/modificadas locales correspondientes a Phase 1, Phase 1.1, auditorías y estudio de turismo Fase 4).

**Actualización del 25 de diciembre de 2026 (solo Phase 1.3):** el resto del documento conserva el diagnóstico del 24 de diciembre.

- **Phase 1.3 no está validada científicamente.** Su auditoría independiente dictaminó [`FAIL`](../../audit/phase_1_3_independent/FINAL_VERDICT.md).
- **La remediación `1.3.1` está implementada y es reproducible,** pero no está aprobada: [`READY_FOR_INDEPENDENT_AUDIT`](../../audit/phase_1_3_status/FINAL_STATUS.md). Falta una segunda auditoría independiente.
- **Gates de Phase 1.3,** según la [evaluación de estado](../../audit/phase_1_3_status/GATE_ASSESSMENT.md): Engineering `CONDITIONAL`, Scientific `FAIL`, Data Integrity `CONDITIONAL`, Product `NOT EVALUATED`, Independent Audit `FAIL`.

---

## 1. Inventario Técnico Verificado (Sin Suposiciones)

- **Código de plataforma (`humo_platform/` v1.1.0):** Módulos operativos para ingesta FIRMS ([`firms_client.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/ingestion/firms_client.py)), normalización ([`normalizer.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/ingestion/normalizer.py)), deduplicación 1:1 NRT↔SP ([`deduplicator.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/ingestion/deduplicator.py)), asociación espacio-temporal ([`associator.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/associator.py)), clasificación y conteo de pasadas ([`classifier.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/classifier.py)), catálogo volcánico ([`reference_sources.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/reference_sources.py)), geometrías `MultiPolygon` y UTM/AEQD ([`geo.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/engine/geo.py)), persistencia SQLAlchemy/PostGIS ([`repository.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/storage/repository.py)), GeoParquet 1.1 ([`geoparquet.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/storage/geoparquet.py)), orquestación y CLI ([`pipeline.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/pipeline.py), [`cli.py`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/cli.py)).
- **Bases de datos PostgreSQL 16 + PostGIS 3.4 (`localhost:5433`):**
  - `humo` (v1.0.0 intacta): `ingestion_runs=2`, `detections=17.672`, `fire_events=158`, `event_detection_links=17.672`, `event_merges=18`, `event_snapshots=316`, `3` índices GiST.
  - `humo_v1_1_0` (v1.1.0 aislada): `ingestion_runs=2`, `detections=17.672`, `fire_events=164` (`142` canónicos, `22` `merged`), `event_detection_links=17.672`, `event_merges=22`, `event_snapshots=164`, `3` índices GiST.
- **Datasets derivados (`data/platform/derived/`):**
  - `v1.0.0/` (`158` eventos), `v1.0.0-multisensor-pilot/` (`1.605` det., `4` eventos), `v1.1.0/` (`164` eventos, `content_sha256` determinista), `v1.1.0-multisensor-pilot/` (`1.605` det., `3` eventos / `2` canónicos).
- **Datos crudos (`data/raw/`):** 5 CSVs históricos VIIRS S-NPP (`17.676` filas, `2023-11-03` a `2026-03-03`) + piloto multisensor (`1.605` filas) + archivos legacy de turismo/CEP/OEDE/Parques (excluidos de Git vía `.gitignore`).
- **Tests e Infraestructura:** `26 passed` en `tests/` (SQLite + `humo_v1_1_0` PostGIS + Hypothesis); `Dockerfile` + `docker-compose.yml` + `migrations/001_init_postgis.sql` + `migrations/002_v1_1_0_hardening.sql`.
- **Auditorías:** [`audit/phase_1/`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/FINAL_VERDICT.md) (NO-GO para `v1.0.0`) y [`audit/phase_1_1/`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_1/FINAL_VERDICT.md) (CONDITIONAL GO para `v1.1.0`).
- **Investigación legacy (`src/`, [`AUDITORIA_INTEGRAL.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/AUDITORIA_INTEGRAL.md)):** Reproducida al $10^{-13}$. Demostró invalidez de constructo y falla de tendencias previas ($p < 0,001$) para inferencia causal vía reseñas de Booking/Maps; línea **formalmente cerrada**.

---

## 2. Separación Estricta: Implementado vs. Probado vs. Validado vs. Documentado

| Capacidad / Componente | Implementado | Probado (Ingeniería) | Validado Científicamente (Ground Truth) | Solo Documentado como Objetivo |
|---|---|---|---|---|
| **Ingesta FIRMS + normalización + dedup 1:1 (`v1.1.1`)** | Sí (`humo_platform/ingestion/`) | Sí (`43 passed`, SQLite + PostGIS) | **No validado.** Los resultados de Phase 1.3 tienen dictamen [`FAIL`](../../audit/phase_1_3_independent/FINAL_VERDICT.md); H1 quedó como [exploratoria](../../audit/phase_1_3_1/STATISTICAL_REMEDIATION.md) | — |
| **Asociación espacio-temporal + linaje + `MultiPolygon` (`v1.1.1`)** | Sí (`associator.py`, `geo.py`) | Sí (`tests/test_hotfix_v1_1_1.py`, `11,05×` speedup) | **No validado.** La envolvente no es área quemada. El rango publicado en Phase 1.3 era [incorrecto (`IA-008`)](../../audit/phase_1_3_independent/FINDINGS_REGISTER.md); `1.3.1` informa [`1,84×–27,70×`](../../audit/phase_1_3_1/SENTINEL2_REMEDIATION.md) en la muestra original, pendiente de segunda auditoría | — |
| **Aislamiento Volcán Villarrica (`type` + catálogo GVP)** | Sí (`reference_sources.py`) | Sí (`5` eventos volcánicos, `0` falsos incendios en SP/NRT) | **No validado.** Los `5` eventos son [un solo sitio](../../audit/phase_1_3_independent/STATISTICAL_REANALYSIS.md) y solo `2` tienen documento; H2 quedó como [exploratoria](../../audit/phase_1_3_1/STATISTICAL_REMEDIATION.md) | — |
| **Compuerta de confirmación externa (`ExternalEvidenceRecord`)** | Sí (`003_external_evidence.sql`, `humo_platform/validation/`) | Sí (`test_validation_v1_3.py`, CLI `attach-external-evidence`) | **No validado.** `1.3.1` reclasificó los `142` eventos: [`23` confirmados por documento, `13` con área quemada respaldada, `5` refutados, `1` en conflicto y `100` `unverified`](../../audit/phase_1_3_1/REPRODUCIBILITY_REPORT.md); pendiente de segunda auditoría | — |
| **Inteligencia atmosférica (CAMS, WRF-SMN, ERA5, HYSPLIT, METAR)** | **No** | **No** | **No** | Sí (`PRODUCT_OPPORTUNITIES.md`, `VALIDATION_ROADMAP.md`) |
| **Evaluación post-incendio (Sentinel-2 dNBR, MCD64A1)** | **No** | **No** | **No** | Sí (`ADR-004`, `VALIDATION_ROADMAP.md`) |
| **Inteligencia territorial, riesgo e impacto económico** | **No** (solo estudios locales descriptivos en `src/` para turismo) | **No** | **No** (hipótesis de reseñas refutada) | Sí (`docs/pedidos_datos_impacto_turistico.md`) |
| **API FastAPI, Frontend Next.js + MapLibre, alertas B2B, SRE** | **No** | **No** | **No** | Sí (`IMPLEMENTATION.md`, `PRODUCT_OPPORTUNITIES.md`) |

---

## 3. Brechas Inmediatas Detectadas

1. **Validación externa pendiente:** Phase 1.3 tiene dictamen [`FAIL`](../../audit/phase_1_3_independent/FINAL_VERDICT.md). Con la remediación `1.3.1`, [`100/142` eventos siguen `unverified`](../../audit/phase_1_3_1/REPRODUCIBILITY_REPORT.md) y [no hay una precisión validada del sistema](../../audit/phase_1_3_1/FINAL_VERDICT.md).
2. **Falsos positivos periurbanos por vertederos no catalogados:** `5` eventos de la muestra coincidieron con el Vertedero Municipal de Bariloche (`RN 40 Sur`), requiriendo capas territoriales en **Phase 4**.
3. **Separación de envolvente térmica vs. cicatriz real:** `1.3.1` informa una brecha de [`1,84×–27,70×`](../../audit/phase_1_3_1/SENTINEL2_REMEDIATION.md) frente a Sentinel-2 $\Delta\text{NBR}$ en la muestra original, pendiente de segunda auditoría, requiriendo automatización de área quemada en **Phase 3**.
