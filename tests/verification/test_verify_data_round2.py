"""Independent verification V1, second round, on the first fixes. Every case failed at 89499d9. SYNTHETIC."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import event, text

import humo_platform
from humo_platform.config import Settings
from humo_platform.ingestion import normalizer
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.models.domain import ExternalEvidenceRecord
from humo_platform.pipeline import HumoPipeline

T0 = datetime(2014, 1, 10, 5, 0, tzinfo=timezone.utc)
KM = 1 / 111.195
LANIN = (-39.637, -71.500)  # catalogued volcano inside the default bbox
SP = "VIIRS_SNPP_SP"


def row(north=0.0, hours=0.0, at=(-42.300, -71.300), typ=0, frp=10.0, **extra) -> dict:
    t = T0 + timedelta(hours=hours)
    return {"latitude": round(at[0] + north * KM, 5), "longitude": at[1], "bright_ti4": 330.0, "bright_ti5": 290.0, "scan": 0.4, "track": 0.4,
            "acq_date": t.strftime("%Y-%m-%d"), "acq_time": int(t.strftime("%H%M")), "satellite": "N", "instrument": "VIIRS", "confidence": "n",
            "version": "2", "frp": frp, "daynight": "N", "type": typ, **extra}


def dets(rows, product=SP):
    return normalize_firms_dataframe(pd.DataFrame(rows), run_id="v1b", raw_file_or_url="synthetic", source_product=product)


def pipe(tmp_path, **kw) -> HumoPipeline:
    return HumoPipeline(Settings(database_url=f"sqlite:///{(tmp_path / 'v1b.db').as_posix()}", data_dir=tmp_path / "data", firms_key=None, **kw))


def run(p, rows, product=SP):
    return p._process_normalized_batch(dets(rows, product), mode="incremental", sources=[product], bbox=p.settings.bbox)


def live(p):
    return {e.event_id: e for e in p.repo.load_all_events() if e.lifecycle_status != "merged"}


def document(rid="DOC-1") -> ExternalEvidenceRecord:
    return ExternalEvidenceRecord(source_agency="Agencia Inventada", record_id=rid, evidence_type="official_report", verified_at_utc=T0, stance="supports",
                                  hypothesis="vegetation_fire", phenomenon_label="wildfire", verification_class="verified_primary_source",
                                  source_url="https://example.org/doc", archive_sha256="a" * 64, temporal_match=True, spatial_match=True)


# ---- an event born from a split
def test_a_part_of_a_split_can_be_split_again_by_parameters(tmp_path):
    """Refused in every run, even an empty one, until the parameter goes back."""
    run(pipe(tmp_path, base_assoc_km=3.5), [row(0, 0), row(3, 1)])
    p = pipe(tmp_path, base_assoc_km=1.0)
    run(p, [])
    run(p, [row(3.9, 2)])  # joins the part that got a new identifier
    p = pipe(tmp_path, base_assoc_km=0.4)
    run(p, [])
    assert sum(e.detection_count for e in live(p).values()) == 3


def test_a_part_of_a_split_can_lose_a_detection_by_a_type_correction(tmp_path):
    """Only provider corrections of `type`: the batch that brings the second one is refused every time."""
    p, a, x = pipe(tmp_path), row(2.5, 0, LANIN), row(3.8, 2, LANIN)
    run(p, [a, row(5, 1, LANIN)])
    run(p, [{**a, "type": 1}])
    run(p, [x])
    run(p, [{**x, "type": 1}])
    assert sum(e.detection_count for e in live(p).values()) == 3


def test_evidence_of_a_split_part_survives_two_late_arrivals(tmp_path):
    """The part is merged into X and later X into Y. In the second step the part is skipped and its evidence leaves the surviving event."""
    p, a, d = pipe(tmp_path), row(2.5, 0, LANIN), row(5, 1, LANIN)
    run(p, [a, d])
    before = set(live(p))
    run(p, [{**a, "type": 1}])
    (part,) = set(live(p)) - before
    p.repo.attach_external_evidence(part, [document()])
    uid = dets([d])[0].detection_uid
    same_pass = next(r for k in range(200) if dets([r := row(5.2 + k * 0.002, 1, LANIN)])[0].detection_uid < uid)
    run(p, [same_pass])  # same overpass, arrives later, sorts first
    assert sum(e.external_confirmation_status == "externally_confirmed" for e in live(p).values()) == 1
    run(p, [row(5.9, 0.5, LANIN)])
    assert sum(e.external_confirmation_status == "externally_confirmed" for e in live(p).values()) == 1


def test_explain_event_does_not_list_a_child_that_now_belongs_to_another_event(tmp_path):
    rows = [row(0, 0), row(3, 1), row(4.5, 2)]
    for km in (1.0, 3.5, 2.0):
        p = pipe(tmp_path, base_assoc_km=km)
        run(p, rows)
    now = {e.event_id: e.canonical_event_id for e in p.repo.load_all_events()}
    for eid in live(p):
        assert all(now[child] == eid for child in p.repo.explain_event(eid)["how_it_was_linked"]["merged_child_events"])


def test_rerun_after_attaching_documents_changes_nothing(tmp_path):
    p = pipe(tmp_path)
    run(p, [row()])
    (eid,) = live(p)
    for k in range(6):  # same verification date
        p.repo.attach_external_evidence(eid, [document(f"DOC-{k}")])
    attached = live(p)[eid].external_evidence_json
    run(p, [])
    assert live(p)[eid].external_evidence_json == attached


# ---- values and archives
def test_rt03_a_correction_in_a_newer_file_is_applied_while_the_old_file_is_still_there(tmp_path):
    d, p = tmp_path / "raw", pipe(tmp_path)
    d.mkdir()
    for name, frp in (("firms_1.csv", 10.0), ("firms_2.csv", 99.0)):
        pd.DataFrame([row(frp=frp)]).to_csv(d / name, index=False)
        p.reconstruct_history(raw_glob=str(d / "firms_*.csv"), export_version=None)
    assert p.repo.load_all_detections_ordered()[0].frp_mw == 99.0


def test_the_new_meaning_of_satellite_code_1_does_not_duplicate_stored_detections(tmp_path, monkeypatch):
    p, r = pipe(tmp_path), row(satellite="1")
    with monkeypatch.context() as m:
        m.setitem(normalizer._SATELLITE_ALIASES, "1", "SNPP")  # as every version before 89499d9
        old = dets([r], None)
    run(p, [])
    for recs in (old, dets([r], None)):
        p._process_normalized_batch(recs, mode="incremental", sources=[SP], bbox=p.settings.bbox)
    (e,) = live(p).values()
    assert e.active_detection_count == 1 and "multi_satellite_corroborated" not in e.corroboration_flags_json


@pytest.mark.parametrize("field", ["type", "acq_time"])
def test_rt20_an_infinite_code_rejects_the_row_and_not_the_batch(field):
    rejected: list[str] = []
    good = normalize_firms_dataframe(pd.DataFrame([row(**{field: float("inf")}), row(1, 1)]), run_id="v1b", raw_file_or_url="synthetic", source_product=SP, rejected=rejected)
    assert len(good) == len(rejected) == 1


def test_an_interrupted_column_change_can_be_resumed(tmp_path):
    p = pipe(tmp_path)
    with p.repo.engine.begin() as c:
        sql = c.execute(text("select sql from sqlite_master where name = 'detections'")).scalar()
        c.execute(text("drop table detections"))
        c.execute(text(sql.replace("frp_mw FLOAT", "frp_mw FLOAT NOT NULL")))
    run(p, [row()])

    def killed(conn, cursor, statement, *_):
        if statement.startswith("UPDATE detections SET frp_mw_new"):
            raise KeyboardInterrupt

    event.listen(p.repo.engine, "before_cursor_execute", killed)
    with pytest.raises(KeyboardInterrupt):
        run(p, [row(0.2, 1, frp=float("nan"))])
    event.remove(p.repo.engine, "before_cursor_execute", killed)
    run(p, [row(0.2, 1, frp=float("nan"))])
    assert [d.frp_mw for d in p.repo.load_all_detections_ordered()] == [10.0, None]


def test_rt09_rereading_an_old_file_does_not_reopen_a_closed_fire(tmp_path):
    d, p, rows = tmp_path / "raw", pipe(tmp_path), [row(0, 0), row(0.2, 2)]
    d.mkdir()
    pd.DataFrame(rows).to_csv(d / "firms_1.csv", index=False)
    run(p, rows)
    before = [e.lifecycle_status for e in live(p).values()]
    p.reconstruct_history(raw_glob=str(d / "firms_*.csv"), export_version=None)
    assert [e.lifecycle_status for e in live(p).values()] == before == ["closed"]


# ---- backup
@pytest.fixture
def rd():
    path = Path(humo_platform.__file__).resolve().parents[1] / "src" / "respaldo_datos.py"
    spec = importlib.util.spec_from_file_location("respaldo_v1b", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def origin(tmp_path):
    (tmp_path / "o/data").mkdir(parents=True)
    (tmp_path / "o/data/a.csv").write_text("1")
    return tmp_path / "o"


def test_restore_does_not_delete_a_file_that_ends_in_parcial(rd, origin, tmp_path):
    rd.crear(origin, tmp_path / "d", en_git=set())
    (origin / "data/a.csv").unlink()
    (origin / "data/a.csv.parcial").write_text("mine")
    rd.restaurar(tmp_path / "d", origin)
    assert (origin / "data/a.csv.parcial").exists() and (origin / "data/a.csv.parcial").read_text() == "mine"


@pytest.mark.skipif(sys.platform != "win32", reason="NTFS junctions")
def test_a_skipped_junction_is_listed_as_omitted(rd, origin, tmp_path):
    (tmp_path / "disk").mkdir()
    (tmp_path / "disk/raw.csv").write_text("r")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(origin / "data" / "raw"), str(tmp_path / "disk")], capture_output=True, check=True)
    assert "data/raw" in json.dumps(rd.crear(origin, tmp_path / "d", en_git=set()))


def test_an_origin_outside_git_can_be_backed_up(rd, origin, tmp_path):
    assert list(rd.crear(origin, tmp_path / "d")["archivos"]) == ["data/a.csv"]
