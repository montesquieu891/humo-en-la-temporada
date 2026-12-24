"""Compare HUMO v1.0.0 vs v1.1.0 (historical & multisensor pilot) + verify data integrity."""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import Transformer
from shapely import transform as shapely_transform
from sqlalchemy import create_engine, text

from humo_platform.config import Settings
from humo_platform.engine.geo import choose_local_utm_epsg, haversine_km
from humo_platform.pipeline import HumoPipeline

OUT_DIR = Path("audit/phase_1_1/outputs")
TMP_DIR = Path("audit/phase_1_1/tmp")
OUT_DIR.mkdir(parents=True, exist_ok=True)
TMP_DIR.mkdir(parents=True, exist_ok=True)

POSTGIS_V11_URL = "postgresql+psycopg://humo:humo_dev_password@localhost:5433/humo_v1_1_0"


def compare_datasets(dir_v10: Path, dir_v11: Path) -> tuple[dict, pd.DataFrame]:
    ev10 = gpd.read_parquet(dir_v10 / "fire_events.parquet")
    ev11 = gpd.read_parquet(dir_v11 / "fire_events.parquet")
    det10 = gpd.read_parquet(dir_v10 / "detections.parquet")
    det11 = gpd.read_parquet(dir_v11 / "detections.parquet")
    lnk10 = pd.read_parquet(dir_v10 / "event_detection_links.parquet")
    lnk11 = pd.read_parquet(dir_v11 / "event_detection_links.parquet")
    mrg10 = pd.read_parquet(dir_v10 / "event_merges.parquet")
    mrg11 = pd.read_parquet(dir_v11 / "event_merges.parquet")

    can10 = ev10[ev10["lifecycle_status"] != "merged"].copy()
    can11 = ev11[ev11["lifecycle_status"] != "merged"].copy()

    # Map every detection_uid -> canonical event_id in v1.0 and v1.1
    map10 = lnk10.set_index("detection_uid")["current_event_id"].to_dict()
    map11 = lnk11.set_index("detection_uid")["current_event_id"].to_dict()

    # Build event-level diff table for every canonical event in v1.0 and v1.1
    all_eids = sorted(set(ev10["event_id"]).union(set(ev11["event_id"])))
    ev10_idx = ev10.set_index("event_id")
    ev11_idx = ev11.set_index("event_id")

    diff_rows = []
    for eid in all_eids:
        in10 = eid in ev10_idx.index
        in11 = eid in ev11_idx.index
        r10 = ev10_idx.loc[eid] if in10 else None
        r11 = ev11_idx.loc[eid] if in11 else None
        uids10 = set(lnk10[lnk10["current_event_id"] == eid]["detection_uid"]) if in10 else set()
        uids11 = set(lnk11[lnk11["current_event_id"] == eid]["detection_uid"]) if in11 else set()
        # Where did v1.0 detections go in v1.1?
        dest11 = sorted({map11.get(u, "") for u in uids10}) if uids10 else []
        src10 = sorted({map10.get(u, "") for u in uids11}) if uids11 else []

        diff_rows.append({
            "event_id": eid,
            "in_v1_0_0": in10,
            "in_v1_1_0": in11,
            "status_v1_0": str(r10["lifecycle_status"]) if in10 else "",
            "status_v1_1": str(r11["lifecycle_status"]) if in11 else "",
            "tier_v1_0": str(r10["evidence_tier"]) if in10 else "",
            "tier_v1_1": str(r11["evidence_tier"]) if in11 else "",
            "det_v1_0": int(r10["active_detection_count"]) if in10 else 0,
            "det_v1_1": int(r11["active_detection_count"]) if in11 else 0,
            "overpass_v1_0": int(r10["overpass_count"]) if in10 else 0,
            "overpass_v1_1": int(r11["overpass_count"]) if in11 else 0,
            "frp_v1_0": float(r10["frp_total_mw"]) if in10 else 0.0,
            "frp_v1_1": float(r11["frp_total_mw"]) if in11 else 0.0,
            "km2_v1_0": float(r10["thermal_envelope_km2"]) if in10 else 0.0,
            "km2_v1_1": float(r11["thermal_envelope_km2"]) if in11 else 0.0,
            "v1_0_detections_mapped_to_v1_1": ";".join(dest11[:5]),
            "v1_1_detections_came_from_v1_0": ";".join(src10[:5]),
        })
    diff_df = pd.DataFrame(diff_rows)

    # Villarrica comparison (within 10 km of crater -39.420, -71.939)
    vil10 = [
        {"event_id": r["event_id"], "tier": r["evidence_tier"], "det": int(r["active_detection_count"])}
        for _, r in can10.iterrows()
        if haversine_km(float(r["centroid_lat"]), float(r["centroid_lon"]), -39.420, -71.939) <= 10.0
    ]
    vil11 = [
        {"event_id": r["event_id"], "tier": r["evidence_tier"], "det": int(r["active_detection_count"])}
        for _, r in can11.iterrows()
        if haversine_km(float(r["centroid_lat"]), float(r["centroid_lon"]), -39.420, -71.939) <= 10.0
    ]

    # Geometry area parity in v1.1.0 (projected area vs reported thermal_envelope_km2)
    area_rel_diffs = []
    for _, r in can11.iterrows():
        epsg = int(r["area_projection_epsg"])
        if epsg == 0:
            continue
        to_utm = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)
        geom_km2 = shapely_transform(r.geometry, lambda c: np.column_stack(to_utm.transform(c[:, 0], c[:, 1]))).area / 1e6
        rep_km2 = float(r["thermal_envelope_km2"])
        if rep_km2 > 0:
            area_rel_diffs.append(abs(geom_km2 - rep_km2) / rep_km2)

    summary = {
        "v1_0_0": {
            "detections": int(len(det10)),
            "events_total": int(len(ev10)),
            "events_canonical": int(len(can10)),
            "events_merged": int((ev10["lifecycle_status"] == "merged").sum()),
            "merges": int(len(mrg10)),
            "tiers_canonical": can10["evidence_tier"].value_counts().to_dict(),
            "sum_detection_count_all_rows": int(ev10["detection_count"].sum()),
            "sum_frp_all_rows": round(float(ev10["frp_total_mw"].sum()), 2),
            "sum_envelope_km2_canonical": round(float(can10["thermal_envelope_km2"].sum()), 2),
            "villarrica_events_within_10km": len(vil10),
            "villarrica_tiers": pd.Series([x["tier"] for x in vil10]).value_counts().to_dict(),
        },
        "v1_1_0": {
            "detections": int(len(det11)),
            "events_total": int(len(ev11)),
            "events_canonical": int(len(can11)),
            "events_merged": int((ev11["lifecycle_status"] == "merged").sum()),
            "merges": int(len(mrg11)),
            "tiers_canonical": can11["evidence_tier"].value_counts().to_dict(),
            "sum_detection_count_all_rows": int(ev11["detection_count"].sum()),
            "sum_frp_all_rows": round(float(ev11["frp_total_mw"].sum()), 2),
            "sum_envelope_km2_canonical": round(float(can11["thermal_envelope_km2"].sum()), 2),
            "max_geom_vs_reported_area_rel_diff": round(max(area_rel_diffs), 6) if area_rel_diffs else 0.0,
            "villarrica_events_within_10km": len(vil11),
            "villarrica_tiers": pd.Series([x["tier"] for x in vil11]).value_counts().to_dict(),
        },
        "changes": {
            "events_in_both": int(((diff_df["in_v1_0_0"]) & (diff_df["in_v1_1_0"])).sum()),
            "events_only_in_v1_0_0": int(((diff_df["in_v1_0_0"]) & (~diff_df["in_v1_1_0"])).sum()),
            "events_only_in_v1_1_0": int(((~diff_df["in_v1_0_0"]) & (diff_df["in_v1_1_0"])).sum()),
            "bucket_artifact_EVT_20251118_4217S_7142W_41f3c923": diff_df[
                diff_df["event_id"] == "EVT-20251118-4217S-7142W-41f3c923"
            ].to_dict(orient="records"),
            "esquel_EVT_20260220_4317S_7166W_b38d2321": diff_df[
                diff_df["event_id"] == "EVT-20260220-4317S-7166W-b38d2321"
            ].to_dict(orient="records"),
        },
    }
    return summary, diff_df


