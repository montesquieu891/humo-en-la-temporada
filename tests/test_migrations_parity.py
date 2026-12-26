"""Parity between SQLAlchemy ORM models and cumulative SQL migrations, migration idempotency, and synthetic pipeline test."""
from __future__ import annotations

import re
from pathlib import Path

import geopandas as gpd
import pytest

from humo_platform.config import Settings
from humo_platform.models.orm import Base
from humo_platform.pipeline import HumoPipeline

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = [
    ROOT / "migrations" / "001_init_postgis.sql",
    ROOT / "migrations" / "002_v1_1_0_hardening.sql",
    ROOT / "migrations" / "003_external_evidence.sql",
    ROOT / "migrations" / "004_v1_3_1_evidence_governance.sql",
]


def _strip_comments(sql: str) -> str:
    return "\n".join(line.split("--", 1)[0] for line in sql.splitlines())


def _parse_cumulative_schema(paths: list[Path]) -> dict[str, set[str]]:
    """Extract {table_name: {col_names}} from CREATE TABLE and ALTER TABLE ... ADD COLUMN statements."""
    tables: dict[str, set[str]] = {}
    for path in paths:
        sql = _strip_comments(path.read_text(encoding="utf-8"))

        # CREATE TABLE [IF NOT EXISTS] name ( ... );
        for m in re.finditer(
            r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)\s*\((.*?)\)\s*;",
            sql,
            flags=re.IGNORECASE | re.DOTALL,
        ):
            tname = m.group(1).lower()
            cols = tables.setdefault(tname, set())
            body = m.group(2)
            # Split top-level comma-separated definitions (respecting parentheses)
            depth = 0
            buf: list[str] = []
            parts: list[str] = []
            for ch in body:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                if ch == "," and depth == 0:
                    parts.append("".join(buf))
                    buf = []
                else:
                    buf.append(ch)
            if buf:
                parts.append("".join(buf))
            for part in parts:
                tok = part.strip().split()
                if not tok:
                    continue
                first = tok[0].upper()
                if first in {"PRIMARY", "FOREIGN", "UNIQUE", "CHECK", "CONSTRAINT"}:
                    continue
                cols.add(tok[0].lower())

        # ALTER TABLE name ADD COLUMN [IF NOT EXISTS] col ... [, ADD COLUMN ...];
        for m in re.finditer(
            r"ALTER\s+TABLE\s+(\w+)\s+(.*?);",
            sql,
            flags=re.IGNORECASE | re.DOTALL,
        ):
            tname = m.group(1).lower()
            body = m.group(2)
            for col_m in re.finditer(
                r"ADD\s+COLUMN\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)\b",
                body,
                flags=re.IGNORECASE,
            ):
                tables.setdefault(tname, set()).add(col_m.group(1).lower())

    return tables


def test_orm_and_sql_migrations_parity():
    sql_schema = _parse_cumulative_schema(MIGRATIONS)
    orm_tables = Base.metadata.tables

    missing_tables = sorted(set(orm_tables) - set(sql_schema))
    assert not missing_tables, f"ORM tables missing from SQL migrations: {missing_tables}"

    drift: list[str] = []
    for tname, table in sorted(orm_tables.items()):
        orm_cols = {c.name.lower() for c in table.columns}
        sql_cols = sql_schema.get(tname, set())
        missing_cols = sorted(orm_cols - sql_cols)
        extra_cols = sorted(sql_cols - orm_cols)
        if missing_cols:
            drift.append(f"{tname}: missing in SQL migrations: {missing_cols}")
        if extra_cols:
            drift.append(f"{tname}: extra in SQL migrations not in ORM: {extra_cols}")

    assert not drift, "ORM/SQL migration drift detected:\n" + "\n".join(drift)


