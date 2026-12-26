# HUMO — Release Acceptance Report (Release Readiness & Independent Audit Preparation)

> **Superado el 26/12/2026.** Este informe describe el commit `2af06a0`. Una verificación independiente encontró después defectos que
> acá figuran como resueltos o ausentes. El más grave: el pipeline quedaba bloqueado para siempre cuando FIRMS corregía un dato cerca
> de un volcán (`RR-B07`, `IR-03`). El estado vigente está en [`SWARM_FINAL_REPORT.md`](../swarm/SWARM_FINAL_REPORT.md).

**Rama evaluada:** `swarm/release-readiness` (`.claude/worktrees/swarm-release-readiness`, basada en `swarm/integration` `175a222`)  
**Rama `main`:** intacta (`55ce5b9`) | **PRs #2–#6:** intactos en estado `DRAFT`  
**Integridad de auditoría:** Los 64 eventos reservados nunca fueron abiertos, leídos ni consultados (`HUMO_RESERVED_AUDIT` nunca activado); el catálogo publicado `data/platform/validation/v1_3_1/` no fue modificado; el workspace raíz no fue alterado.

---

## Decisión Explícita

### **`READY WITH TECHNICAL LIMITATIONS`**

*(Preparación técnica para revisión de código y ejecución de auditoría científica en entorno controlado; **NO** implica validación científica, ya que la validación prospectiva sobre los 64 eventos reservados permanece sin ejecutar.)*

#### Justificación basada en evidencia
1. **Motor, evidencia y persistencia (`VERIFIED`):**
   - Resueltos `RR-B01..RR-B08`: tolerancia espacial dependiente del radio del evento (`event_radius_km + 15.0 km`, o `25.0 km` standalone), ventanas temporales históricas y tardías sin el falso rechazo de 10 años, coherencia estricta hipótesis–etiqueta (`wildfire` requerido para confirmar `vegetation_fire`), resolución transitiva de reemplazos con detección de ciclos, deduplicación de familia priorizando fuentes verificadas, atomicidad de `HumoPipeline` antes de insertar detecciones en DB (`RT-02`), y `maturity="partially_verified"` ante origen indeterminado.
   - Comparación sobre los **78 eventos ya analizados** (`research/swarm/evidence/v1_3_1_policy_diff.json`): **0 / 78 eventos cambian de estado** bajo `v1.3.3` (con y sin `event_window`/`event_radius_km`).
2. **Suite de tests e integridad (`VERIFIED` en SQLite/GeoParquet; `BLOCKED` localmente para PostGIS):**
   - Modo clon limpio (sin `HUMO_TERRITORY_DATA`): **`503 passed, 44 skipped, 0 failed`**.
   - Modo local completo (con `HUMO_TERRITORY_DATA` apuntando a las 17 capas territoriales): **`533 passed, 14 skipped, 0 failed`** (incluyendo 17/17 tests de integridad GeoParquet y 40/40 puntos de control reales de Phase 4.1).
   - Red Team independiente (`IR-01`..`IR-10`): **`10/10 passed`** sin descubrir nuevos defectos.
   - Integridad de repositorio (`scripts/check_repo.py`): `repository check: ok` (299 archivos congelados intactos).
   - Arquitectura (`docs/architecture/measure.py`): `cycles: []` (74 módulos, 10.005 líneas).
3. **Limitaciones técnicas abiertas (por qué no es `READY FOR EXTERNAL SCIENTIFIC AUDIT` sin salvedades):**
   - **L-01 (`BLOCKED` localmente):** Los **9 tests de PostGIS** (`test_hotfix_v1_1_1.py` [2], `test_storage_geoparquet.py` [1], `test_v1_3_1_evidence_policy.py` [5], `test_validation_v1_3.py` [1]) no pudieron ejecutarse localmente porque Docker Desktop está detenido y `psql` no está instalado. Se mitigó verificando paridad estática ORM vs `migrations/001..004` (`tests/test_migrations_parity.py`) y creando `.github/workflows/ci.yml` con servicio `postgis/postgis:16-3.4`, pero su ejecución real queda pendiente de correr en Docker/CI.
   - **L-02 (`OPEN` en Git/PRs):** La pila de PRs `#3–#6` (`split/01..04`) y `swarm/release-readiness` aún deben ordenarse según el plan del Frente A (cerrar PR `#2` por estar 100% superado por `#3–#6`, desacoplar PR `#5` de `#4`, y rebasar/separar `swarm/release-readiness` en PRs revisables sin mezclar módulos `experimental`).
   - **L-03 (`NOT IMPLEMENTED` / `OPEN` menor):** Indexación `H3` no existe en `humo_platform/` (`RR-D02`); 3 de 16 capas territoriales carecen de puntos de control (`RR-D04`); `export_versioned_geoparquet` no pre-valida WKT `is_valid` al exportar (`RR-D05`).
   - **L-04 (`NOT VERIFIED` científico):** Experimentos STAC en vivo (`B1–B4`), `S4` (descubrimiento de sitios recurrentes) y la auditoría prospectiva sobre los **64 eventos reservados** permanecen sin ejecutar.

---

## Riesgos Restantes

1. **Paridad PostGIS en runtime real:** Aunque la paridad estructural ORM–SQL y la sintaxis de `migrations/001..004` fueron verificadas, las restricciones `CHECK` de PostgreSQL (`004_v1_3_1_evidence_governance.sql`) y la consulta SQL actualizada de RT-01 en `test_v1_3_1_evidence_policy.py` requieren ejecución real contra `postgis/postgis:16-3.4`.
2. **Mezcla de código experimental y productivo en una sola rama:** `humo_platform/{epistemic,intelligence,burn,evidence}` y `validation/protocol/` son experimentales y no están alcanzados por `pipeline.py` (verificado por `test_module_contracts.py`), pero deben separarse en un PR independiente fuera de `main` antes de liberar la rama productiva.
3. **Licencias territoriales:** 14 de 17 capas de Phase 4.1 tienen licencia ambigua; no deben redistribuirse públicamente.

---

## Pasos Concretos para Iniciar la Auditoría Externa Real

1. **Ordenar ramas y PRs (Operador / Maintainer):**
   - Cerrar PR `#2` (`fix/low-risk-corrections`) sin mergear.
   - Revisar y mergear PR `#3` (`split/01-territorial-layers`), `#4` (`split/02-engine-research`), `#5` (`split/03-engine-1.3.2`, desacoplado de `#4`) y `#6` (`split/04-data-backup`) hacia `phase-1-3-1/scientific-remediation` (y sincronizar `origin/main`).
   - Abrir PRs separados desde `swarm/release-readiness`: (a) Core Reliability + Evidence `v1.3.3` + CI, (b) Product & Geospatial fixes, y mantener módulos `experimental`/`research` fuera de `main`.
2. **Ejecutar CI / PostGIS (`postgis/postgis:16-3.4`):**
   - Levantar Docker Desktop o ejecutar `.github/workflows/ci.yml` y confirmar `9/9` tests `postgis and not catalogue_db` en verde tras aplicar `migrations/001..004` dos veces.
3. **Entregar al auditor externo el paquete en [`EXTERNAL_AUDIT_PACKAGE.md`](EXTERNAL_AUDIT_PACKAGE.md):**
   - El auditor independiente ejecuta en entorno limpio con `HUMO_RESERVED_AUDIT=1` exclusivamente la evaluación congelada sobre los 64 eventos reservados.
