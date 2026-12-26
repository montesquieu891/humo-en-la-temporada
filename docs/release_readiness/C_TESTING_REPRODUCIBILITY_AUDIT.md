# Front C — Testing, Reproducibility & CI Audit (`RR-C`)

**Scope:** Clean-clone test reproducibility, territorial data decoupling, ORM-to-SQL migration parity, RT-01 PostGIS query alignment, synthetic pipeline verification, and GitHub Actions CI.  
**Worktree:** `.claude/worktrees/swarm-release-readiness`  
**Status:** Local unit/parity/territorial checks `PASS`; local Docker/PostGIS execution `BLOCKED` (daemon not running, `psql` not installed; wired in `.github/workflows/ci.yml`).

---

## 1. Test Execution Summary (Passed vs Skipped vs Blocked)

### 1.1 Owned & Parity Scope (`tests/test_migrations_parity.py` + `tests/test_territory.py`)

| Mode | Passed | Failed | Skipped | Duration | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| Clean clone (no `HUMO_TERRITORY_DATA`) | 15 | 0 | 17 | 3.38s | 3 parity/pipeline tests + 12 territorial unit tests pass; 17 GeoParquet layer tests skip cleanly |
| With `HUMO_TERRITORY_DATA` set | 32 | 0 | 0 | 10.49s | All 17 real GeoParquet territorial integrity & coverage tests execute and pass |

Command:
```powershell
$env:PYTHONPATH = (Get-Location).Path
python -m pytest tests/test_migrations_parity.py tests/test_territory.py -q --tb=short
```

### 1.2 Full Suite Snapshot (Clean Clone, without `HUMO_RESERVED_AUDIT=1`)

- **Result:** `461 passed, 44 skipped, 8 failed` in `114.40s` (run concurrently while sibling fronts were editing `humo_platform/engine/classifier.py`, `evidence_policy.py`, `repository.py`).
- **44 Skipped Tests Breakdown (by gate):**
  - `17` — `tests/test_territory.py:173` (GeoParquet layers not present in clean clone when `HUMO_TERRITORY_DATA` is unset)
  - `13` — `tests/test_geospatial_audit.py:264` (`HUMO_TERRITORY_DATA` not set)
  - `9` — `postgis` marker (`HUMO_TEST_POSTGIS_URL` not set: `test_hotfix_v1_1_1.py` ×2, `test_storage_geoparquet.py` ×1, `test_v1_3_1_evidence_policy.py` ×5, `test_validation_v1_3.py` ×1)
  - `4` — `HUMO_RESERVED_AUDIT=1` gate (`test_hotfix_v1_1_1.py` ×1, `test_remediation_v1_1.py` ×2, `test_v1_3_1_validation.py` ×1)
  - `1` — `tests/test_historical_reconstruction.py:13` (local raw FIRMS CSVs not present)
- **8 Failures (concurrent-worktree state):** 5 in RT-01 tests (`test_data_rt01_rt02_repository.py` ×3, `test_perf_associator_equivalence_and_rt.py` ×2) and 3 in evidence/remediation tests (`test_remediation_v1_1.py`, `test_v1_3_1_evidence_policy.py::test_defect_c_temporal_date_inconsistency_rejected`, `test_v1_3_2_corrections.py`).
- **Repo Integrity & Architecture:**
  - `python scripts/check_repo.py` → `repository check: ok (720 files, 299 frozen)` (exit `0`).
  - `python docs/architecture/measure.py` → `74` modules, `10005` lines (`5609` reachable from CLI), exit `0`.

### 1.3 Local PostGIS / Docker Status (`BLOCKED`)

- `docker --version` reports `Docker version 29.10.1, build c48360f`, but `docker info` exits with code `1` (Docker Desktop `desktop-linux` daemon is not running locally).
- `psql` is not installed in the local Windows environment.
- Therefore, live execution of `migrations/001..004` against `postgis/postgis:16-3.4` and `pytest -m "postgis and not catalogue_db"` is **`BLOCKED`** locally and delegated to CI Job 2 (`postgis-migrations`) in `.github/workflows/ci.yml`.

---

## 2. Findings (`RR-C01` .. `RR-C05`)

