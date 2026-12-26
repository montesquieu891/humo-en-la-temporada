# Front A — Git & Integration Audit (`RR-A01`..`RR-A07`)

**Worktree:** `.claude/worktrees/swarm-release-readiness`  
**Auditado por:** Front A (Git & Integration Audit)  
**Estado de `main` local:** `55ce5b9` (`origin/main` en `a5b75dd`)  
**Estado de `swarm/integration`:** `175a222` (basado en `swarm/base` `3e46420`)  
**Regla de integridad:** Solo lectura sobre `git` y `gh`; ningún archivo reservado (`scripts/reserved.py` / `HUMO_RESERVED_AUDIT=1`) fue abierto ni consultado.

---

## 1. Grafo de Commits y Ramas Exacto

| Rama / Ref | Tip SHA (local) | Tip SHA (`origin`) | Base / Ancestro inmediato | Alcance / Contenido |
|---|---|---|---|---|
| `main` | `55ce5b9` | `a5b75dd` (6 commits atrás) | — | Baseline v1.1.1 en local; `origin/main` está desactualizado en 6 commits (`7e59538`..`55ce5b9`). |
| `phase-1-3-1/scientific-remediation` | `0794711` | `66aa350` (1 commit atrás) | `55ce5b9` (`main`) | `origin` tiene 6 commits (`0928894`..`66aa350`, 214 archivos, +55,609/-43); local ya incluye `0794711` (PR #3). |
| `fix/low-risk-corrections` (**PR #2**, OPEN) | `677e2e5` | `677e2e5` | `66aa350` (en GitHub) | 4 commits sobre `66aa350`: `0794711`, `b08900b`, `0ac854a`, `677e2e5`. **108 archivos** (+9,471/-14). |
| `split/01-territorial-layers` (**PR #3**, OPEN) | `0794711` | `0794711` | `66aa350` (`origin/phase-1-3-1/scientific-remediation`) | 1 commit: `0794711`. **28 archivos** (+2,633). Capas territoriales base Phase 4.1. |
| `split/02-engine-research` (**PR #4**, OPEN) | `b2b49f7` | `b2b49f7` | `0794711` (`split/01-territorial-layers`) | 3 commits: `b08900b`, `0ac854a`, `b2b49f7`. **58 archivos** (+6,357). Investigación 2012–2022 (`research/autonomous_engine_recovery/`). |
| `split/03-engine-1.3.2` (**PR #5**, OPEN) | `9fa3dcc` | `9fa3dcc` | `b2b49f7` (`split/02-engine-research`) | 1 commit: `9fa3dcc`. **20 archivos** (+322/-15). Motor 1.3.2, textos honestos, historial de sitios, Cordón Caulle. |
| `split/04-data-backup` (**PR #6**, OPEN) | `8bd54db` | `8bd54db` | `9fa3dcc` (`split/03-engine-1.3.2`) | 1 commit: `8bd54db`. **6 archivos** (+163/-3). Respaldo verificable (`src/respaldo_datos.py`). |
| `swarm/base` | `3e46420` | — (solo local) | `677e2e5` (`fix/low-risk-corrections`) | 1 commit sobre `677e2e5` (7 archivos, +385/-2): contratos epistémicos y barrera de datos reservados. |
| `swarm/t01`..`swarm/t12` | ver tabla §2 | — (solo local) | `3e46420` (`swarm/base`) | 12 tracks paralelos (1 a 6 commits cada uno antes de integración; `t11-redteam` integra los 12 + RT-01..RT-20). |
| `swarm/integration` | `175a222` | — (solo local) | `3e46420` (`swarm/base`) | 39 commits desde `swarm/base` (10 merges + `8cb1091` + `0da32f9` + `175a222`). **139 archivos** (+19,943/-461). |

---

## 2. Matriz de Solapamiento PR #2 vs PRs #3–#6 y Tracks del Swarm

### 2.1 PR #2 (`fix/low-risk-corrections`, `677e2e5`) vs PRs #3–#6 (`8bd54db`)
- `git diff --name-status fix/low-risk-corrections split/04-data-backup` = **vacío (0 archivos distintos)**.
- PR #2 cambia **108 archivos** (+9,471 / -14 líneas) respecto a `origin/phase-1-3-1/scientific-remediation` (`66aa350`).
- PRs #3–#6 acumulan **28 + 58 + 20 + 6 = 112** entradas de archivo (4 archivos tocados en más de un PR del stack: `research/autonomous_engine_recovery/MIGRATION_PROPOSAL.md`, `research/autonomous_engine_recovery/tests/test_lab.py`, `docs/platform/ADR.md`, `tests/test_v1_3_2_corrections.py`), sumando exactamente los mismos **108 archivos únicos** y el mismo árbol final byte-a-byte.
- **Conclusión:** PR #2 está **100% superado** por el stack PR #3–#6. Debe cerrarse sin mergear.

### 2.2 Tracks del Swarm (`swarm/t01`..`swarm/t12` -> `swarm/integration` `175a222`)

| Track | Rama | Tip SHA | Commits desde `swarm/base` | Cherry-picks duplicados / Notas |
|---|---|---|---|---|
| T01 Architect | `swarm/t01-architect` | `d34ca83` | 3 | Contiene `f1ee78b` (`feat(resolver): ...`) |
| T02 Thermal | `swarm/t02-thermal` | `b1d2d52` | 2 | Contiene `f54f4ff` (duplicado de `f1ee78b`) |
| T03 Burn | `swarm/t03-burn` | `0cfe3a5` | 4 | Contiene `e86ba76` (duplicado de `f1ee78b`) |
| T04 Source | `swarm/t04-source` | `0ff133b` | 3 | — |
| T05 Evidence | `swarm/t05-evidence` | `7bff479` | 1 | — |
| T06 Geospatial | `swarm/t06-geospatial` | `437fb4e` | 1 | — |
| T07 Data | `swarm/t07-data` | `90046d5` | 2 | Contiene `9a0c443` (`feat(evidence): shared rule...`) |
| T08 Science | `swarm/t08-science` | `e76ba2c` | 3 | — |
| T09 Product | `swarm/t09-product` | `6533729` | 6 | Mergea `swarm/t01-architect` (`944faa9`, incluye `f1ee78b`) |
| T10 Performance | `swarm/t10-performance` | `4a88239` | 2 | Contiene `21dd2e5` (duplicado de `9a0c443`) |
| T11 Red Team | `swarm/t11-redteam` | `0da32f9` | 39 | Integra T01–T10 + T12 + `8cb1091` + `0da32f9` |
| T12 DevOps | `swarm/t12-devops` | `14d2034` | 2 | — |

---

## 3. Hallazgos (`RR-A01`..`RR-A07`)

### `RR-A01` — PR #2 (`fix/low-risk-corrections`) es 100% redundante con PRs #3–#6
- **Clasificación:** `VERIFIED`
- **Identificador:** `RR-A01`
- **Severidad:** `HIGH`
- **Evidencia:** `git diff --name-status fix/low-risk-corrections split/04-data-backup` devuelve salida vacía (0 diferencias). PR #2 (`677e2e5`) modifica 108 archivos (+9,471/-14) sobre `66aa350`; el stack PR #3 (`0794711`, 28 archivos), PR #4 (`b2b49f7`, 58 archivos), PR #5 (`9fa3dcc`, 20 archivos) y PR #6 (`8bd54db`, 6 archivos) produce exactamente el mismo árbol final. `gh pr list` muestra PR #2 y PRs #3–#6 todos en estado `OPEN`.
- **Archivo y ubicación:** Rama remota `origin/fix/low-risk-corrections` (`677e2e5`), PR #2 (`https://github.com/montesquieu891/humo-en-la-temporada/pull/2`).
- **Impacto:** Riesgo de doble merge o conflictos innecesarios si alguien aprueba PR #2 junto con o después de PRs #3–#6.
- **Solución propuesta:** Cerrar PR #2 en GitHub con comentario explícito indicando que fue reemplazado íntegramente por PRs #3–#6, y eliminar la rama remota `fix/low-risk-corrections` tras verificar el cierre.
- **Estado de resolución:** `OPEN` (requiere acción en GitHub).
- **Test de regresión:** `git diff --exit-code fix/low-risk-corrections split/04-data-backup` (exit code `0`).

---

### `RR-A02` — Desincronización entre ramas locales y `origin` en `main` y `phase-1-3-1/scientific-remediation`
- **Clasificación:** `VERIFIED`
- **Identificador:** `RR-A02`
- **Severidad:** `HIGH`
- **Evidencia:** `git show-ref --abbrev=7` muestra `refs/heads/main` en `55ce5b9` vs `refs/remotes/origin/main` en `a5b75dd` (6 commits de diferencia: `7e59538`, `ad6325d`, `ac4ce0a`, `60195af`, `7e51e24`, `55ce5b9`). Asimismo, `refs/heads/phase-1-3-1/scientific-remediation` está en `0794711` (ya incluye PR #3) mientras `refs/remotes/origin/phase-1-3-1/scientific-remediation` está en `66aa350`.
- **Archivo y ubicación:** Refs `main` vs `origin/main` y `phase-1-3-1/scientific-remediation` vs `origin/phase-1-3-1/scientific-remediation`.
- **Impacto:** Los PRs abiertos en GitHub (#2–#6) apuntan a `origin/phase-1-3-1/scientific-remediation` (`66aa350`), mientras los worktrees locales y `git log` ven `0794711`. Además, cualquier PR futuro hacia `main` sobre GitHub usaría `a5b75dd` (pre-v1.1.1) si no se sincroniza `origin/main` con `55ce5b9`.
- **Solución propuesta:** Sincronizar `origin/main` con `main` (`55ce5b9`) antes de abrir o redirigir PRs hacia `main`, y mantener `phase-1-3-1/scientific-remediation` alineado con `origin` según el orden de merge de PR #3 (`0794711`).
- **Estado de resolución:** `OPEN`.
- **Test de regresión:** `git rev-parse main origin/main` y `git rev-parse phase-1-3-1/scientific-remediation origin/phase-1-3-1/scientific-remediation` deben coincidir tras la sincronización.

---

### `RR-A03` — Commits cherry-pick duplicados en `swarm/integration`
- **Clasificación:** `VERIFIED`
- **Identificador:** `RR-A03`
- **Severidad:** `MEDIUM`
- **Evidencia:**
  1. `f1ee78b` (`swarm/t01-architect`, `swarm/t09-product` vía `944faa9`), `f54f4ff` (`swarm/t02-thermal`) y `e86ba76` (`swarm/t03-burn`) tienen idéntico autor, timestamp (`Fri Dec 25 22:38:30 2026 -0300`), mensaje (`feat(resolver): experimental resolver, contract 1.1 and deterministic identity`) y diff (5 archivos, +532/-6: `humo_platform/epistemic/identity.py`, `humo_platform/intelligence/contracts.py`, `humo_platform/intelligence/resolver.py`, `tests/test_module_contracts.py`, `tests/test_resolver.py`).
  2. `9a0c443` (`swarm/t07-data`) y `21dd2e5` (`swarm/t10-performance`) tienen idéntico autor, timestamp (`Fri Dec 25 22:42:49 2026 -0300`), mensaje (`feat(evidence): shared rule for the external evidence of merged events`) y diff (2 archivos, +110: `humo_platform/models/evidence_family.py`, `tests/test_data_evidence_family.py`).
  Todos confluyen en `swarm/integration` (`175a222`).
- **Archivo y ubicación:** Historial de `swarm/integration` (`175a222`) y ramas `swarm/t01`, `t02`, `t03`, `t07`, `t09`, `t10`, `t11`.
- **Impacto:** Aunque los contenidos eran idénticos y no rompieron el árbol final de `swarm/integration`, contaminan el historial con 3 commits duplicados y complican cherry-picks o `git bisect` si se toman ramas de track individuales.
- **Solución propuesta:** Al extraer PRs limpios desde `swarm/integration` hacia ramas de release, aplicar cada cambio una única vez (por subsistema según el plan de separación §4) en lugar de mergear los commits históricos duplicados.
- **Estado de resolución:** `OPEN` (a limpiar al crear PRs por subsistema).
- **Test de regresión:** `git log --format="%s" swarm/base..HEAD | Sort-Object | Group-Object | Where-Object { $_.Count -gt 1 }` en las nuevas ramas de PR debe devolver vacío para esos mensajes.

---

### `RR-A04` — Commit `b2b49f7` presente en PR #4 (`split/02-engine-research`) pero ausente del historial de `swarm/base`/`swarm/integration`
- **Clasificación:** `VERIFIED`
- **Identificador:** `RR-A04`
- **Severidad:** `LOW`
- **Evidencia:** `b2b49f7` (`docs(engine-recovery): state that results lack independent validation`, 8 archivos, +15/-1 en `research/autonomous_engine_recovery/`) existe en PR #4 (`split/02-engine-research`) y sus descendientes PR #5 y PR #6, pero no es ancestro de `swarm/base` (`3e46420`) ni de `swarm/integration` (`175a222`), porque `swarm/base` partió de `fix/low-risk-corrections` (`677e2e5`). Sin embargo, `git diff 677e2e5 b2b49f7` confirma que `677e2e5` ya contenía esas ediciones de los 8 archivos (`b2b49f7` fue extraído de `677e2e5` sin cambios de contenido).
- **Archivo y ubicación:** `research/autonomous_engine_recovery/{ALGORITHM_COMPARISON,CURRENT_STATE_AUDIT,DATA_SOURCE_ASSESSMENT,EXPERIMENT_RESULTS,FINAL_RECOMMENDATION,PROPOSED_ARCHITECTURE,README,RESEARCH_AND_BENCHMARKS}.md`.
- **Impacto:** No hay pérdida de contenido en `swarm/integration`, pero sí divergencia de historial SHA entre `split/04-data-backup` (`8bd54db`) y `swarm/base` (`3e46420`).
- **Solución propuesta:** No mergear `swarm/integration` contra `split/04-data-backup` con 3-way merge; rebasar o extraer los commits `swarm/base..swarm/integration` sobre `split/04-data-backup` (o sobre la rama base correspondiente del plan de separación).
- **Estado de resolución:** `OPEN`.
- **Test de regresión:** `git log --all --grep="lack independent validation" --oneline` y `git diff fix/low-risk-corrections split/04-data-backup`.

---

### `RR-A05` — Conflicto sintético de 3-way merge entre PR #6 (`8bd54db`) y `swarm/integration` (`175a222`), aunque son semánticamente compatibles
- **Clasificación:** `VERIFIED`
- **Identificador:** `RR-A05`
- **Severidad:** `MEDIUM`
- **Evidencia:** `git merge-tree --write-tree split/04-data-backup swarm/integration` falla (exit code 1) con **8 conflictos**: `humo_platform/cli.py`, `humo_platform/config.py`, `humo_platform/engine/associator.py`, `humo_platform/engine/classifier.py`, `humo_platform/engine/product_text.py` (add/add), `humo_platform/storage/repository.py`, `pyproject.toml`, `tests/test_v1_3_2_corrections.py` (add/add). La causa es que el `merge-base` entre `8bd54db` y `175a222` es `0ac854a`, no `677e2e5`/`8bd54db`. Al ser `tree(677e2e5) == tree(8bd54db)`, `swarm/integration` es estrictamente posterior a PR #6 y no introduce incompatibilidades semánticas con PRs #3–#6. Dentro de `swarm/integration`, `8cb1091` ya resolvió los conflictos internos entre tracks (`evidence_policy.py`, `product_text.py`, `firms_client.py`, `scripts/check_repo.py`, `tests/test_v1_3_1_validation.py`).
- **Archivo y ubicación:** Los 8 archivos listados arriba, comunes entre `66aa350..split/04-data-backup` y `swarm/base..swarm/integration`.
- **Impacto:** Un `git merge` directo de `swarm/integration` tras mergear PRs #3–#6 produciría 8 conflictos falsos positivos en GitHub/local.
- **Solución propuesta:** Rebasar `swarm/base..swarm/integration` sobre `split/04-data-backup` (`8bd54db`) una vez mergeados PRs #3, #5 y #6 (o extraer PRs separados por subsistema directamente sobre la base ya mergeada).
- **Estado de resolución:** `OPEN`.
- **Test de regresión:** Tras el rebase sobre `8bd54db`, `git merge-tree --write-tree split/04-data-backup <rama-rebasada>` debe salir con código `0` y sin líneas `CONFLICT`.

---

### `RR-A06` — Mezcla de código productivo (`v1.3.2`) con artefactos de investigación en PR #5 (`split/03-engine-1.3.2`)
- **Clasificación:** `VERIFIED`
- **Identificador:** `RR-A06`
- **Severidad:** `MEDIUM`
- **Evidencia:** `git diff --name-only split/02-engine-research..split/03-engine-1.3.2` muestra 20 archivos, de los cuales 4 pertenecen a `research/autonomous_engine_recovery/` (`MIGRATION_PROPOSAL.md`, `experiments/check_v1_3_2_equivalence.py`, `results/v1_3_2_equivalence.json`, `tests/test_lab.py`) y PR #5 tiene como base `split/02-engine-research` (PR #4, 58 archivos de `research/autonomous_engine_recovery/`).
- **Archivo y ubicación:** `split/03-engine-1.3.2` (`9fa3dcc`), `research/autonomous_engine_recovery/*`.
- **Impacto:** Mergear PR #5 en cadena detrás de PR #4 arrastraría 58+ archivos experimentales/de investigación (`research/autonomous_engine_recovery/`) hacia `phase-1-3-1/scientific-remediation` y eventualmente `main`.
- **Solución propuesta:** Separar PR #4 (`research/autonomous_engine_recovery/`) en una rama `research/engine-recovery` fuera de `main`, y rebasar PR #5 (`split/03-engine-1.3.2`) y PR #6 (`split/04-data-backup`) sobre `split/01-territorial-layers` (`0794711`) sin incluir los 4 archivos de `research/autonomous_engine_recovery/` (o moviéndolos a la rama `research`).
- **Estado de resolución:** `OPEN`.
- **Test de regresión:** `git diff --name-only <base>..<pr5-clean> | Select-String "^research/"` debe devolver vacío.

---

### `RR-A07` — `swarm/integration` mezcla mejoras `VERIFIED` de integridad/producto con módulos `EXPERIMENTAL` y `PARTIALLY VERIFIED`
- **Clasificación:** `VERIFIED`
- **Identificador:** `RR-A07`
- **Severidad:** `HIGH`
- **Evidencia:** `git diff --name-status swarm/base..swarm/integration` abarca **139 archivos** (+19,943/-461) que combinan: fixes verificados (`evidence_family.py`, RT-01/RT-02, `evidence_policy.py` v1.3.3, `scripts/reserved.py`, `validation/protocol/`, `product/`), mejoras parcialmente verificadas (`geo.py`, `burn/`, `classifier.py` `proximity_free_v1`), código experimental (`intelligence/resolver.py`) y reportes/scripts de investigación (`research/swarm/*`, `benchmarks/`).
- **Archivo y ubicación:** Rama `swarm/integration` (`175a222`).
- **Impacto:** Abrir un único PR desde `swarm/integration` hacia `main` mezclaría código `EXPERIMENTAL` / `NOT VERIFIED` en producción.
- **Solución propuesta:** Aplicar el Plan de Separación Exacto de PRs detallado en §4.
- **Estado de resolución:** `OPEN`.
- **Test de regresión:** Verificar por cada PR separado que `pytest` y `python scripts/check_repo.py` pasen sin importar paquetes experimentales en el pipeline por defecto (`tests/test_module_contracts.py`).

---

## 4. Plan de Separación Exacto de PRs

1. **Hacia `phase-1-3-1/scientific-remediation` (base de remediación + v1.3.2 + backup):**
   - Sincronizar `origin/main` con `main` (`55ce5b9`) y cerrar PR #2 (`fix/low-risk-corrections`).
   - **PR #3 (`split/01-territorial-layers`, `0794711`, 28 archivos):** capas territoriales base Phase 4.1 (nota: 14/17 capas en `audit_layers.json` tienen licencia ambigua y no deben redistribuirse).
   - **PR #5 limpio (`split/03-engine-1.3.2`, 16 archivos productivos/docs):** `humo_platform/` v1.3.2, `docs/platform/{ADR,DATA_MODEL,VALIDATION_REPORT}.md`, `pyproject.toml`, `tests/test_v1_3_2_corrections.py` (rebasado sobre `0794711`, excluyendo `research/autonomous_engine_recovery/`).
   - **PR #6 (`split/04-data-backup`, `8bd54db`, 6 archivos):** `src/respaldo_datos.py`, `docs/platform/{ADR,OPERATIONS}.md`, tests.

2. **Hacia Core Reliability & Integrity (PRs secuenciales sobre la base anterior, `VERIFIED`):**
   - **PR Core-1 (DevOps & Guardrails, T12):** `scripts/{reserved.py,check_repo.py,frozen_files.lock.json,_barrier/sitecustomize.py}`, `requirements-lock.txt`, `requirements-dev-lock.txt`, `.env.platform.example`, `docs/operations/RUNBOOK.md`, `tests/test_ops_*.py`.
   - **PR Core-2 (Data, Associator RT-01/RT-02 & Perf, T07+T10):** `humo_platform/models/evidence_family.py`, `humo_platform/engine/associator.py`, `humo_platform/storage/repository.py`, `humo_platform/ingestion/{bronze.py,firms_csv.py,firms_client.py}`, `tests/test_data_*.py`, `tests/test_perf_*.py`, `tests/redteam/` (aplicando `9a0c443` una sola vez).
   - **PR Core-3 (Evidence Policy v1.3.3, T05):** `humo_platform/evidence/*`, `humo_platform/engine/evidence_policy.py`, `tests/test_evidence_provenance.py`, `tests/test_v1_3_1_evidence_policy.py`.
   - **PR Core-4 (Validation Protocol, T08 código):** `humo_platform/validation/protocol/*`, `tests/test_science_protocol.py`.
   - **PR Core-5 (Architecture Contracts & Epistemic Types, T01 sin resolver experimental):** `humo_platform/epistemic/*`, `humo_platform/intelligence/contracts.py`, `docs/architecture/*`, `tests/test_epistemic_core.py`, `tests/test_module_contracts.py` (aplicando contratos una sola vez, sin `resolver.py`).

3. **Hacia Product / Geo (PRs dedicados tras Core):**
   - **PR Product (T09, `VERIFIED`):** `humo_platform/product/*`, `humo_platform/engine/product_text.py`, `docs/product/examples/*`, `tests/test_product_card.py`, `tests/test_product_text.py`.
   - **PR Geo (T06, `PARTIALLY VERIFIED`):** `humo_platform/engine/geo.py`, `tests/test_geo_envelope.py` (sujeto a revisión independiente de envolvente con datos territoriales).

4. **Debe quedar FUERA de `main` en ramas `experimental` / `research`:**
   - **PR #4 (`split/02-engine-research`, `b2b49f7`, 58 archivos):** `research/autonomous_engine_recovery/*` + los 4 archivos `research/` originalmente tocados en PR #5 -> rama `research/engine-recovery`.
   - **Investigación del Swarm (`research/swarm/*`, `benchmarks/*`, `docs/swarm/SWARM_FINAL_REPORT.md`):** -> rama `research/swarm-experiments`.
   - **Módulos experimentales / no verificados en vivo:** `humo_platform/intelligence/resolver.py` (`EXPERIMENTAL`), `humo_platform/burn/{delineate.py,imagery.py}` y `humo_platform/validation/{mcd64a1,s2_dnbr,s2_radiometry}.py` (`PARTIALLY VERIFIED` / `NOT VERIFIED` STAC en vivo), `humo_platform/engine/classifier.py` política `proximity_free_v1` (`PARTIALLY VERIFIED`) -> rama `experimental/engine-next` hasta auditoría independiente con `HUMO_RESERVED_AUDIT=1`.
