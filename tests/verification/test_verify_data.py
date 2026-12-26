"""Independent verification V1: data engineering. Every case failed at 175a222. SYNTHETIC. RT numbers follow the red-team board."""
from __future__ import annotations

import importlib.util
import json
import math
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import text

import humo_platform
from humo_platform.config import Settings
from humo_platform.engine.associator import associate_detections
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.pipeline import HumoPipeline

T0 = datetime(2014, 1, 10, 5, 0, tzinfo=timezone.utc)
KM = 1 / 111.195
LANIN = (-39.637, -71.500)  # catalogued volcano inside the default bbox
SP, NRT = "VIIRS_SNPP_SP", "VIIRS_SNPP_NRT"


def row(north=0.0, hours=0.0, east=0.0, at=(-42.300, -71.300), typ=0, frp=10.0, **extra) -> dict:
    t = T0 + timedelta(hours=hours)
    r = {"latitude": round(at[0] + north * KM, 5), "longitude": round(at[1] + east * KM / 0.74, 5), "bright_ti4": 330.0, "bright_ti5": 290.0,
         "scan": 0.4, "track": 0.4, "acq_date": t.strftime("%Y-%m-%d"), "acq_time": int(t.strftime("%H%M")), "satellite": "N",
         "instrument": "VIIRS", "confidence": "n", "version": "2", "frp": frp, "daynight": "N", "type": typ, **extra}
    return {k: v for k, v in r.items() if v is not ...}


def dets(rows, product=SP):
    return normalize_firms_dataframe(pd.DataFrame(rows), run_id="v1", raw_file_or_url="synthetic", source_product=product)


def pipe(tmp_path, **kw) -> HumoPipeline:
    return HumoPipeline(Settings(database_url=f"sqlite:///{(tmp_path / 'v1.db').as_posix()}", data_dir=tmp_path / "data", firms_key=None, **kw))


def run(p, rows, product=SP, **kw):
    return p._process_normalized_batch(dets(rows, product), mode="incremental", sources=[product], bbox=p.settings.bbox, **kw)


def live(p):
    return [e for e in p.repo.load_all_events() if e.lifecycle_status != "merged"]


def scalar(p, q):
    with p.repo.engine.connect() as c:
        return c.execute(text(q)).scalar()


# ---- RT-02: the refusal blocks normal operation (regression against 677e2e5, where the first test passes)
def test_rt02_standard_product_replacing_nrt_near_a_volcano_is_ingested(tmp_path):
    p = pipe(tmp_path)
    run(p, [row(1.208, 0, -1.95, LANIN, typ=...), row(3.52, 6.3, -2.2, LANIN, typ=...)], NRT)
    run(p, [row(1.418, 0, -1.95, LANIN, typ=1), row(3.50, 6.3, -2.2, LANIN, typ=0)])
    assert sum(e.detection_count for e in live(p)) == 4


def test_rt02_provider_type_correction_keeps_every_detection_in_an_event(tmp_path):
    p, rows = pipe(tmp_path), [row(2.5, 0, 0, LANIN), row(5, 1, 0, LANIN), row(8, 2, 0, LANIN)]
    run(p, rows)
    rows[0]["type"] = 1
    run(p, rows)
    assert sum(e.detection_count for e in live(p)) == 3


def test_rt02_a_refused_run_leaves_the_database_usable(tmp_path):
    p, rows = pipe(tmp_path), [row(2.5, 0, 0, LANIN), row(5, 1, 0, LANIN), row(8, 2, 0, LANIN)]
    run(p, rows)
    rows[0]["type"] = 1
    try:
        run(p, rows)
    except ValueError:
        pass
    run(p, [row(0, 500)])  # unrelated fire 300 km away: must not be refused for ever
    assert scalar(p, "select count(*) from detections") == scalar(p, "select count(*) from event_detection_links")


# ---- the rest of T07
def test_rt03_reprocessing_the_same_files_is_idempotent(tmp_path):
    d, p = tmp_path / "raw", pipe(tmp_path)
    d.mkdir()
    for name, frp in (("firms_a.csv", 10.0), ("firms_b.csv", 99.0)):
        pd.DataFrame([row(frp=frp)]).to_csv(d / name, index=False)
    seen = []
    for _ in range(3):
        p.reconstruct_history(raw_glob=str(d / "firms_*.csv"), export_version=None)
        seen.append(p.repo.load_all_detections_ordered()[0].frp_mw)
    assert len(set(seen)) == 1, seen


