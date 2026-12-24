"""Controlled benchmark: v1.0.0 (ref) vs v1.1.0 (frozen tag) vs v1.1.1 candidate on 17,672 historical detections."""
from __future__ import annotations

import cProfile
import io
import json
import pstats
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import pandas as pd

from humo_platform.engine.associator import associate_detections
from humo_platform.models.domain import DetectionRecord

OUT_PATH = Path("audit/phase_1_1_1/outputs/benchmark_v1_1_1.json")
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)


def load_historical_records() -> list[DetectionRecord]:
    det = gpd.read_parquet("data/platform/derived/v1.1.0/detections.parquet")
    records = []
    for row in det.drop(columns=["geometry"]).to_dict(orient="records"):
        records.append(
            DetectionRecord(
                detection_uid=row["detection_uid"],
                run_id=row["run_id"],
                source_product=row["source_product"],
                sensor_family=row["sensor_family"],
                satellite=row["satellite"],
                instrument=row["instrument"],
                processing_tier=row["processing_tier"],
                version=str(row["version"]),
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
                acq_date=str(row["acq_date"]),
                acq_time_hhmm=str(row["acq_time_hhmm"]),
                acq_datetime_utc=pd.Timestamp(row["acq_datetime_utc"]).to_pydatetime(),
                acq_datetime_local=str(row["acq_datetime_local"]),
                brightness_primary_k=None if pd.isna(row["brightness_primary_k"]) else float(row["brightness_primary_k"]),
                brightness_secondary_k=None if pd.isna(row["brightness_secondary_k"]) else float(row["brightness_secondary_k"]),
                frp_mw=float(row["frp_mw"]),
                scan_km=None if pd.isna(row["scan_km"]) else float(row["scan_km"]),
                track_km=None if pd.isna(row["track_km"]) else float(row["track_km"]),
                footprint_radius_km=float(row["footprint_radius_km"]),
                daynight=str(row["daynight"]),
                confidence_raw=str(row["confidence_raw"]),
                confidence_tier=row["confidence_tier"],
                firms_type=None if pd.isna(row["firms_type"]) else int(row["firms_type"]),
                source_class=row["source_class"],
                superseded_by=None if pd.isna(row["superseded_by"]) else str(row["superseded_by"]),
                raw_file_or_url=str(row["raw_file_or_url"]),
                raw_metadata_json=str(row["raw_metadata_json"]),
                ingested_at_utc=pd.Timestamp(row["ingested_at_utc"]).to_pydatetime(),
            )
        )
    return records


def bench_v110_isolated() -> dict:
    """Extract frozen tag v1.1.0 into a temp directory and benchmark associate_detections in an isolated subprocess."""
    tmp_dir = Path(tempfile.mkdtemp(prefix="humo_bench_v110_"))
    try:
        tar_path = tmp_dir / "v110.tar"
        subprocess.run(["git", "archive", "--format=tar", "-o", str(tar_path), "v1.1.0", "humo_platform"], check=True)
        import tarfile

        with tarfile.open(tar_path, "r") as tf:
            tf.extractall(tmp_dir)

        det_parquet = Path("data/platform/derived/v1.1.0/detections.parquet").resolve()
        script = f"""
import json, time
import geopandas as gpd, pandas as pd
import humo_platform
from humo_platform.engine.associator import associate_detections
from humo_platform.models.domain import DetectionRecord

det = gpd.read_parquet(r"{det_parquet}")
records = [
    DetectionRecord(
        detection_uid=r["detection_uid"], run_id=r["run_id"], source_product=r["source_product"],
        sensor_family=r["sensor_family"], satellite=r["satellite"], instrument=r["instrument"],
        processing_tier=r["processing_tier"], version=str(r["version"]),
        latitude=float(r["latitude"]), longitude=float(r["longitude"]),
        acq_date=str(r["acq_date"]), acq_time_hhmm=str(r["acq_time_hhmm"]),
        acq_datetime_utc=pd.Timestamp(r["acq_datetime_utc"]).to_pydatetime(),
        acq_datetime_local=str(r["acq_datetime_local"]),
        brightness_primary_k=None if pd.isna(r["brightness_primary_k"]) else float(r["brightness_primary_k"]),
        brightness_secondary_k=None if pd.isna(r["brightness_secondary_k"]) else float(r["brightness_secondary_k"]),
        frp_mw=float(r["frp_mw"]),
        scan_km=None if pd.isna(r["scan_km"]) else float(r["scan_km"]),
        track_km=None if pd.isna(r["track_km"]) else float(r["track_km"]),
        footprint_radius_km=float(r["footprint_radius_km"]),
        daynight=str(r["daynight"]), confidence_raw=str(r["confidence_raw"]),
        confidence_tier=r["confidence_tier"],
        firms_type=None if pd.isna(r["firms_type"]) else int(r["firms_type"]),
        source_class=r["source_class"],
        superseded_by=None if pd.isna(r["superseded_by"]) else str(r["superseded_by"]),
        raw_file_or_url=str(r["raw_file_or_url"]), raw_metadata_json=str(r["raw_metadata_json"]),
        ingested_at_utc=pd.Timestamp(r["ingested_at_utc"]).to_pydatetime(),
    )
    for r in det.drop(columns=["geometry"]).to_dict(orient="records")
]
times = []
for _ in range(3):
    t0 = time.perf_counter()
    res = associate_detections(records)
    times.append(round(time.perf_counter() - t0, 4))
print(json.dumps({{
    "imported_from": humo_platform.__file__,
    "runs_sec": times,
    "median_sec": sorted(times)[1],
    "min_sec": min(times),
    "events_total": len(res.events),
    "events_canonical": sum(1 for e in res.events if e.lifecycle_status != "merged"),
    "merges_total": len(res.merges),
}}))
"""
        env = {"PYTHONPATH": str(tmp_dir), "PATH": str(Path(sys.executable).parent)}
        import os

        full_env = dict(os.environ)
        full_env["PYTHONPATH"] = str(tmp_dir)
        proc = subprocess.run([sys.executable, "-X", "utf8", "-c", script], cwd=str(tmp_dir), capture_output=True, text=True, env=full_env, check=True)
        return json.loads(proc.stdout.strip().splitlines()[-1])
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def bench_v111(records: list[DetectionRecord]) -> tuple[dict, object]:
    times = []
    res = None
    for _ in range(3):
        t0 = time.perf_counter()
        res = associate_detections(records)
        times.append(round(time.perf_counter() - t0, 4))

    pr = cProfile.Profile()
    pr.enable()
    associate_detections(records)
    pr.disable()
    stats = pstats.Stats(pr)
    breakdown = {}
    for func_key, stat in stats.stats.items():
        fname, line, fn = func_key
        if fn in {"associate_detections", "compute_thermal_envelope", "classify_event_evidence", "min_distance_within_gap", "unary_union"}:
            breakdown[f"{Path(fname).name}:{fn}"] = round(stat[3], 4)

    return {
        "runs_sec": times,
        "median_sec": sorted(times)[1],
        "min_sec": min(times),
        "events_total": len(res.events),
        "events_canonical": sum(1 for e in res.events if e.lifecycle_status != "merged"),
        "merges_total": len(res.merges),
        "profile_cumtime_sec": breakdown,
    }, res


