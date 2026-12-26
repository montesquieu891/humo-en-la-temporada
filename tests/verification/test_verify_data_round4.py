"""Independent verification V1, fourth round. Every case failed at 3467067. SYNTHETIC."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd

from humo_platform.config import Settings
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.models.domain import ExternalEvidenceRecord
from humo_platform.pipeline import HumoPipeline

T0 = datetime(2014, 1, 10, 5, 0, tzinfo=timezone.utc)
KM = 1 / 111.195
LANIN = (-39.637, -71.500)  # catalogued volcano inside the default bbox
SP, NRT = "VIIRS_NOAA20_SP", "VIIRS_NOAA20_NRT"
SPLIT = "event_split_after_data_change"


def row(north=0.0, hours=0.0, at=(-42.300, -71.300), typ=0, frp=10.0, **extra) -> dict:
    t = T0 + timedelta(hours=hours)
    return {"latitude": round(at[0] + north * KM, 5), "longitude": at[1], "bright_ti4": 330.0, "bright_ti5": 290.0, "scan": 0.4, "track": 0.4,
            "acq_date": t.strftime("%Y-%m-%d"), "acq_time": int(t.strftime("%H%M")), "satellite": "N", "instrument": "VIIRS", "confidence": "n",
            "version": "2", "frp": frp, "daynight": "N", "type": typ, **extra}


def dets(rows, product="VIIRS_SNPP_SP"):
    return normalize_firms_dataframe(pd.DataFrame(rows), run_id="v1d", raw_file_or_url="synthetic", source_product=product)


def pipe(tmp_path, **kw) -> HumoPipeline:
    return HumoPipeline(Settings(database_url=f"sqlite:///{(tmp_path / 'v1d.db').as_posix()}", data_dir=tmp_path / "data", firms_key=None, **kw))


def store(p, recs):
    return p._process_normalized_batch(recs, mode="incremental", sources=["synthetic"], bbox=p.settings.bbox)


def run(p, rows, product="VIIRS_SNPP_SP"):
    return store(p, dets(rows, product))


def live(p):
    return {e.event_id: e for e in p.repo.load_all_events() if e.lifecycle_status != "merged"}


def event_of(p, detection):
    return live(p)[p.repo.load_all_links()[dets([detection])[0].detection_uid].current_event_id]


def document() -> ExternalEvidenceRecord:
    return ExternalEvidenceRecord(source_agency="Agencia Inventada", record_id="DOC-1", evidence_type="official_report", verified_at_utc=T0, stance="supports",
                                  hypothesis="vegetation_fire", phenomenon_label="wildfire", verification_class="verified_primary_source",
                                  source_url="https://example.org/doc", archive_sha256="a" * 64, temporal_match=True, spatial_match=True)


CONFIRMED = "externally_confirmed"


def test_a_late_arrival_does_not_give_the_document_of_one_fire_to_another(tmp_path):
    """Two separate fires, the document on the first. One earlier volcanic pixel arrives late: the two exchange identifiers and the document
    counts for the fire that never had it, while the documented one is unverified."""
    p, first, second = pipe(tmp_path), row(-1.4, 10, LANIN), row(-3.3, 128, LANIN, typ=1)
    run(p, [first])
    run(p, [second])
    run(p, [{**second, "type": 0}])  # corrected: more than 3 km from the volcano, no longer the same event
    a, b = event_of(p, first), event_of(p, second)
    assert (a.detection_count, b.detection_count) == (1, 1) and a.event_id != b.event_id
    p.repo.attach_external_evidence(a.event_id, [document()])
    assert (event_of(p, first).external_confirmation_status, event_of(p, second).external_confirmation_status) == (CONFIRMED, "unverified")
    run(p, [row(1.2, 0, LANIN, typ=1)])  # late arrival, 2.6 km from the first and 4.5 km from the second
    assert event_of(p, first).event_id != event_of(p, second).event_id
    assert (event_of(p, first).external_confirmation_status, event_of(p, second).external_confirmation_status) == (CONFIRMED, "unverified")


def test_the_document_of_a_fire_does_not_stay_on_its_one_volcanic_pixel(tmp_path):
    """One type correction. The largest-part rule is not applied to an event that stays live: 1 of 4 detections keeps the document."""
    p, pixel = pipe(tmp_path), row(2.5, 0, LANIN)
    fire = [row(5, 1, LANIN), row(5.05, 1.2, LANIN), row(5.1, 1.4, LANIN)]
    run(p, [pixel, *fire])
    p.repo.attach_external_evidence(event_of(p, fire[0]).event_id, [document()])
    run(p, [{**pixel, "type": 1}])
    assert event_of(p, fire[0]).detection_count == 3
    assert event_of(p, fire[0]).external_confirmation_status == CONFIRMED
