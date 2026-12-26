# HUMO Platform Operations Runbook

Operational reference for installing, configuring, running, and verifying the HUMO platform (`humo_platform`).

---

## 1. Clean-Clone Installation (Hash-Locked)

Install dependencies from the hash-locked requirement files so every package is verified by SHA-256:

```bash
python -m venv .venv
# Linux / macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install --require-hashes -r requirements-lock.txt
# Include development and test dependencies:
pip install --require-hashes -r requirements-dev-lock.txt
# Install the local package without re-resolving dependencies:
pip install --no-deps -e .
```

The lock files are generated with `uv pip compile pyproject.toml --universal --python-version 3.11 --generate-hashes` (see headers of `requirements-lock.txt` and `requirements-dev-lock.txt`).

---

## 2. Environment Configuration

Copy the template and edit only what you need:

```bash
cp .env.platform.example .env.platform
```

Key variables (all optional except `FIRMS_KEY` for `ingest`):

| Variable | Purpose | Default |
|---|---|---|
| `FIRMS_KEY` | NASA FIRMS API key (required for `ingest`; never commit) | — |
| `HUMO_DATABASE_URL` | SQLAlchemy DB URL (SQLite if unset; PostGIS for Docker) | `sqlite:///data/platform/humo_platform.db` |
| `HUMO_HOME` | Base directory for relative paths | Repository root |
| `HUMO_DATA_DIR` | Platform data directory | `data/platform` |
| `HUMO_BBOX` | Study area `west,south,east,north` in WGS84 | `-72.3,-43.4,-70.5,-39.4` |
| `HUMO_FIRMS_SOURCES` | Comma-separated FIRMS source IDs | `VIIRS_SNPP_SP,VIIRS_NOAA20_SP,VIIRS_NOAA21_SP,MODIS_SP` |
| `HUMO_BASE_ASSOC_KM` | Spatial association threshold (km) | `3.5` |
| `HUMO_MAX_GAP_HOURS` | Max temporal gap within an event (hours) | `120.0` |
| `HUMO_COOLING_HOURS` | Hours without detections before `cooling` | `24.0` |
| `HUMO_CLOSE_HOURS` | Hours without detections before `closed` | `168.0` |
| `HUMO_LOCAL_TZ_OFFSET_HOURS` | Local timezone offset | `-3` |

Leave commented defaults commented in `.env.platform` unless intentionally changing them: they feed into `Settings.config_hash()` and are recorded with every run.

Never commit `.env`, `.env.platform`, or credential JSON files.

---

## 3. CLI Usage & Exit Codes

Run via `python -m humo_platform.cli` (or the installed `humo-engine` entry point). JSON results are written to `stdout`; logs and error messages go to `stderr` without printing credentials or tracebacks.

### Common Subcommands

- `status` — summarize database state and coverage note.
- `ingest --start YYYY-MM-DD --end YYYY-MM-DD [--sources ...]` — fetch FIRMS detections and process events.
- `reconstruct-history --raw-glob ...` — reconstruct historical events from local FIRMS CSVs.
- `explain-event --event-id <ID>` — return event details and plain-language Spanish summary.
- `attach-external-evidence --file <path.json>` — attach verified external evidence records.

### Exit Codes

| Code | Meaning | Notes |
|---|---|---|
| `0` | Success | Command completed and wrote JSON to `stdout`. |
| `1` | Not found | Requested item (e.g. `explain-event` event ID) does not exist. |
| `2` | Usage / configuration error | Invalid CLI flags, bad date range, invalid bbox/sources, missing `FIRMS_KEY`, missing `--env-file`, or reserved-data barrier hit. |
| `3` | Provider failure | NASA FIRMS request failed (network/HTTP error). **Does not indicate an absence of fires.** |
| `4` | Database / processing failure | Database connection/query error or unexpected processing failure. |

### When FIRMS corrects data

- A correction, or a change of parameters, can split one event into several. The run completes and every part carries the flag
  `event_split_after_data_change`. Documents stay with the part that has most of the detections: **review them by hand**, they may describe another part. If two events
  were together for a while before the split, a document can end on the wrong one.
- If the same detection comes with different values in one input, the last one read counts. Files are read by modification time: a copy
  that does not keep that time can bring back an old value. The run
  completes and its `error_message` says how many there were.

---

## 4. Docker / PostGIS Local Setup

`docker-compose.yml` defines a local PostGIS 16 (`postgis/postgis:16-3.4`) database and the `humo-engine` container:

1. Start PostGIS (exposed on host port `5433` by default):
   ```bash
   docker compose up -d postgis
   ```
   On first initialization, PostgreSQL automatically applies:
   - `migrations/001_init_postgis.sql`
   - `migrations/002_v1_1_0_hardening.sql`
   - `migrations/003_external_evidence.sql`
   - `migrations/004_v1_3_1_evidence_governance.sql`
   - `migrations/005_missing_values.sql`

2. Connect from the host by setting `HUMO_DATABASE_URL` in `.env.platform`:
   ```dotenv
   HUMO_DATABASE_URL=postgresql+psycopg://humo:humo_dev_password@127.0.0.1:5433/humo
   ```

3. Or run the engine container directly:
   ```bash
   docker compose run --rm humo-engine status
   ```

---

## 5. Reserved Data

`scripts/reserved.py` implements an in-process audit barrier that keeps the test suite and the repository check from accidentally reading, modifying, or referencing data reserved for the independent audit.

### Protected Paths & Rules

- **Reserved (`RESERVED`)**: `data/raw/firms`, `data/processed/firms`, `data/processed/sheets/focos`, `data/platform/raw`, `data/platform/derived`, `data/platform/*.db|*.sqlite*`, `catalog_142_with_sites*`, `catalog_status_v1_3_0_vs*`, `prospective_validation_sample*`, `audit/`, and `docs/platform/{operations,remediation_log,validation_report}.md`.
- **Frozen (`FROZEN`)**: All `RESERVED` paths plus `data/platform/validation/v1_3/` and `data/platform/validation/v1_3_1/`.
- **Environment rule**: **NEVER** set `HUMO_RESERVED_AUDIT=1` during development or testing. That variable disables the barrier and is reserved strictly for independent audit runs.
- **Propagation**: `reserved.install()` registers a `sys.addaudithook`, prepends `scripts/_barrier` to `PYTHONPATH` so child Python processes inherit the barrier via `sitecustomize.py`, sets `GDAL_HTTP_PROXY=127.0.0.1:9`, and blocks non-local sockets (`localhost` / `127.*` only).

### Known Limits of the Barrier

As documented in `scripts/reserved.py`, the barrier prevents **accidents** and is **not a security boundary**:

1. Native readers not listed in `NATIVE_READERS` (`pyarrow`, `pyogrio`, `rasterio` wrapped entry points).
2. Hard links created outside the Python process.
3. Non-Python child processes that receive a reserved path indirectly (e.g., via environment variables or config files rather than command-line arguments).
4. Python child processes started with `-I` or `-S` or a stripped/custom environment that drops `PYTHONPATH`.
5. `git` objects read by revision/blob hash rather than file path.
6. Any process that does not install it. Only the test suite and `scripts/check_repo.py` install it. The scripts in `research/swarm/` do not: they rely on their own date limits. A plain `python` or a notebook is not protected.

---

## 6. Frozen-File Lock Verification

`scripts/check_repo.py` verifies repository integrity without external dependencies and without opening reserved files:

```bash
# Check staged/committed tree
python scripts/check_repo.py

# Also check every commit added since origin/main
python scripts/check_repo.py --base origin/main
```

Checks performed:
- **Frozen files** against `scripts/frozen_files.lock.json` (detects modifications, deletions, or new files in frozen locations outside `audit/`).
- **Disallowed data/secret filenames** (`data/raw/*` except `.gitkeep`, `.parquet`, `.gpkg`, `.tif`, `.db`, `.sqlite`, `.env*` other than examples, credential JSONs).
- **Large files** over 5 MB (unless already in the frozen lock).
- **Accidental secrets** (FIRMS/MAP keys, Apify/GitHub/AWS/Google tokens, private keys, database passwords) in tracked files and commit diffs.

Exit codes: `0` clean, `1` problems found, `2` check could not run.

> **Important**: Never run `python scripts/check_repo.py --update-lock` to silence a failure. Updating `scripts/frozen_files.lock.json` requires an explicit decision by the project owner.

---

## 7. CI & Pre-Commit Checks

Before opening a PR or merging:

```powershell
# PowerShell
$env:PYTHONPATH = (Get-Location).Path
python scripts/check_repo.py
python -m pytest tests/test_ops_barrier.py tests/test_ops_cli.py tests/test_ops_repo_check.py -q --tb=short
python -m pytest -q --tb=short
```

```bash
# Bash
export PYTHONPATH="$(pwd)"
python scripts/check_repo.py
python -m pytest tests/test_ops_barrier.py tests/test_ops_cli.py tests/test_ops_repo_check.py -q --tb=short
python -m pytest -q --tb=short
```