def test_rt09_one_future_dated_row_does_not_close_a_fire(tmp_path):
    """V1 used a row five years after the fire, in 2019: that one is a legitimate later detection. The wrong date must be in the future."""
    now = (datetime.now(timezone.utc) - T0).total_seconds() / 3600
    fire, future = [row(0, now - 3), row(0.2, now - 1)], row(50, now + 24 * 365 * 5)
    with pytest.raises(ValueError, match="future"):
        dets([future])
    rejected: list[str] = []
    good = normalize_firms_dataframe(pd.DataFrame([*fire, future]), run_id="v1", raw_file_or_url="synthetic", source_product=SP, rejected=rejected)
    assert len(good) == 2 and len(rejected) == 1
    p = pipe(tmp_path)
    p._process_normalized_batch(good, mode="incremental", sources=[SP], bbox=p.settings.bbox, rejected=rejected)
    assert live(p)[0].lifecycle_status == "active"
    assert "1 rows rejected" in scalar(p, "select error_message from ingestion_runs")


def test_rt09_an_event_without_new_detections_for_years_is_not_active(tmp_path):
    p = pipe(tmp_path)
    run(p, [row(0, 0), row(0.2, 2)])  # 2014
    run(p, [])
    assert live(p)[0].lifecycle_status != "active"


def test_rt10_events_rewritten_by_a_config_change_leave_a_snapshot(tmp_path):
    rows = [row(0, 0), row(4.5, 1)]
    run(pipe(tmp_path, base_assoc_km=3.5), rows)
    p = pipe(tmp_path, base_assoc_km=6.0)
    before = scalar(p, "select count(*) from event_snapshots")
    run(p, rows)
    assert len(live(p)) == 1 and scalar(p, "select count(*) from event_snapshots") > before


def test_rt11_failed_export_does_not_hide_the_committed_rows(tmp_path):
    p = pipe(tmp_path)
    run(p, [row()], export_version="1")
    with pytest.raises(FileExistsError):
        run(p, [row(5, 1), row(20, 2)], export_version="1")
    assert scalar(p, "select sum(records_inserted) from ingestion_runs") == scalar(p, "select count(*) from detections")


def test_rt13_unknown_confidence_code_is_not_read_as_low():
    try:
        tier = dets([row(confidence="nominal_v3")])[0].confidence_tier
    except ValueError:
        return
    assert tier != "low"


@pytest.mark.parametrize("frp", [float("nan"), -5.0, float("inf")])
def test_rt14_absent_or_impossible_frp_is_not_a_measurement(frp):
    try:
        value = dets([row(frp=frp)])[0].frp_mw
    except ValueError:
        return
    assert value is None


def test_rt15_result_does_not_depend_on_how_the_batches_are_cut(tmp_path):
    out = []
    n1, n2 = dets([row(0.2, typ=...)], NRT), dets([row(-0.2, typ=...)], NRT)
    for name, batches in (("a", [n1 + n2]), ("b", [n1, n2])):
        (tmp_path / name).mkdir()
        p = pipe(tmp_path / name)
        run(p, [row(0)])
        for b in batches:
            p._process_normalized_batch([x.model_copy() for x in b], mode="incremental", sources=[NRT], bbox=p.settings.bbox)
        out.append(scalar(p, "select count(*) from detections where superseded_by is not null"))
    assert out[0] == out[1] == 1


@pytest.mark.parametrize("name,expected", [("Suomi NPP", "SNPP"), ("NOAA 20", "NOAA-20"), ("N", "SNPP"), ("1.0", "NOAA-20"), ("1", "NOAA-20")])  # V1 expected 1 = SNPP; the FIRMS table says NOAA-20
def test_rt19_satellite_names_are_canonical(name, expected):
    assert dets([row(satellite=name)])[0].satellite == expected


def test_rt20_one_malformed_row_does_not_lose_the_batch_without_a_trace(tmp_path):
    d, p = tmp_path / "raw", pipe(tmp_path)
    d.mkdir()
    pd.DataFrame([row(), row(5, 1, acq_date="10/01/2014")]).to_csv(d / "firms_x.csv", index=False)
    try:
        p.reconstruct_history(raw_glob=str(d / "firms_*.csv"), export_version=None)
    except ValueError:
        pass
    assert scalar(p, "select count(*) from ingestion_runs") == 1