def test_migrations_have_idempotency_guards():
    for path in MIGRATIONS:
        sql = _strip_comments(path.read_text(encoding="utf-8"))
        name = path.name

        for m in re.finditer(r"CREATE\s+TABLE\b(?!\s+IF\s+NOT\s+EXISTS\b)", sql, flags=re.IGNORECASE):
            pytest.fail(f"{name}: CREATE TABLE without IF NOT EXISTS at offset {m.start()}")

        for m in re.finditer(r"CREATE\s+(?:UNIQUE\s+)?INDEX\b(?!\s+IF\s+NOT\s+EXISTS\b)", sql, flags=re.IGNORECASE):
            pytest.fail(f"{name}: CREATE INDEX without IF NOT EXISTS at offset {m.start()}")

        for m in re.finditer(r"CREATE\s+EXTENSION\b(?!\s+IF\s+NOT\s+EXISTS\b)", sql, flags=re.IGNORECASE):
            pytest.fail(f"{name}: CREATE EXTENSION without IF NOT EXISTS at offset {m.start()}")

        for m in re.finditer(r"ADD\s+COLUMN\b(?!\s+IF\s+NOT\s+EXISTS\b)", sql, flags=re.IGNORECASE):
            pytest.fail(f"{name}: ADD COLUMN without IF NOT EXISTS at offset {m.start()}")

        for m in re.finditer(r"DROP\s+CONSTRAINT\b(?!\s+IF\s+EXISTS\b)", sql, flags=re.IGNORECASE):
            pytest.fail(f"{name}: DROP CONSTRAINT without IF EXISTS at offset {m.start()}")

        # Every ADD CONSTRAINT must either be guarded by pg_constraint check or preceded by DROP CONSTRAINT IF EXISTS
        for m in re.finditer(r"ADD\s+CONSTRAINT\s+(\w+)", sql, flags=re.IGNORECASE):
            cname = m.group(1)
            has_pg_guard = "pg_constraint" in sql[: m.start()]
            has_drop_guard = bool(
                re.search(rf"DROP\s+CONSTRAINT\s+IF\s+EXISTS\s+{re.escape(cname)}\b", sql[: m.start()], flags=re.IGNORECASE)
            )
            assert has_pg_guard or has_drop_guard, f"{name}: ADD CONSTRAINT {cname} lacks idempotency guard"

        # Every INSERT INTO must have ON CONFLICT
        for m in re.finditer(r"INSERT\s+INTO\b(.*?);", sql, flags=re.IGNORECASE | re.DOTALL):
            assert re.search(r"\bON\s+CONFLICT\b", m.group(1), flags=re.IGNORECASE), (
                f"{name}: INSERT INTO without ON CONFLICT"
            )


def test_synthetic_reconstruct_history_end_to_end(tmp_path):
    csv_path = tmp_path / "firms_synthetic_sp.csv"
    csv_path.write_text(
        "\n".join([
            "latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,instrument,confidence,version,bright_ti5,frp,daynight,type",
            "-41.500,-71.300,340.5,0.4,0.4,2021-01-15,1730,N,VIIRS,h,2.0NRT,295.1,18.4,D,0",
            "-41.502,-71.298,338.2,0.4,0.4,2021-01-15,1910,N20,VIIRS,n,2.0,294.0,15.2,D,0",
            "-41.501,-71.299,335.0,0.4,0.4,2021-01-16,0530,N,VIIRS,h,2.0,290.5,12.1,N,0",
        ]) + "\n",
        encoding="utf-8",
    )

    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'humo_synthetic.db'}",
        data_dir=tmp_path / "platform",
    )
    pipeline = HumoPipeline(settings)
    summary = pipeline.reconstruct_history(
        raw_glob=str(csv_path),
        export_version="1.3.2-synthetic",
        overwrite_export=True,
    )

    assert summary["mode"] == "historical_backfill"
    assert summary["records_fetched"] == 3
    assert summary["records_inserted"] == 3
    assert summary["events_total"] >= 1
    assert summary["events_canonical"] >= 1
    assert summary["export_dir"]

    parquets = list((tmp_path / "platform").rglob("*.parquet"))
    assert parquets, "Expected GeoParquet export files to be written"
    events_pq = [p for p in parquets if "events" in p.name or "fire_events" in p.name]
    assert events_pq, f"Expected fire_events parquet in {parquets}"
    gdf = gpd.read_parquet(events_pq[0])
    assert len(gdf) >= 1
