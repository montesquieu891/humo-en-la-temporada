"""Command-line interface for HUMO Wildfire Intelligence Platform (Phase 1).

Results go to stdout as JSON, logs and errors to stderr. Exit codes: 0 done; 1 the requested item does not exist;
2 wrong arguments, configuration or input file; 3 FIRMS failed, so nothing is known about the requested dates;
4 database or processing failure.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import requests
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from humo_platform.config import RESERVED_PERIOD, Settings, check_sources, get_settings, parse_bbox, project_root
from humo_platform.engine.comparison import compare_with_legacy
from humo_platform.ingestion.firms_client import FirmsApiError
from humo_platform.logging_utils import redact_text
from humo_platform.pipeline import HumoPipeline
from humo_platform.validation.loader import load_external_evidence_file

EXIT_OK, EXIT_NOT_FOUND, EXIT_USAGE, EXIT_PROVIDER, EXIT_FAILED = range(5)
READ_ONLY = {"status", "explain-event", "compare-legacy"}


class UsageError(Exception):
    """The command cannot run as requested."""


def _tag(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", value) or ".." in value:
        raise argparse.ArgumentTypeError("use only letters, digits, dot, dash and underscore")
    return value


def _day(value: str) -> str:
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a date YYYY-MM-DD: {value}") from None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="humo-engine", description="HUMO Wildfire Intelligence Engine (engine v1.3.2)",
        epilog="Exit codes: 0 done, 1 not found, 2 wrong arguments or configuration, 3 FIRMS failed, 4 database or processing failure.")
    parser.add_argument("--env-file", help="read this file before <root>/.env.platform and <root>/.env")
    sub = parser.add_subparsers(dest="command", required=True)

    p_rec = sub.add_parser("reconstruct-history", help="Build events from raw FIRMS CSV files")
    p_rec.add_argument("--raw-glob", required=True, help="CSV files to read, for example 'my_data/*.csv'")
    p_rec.add_argument("--export-version", type=_tag, default="1.3.2")
    p_rec.add_argument("--no-export", action="store_true")
    p_rec.add_argument("--overwrite-export", action="store_true")

    p_ing = sub.add_parser("ingest", help="Incremental multisensor ingestion from NASA FIRMS API")
    p_ing.add_argument("--start", required=True, type=_day, help="Start date YYYY-MM-DD (UTC)")
    p_ing.add_argument("--end", required=True, type=_day, help="End date YYYY-MM-DD (UTC), included")
    p_ing.add_argument("--sources", nargs="+", help="FIRMS sources (default from settings)")
    p_ing.add_argument("--bbox", help="west,south,east,north. Write it with '=': --bbox=-72.3,-43.4,-70.5,-39.4")
    p_ing.add_argument("--save-raw-subdir", type=_tag, default="firms_incremental")
    p_ing.add_argument("--export-version", type=_tag)
    p_ing.add_argument("--overwrite-export", action="store_true")
    p_ing.add_argument("--mode", default="incremental", choices=["incremental", "multisensor_pilot"])

    p_cmp = sub.add_parser("compare-legacy", help="Compare persistent engine events against legacy DBSCAN CSVs")
    p_cmp.add_argument("--out", type=Path, help="default: <data_dir>/derived/v1.3.2/legacy_comparison.json")

    p_exp = sub.add_parser("explain-event", help="Print auditable evidence card for a specific event_id")
    p_exp.add_argument("--event-id", required=True)

    p_att = sub.add_parser("attach-external-evidence", help="Attach validated external evidence JSON to persisted events")
    p_att.add_argument("--file", required=True, type=Path, help="Path to external evidence JSON file")

    sub.add_parser("status", help="Show persistent registry status summary")
    return parser


def _require_authorization(what: str) -> None:
    if os.getenv("HUMO_RESERVED_AUDIT") != "1":
        raise UsageError(f"{what} belongs to the period of the published catalogue ({RESERVED_PERIOD[0]} to {RESERVED_PERIOD[1]}), which holds the 64 events "
                         "reserved for the independent audit. Only that audit sets HUMO_RESERVED_AUDIT=1. See docs/operations/RUNBOOK.md, section 'Reserved data'.")


def _touches_reserved(pattern: str) -> bool:
    """Whether a glob may reach a reserved folder, whatever its spelling: the text itself, `..`, or a wildcard in a folder name."""
    path = Path(os.path.abspath(Path.cwd() / pattern))
    if re.search(r"(^|/)data/(raw|processed|platform/raw|platform/derived)(/|$)", path.as_posix(), re.I):
        return True
    root = project_root()
    folders = [root / "data" / d for d in ("raw", "processed", "platform/raw", "platform/derived")]
    parts = [p.lower() for p in path.parts]
    return any(
        "**" in parts[: i + 1] or len(parts) > len(f.parts) and all(fnmatch.fnmatchcase(b.lower(), a) for a, b in zip(parts, f.parts))
        for f in folders for i in [len(root.parts)]
    )


def _check_request(args: argparse.Namespace, settings: Settings) -> None:
    """Everything that can be refused before the database is opened or a request is sent."""
    if args.command == "ingest":
        if args.start > args.end:
            raise UsageError(f"--start {args.start} is after --end {args.end}")
        if args.end > (today := datetime.now(timezone.utc).date().isoformat()):
            raise UsageError(f"--end {args.end} is in the future (today is {today} UTC): FIRMS would answer zero rows")
        parse_bbox(args.bbox or settings.bbox)
        check_sources(args.sources or settings.sources_list)
        if args.start <= RESERVED_PERIOD[1].isoformat() and args.end >= RESERVED_PERIOD[0].isoformat():
            _require_authorization("this range of dates")
        if not settings.firms_key:
            raise UsageError("the FIRMS key is missing. Get a free one at https://firms.modaps.eosdis.nasa.gov/api/map_key/ and set FIRMS_KEY "
                             f"in the environment or in {project_root() / '.env'}")
    elif args.command == "reconstruct-history":
        if _touches_reserved(args.raw_glob):
            _require_authorization("data/raw")
    elif args.command == "attach-external-evidence" and not args.file.is_file():
        raise UsageError(f"file not found: {args.file}")
    if args.command in READ_ONLY and settings.database_url.startswith("sqlite:///"):
        db = Path(settings.database_url.removeprefix("sqlite:///"))
        if not db.is_file():
            raise UsageError(f"there is no database at {db}. This does not mean that there were no fires: nothing was ingested here. "
                             "Run ingest or reconstruct-history, or set HUMO_DATABASE_URL")


def _run(args: argparse.Namespace, settings: Settings) -> tuple[int, object]:
    pipe = HumoPipeline(settings)
    if args.command == "reconstruct-history":
        return EXIT_OK, pipe.reconstruct_history(raw_glob=args.raw_glob, export_version=None if args.no_export else args.export_version,
                                                 overwrite_export=args.overwrite_export)
    if args.command == "ingest":
        return EXIT_OK, pipe.ingest_from_firms(
            start_date=args.start, end_date=args.end, sources=args.sources, bbox=args.bbox, save_raw_subdir=args.save_raw_subdir,
            export_version=args.export_version, overwrite_export=args.overwrite_export, mode=args.mode)
    if args.command == "compare-legacy":
        legacy = [project_root() / "data/processed/firms_eventos.csv", project_root() / "data/processed/firms_alerces/eventos50.csv"]
        if missing := [str(p) for p in legacy if not p.is_file()]:
            raise UsageError(f"file not found: {', '.join(missing)}")
        return EXIT_OK, compare_with_legacy(pipe.repo.load_all_events(), *legacy, out_json=args.out or settings.derived_dir / "v1.3.2/legacy_comparison.json")
    if args.command == "explain-event":
        card = pipe.repo.explain_event(args.event_id)
        return (EXIT_OK, card) if card else (EXIT_NOT_FOUND, {"error": f"Event not found: {args.event_id}"})
    if args.command == "attach-external-evidence":
        return EXIT_OK, load_external_evidence_file(pipe.repo, args.file, overpass_gap_minutes=settings.overpass_gap_minutes)
    return EXIT_OK, pipe.repo.get_status_summary()


def _describe(exc: Exception) -> str:
    if isinstance(exc, ValidationError):  # the default text repeats the rejected value, which can be a password
        return "; ".join(f"{'.'.join(map(str, e['loc'])) or exc.title}: {e['msg']}" for e in exc.errors())
    if isinstance(exc, SQLAlchemyError) and getattr(exc, "orig", None):
        return f"database: {exc.orig}"
    return str(exc) or type(exc).__name__


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):  # the Windows console defaults to cp1252
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    key: str | None = None
    try:
        settings = get_settings(args.env_file)
        key = settings.firms_key
        _check_request(args, settings)
    except (UsageError, OSError, ValueError) as exc:  # pydantic's ValidationError is a ValueError
        print(f"humo-engine: {redact_text(_describe(exc), [key or ''])}", file=sys.stderr)
        return EXIT_USAGE
    try:
        code, result = _run(args, settings)
    except (UsageError, FileNotFoundError, FileExistsError, ValidationError, json.JSONDecodeError) as exc:
        code, error = EXIT_USAGE, exc
    except (FirmsApiError, requests.RequestException) as exc:
        code, error = EXIT_PROVIDER, exc
    except Exception as exc:  # noqa: BLE001 - last line of defence: a traceback can carry the key or the password
        code, error = EXIT_FAILED, exc
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return code
    note = " No data was obtained: this is not an absence of fires." if code == EXIT_PROVIDER else ""
    print(f"humo-engine: {redact_text(_describe(error), [key or ''])}{note}", file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
