"""Reconstruct historical v1.1.1 in isolated PostGIS DB humo_v1_1_1 + parallel SQLite parity + v1.0.0/v1.1.0/v1.1.1 comparison."""
from __future__ import annotations

import json
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, func, select, text

from humo_platform.config import Settings
from humo_platform.engine.comparison import compare_with_legacy
from humo_platform.models.orm import EventSnapshotORM
from humo_platform.pipeline import HumoPipeline

PG_BASE = "postgresql+psycopg://humo:humo_dev_password@localhost:5433"
OUT_CMP = Path("audit/phase_1_1_1/outputs/historical_comparison_v1_1_1.json")
OUT_DB = Path("audit/phase_1_1_1/outputs/postgis_db_integrity.json")
OUT_CMP.parent.mkdir(parents=True, exist_ok=True)


def _exec_sql(db_name: str, sql_text: str) -> None:
    subprocess.run(
        ["docker", "exec", "-i", "humo_postgis", "psql", "-U", "humo", "-d", db_name, "-v", "ON_ERROR_STOP=1"],
        input=sql_text,
        check=True,
        capture_output=True,
        text=True,
    )


def main() -> None:
    # 1. Create clean isolated humo_v1_1_1 database using 001 + 002
    admin_eng = create_engine(f"{PG_BASE}/postgres", isolation_level="AUTOCOMMIT", future=True)
    with admin_eng.connect() as conn:
        conn.execute(
            text(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = 'humo_v1_1_1' AND pid <> pg_backend_pid()"
            )
        )
        conn.execute(text("DROP DATABASE IF EXISTS humo_v1_1_1"))
        conn.execute(text("CREATE DATABASE humo_v1_1_1"))
    admin_eng.dispose()

    _exec_sql("humo_v1_1_1", Path("migrations/001_init_postgis.sql").read_text(encoding="utf-8"))
    _exec_sql("humo_v1_1_1", Path("migrations/002_v1_1_0_hardening.sql").read_text(encoding="utf-8"))

    # 2. Run historical reconstruction v1.1.1 + idempotent 2nd run
    pg_url = f"{PG_BASE}/humo_v1_1_1"
    pipe_pg = HumoPipeline(Settings(database_url=pg_url))
    run1 = pipe_pg.reconstruct_history(export_version="1.1.1", overwrite_export=True)
    events_pg = pipe_pg.repo.load_all_events()
    compare_with_legacy(events_pg, out_json=Path("data/platform/derived/v1.1.1/legacy_comparison.json"))

    with pipe_pg.repo.SessionLocal() as s:
        snaps_after_r1 = int(s.scalar(select(func.count()).select_from(EventSnapshotORM)) or 0)

    run2 = pipe_pg.reconstruct_history(export_version=None)
    with pipe_pg.repo.SessionLocal() as s:
        snaps_after_r2 = int(s.scalar(select(func.count()).select_from(EventSnapshotORM)) or 0)

    # 3. Parallel clean SQLite rebuild to verify content_sha256 parity
    with tempfile.TemporaryDirectory(prefix="humo_p111_sq_", ignore_cleanup_errors=True) as td:
        td_path = Path(td)
        pipe_sq = HumoPipeline(Settings(database_url=f"sqlite:///{td_path / 'sq.db'}", data_dir=td_path / "derived_base"))
        pipe_sq.reconstruct_history(export_version="1.1.1-sq", overwrite_export=True)
        pipe_sq.repo.engine.dispose()
        m_pg = json.loads(Path("data/platform/derived/v1.1.1/manifest.json").read_text(encoding="utf-8"))
        m_sq = json.loads((td_path / "derived_base" / "derived" / "v1.1.1-sq" / "manifest.json").read_text(encoding="utf-8"))
        sha_parity = {
            fname: (m_pg["files"][fname]["content_sha256"] == m_sq["files"][fname]["content_sha256"])
            for fname in m_pg["files"]
        }
    pipe_pg.repo.engine.dispose()

    # 4. Compare v1.0.0 vs v1.1.0 vs v1.1.1 manifests and PostGIS integrity
    m_100 = json.loads(Path("data/platform/derived/v1.0.0/manifest.json").read_text(encoding="utf-8"))
    m_110 = json.loads(Path("data/platform/derived/v1.1.0/manifest.json").read_text(encoding="utf-8"))
    m_111 = json.loads(Path("data/platform/derived/v1.1.1/manifest.json").read_text(encoding="utf-8"))

    # DB integrity summary across all 3 DBs
    db_summary: dict[str, object] = {}
    for db_name in ["humo", "humo_v1_1_0", "humo_v1_1_1"]:
        e = create_engine(f"{PG_BASE}/{db_name}", future=True)
        with e.connect() as conn:
            dets = conn.execute(text("SELECT COUNT(*) FROM detections")).scalar_one()
            ev_tot = conn.execute(text("SELECT COUNT(*) FROM fire_events")).scalar_one()
            ev_can = conn.execute(text("SELECT COUNT(*) FROM fire_events WHERE lifecycle_status != 'merged'")).scalar_one()
            merges = conn.execute(text("SELECT COUNT(*) FROM event_merges")).scalar_one()
            snaps = conn.execute(text("SELECT COUNT(*) FROM event_snapshots")).scalar_one()
            valid_geom = conn.execute(text("SELECT COUNT(*) FROM fire_events WHERE ST_IsValid(thermal_envelope_geom)")).scalar_one()
            tiers = dict(
                conn.execute(
                    text("SELECT evidence_tier, COUNT(*) FROM fire_events WHERE lifecycle_status != 'merged' GROUP BY 1 ORDER BY 1")
                ).all()
            )
        e.dispose()
        db_summary[db_name] = {
            "detections": int(dets),
            "fire_events_total": int(ev_tot),
            "fire_events_canonical": int(ev_can),
            "event_merges": int(merges),
            "event_snapshots": int(snaps),
            "st_isvalid_count": int(valid_geom),
            "canonical_tiers": tiers,
        }

    admin_eng2 = create_engine(f"{PG_BASE}/postgres", future=True)
    with admin_eng2.connect() as conn:
        all_dbs = [
            r[0]
            for r in conn.execute(
                text("SELECT datname FROM pg_database WHERE datistemplate = false ORDER BY datname")
            ).all()
        ]
    admin_eng2.dispose()

    OUT_DB.write_text(
        json.dumps({"generated_at_utc": datetime.now(timezone.utc).isoformat(), "databases": all_dbs, "summary": db_summary}, indent=2),
        encoding="utf-8",
    )

    cmp_payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "run1": run1,
        "run2_idempotent": run2,
        "snapshots_after_run1": snaps_after_r1,
        "snapshots_after_run2": snaps_after_r2,
        "postgis_sqlite_content_sha256_parity": sha_parity,
        "manifest_v1_0_0": m_100,
        "manifest_v1_1_0": m_110,
        "manifest_v1_1_1": m_111,
        "content_sha256_identical_v1_1_0_vs_v1_1_1": {
            fname: (m_110["files"][fname]["content_sha256"] == m_111["files"][fname]["content_sha256"])
            for fname in m_111["files"]
        },
    }
    OUT_CMP.write_text(json.dumps(cmp_payload, indent=2), encoding="utf-8")
    print("Reconstruction & comparison complete. All DBs:", all_dbs)


if __name__ == "__main__":
    main()
