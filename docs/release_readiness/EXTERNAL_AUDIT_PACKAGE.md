# HUMO — Paquete para Auditoría Científica Externa

**Propósito:** Instrucciones exactas y reproducibles para que un auditor independiente evalúe HUMO sin sesgo de desarrollo, preservando la barrera sobre los 64 eventos reservados hasta el momento de la auditoría oficial.

---

## 1. Línea Base y Secuencia de PRs Previa a la Auditoría

1. **Cerrar PR `#2`** (`fix/low-risk-corrections`) sin mergear (100% superado por `#3–#6`).
2. **Mergear pila `#3 -> #4 -> #5 -> #6`** hacia `phase-1-3-1/scientific-remediation` (desacoplando `#5` de `#4` según `docs/release_readiness/A_GIT_INTEGRATION_AUDIT.md`).
3. **Abrir PRs separados desde `swarm/release-readiness`:**
   - **PR-A (Core Reliability, Evidence `v1.3.3` & CI):** `scripts/reserved.py`, `scripts/check_repo.py`, `humo_platform/models/evidence_family.py`, `humo_platform/engine/{evidence_policy,classifier,associator}.py`, `humo_platform/storage/repository.py`, `humo_platform/pipeline.py`, `humo_platform/ingestion/*`, `.github/workflows/ci.yml`, `docs/operations/RUNBOOK.md` y tests asociados.
   - **PR-B (Product & Geospatial Fixes):** `humo_platform/engine/{geo,product_text}.py`, `humo_platform/product/*`, `tests/test_geospatial_audit.py`, `tests/test_product_card.py`.
   - **Fuera de `main` (Experimental / Research):** `humo_platform/{epistemic,intelligence,burn,evidence}/`, `humo_platform/validation/protocol/`, `research/swarm/`.

---

## 2. Verificación Técnica Pre-Auditoría (Sin `HUMO_RESERVED_AUDIT`)

En un clon limpio con Python 3.12 o 3.13 y dependencias bloqueadas (`requirements-lock.txt` / `requirements-dev-lock.txt`):

```powershell
$env:PYTHONPATH = (Get-Location).Path
python scripts/check_repo.py
python docs/architecture/measure.py
python -m pytest -q --tb=short
```

Opcionalmente, con las capas territoriales públicas de Phase 4.1:
```powershell
$env:HUMO_TERRITORY_DATA = "<ruta-a-data/platform>"
python -m pytest -q --tb=short
```

Con PostgreSQL + PostGIS 16 (`postgis/postgis:16-3.4`) levantado y migraciones `migrations/001..004` aplicadas dos veces:
```powershell
$env:HUMO_TEST_POSTGIS_URL = "postgresql+psycopg://humo:humo_dev_password@localhost:5433/humo"
python -m pytest -m "postgis and not catalogue_db" -q --tb=short
```

---

## 3. Ejecución de la Auditoría Científica Independiente (`HUMO_RESERVED_AUDIT=1`)

**Únicamente el auditor externo** en un entorno aislado habilita la variable de auditoría:

```powershell
$env:PYTHONPATH = (Get-Location).Path
$env:HUMO_RESERVED_AUDIT = "1"
python -m pytest tests/test_hotfix_v1_1_1.py tests/test_remediation_v1_1.py tests/test_v1_3_1_validation.py -q --tb=short
```

### Criterios de Aceptación / Rechazo para la Auditoría Externa
1. `scripts/check_repo.py` devuelve código `0` y los 299 archivos congelados coinciden bit a bit con `scripts/frozen_files.lock.json`.
2. Los 9 tests de PostGIS pasan sin violaciones de constraints ni regresiones tras doble aplicación de `migrations/001..004`.
3. La evaluación prospectiva sobre los 64 eventos reservados se ejecuta con el protocolo congelado (`humo_platform/validation/protocol/`) sin reajustar parámetros.
4. Ningún módulo `experimental` (`resolver.py`, `burn/`, `evidence/`) es promovido a `verified` sin cumplir los umbrales pre-registrados sobre datos reservados no inspeccionados.