def test_rt20_infinite_scan_does_not_block_later_runs(tmp_path):
    p = pipe(tmp_path)
    try:
        run(p, [row(scan=math.inf)])
    except ValueError:
        pass
    run(p, [row(50, 1)])


def test_rt21_error_text_in_a_local_csv_is_not_zero_fires(tmp_path):
    d = tmp_path / "raw"
    d.mkdir()
    (d / "firms_x.csv").write_text("Exceeding allowed transaction limit.\n")
    with pytest.raises(Exception):
        pipe(tmp_path).reconstruct_history(raw_glob=str(d / "firms_*.csv"), export_version=None)


def test_rt33_no_merge_row_for_an_event_that_is_live_again(tmp_path):
    p = pipe(tmp_path)
    for north, east, hours, typ in ((4.403, 0.281, 139.92, 1), (5.618, 3.527, 121.22, 1), (6.318, -1.359, 75.85, 0), (1.406, -0.574, 67.85, 1)):
        run(p, [row(north, hours, east, LANIN, typ=typ)])
    assert not {m.merged_event_id for m in p.repo.load_all_merges()} & {e.event_id for e in live(p)}


# ---- backup: src/respaldo_datos.py did not change since 677e2e5
@pytest.fixture
def rd():
    path = Path(humo_platform.__file__).resolve().parents[1] / "src" / "respaldo_datos.py"
    spec = importlib.util.spec_from_file_location("respaldo_v1", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def origin(tmp_path):
    (tmp_path / "o/data").mkdir(parents=True)
    (tmp_path / "o/data/a.csv").write_text("1")
    return tmp_path / "o"


def test_rt29_a_tracked_file_that_is_not_copied_is_reported(rd, origin, tmp_path):
    (origin / "data/tracked.csv").write_text("locally modified")
    assert "tracked.csv" in json.dumps(rd.crear(origin, tmp_path / "d", en_git={"data/tracked.csv"}))


def test_rt30_restore_does_not_accept_a_truncated_file_as_present(rd, origin, tmp_path):
    rd.crear(origin, tmp_path / "d", en_git=set())
    (origin / "data/a.csv").write_text("")
    try:
        result = rd.restaurar(tmp_path / "d", origin)
    except (OSError, ValueError):
        return
    assert (origin / "data/a.csv").read_text() == "1" or result != (0, 1)


def test_rt31_env_files_are_never_copied(rd, origin, tmp_path):
    (origin / "data/prod.env").write_text("SECRET=x")
    assert "data/prod.env" not in rd.crear(origin, tmp_path / "d", en_git=set())["archivos"]


@pytest.mark.skipif(sys.platform != "win32", reason="NTFS junctions")
def test_rt31_junctions_are_not_followed(rd, origin, tmp_path):
    (tmp_path / "ext").mkdir()
    (tmp_path / "ext/secret.txt").write_text("s")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(origin / "data" / "j"), str(tmp_path / "ext")], capture_output=True, check=True)
    assert list(rd.crear(origin, tmp_path / "d", en_git=set())["archivos"]) == ["data/a.csv"]


def test_rt32_a_manifest_without_files_is_not_intact(rd, origin, tmp_path):
    rd.crear(origin, tmp_path / "d", en_git=set())
    m = tmp_path / "d" / rd.MANIFIESTO
    m.write_text(json.dumps({**json.loads(m.read_text("utf-8")), "archivos": {}}), encoding="utf-8")
    assert rd.verificar(tmp_path / "d")


def test_rt26_the_key_is_not_stored_with_the_detection(tmp_path):
    p = pipe(tmp_path)
    p.secrets = ["ABCDEF0123456789"]
    recs = dets([row()])
    recs[0].raw_file_or_url = "https://firms.modaps.eosdis.nasa.gov/api/area/csv/ABCDEF0123456789/VIIRS_SNPP_SP/1,2,3,4/5/2014-01-10"
    p._process_normalized_batch(recs, mode="incremental", sources=[SP], bbox=p.settings.bbox)
    assert "ABCDEF0123456789" not in scalar(p, "select raw_file_or_url from detections")


# ---- splits are declared, stable and reversible
def _split(tmp_path):
    p, rows = pipe(tmp_path), [row(2.5, 0, 0, LANIN), row(5, 1, 0, LANIN), row(8, 2, 0, LANIN)]
    run(p, rows)
    before = {e.event_id for e in live(p)}
    rows[0]["type"] = 1
    run(p, rows)
    return p, rows, before


