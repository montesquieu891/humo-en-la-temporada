"""Loader for validated ExternalEvidenceRecord JSON bundles."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from humo_platform.models.domain import ExternalEvidenceRecord
from humo_platform.storage.repository import EventRepository


def load_external_evidence_file(
    repo: EventRepository,
    json_path: Path,
    overpass_gap_minutes: float = 30.0,
) -> dict[str, Any]:
    """Load an external evidence JSON file and idempotently attach records to persisted events."""
    raw = json.loads(Path(json_path).read_text(encoding="utf-8"))
    items = raw["records"] if isinstance(raw, dict) and "records" in raw else raw
    if not isinstance(items, list):
        raise ValueError("External evidence JSON must be a list or an object with a 'records' list.")

    by_event: dict[str, list[ExternalEvidenceRecord]] = {}
    for entry in items:
        event_id = str(entry["event_id"])
        rec = ExternalEvidenceRecord.model_validate(entry)
        by_event.setdefault(event_id, []).append(rec)

    attached_events = 0
    total_records = 0
    tier_counts: dict[str, int] = {}
    for event_id, recs in by_event.items():
        res = repo.attach_external_evidence(event_id, recs, overpass_gap_minutes=overpass_gap_minutes)
        attached_events += 1
        total_records += len(recs)
        t = str(res["evidence_tier"])
        tier_counts[t] = tier_counts.get(t, 0) + 1

    return {
        "file": str(json_path),
        "events_updated": attached_events,
        "records_attached": total_records,
        "events_by_resulting_tier": tier_counts,
    }