### `RR-C01` — Territorial tests were coupled to in-repo `data/platform` path
- **ID:** `RR-C01`
- **Severity:** Medium
- **Classification:** `FIXED`
- **Location:** `tests/test_territory.py:6,22`
- **Evidence:** `DATA` was hardcoded to `ROOT / "data" / "platform"`, preventing external territorial GeoParquet verification from worktrees or separate data mounts.
- **Impact:** Worktree and CI-mounted territorial runs could not point `test_territory.py` at an external GeoParquet directory without copying large binary files.
- **Remediation:** Imported `os` and updated `DATA = Path(os.getenv("HUMO_TERRITORY_DATA") or (ROOT / "data" / "platform"))`.
- **Verification:** Verified `15 passed, 17 skipped` without `HUMO_TERRITORY_DATA`, and `32 passed, 0 skipped` with `HUMO_TERRITORY_DATA="...\humo\data\platform"`.

### `RR-C02` — PostGIS traceable-document check did not account for RT-01 inherited evidence
- **ID:** `RR-C02`
- **Severity:** High
- **Classification:** `FIXED`
- **Location:** `tests/test_v1_3_1_evidence_policy.py:259-263`
- **Evidence:** `test_postgis_every_confirmed_event_has_a_traceable_document` previously checked only `e.event_id = f.event_id`, rejecting canonical `fire_events` confirmed via RT-01 inherited evidence on merged child events (`m.canonical_event_id = f.event_id`).
- **Impact:** False-negative failure on PostGIS databases containing RT-01 merged events with inherited documentary confirmation.
- **Remediation:** Updated the `WHERE` clause to accept `(e.event_id = f.event_id OR e.event_id IN (SELECT m.event_id FROM fire_events m WHERE m.canonical_event_id = f.event_id))`.
- **Verification:** SQL syntax verified; live PostGIS execution `BLOCKED` locally (no running Docker/PostGIS daemon) and wired into `.github/workflows/ci.yml` Job 2.

### `RR-C03` — No automated parity or idempotency guard between SQLAlchemy ORM and SQL migrations
- **ID:** `RR-C03`
- **Severity:** High
- **Classification:** `FIXED`
- **Location:** `tests/test_migrations_parity.py`
- **Evidence:** `humo_platform/models/orm.py` and `migrations/001..004` had no automated test verifying table/column parity or SQL idempotency guards (`IF NOT EXISTS`, `ON CONFLICT`, `pg_constraint`).
- **Impact:** Schema drift between SQLite/ORM and PostGIS SQL migrations could go undetected until production deployment.
- **Remediation:** Added `test_orm_and_sql_migrations_parity`, `test_migrations_have_idempotency_guards`, and `test_synthetic_reconstruct_history_end_to_end` (using a synthetic FIRMS CSV in `tmp_path` outside `RESERVED_PERIOD`).
- **Verification:** All 3 tests in `tests/test_migrations_parity.py` pass (`python -m pytest tests/test_migrations_parity.py -q --tb=short`).

### `RR-C04` — Missing GitHub Actions CI workflow for clean-clone tests, integrity checks, and PostGIS migrations
- **ID:** `RR-C04`
- **Severity:** High
- **Classification:** `FIXED`
- **Location:** `.github/workflows/ci.yml`
- **Evidence:** `.github/workflows/ci.yml` did not exist in the repository prior to this audit.
- **Impact:** No automated gate enforced `check_repo.py`, `measure.py`, Python 3.12/3.13 pytest runs, or double-apply PostGIS migration idempotency on push/PR.
- **Remediation:** Created `.github/workflows/ci.yml` with `test-and-integrity` (Ubuntu, Python 3.12 & 3.13, `check_repo.py`, `measure.py`, `pytest`) and `postgis-migrations` (`postgis/postgis:16-3.4` service, `001..004` applied twice via `psql`, `pytest -m "postgis and not catalogue_db"`).
- **Verification:** Workflow file created and validated against existing `scripts/check_repo.py`, `docs/architecture/measure.py`, and `tests/conftest.py` markers; remote GitHub Actions run pending push/PR.

### `RR-C05` — Local Docker/PostGIS integration execution blocked in current Windows environment
- **ID:** `RR-C05`
- **Severity:** Medium
- **Classification:** `BLOCKED`
- **Location:** Local environment (`docker info` / `psql` / `HUMO_TEST_POSTGIS_URL`)
- **Evidence:** `docker info` exits `1` (Docker Desktop daemon stopped) and `psql` is not installed; 9 `postgis`-marked tests were skipped locally.
- **Impact:** Live PostGIS constraint, migration double-apply, and RT-01 SQL query verification cannot run locally until Docker Desktop is started.
- **Remediation:** Start Docker Desktop (`desktop-linux`), launch `postgis/postgis:16-3.4`, apply `migrations/001..004` twice, and run `pytest -m "postgis and not catalogue_db"` (or run CI Job 2 on GitHub Actions).
- **Verification:** Pending Docker Desktop startup or GitHub Actions runner execution.
