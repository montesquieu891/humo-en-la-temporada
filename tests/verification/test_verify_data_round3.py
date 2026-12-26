"""Independent verification V1, third round. Every case failed at 1ca4794. SYNTHETIC."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from humo_platform.config import Settings
from humo_platform.ingestion import normalizer
from humo_platform.ingestion.firms_client import FirmsClient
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
    return normalize_firms_dataframe(pd.DataFrame(rows), run_id="v1c", raw_file_or_url="synthetic", source_product=product)


def pipe(tmp_path, **kw) -> HumoPipeline:
    return HumoPipeline(Settings(database_url=f"sqlite:///{(tmp_path / 'v1c.db').as_posix()}", data_dir=tmp_path / "data", firms_key=None, **kw))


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


# ---- 1. identity and evidence of an event born from a split
def test_a_document_follows_the_largest_part_and_not_the_one_detection_that_joined_later(tmp_path):
    """Only a type correction, a late arrival and another type correction. The document of a fire ends on the volcanic event."""
    p, a, x = pipe(tmp_path), row(2.5, 0, LANIN), row(3.8, 3, LANIN)
    fire = [row(5, 1, LANIN), row(5.05, 1.2, LANIN), row(5.1, 1.4, LANIN)]
    run(p, [a, *fire])
    run(p, [{**a, "type": 1}])
    run(p, [x])
    part = event_of(p, fire[0])
    assert part.detection_count == 4
    p.repo.attach_external_evidence(part.event_id, [document()])
    run(p, [row(5.9, 0.5, LANIN)])  # late arrival: the part is merged, with its document
    assert event_of(p, fire[0]).external_confirmation_status == "externally_confirmed"
    run(p, [{**x, "type": 1}])
    assert event_of(p, fire[0]).external_confirmation_status == "externally_confirmed"


@pytest.fixture
def part_after_a_temporary_merge(tmp_path):
    """A part S (with a document) returns to its event A; a wider radius merges A into B; the normal radius separates A and B again."""
    a, d, b = row(0, 1), row(3, 2), row(-5, 0)
    p = pipe(tmp_path, base_assoc_km=3.5)
    run(p, [a, d, b])
    p = pipe(tmp_path, base_assoc_km=1.0)
    run(p, [])
    part = event_of(p, d).event_id
    p.repo.attach_external_evidence(part, [document()])
    for km in (3.5, 6.0, 3.5):
        p = pipe(tmp_path, base_assoc_km=km)
        run(p, [])
    assert event_of(p, a).event_id == event_of(p, d).event_id != event_of(p, b).event_id
    return p, part, d, b


def test_a_document_does_not_move_to_a_fire_that_was_merged_for_a_while(part_after_a_temporary_merge):
    p, _, d, b = part_after_a_temporary_merge
    assert (event_of(p, d).external_confirmation_status, event_of(p, b).external_confirmation_status) == ("externally_confirmed", "unverified")


def test_the_true_merge_row_is_not_deleted(part_after_a_temporary_merge):
    p, part, d, _ = part_after_a_temporary_merge
    assert [m.canonical_event_id for m in p.repo.load_all_merges() if m.merged_event_id == part] == [event_of(p, d).event_id]


# ---- 3. the flag
def test_fronts_that_converged_and_separate_again_are_declared(tmp_path):
    rows = [row(0, 0), row(6, 1), row(3, 12)]
    p = pipe(tmp_path, base_assoc_km=3.5)
    run(p, rows)
    assert len(live(p)) == 1
    p = pipe(tmp_path, base_assoc_km=1.0)
    run(p, [])
    assert len(live(p)) == 3 and all(SPLIT in e.uncertainty_flags_json for e in live(p).values())


# ---- 4. several versions of one detection
def test_the_latest_download_wins_and_not_the_last_file_name(tmp_path):
    """File names written by FirmsClient.fetch_range itself: X.csv, X__<sha>.csv, X__<sha>.csv. Their order is that of the hash."""
    class Session:
        def get(self, url, timeout):
            r = type("R", (), {"status_code": 200})()
            r.text = pd.DataFrame([row(frp=self.frp)]).to_csv(index=False)
            return r

    p, s, raw = pipe(tmp_path), Session(), tmp_path / "raw"
    got = []
    for frp in (10.0, 20.0, 30.0, 40.0, 50.0):  # successive corrections of the provider
        s.frp = frp
        FirmsClient("K" * 32, pause_sec=0, session=s).fetch_range(["VIIRS_SNPP_SP"], "b", "2014-01-10", "2014-01-10", raw_save_dir=raw)
        p.reconstruct_history(raw_glob=str(raw / "*.csv"), export_version=None)
        got.append(p.repo.load_all_detections_ordered()[0].frp_mw)
    assert got == [10.0, 20.0, 30.0, 40.0, 50.0]


def test_rereading_the_folder_does_not_undo_a_correction_already_stored(tmp_path):
    """Regression: at 89499d9 the stored value stays, because one of the files has it."""
    d, p = tmp_path / "raw", pipe(tmp_path)
    d.mkdir()
    for name, frp in (("firms_2.csv", 10.0), ("firms_10.csv", 99.0)):  # 10 is newer, but sorts before 2
        pd.DataFrame([row(frp=frp)]).to_csv(d / name, index=False)
        run(p, [row(frp=frp)])
    p.reconstruct_history(raw_glob=str(d / "firms_*.csv"), export_version=None)
    assert p.repo.load_all_detections_ordered()[0].frp_mw == 99.0


# ---- 5. satellite code 1 stored as SNPP by earlier versions
@pytest.fixture
def old_dets(monkeypatch):
    def make(rows, product):
        with monkeypatch.context() as m:
            m.setitem(normalizer._SATELLITE_ALIASES, "1", "SNPP")
            return dets(rows, product)
    return make


def test_a_standard_pixel_replaces_the_nrt_one_that_was_stored_under_the_old_satellite(tmp_path, old_dets):
    p = pipe(tmp_path)
    store(p, old_dets([row(satellite="1", typ=None)], NRT))
    run(p, [row(0.1, satellite="1")], SP)
    run(p, [])
    (e,) = live(p).values()
    assert e.active_detection_count == 1 and "multi_satellite_corroborated" not in e.corroboration_flags_json


def test_correcting_the_satellite_gives_the_same_result_in_one_run_as_in_two(tmp_path, old_dets):
    p, sp = pipe(tmp_path), [row(0.1, satellite="1")]
    store(p, old_dets(sp, SP))
    run(p, [row(satellite="N20", typ=None)], NRT)
    run(p, sp, SP)
    first = [e.active_detection_count for e in live(p).values()]
    run(p, sp, SP)
    assert first == [e.active_detection_count for e in live(p).values()] == [1]


def test_a_corrected_satellite_is_also_corrected_in_the_product(tmp_path, old_dets):
    p, r = pipe(tmp_path), [row(satellite="1")]
    store(p, old_dets(r, None))
    store(p, dets(r, None))
    (d,) = p.repo.load_all_detections_ordered()
    assert (d.satellite, d.source_product) == ("NOAA-20", "VIIRS_NOAA20_SP")