def compare_equivalence(res_v111) -> dict:
    v110_ev = gpd.read_parquet("data/platform/derived/v1.1.0/fire_events.parquet")
    v110_lnk = pd.read_parquet("data/platform/derived/v1.1.0/event_detection_links.parquet")

    v110_canon = v110_ev[v110_ev["lifecycle_status"] != "merged"].set_index("event_id")
    v111_canon = {e.event_id: e for e in res_v111.events if e.lifecycle_status != "merged"}

    common_ids = sorted(set(v110_canon.index) & set(v111_canon.keys()))
    max_area_rel_diff = 0.0
    tier_diffs = []
    for eid in common_ids:
        a0 = float(v110_canon.loc[eid, "thermal_envelope_km2"])
        a1 = float(v111_canon[eid].thermal_envelope_km2)
        if a0 > 0:
            max_area_rel_diff = max(max_area_rel_diff, abs(a1 - a0) / a0)
        t0 = str(v110_canon.loc[eid, "evidence_tier"])
        t1 = str(v111_canon[eid].evidence_tier)
        if t0 != t1:
            tier_diffs.append({"event_id": eid, "v1_1_0": t0, "v1_1_1": t1})

    v110_links = set(zip(v110_lnk["detection_uid"], v110_lnk["initial_event_id"], v110_lnk["current_event_id"]))
    v111_links = {(l.detection_uid, l.initial_event_id, l.current_event_id) for l in res_v111.links}

    return {
        "v1_1_0_canonical": len(v110_canon),
        "v1_1_1_canonical": len(v111_canon),
        "common_canonical_ids": len(common_ids),
        "exact_link_tuples_equal": v110_links == v111_links,
        "link_tuple_diffs": len(v110_links ^ v111_links),
        "max_thermal_envelope_km2_rel_diff": round(max_area_rel_diff, 8),
        "evidence_tier_diffs": tier_diffs,
        "total_owned_detections_v111": sum(e.detection_count for e in res_v111.events),
        "total_owned_frp_v111": round(sum(e.frp_total_mw for e in res_v111.events), 3),
    }


if __name__ == "__main__":
    records = load_historical_records()
    v110_stats = bench_v110_isolated()
    v111_stats, res_v111 = bench_v111(records)
    eq = compare_equivalence(res_v111)

    v100_ref_sec = 15.16
    speedup_vs_v110 = round(v110_stats["median_sec"] / v111_stats["median_sec"], 2)
    ratio_vs_v100 = round(v111_stats["median_sec"] / v100_ref_sec, 3)

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_detections": len(records),
        "v1_0_0_reference_sec": v100_ref_sec,
        "v1_1_0_benchmark": v110_stats,
        "v1_1_1_benchmark": v111_stats,
        "speedup_vs_v1_1_0": speedup_vs_v110,
        "ratio_vs_v1_0_0": ratio_vs_v100,
        "semantic_equivalence": eq,
    }
    OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
