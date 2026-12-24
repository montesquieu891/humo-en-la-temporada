"""VER-002 Migration Compatibility Matrix: pre-fix repro + 5 scenarios (empty, v1.0.0 clone, v1.1.0 clone, idempotent re-run, fresh docker compose)."""
from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, text

OUT_PATH = Path("audit/phase_1_1_1/outputs/migration_matrix.json")
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

PG_BASE = "postgresql+psycopg://humo:humo_dev_password@localhost:5433"
SQL_001 = Path("migrations/001_init_postgis.sql").read_text(encoding="utf-8")
SQL_002 = Path("migrations/002_v1_1_0_hardening.sql").read_text(encoding="utf-8")


def _exec_sql_script(db_name: str, sql_text: str) -> tuple[bool, str]:
    proc = subprocess.run(
        ["docker", "exec", "-i", "humo_postgis", "psql", "-U", "humo", "-d", db_name, "-v", "ON_ERROR_STOP=1"],
        input=sql_text,
        capture_output=True,
        text=True,
    )
    return proc.returncode == 0, (proc.stderr or proc.stdout).strip()


def _create_db(db_name: str, template: str | None = None) -> None:
    eng = create_engine(f"{PG_BASE}/postgres", isolation_level="AUTOCOMMIT", future=True)
    try:
        with eng.connect() as conn:
            conn.execute(text(f"DROP DATABASE IF EXISTS {db_name}"))
            if template:
                conn.execute(text(f"CREATE DATABASE {db_name} WITH TEMPLATE {template}"))
            else:
                conn.execute(text(f"CREATE DATABASE {db_name}"))
    finally:
        eng.dispose()


def _drop_db(db_name: str) -> None:
    eng = create_engine(f"{PG_BASE}/postgres", isolation_level="AUTOCOMMIT", future=True)
    try:
        with eng.connect() as conn:
            conn.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = :d AND pid <> pg_backend_pid()"
                ),
                {"d": db_name},
            )
            conn.execute(text(f"DROP DATABASE IF EXISTS {db_name}"))
    finally:
        eng.dispose()


def run_matrix() -> dict:
    results: dict[str, object] = {"generated_at_utc": datetime.now(timezone.utc).isoformat()}
    temp_dbs = ["humo_p111_pref", "humo_p111_empty", "humo_p111_v100", "humo_p111_v110"]

    try:
        # 0. Reproduce v1.1.0 failure on populated v1.0.0 clone
        sql_002_v110 = subprocess.check_output(
            ["git", "show", "v1.1.0:migrations/002_v1_1_0_hardening.sql"], text=True, encoding="utf-8"
        )
        _create_db("humo_p111_pref", template="humo")
        ok_pref, err_pref = _exec_sql_script("humo_p111_pref", sql_002_v110)
        results["0_v110_pre_fix_repro"] = {
            "passed_unexpectedly": ok_pref,
            "expected_failure": not ok_pref,
            "error_excerpt": err_pref[:400],
        }

        # 1. Empty DB: 001 + 002
        _create_db("humo_p111_empty")
        ok1a, err1a = _exec_sql_script("humo_p111_empty", SQL_001)
        ok1b, err1b = _exec_sql_script("humo_p111_empty", SQL_002)
        results["1_empty_db_001_plus_002"] = {"ok": ok1a and ok1b, "err": (err1a + "\n" + err1b).strip()[:300]}

        # 2. Populated v1.0.0 clone: 002
        _create_db("humo_p111_v100", template="humo")
        ok2, err2 = _exec_sql_script("humo_p111_v100", SQL_002)
        if not ok2:
            print(f"[DEBUG] 002 on v1.0.0 clone failed:\n{err2}")
            results["2_populated_v100_clone"] = {"ok": False, "err": err2}
        else:
            eng2 = create_engine(f"{PG_BASE}/humo_p111_v100", future=True)
            with eng2.connect() as conn:
                cnt = conn.execute(text("SELECT COUNT(*) FROM fire_events")).scalar_one()
                tiers = dict(conn.execute(text("SELECT evidence_tier, COUNT(*) FROM fire_events GROUP BY 1 ORDER BY 1")).all())
                prov = conn.execute(
                    text("SELECT COUNT(*) FROM fire_events WHERE classification_rationale_json LIKE '%migrated_from_schema%'")
                ).scalar_one()
            eng2.dispose()
            results["2_populated_v100_clone"] = {
                "ok": True,
                "fire_events_preserved": int(cnt),
                "tiers_after_migration": tiers,
                "rows_with_migration_provenance": int(prov),
                "err": "",
            }

        # 3. Already-migrated v1.1.0 clone: 002
        _create_db("humo_p111_v110", template="humo_v1_1_0")
        ok3, err3 = _exec_sql_script("humo_p111_v110", SQL_002)
        results["3_already_migrated_v110_clone"] = {"ok": ok3, "err": err3[:300] if not ok3 else ""}

        # 4. Idempotent re-run on v1.0.0 migrated + empty migrated
        ok4a, err4a = _exec_sql_script("humo_p111_v100", SQL_002)
        ok4b, err4b = _exec_sql_script("humo_p111_empty", SQL_002)
        results["4_idempotent_rerun"] = {"ok": ok4a and ok4b, "err": (err4a + "\n" + err4b).strip()[:300]}

        # 5. Fresh Docker Compose startup from scratch
        compose_env = dict(os.environ)
        compose_env["HUMO_PG_CONTAINER_NAME"] = "humo_p111_fresh_pg"
        compose_env["HUMO_PG_PORT"] = "5439"
        try:
            subprocess.run(
                ["docker", "compose", "-p", "humo_p111_fresh", "up", "-d", "postgis"],
                env=compose_env,
                check=True,
                capture_output=True,
                text=True,
            )
            ready = False
            eng5 = create_engine("postgresql+psycopg://humo:humo_dev_password@localhost:5439/humo", future=True)
            for _ in range(45):
                try:
                    with eng5.connect() as conn:
                        conn.execute(text("SELECT 1"))
                    ready = True
                    break
                except Exception:
                    time.sleep(1)
            with eng5.connect() as conn:
                n_cols = conn.execute(
                    text(
                        "SELECT COUNT(*) FROM information_schema.columns "
                        "WHERE table_name='fire_events' AND column_name IN ('thermal_persistence_tier','external_confirmation_status','classification_rationale_json')"
                    )
                ).scalar_one()
                n_gist = conn.execute(
                    text("SELECT COUNT(*) FROM pg_indexes WHERE schemaname='public' AND indexdef ILIKE '%USING gist%'")
                ).scalar_one()
                has_chk = conn.execute(
                    text(
                        "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                        "WHERE conname='fire_events_evidence_tier_check'"
                    )
                ).scalar_one()
            eng5.dispose()
            results["5_fresh_docker_compose"] = {
                "ok": ready and n_cols == 3 and n_gist >= 3 and "externally_confirmed_wildfire" in has_chk,
                "ready": ready,
                "v1_1_columns_present": int(n_cols),
                "gist_indexes": int(n_gist),
                "check_constraint": has_chk,
            }
        finally:
            subprocess.run(
                ["docker", "compose", "-p", "humo_p111_fresh", "down", "-v"],
                env=compose_env,
                capture_output=True,
                text=True,
            )
    finally:
        for db in temp_dbs:
            _drop_db(db)

    OUT_PATH.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(results, indent=2, ensure_ascii=False))
    return results


if __name__ == "__main__":
    run_matrix()
