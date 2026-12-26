"""Independent verification V5 of the identity rule at 9c7b927, where every case failed. SYNTHETIC."""
from datetime import datetime, timedelta, timezone
from math import cos, radians

import pandas as pd
import pytest

from humo_platform.config import Settings
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.models.domain import ExternalEvidenceRecord
from humo_platform.pipeline import HumoPipeline

T0 = datetime(2014, 1, 10, 5, 0, tzinfo=timezone.utc)
KM = 1 / 111.195
LANIN = (-39.637, -71.500)
CONFIRMED = "externally_confirmed"


def row(north, hours, east=0.0, typ=0):
    t = T0 + timedelta(hours=hours)
    return {"latitude": round(LANIN[0] + north * KM, 5), "longitude": round(LANIN[1] + east * KM / cos(radians(LANIN[0])), 5), "bright_ti4": 330.0,
            "bright_ti5": 290.0, "scan": 0.4, "track": 0.4, "acq_date": t.strftime("%Y-%m-%d"), "acq_time": int(t.strftime("%H%M")), "satellite": "N",
            "instrument": "VIIRS", "confidence": "n", "version": "2", "frp": 10.0, "daynight": "N", "type": typ}


def dets(rows, product="VIIRS_SNPP_SP"):
    return normalize_firms_dataframe(pd.DataFrame(rows), run_id="v5", raw_file_or_url="synthetic", source_product=product)


def pipe():
    return HumoPipeline(Settings(database_url="sqlite:///:memory:", firms_key=None))


def run(p, rows, product="VIIRS_SNPP_SP"):
    return p._process_normalized_batch(dets(rows, product) if rows else [], mode="incremental", sources=["synthetic"], bbox=p.settings.bbox)


def event_of(p, detection):
    e = {e.event_id: e for e in p.repo.load_all_events()}
    return e[p.repo.load_all_links()[dets([detection])[0].detection_uid].current_event_id]


def document():
    return ExternalEvidenceRecord(source_agency="Agencia Inventada", record_id="DOC-1", evidence_type="official_report", verified_at_utc=T0, stance="supports",
                                  hypothesis="vegetation_fire", phenomenon_label="wildfire", verification_class="verified_primary_source",
                                  source_url="https://example.org/doc", archive_sha256="a" * 64, temporal_match=True, spatial_match=True)


def test_two_events_get_the_same_split_identifier_and_the_run_is_refused():
    """u leaves its first event E and becomes <u|split>. f then leaves E, founds the event that holds u, and that event takes the name
    <u|split>; the new pixel v joins it and stores <u|split> as its INITIAL identifier. When f goes back to the volcano, v founds
    <u|split>, and u (E is taken) builds <u|split> again: associate_detections does not check that this second name is free."""
    p = pipe()
    volcano, f, v, u = [row(2.5, 0), row(2.55, 1)], row(3.3, 5, typ=1), row(5.5, 10, -2.5), row(5.5, 20, 2.5)
    run(p, [*volcano, f, u])
    run(p, [{**r, "type": 1} for r in volcano])
    assert event_of(p, u).event_id != event_of(p, f).event_id
    run(p, [{**f, "type": 0}, v])
    assert event_of(p, u).event_id == event_of(p, v).event_id == event_of(p, f).event_id
    run(p, [f])  # ReconciliationIntegrityError: ... has detection_count=1 but 2 links
    assert event_of(p, u).event_id != event_of(p, v).event_id


@pytest.mark.xfail(strict=True, reason="Known limit: a document is tied to its event, not to the detections the event had when it was attached")
def test_the_document_of_the_surviving_event_does_not_go_to_the_fire_it_absorbed():
    """Two separate events, the document on the first. A late pixel joins them, a type correction separates them again. The first had
    the earliest pixel, so it stayed live and its list grew with the other fire: the document ends on the fire that never had it."""
    p = pipe()
    first = [row(2.5, 0), row(2.6, 1)]
    other = [row(7.0 + i / 20, 20 + i) for i in range(5)]
    run(p, [*first, *other])
    a, b = event_of(p, first[0]), event_of(p, other[0])
    assert a.event_id != b.event_id
    p.repo.attach_external_evidence(a.event_id, [document()])
    run(p, [row(5.0, 10)])  # late arrival, between the two
    assert event_of(p, first[0]).event_id == event_of(p, other[0]).event_id
    run(p, [{**r, "type": 1} for r in first])
    assert event_of(p, first[0]).event_id != event_of(p, other[0]).event_id
    assert (event_of(p, first[0]).external_confirmation_status, event_of(p, other[0]).external_confirmation_status) == (CONFIRMED, "unverified")


def test_replaced_nrt_copies_do_not_vote_for_the_largest_part():
    """The old event had 2 pixels near the volcano, each with its NRT copy, and 3 of the fire: the fire is the largest part."""
    p = pipe()
    near = [row(2.5, 0), row(2.6, 1)]
    fire = [row(5.0, 2), row(5.1, 3), row(5.2, 4)]
    run(p, near, "VIIRS_SNPP_NRT")
    run(p, [*near, *fire])
    before = event_of(p, fire[0])
    assert (before.detection_count, before.active_detection_count) == (7, 5) and event_of(p, near[0]).event_id == before.event_id
    p.repo.attach_external_evidence(before.event_id, [document()])
    run(p, [{**r, "type": 1} for r in near])
    assert event_of(p, near[0]).event_id != event_of(p, fire[0]).event_id == before.event_id
    assert event_of(p, fire[0]).external_confirmation_status == CONFIRMED
