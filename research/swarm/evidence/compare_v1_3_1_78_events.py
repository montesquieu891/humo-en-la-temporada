"""Compare v1.3.1 vs v1.3.3 evidence_policy across the 78 events in data/platform/validation/v1_3_1 (read-only)."""
from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path

import pandas as pd

from humo_platform.engine.evidence_policy import assess_external_evidence
from humo_platform.models.domain import ExternalEvidenceRecord

EVIDENCE_PATH = Path("data/platform/validation/v1_3_1/external_evidence_v1_3_1.json")
RESULTS_PATH = Path("data/platform/validation/v1_3_1/event_results_v1_3_1.csv")
OUT_DIFF_PATH = Path("research/swarm/evidence/v1_3_1_policy_diff.json")


def main() -> None:
    raw = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
    df = pd.read_csv(RESULTS_PATH)

    by_event: dict[str, list[ExternalEvidenceRecord]] = {}
    for item in raw["records"]:
        by_event.setdefault(item["event_id"], []).append(ExternalEvidenceRecord.model_validate(item))

    events_compared = 0
    changed_events: list[dict] = []
    changed_events_zero_radius: list[dict] = []
    changed_no_window: list[dict] = []
    csv_mismatches_v131: list[dict] = []

    for row in df.to_dict(orient="records"):
        eid = row["event_id"]
        recs = by_event.get(eid, [])
        ev_window = (
            datetime.fromisoformat(row["first_seen_utc"]),
            datetime.fromisoformat(row["last_seen_utc"]),
        )
        ev_radius_km = math.sqrt(max(float(row.get("thermal_envelope_km2") or 0.0), 0.0) / math.pi)
        old = assess_external_evidence(recs, event_window=ev_window, policy_version="v1.3.1")
        new = assess_external_evidence(recs, event_window=ev_window, event_radius_km=ev_radius_km, policy_version="v1.3.3")
        new_zero_r = assess_external_evidence(recs, event_window=ev_window, event_radius_km=0.0, policy_version="v1.3.3")
        new_no_win = assess_external_evidence(recs, event_window=None, event_radius_km=None, policy_version="v1.3.3")
        events_compared += 1

        if old.status != row["resulting_status"]:
            csv_mismatches_v131.append({
                "event_id": eid,
                "csv_status": row["resulting_status"],
                "v1_3_1_status": old.status,
            })

        if old.status != new.status or old.balance != new.balance or old.rule_id != new.rule_id:
            changed_events.append({
                "event_id": eid,
                "first_seen_utc": row["first_seen_utc"],
                "last_seen_utc": row["last_seen_utc"],
                "event_radius_km": round(ev_radius_km, 3),
                "old_status": old.status,
                "new_status": new.status,
                "old_balance": old.balance,
                "new_balance": new.balance,
                "old_rule_id": old.rule_id,
                "new_rule_id": new.rule_id,
                "old_not_counted": old.not_counted,
                "new_not_counted": new.not_counted,
            })

        if old.status != new_zero_r.status:
            changed_events_zero_radius.append({
                "event_id": eid,
                "old_status": old.status,
                "new_status_zero_radius": new_zero_r.status,
                "new_not_counted": new_zero_r.not_counted,
            })

        if old.status != new_no_win.status:
            changed_no_window.append({
                "event_id": eid,
                "old_status": old.status,
                "new_status_no_window": new_no_win.status,
                "new_not_counted": new_no_win.not_counted,
            })

    summary = {
        "events_compared": events_compared,
        "records_total": len(raw["records"]),
        "csv_mismatches_under_v1_3_1": csv_mismatches_v131,
        "changed_count_with_event_window": len(changed_events),
        "changed_events_with_event_window": changed_events,
        "changed_count_with_zero_radius": len(changed_events_zero_radius),
        "changed_events_with_zero_radius": changed_events_zero_radius,
        "changed_count_without_event_window": len(changed_no_window),
        "changed_events_without_event_window": changed_no_window,
    }
    OUT_DIFF_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_DIFF_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Compared {events_compared} events ({len(raw['records'])} records).")
    print(f"CSV mismatches under v1.3.1: {len(csv_mismatches_v131)}")
    print(f"Changed under v1.3.3 (with event_window & event_radius_km): {len(changed_events)}")
    for c in changed_events:
        print(" ", c["event_id"], c["old_status"], "->", c["new_status"], c["new_not_counted"])
    print(f"Changed under v1.3.3 (with event_window & event_radius_km=0.0): {len(changed_events_zero_radius)}")
    print(f"Changed under v1.3.3 (without event_window & event_radius_km=None): {len(changed_no_window)}")


if __name__ == "__main__":
    main()