def test_split_keeps_the_identity_in_one_part_and_declares_every_part(tmp_path):
    p, rows, before = _split(tmp_path)
    after = {e.event_id: e for e in live(p)}
    assert len(before) == 1 and len(after) == 2 and before < set(after)
    assert all("event_split_after_data_change" in e.uncertainty_flags_json for e in after.values())
    snapshots = scalar(p, "select count(*) from event_snapshots")
    run(p, rows)
    assert {e.event_id for e in live(p)} == set(after) and scalar(p, "select count(*) from event_snapshots") == snapshots


def test_a_reverted_correction_joins_the_parts_again_without_orphans(tmp_path):
    p, rows, before = _split(tmp_path)
    rows[0]["type"] = 0
    for _ in range(2):
        run(p, rows)
        assert {e.event_id for e in live(p)} == before and live(p)[0].detection_count == 3
        assert "event_split" not in live(p)[0].uncertainty_flags_json
    rows[0]["type"] = 1
    run(p, rows)
    assert len(live(p)) == 2
    assert not {m.merged_event_id for m in p.repo.load_all_merges()} & {e.event_id for e in live(p)}


def test_random_product_replacements_never_block_nor_lose_detections(tmp_path):
    import random

    for seed in range(25):
        rng = random.Random(seed)
        (tmp_path / str(seed)).mkdir()
        p = pipe(tmp_path / str(seed))
        rows = [row(rng.uniform(-6, 9), rng.uniform(0, 240), rng.uniform(-6, 6), LANIN, typ=...) for _ in range(14)]
        rng.shuffle(rows)
        run(p, rows[:7], NRT)
        run(p, rows[7:], NRT)
        for part in (rows[:5], rows[5:]):
            run(p, [{**r, "latitude": round(r["latitude"] + rng.uniform(-0.003, 0.003), 5), "type": rng.choice([0, 0, 1])} for r in part])
        links = scalar(p, "select count(*) from event_detection_links")
        assert links == scalar(p, "select count(*) from detections") == 28 == sum(e.detection_count for e in live(p))
        ids = {e.event_id for e in live(p)}
        assert scalar(p, "select count(*) from event_detection_links l join fire_events e on e.event_id = l.current_event_id where e.lifecycle_status = 'merged'") == 0
        run(p, [])
        assert {e.event_id for e in live(p)} == ids


def test_absent_fire_power_fits_a_database_created_before_migration_005(tmp_path):
    p = pipe(tmp_path)
    with p.repo.engine.begin() as c:
        sql = c.execute(text("select sql from sqlite_master where name = 'detections'")).scalar()
        c.execute(text("drop table detections"))
        c.execute(text(sql.replace("frp_mw FLOAT", "frp_mw FLOAT NOT NULL")))
    run(p, [row()])
    run(p, [row(0.2, 1, frp=float("nan"))])
    assert [d.frp_mw for d in p.repo.load_all_detections_ordered()] == [10.0, None]
    assert live(p)[0].frp_total_mw == 10.0 and "fire_power_not_reported" in live(p)[0].uncertainty_flags_json


def test_an_unreadable_input_is_recorded_as_a_failed_run(tmp_path):
    d, p = tmp_path / "raw", pipe(tmp_path)
    d.mkdir()
    (d / "firms_x.csv").write_text("Exceeding allowed transaction limit.\n")
    with pytest.raises(Exception):
        p.reconstruct_history(raw_glob=str(d / "firms_*.csv"), export_version=None)
    assert scalar(p, "select status from ingestion_runs") == "failed"


def test_rt29_a_modified_tracked_file_is_copied(rd, tmp_path):
    o = tmp_path / "o"
    (o / "data").mkdir(parents=True)
    (o / "data/a.csv").write_text("1")
    (o / "data/b.csv").write_text("1")
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
    for args in (["init", "-q"], ["add", "."], ["commit", "-qm", "x"]):
        subprocess.run(git + args, cwd=o, check=True, capture_output=True)
    (o / "data/b.csv").write_text("2")
    m = rd.crear(o, tmp_path / "d")
    assert list(m["archivos"]) == ["data/b.csv"] and m["omitidos_en_git"] == ["data/a.csv"]
