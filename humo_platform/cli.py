"""Command-line interface for HUMO Wildfire Intelligence Platform (Phase 1)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from humo_platform.config import get_settings
from humo_platform.engine.comparison import compare_with_legacy
from humo_platform.pipeline import HumoPipeline
from humo_platform.validation.loader import load_external_evidence_file


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="humo-engine", description="HUMO Wildfire Intelligence Engine (engine v1.3.2)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_rec = sub.add_parser("reconstruct-history", help="Reconstruct Patagonia historical events from raw FIRMS CSVs")
    p_rec.add_argument("--raw-glob", default="data/raw/firms_crudo_sp*.csv")
    p_rec.add_argument("--export-version", default="1.3.2")
    p_rec.add_argument("--no-export", action="store_true")
    p_rec.add_argument("--overwrite-export", action="store_true")

    p_ing = sub.add_parser("ingest", help="Incremental multisensor ingestion from NASA FIRMS API")
    p_ing.add_argument("--start", required=True, help="Start date YYYY-MM-DD")
    p_ing.add_argument("--end", required=True, help="End date YYYY-MM-DD")
    p_ing.add_argument("--sources", nargs="+", help="FIRMS sources (default from settings)")
    p_ing.add_argument("--bbox", help="west,south,east,north")
    p_ing.add_argument("--save-raw-subdir", default="firms_incremental")
    p_ing.add_argument("--export-version")
    p_ing.add_argument("--overwrite-export", action="store_true")
    p_ing.add_argument("--mode", default="incremental", choices=["incremental", "multisensor_pilot"])

    p_cmp = sub.add_parser("compare-legacy", help="Compare persistent engine events against legacy DBSCAN CSVs")
    p_cmp.add_argument("--out", default="data/platform/derived/v1.3.2/legacy_comparison.json")

    p_exp = sub.add_parser("explain-event", help="Print auditable evidence card for a specific event_id")
    p_exp.add_argument("--event-id", required=True)

    p_att = sub.add_parser("attach-external-evidence", help="Attach validated external evidence JSON to persisted events")
    p_att.add_argument("--file", required=True, help="Path to external evidence JSON file")

    sub.add_parser("status", help="Show persistent registry status summary")

    args = parser.parse_args(argv)
    settings = get_settings()
    pipe = HumoPipeline(settings)

    if args.command == "reconstruct-history":
        res = pipe.reconstruct_history(
            raw_glob=args.raw_glob,
            export_version=None if args.no_export else args.export_version,
            overwrite_export=args.overwrite_export,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.command == "ingest":
        res = pipe.ingest_from_firms(
            start_date=args.start,
            end_date=args.end,
            sources=args.sources,
            bbox=args.bbox,
            save_raw_subdir=args.save_raw_subdir,
            export_version=args.export_version,
            overwrite_export=args.overwrite_export,
            mode=args.mode,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.command == "compare-legacy":
        events = pipe.repo.load_all_events()
        rep = compare_with_legacy(events, out_json=Path(args.out))
        print(json.dumps(rep, indent=2, ensure_ascii=False))
        return 0

    if args.command == "explain-event":
        card = pipe.repo.explain_event(args.event_id)
        if not card:
            print(json.dumps({"error": f"Event not found: {args.event_id}"}))
            return 1
        print(json.dumps(card, indent=2, ensure_ascii=False))
        return 0

    if args.command == "attach-external-evidence":
        summary = load_external_evidence_file(
            pipe.repo,
            Path(args.file),
            overpass_gap_minutes=settings.overpass_gap_minutes,
        )
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0

    if args.command == "status":
        print(json.dumps(pipe.repo.get_status_summary(), indent=2, ensure_ascii=False))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