def verify_data_integrity() -> dict:
    dir_v11 = Path("data/platform/derived/v1.1.0")
    ev11 = gpd.read_parquet(dir_v11 / "fire_events.parquet")
    det11 = gpd.read_parquet(dir_v11 / "detections.parquet")
    lnk11 = pd.read_parquet(dir_v11 / "event_detection_links.parquet")
    mrg11 = pd.read_parquet(dir_v11 / "event_merges.parquet")
    manifest11 = json.loads((dir_v11 / "manifest.json").read_text(encoding="utf-8"))

    ev_ids = set(ev11["event_id"])
    fk_initial_ok = set(lnk11["initial_event_id"]).issubset(ev_ids)
    fk_current_ok = set(lnk11["current_event_id"]).issubset(ev_ids)
    fk_merges_ok = set(mrg11["merged_event_id"]).issubset(ev_ids) and set(mrg11["canonical_event_id"]).issubset(ev_ids)

    # Transitive canonical check: no merged event points to another merged event
    merged_ids = set(ev11[ev11["lifecycle_status"] == "merged"]["event_id"])
    canon_targets = set(ev11[ev11["lifecycle_status"] == "merged"]["canonical_event_id"].dropna())
    transitive_clean = len(merged_ids & canon_targets) == 0

    # Zero double counting
    zero_double_count_det = int(ev11["detection_count"].sum()) == len(det11)
    zero_double_count_frp = abs(float(ev11["frp_total_mw"].sum()) - float(det11["frp_mw"].sum())) < 0.5

    # PostGIS v1.1.0 parity
    eng = create_engine(POSTGIS_V11_URL, future=True)
    with eng.connect() as conn:
        pg_counts = {
            t: int(conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar_one())
            for t in ["ingestion_runs", "detections", "fire_events", "event_detection_links", "event_merges", "event_snapshots"]
        }
        pg_valid = int(conn.execute(text("SELECT COUNT(*) FROM fire_events WHERE ST_IsValid(thermal_envelope_geom)")).scalar_one())
        pg_gist = int(conn.execute(text("SELECT COUNT(*) FROM pg_indexes WHERE schemaname='public' AND indexdef ILIKE '%USING gist%'")).scalar_one())

    # Clean-room SQLite content_sha256 reproducibility check
    iso_dir = TMP_DIR / "iso_repro_v11"
    if iso_dir.exists():
        shutil.rmtree(iso_dir)
    iso_dir.mkdir(parents=True)
    p_iso = HumoPipeline(Settings(database_url=f"sqlite:///{iso_dir / 'db.sqlite'}", data_dir=iso_dir / "platform"))
    p_iso.reconstruct_history(raw_glob="data/raw/firms_crudo_sp*.csv", export_version="1.1.0-iso")
    manifest_iso = json.loads((iso_dir / "platform" / "derived" / "v1.1.0-iso" / "manifest.json").read_text(encoding="utf-8"))
    content_sha_match = {
        fname: manifest11["files"][fname]["content_sha256"] == manifest_iso["files"][fname]["content_sha256"]
        for fname in manifest11["files"]
    }

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "fk_initial_event_id_ok": fk_initial_ok,
        "fk_current_event_id_ok": fk_current_ok,
        "fk_merges_ok": fk_merges_ok,
        "transitive_merge_clean": transitive_clean,
        "zero_double_count_detections": zero_double_count_det,
        "zero_double_count_frp": zero_double_count_frp,
        "all_geoms_valid_geoparquet": bool(ev11.geometry.is_valid.all()),
        "postgis_v1_1_0_counts": pg_counts,
        "postgis_v1_1_0_all_valid": pg_valid == pg_counts["fire_events"],
        "postgis_v1_1_0_gist_indexes": pg_gist,
        "content_sha256_match_postgis_vs_clean_sqlite": content_sha_match,
    }


if __name__ == "__main__":
    summary, diff_df = compare_datasets(Path("data/platform/derived/v1.0.0"), Path("data/platform/derived/v1.1.0"))
    pilot_summary, _ = compare_datasets(
        Path("data/platform/derived/v1.0.0-multisensor-pilot"),
        Path("data/platform/derived/v1.1.0-multisensor-pilot"),
    )
    diff_df.to_csv(OUT_DIR / "event_level_diff.csv", index=False)
    (OUT_DIR / "v1_0_vs_v1_1_comparison.json").write_text(
        json.dumps({"historical": summary, "multisensor_pilot": pilot_summary}, indent=2, default=str),
        encoding="utf-8",
    )
    integrity = verify_data_integrity()
    (OUT_DIR / "data_integrity_check.json").write_text(json.dumps(integrity, indent=2, default=str), encoding="utf-8")
    print("Saved v1_0_vs_v1_1_comparison.json, event_level_diff.csv, and data_integrity_check.json")
