$ErrorActionPreference = "Continue"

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

docker start humo_postgis | Out-Null
$pgReady = $false
for ($i = 0; $i -lt 30; $i++) {
    cmd /c "docker exec humo_postgis pg_isready -U humo -d postgres >nul 2>&1"
    if ($LASTEXITCODE -eq 0) { $pgReady = $true; break }
    Start-Sleep -Seconds 1
}
if (-not $pgReady) { throw "humo_postgis failed pg_isready." }

Write-Host "=== Creating isolated humo_v1_3_0 DB with 001 + 002 + 003 ==="
docker exec humo_postgis psql -U humo -d postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='humo_v1_3_0' AND pid <> pg_backend_pid();" | Out-Null
docker exec humo_postgis psql -U humo -d postgres -c "DROP DATABASE IF EXISTS humo_v1_3_0;" | Out-Null
docker exec humo_postgis psql -U humo -d postgres -c "CREATE DATABASE humo_v1_3_0;" | Out-Null

Get-Content -Raw "migrations/001_init_postgis.sql" | docker exec -i humo_postgis psql -U humo -d humo_v1_3_0 -v ON_ERROR_STOP=1 | Out-Null
Get-Content -Raw "migrations/002_v1_1_0_hardening.sql" | docker exec -i humo_postgis psql -U humo -d humo_v1_3_0 -v ON_ERROR_STOP=1 | Out-Null
Get-Content -Raw "migrations/003_external_evidence.sql" | docker exec -i humo_postgis psql -U humo -d humo_v1_3_0 -v ON_ERROR_STOP=1 | Out-Null

$env:HUMO_DATABASE_URL = "postgresql+psycopg://humo:humo_dev_password@localhost:5433/humo_v1_3_0"
Write-Host "=== Reconstructing history into humo_v1_3_0 (no overwrite of v1.1.1) ==="
python -X utf8 -m humo_platform.cli reconstruct-history --no-export
if ($LASTEXITCODE -ne 0) { throw "reconstruct-history failed." }

Write-Host "=== Attaching external_evidence_v1_3.json via CLI ==="
python -X utf8 -m humo_platform.cli attach-external-evidence --file "data/platform/validation/v1_3/external_evidence_v1_3.json"
if ($LASTEXITCODE -ne 0) { throw "attach-external-evidence failed." }

Write-Host "=== humo_v1_3_0 status summary ==="
python -X utf8 -m humo_platform.cli status

New-Item -ItemType Directory -Force -Path "audit/phase_1_3/outputs" | Out-Null
$env:HUMO_TEST_POSTGIS_URL = "postgresql+psycopg://humo:humo_dev_password@localhost:5433/humo_v1_3_0"
Write-Host "=== Running full pytest suite against humo_v1_3_0 ==="
python -X utf8 -m pytest -v 2>&1 | Tee-Object -FilePath "audit/phase_1_3/outputs/pytest_v1_3_full.txt"
if ($LASTEXITCODE -ne 0) { throw "Full pytest suite failed." }

Write-Host "=== Verifying prior DBs remain intact ==="
docker exec humo_postgis psql -U humo -d postgres -c "\l"
docker exec humo_postgis psql -U humo -d humo_v1_1_1 -c "SELECT COUNT(*) AS v111_events FROM fire_events;"
