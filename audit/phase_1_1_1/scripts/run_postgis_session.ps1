$ErrorActionPreference = "Continue"

# 1. Ensure Docker Desktop is running within this command session
cmd /c "docker info --format {{.ServerVersion}} >nul 2>&1"
if ($LASTEXITCODE -ne 0) {
    Write-Host "Starting Docker Desktop..."
    Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
    $ok = $false
    for ($i = 0; $i -lt 45; $i++) {
        cmd /c "docker info --format {{.ServerVersion}} >nul 2>&1"
        if ($LASTEXITCODE -eq 0) { $ok = $true; break }
        Start-Sleep -Seconds 2
    }
    if (-not $ok) { throw "Docker Desktop failed to start within 90s." }
}

$ErrorActionPreference = "Stop"

# 2. Ensure humo_postgis is running and ready
docker start humo_postgis | Out-Null
$pgReady = $false
for ($i = 0; $i -lt 30; $i++) {
    docker exec humo_postgis pg_isready -U humo -d postgres 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { $pgReady = $true; break }
    Start-Sleep -Seconds 1
}
if (-not $pgReady) { throw "humo_postgis failed pg_isready." }

# 3. Run VER-002 Migration Matrix (includes pre-fix repro + 5 scenarios + fresh docker compose)
Write-Host "=== Running VER-002 Migration Matrix ==="
python -X utf8 audit/phase_1_1_1/scripts/run_migration_matrix.py
if ($LASTEXITCODE -ne 0) { throw "run_migration_matrix.py failed." }

# 4. Reconstruct historical v1.1.1 in isolated humo_v1_1_1 + verify parity
Write-Host "=== Reconstructing v1.1.1 in humo_v1_1_1 ==="
python -X utf8 audit/phase_1_1_1/scripts/reconstruct_and_compare_v111.py
if ($LASTEXITCODE -ne 0) { throw "reconstruct_and_compare_v111.py failed." }

# 5. Run full pytest suite against PostGIS humo_v1_1_1
Write-Host "=== Running full pytest suite against PostGIS humo_v1_1_1 ==="
$env:HUMO_TEST_POSTGIS_URL = "postgresql+psycopg://humo:humo_dev_password@localhost:5433/humo_v1_1_1"
python -X utf8 -m pytest -v 2>&1 | Tee-Object -FilePath "audit/phase_1_1_1/outputs/pytest_v1_1_1_full.txt"
$pytestExit = $LASTEXITCODE
if ($pytestExit -ne 0) { throw "Full pytest suite failed with exit code $pytestExit." }

# 6. Run Phase 1.2 adversarial tests post-fix (expecting the 5 old bug assertions to FAIL now)
Write-Host "=== Running Phase 1.2 adversarial tests post-fix ==="
$ErrorActionPreference = "Continue"
python -X utf8 -m pytest -v audit/phase_1_2/tests/test_adversarial_v1_1.py 2>&1 | Tee-Object -FilePath "audit/phase_1_1_1/outputs/phase12_adversarial_post_fix.txt"
$ErrorActionPreference = "Stop"

Write-Host "=== Atomic PostGIS session completed successfully ==="
