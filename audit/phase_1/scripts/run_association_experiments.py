"""Audit Script 2: Spatiotemporal Association Experiments (A-J) & Identity/Lineage Stress Tests."""
from __future__ import annotations

import json
import math
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
from pyproj import Transformer
from shapely import transform as shapely_transform, wkt as shapely_wkt

from humo_platform.config import Settings
from humo_platform.engine.associator import associate_detections
from humo_platform.engine.geo import haversine_km
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.pipeline import HumoPipeline

OUT_DIR = Path("audit/phase_1/outputs")
TMP_DIR = Path("audit/phase_1/tmp")
OUT_DIR.mkdir(parents=True, exist_ok=True)
TMP_DIR.mkdir(parents=True, exist_ok=True)

_TO_UTM19S = Transformer.from_crs("EPSG:4326", "EPSG:32719", always_xy=True)


def _det(
    lat: float,
    lon: float,
    dt_str: str,
    hhmm: int,
    sat: str = "N",
    instr: str = "VIIRS",
    prod: str = "VIIRS_SNPP_SP",
    frp: float = 25.0,
    conf: object = "h",
    scan: float = 0.4,
    track: float = 0.4,
    ftype: int | None = 0,
):
    row = {
        "latitude": lat,
        "longitude": lon,
        "acq_date": dt_str,
        "acq_time": hhmm,
        "satellite": sat,
        "instrument": instr,
        "confidence": conf,
        "version": "2",
        "frp": frp,
        "daynight": "N",
        "scan": scan,
        "track": track,
    }
    if instr == "MODIS":
        row["brightness"] = 330.0
        row["bright_t31"] = 290.0
    else:
        row["bright_ti4"] = 335.0
        row["bright_ti5"] = 290.0
    if ftype is not None:
        row["type"] = ftype
    return normalize_firms_dataframe(pd.DataFrame([row]), "audit", "synth.csv", prod)[0]


def exp_a_two_nearby_independent_fires() -> dict:
    # 1 deg lat ~ 111.195 km -> 0.030 deg ~ 3.34 km
    results = {}
    for sep_km in [2.0, 3.0, 3.5, 3.8, 4.5]:
        dlat = sep_km / 111.195
        dets = [
            _det(-42.500, -71.500, "2025-02-20", 430, frp=30.0),
            _det(-42.500 + dlat, -71.500, "2025-02-20", 430, frp=30.0),
            _det(-42.500, -71.500, "2025-02-20", 1730, frp=35.0),
            _det(-42.500 + dlat, -71.500, "2025-02-20", 1730, frp=35.0),
        ]
        res = associate_detections(dets)
        results[f"sep_{sep_km}km"] = {
            "actual_dist_km": round(haversine_km(-42.500, -71.500, -42.500 + dlat, -71.500), 3),
            "events_total": len(res.events),
            "events_canonical": sum(1 for e in res.events if e.canonical_event_id is None),
            "merges": len(res.merges),
        }
    return results


def exp_b_progressive_expansion_and_spatial_magnet() -> dict:
    # Part 1: fire advancing 1.5 km/day for 8 days
    dets_prog = []
    base_dt = datetime(2025, 2, 1, 5, 0, tzinfo=timezone.utc)
    for day in range(8):
        dt = base_dt + timedelta(days=day)
        lat = -42.500 + (day * 1.5) / 111.195
        dets_prog.append(_det(lat, -71.500, dt.strftime("%Y-%m-%d"), int(dt.strftime("%H%M")), frp=40.0))
    res_prog = associate_detections(dets_prog)

    # Part 2: Spatial magnet bug — fire advances 20 km north over 20 days; on Day 21, an UNRELATED ignition
    # starts 3.0 km from Day-1 pixel (17 km from active Day-20 front). Because ev.lats keeps ALL historical points
    # and gap_h uses event-wide ev.last_seen_utc (24h ago!), the new ignition is absorbed into the old event!
    dets_magnet = []
    for day in range(21):
        dt = base_dt + timedelta(days=day)
        lat = -42.500 + (day * 1.0) / 111.195  # 0 to +20 km north
        dets_magnet.append(_det(lat, -71.500, dt.strftime("%Y-%m-%d"), 500, frp=40.0))
    # Unrelated ignition on Day 21, 3.0 km SOUTH of Day-0 pixel (23 km from Day-20 active front)
    dt21 = base_dt + timedelta(days=21)
    lat_unrelated = -42.500 - 3.0 / 111.195
    dets_magnet.append(_det(lat_unrelated, -71.500, dt21.strftime("%Y-%m-%d"), 500, frp=20.0))
    res_magnet = associate_detections(dets_magnet)

    return {
        "progressive_8d_1_5km_per_day": {
            "events_canonical": sum(1 for e in res_prog.events if e.canonical_event_id is None),
            "duration_hours": res_prog.events[0].duration_hours,
        },
        "spatial_magnet_unrelated_ignition_23km_from_active_front": {
            "dist_to_day0_pixel_km": 3.0,
            "dist_to_day20_active_front_km": 23.0,
            "events_canonical": sum(1 for e in res_magnet.events if e.canonical_event_id is None),
            "bug_absorbed_unrelated_fire": sum(1 for e in res_magnet.events if e.canonical_event_id is None) == 1,
        },
    }


def exp_c_intermittent_detections() -> dict:
    d0 = _det(-42.500, -71.500, "2025-02-01", 500, frp=30.0)
    d1 = _det(-42.501, -71.501, "2025-02-01", 1700, frp=30.0)
    # 119.5h after 2025-02-01 17:00 -> 2025-02-06 16:30
    d_1195 = _det(-42.500, -71.500, "2025-02-06", 1630, frp=30.0)
    # 120.5h after 2025-02-01 17:00 -> 2025-02-06 17:30
    d_1205 = _det(-42.500, -71.500, "2025-02-06", 1730, frp=30.0)

    r_within = associate_detections([d0, d1, d_1195])
    r_beyond = associate_detections([d0, d1, d_1205])
    return {
        "gap_119_5h_events_canonical": len(r_within.events),
        "gap_120_5h_events_canonical": len(r_beyond.events),
        "gap_120_5h_tiers": [e.evidence_tier for e in r_beyond.events],
    }


def exp_d_late_arriving_detections() -> dict:
    # Direct associator test + pipeline test
    d_day2 = _det(-42.905, -71.605, "2025-02-21", 430, frp=35.0)
    d_day1 = _det(-42.900, -71.600, "2025-02-20", 430, frp=25.0)
    batch = associate_detections([d_day1, d_day2])

    inc1 = associate_detections([d_day2])
    links1 = {l.detection_uid: l for l in inc1.links}
    meta1 = {e.event_id: (e.event_uuid,) for e in inc1.events}
    inc2 = associate_detections([d_day1, d_day2], existing_links=links1, existing_events_meta=meta1)

    return {
        "batch_event_id": batch.events[0].event_id,
        "inc_day2_first_event_id": inc1.events[0].event_id,
        "inc_after_day1_arrives_event_id": inc2.events[0].event_id,
        "batch_equals_incremental": batch.events[0].event_id == inc2.events[0].event_id,
        "initial_event_id_of_day2_after_late_day1": next(l.initial_event_id for l in inc2.links if l.detection_uid == d_day2.detection_uid),
        "current_event_id_of_day2_after_late_day1": next(l.current_event_id for l in inc2.links if l.detection_uid == d_day2.detection_uid),
        "dangling_initial_event_id_not_in_output_events": (
            next(l.initial_event_id for l in inc2.links if l.detection_uid == d_day2.detection_uid)
            not in {e.event_id for e in inc2.events}
        ),
    }


def exp_e_chaining_and_transitive_merge() -> dict:
    # E1: Single-linkage spatial-temporal chaining across 14 km (4 bridges * 3.5 km, 3 days apart)
    dets_chain = []
    base = datetime(2025, 2, 1, 5, 0, tzinfo=timezone.utc)
    for i in range(5):
        dt = base + timedelta(days=i * 3)
        lat = -42.500 + (i * 3.5) / 111.195
        dets_chain.append(_det(lat, -71.500, dt.strftime("%Y-%m-%d"), 500, frp=25.0))
    res_chain = associate_detections(dets_chain)

    # E2: Transitive merge chain (C -> B at t=12h, then B -> A at t=24h)
    # A at -42.500 (t=0), B at -42.550 (~5.56 km, t=1h), C at -42.600 (~11.1 km from A, ~5.56 km from B, t=2h)
    dA = _det(-42.500, -71.500, "2025-02-01", 400, frp=30.0)
    dB = _det(-42.550, -71.500, "2025-02-01", 500, frp=30.0)
    dC = _det(-42.600, -71.500, "2025-02-01", 600, frp=30.0)
    # Bridge B-C at -42.575 (t=12h) -> merges C into B
    dBC = _det(-42.575, -71.500, "2025-02-01", 1600, frp=30.0)
    # Bridge A-B at -42.525 (t=24h) -> merges B into A
    dAB = _det(-42.525, -71.500, "2025-02-02", 400, frp=30.0)

    res_trans = associate_detections([dA, dB, dC, dBC, dAB])
    ev_map = {e.event_id: e for e in res_trans.events}
    lnk_map = {l.detection_uid: l for l in res_trans.links}

    idA = lnk_map[dA.detection_uid].initial_event_id
    idB = lnk_map[dB.detection_uid].initial_event_id
    idC = lnk_map[dC.detection_uid].initial_event_id

    return {
        "chaining_14km_12days": {
            "total_span_km": 14.0,
            "events_canonical": len(res_chain.events),
            "evidence_tier": res_chain.events[0].evidence_tier,
        },
        "transitive_merge_C_into_B_then_B_into_A": {
            "idA": idA,
            "idB": idB,
            "idC": idC,
            "C_event_canonical_event_id": ev_map[idC].canonical_event_id,
            "C_detection_link_current_event_id": lnk_map[dC.detection_uid].current_event_id,
            "B_event_canonical_event_id": ev_map[idB].canonical_event_id,
            "lineage_inconsistent_C_points_to_B_while_links_point_to_A": (
                ev_map[idC].canonical_event_id == idB and lnk_map[dC.detection_uid].current_event_id == idA
            ),
            "C_event_detection_count": ev_map[idC].detection_count,
            "B_event_detection_count": ev_map[idB].detection_count,
            "A_event_detection_count": ev_map[idA].detection_count,
            "sum_detection_counts_across_all_rows": sum(e.detection_count for e in res_trans.events),
        },
    }


def exp_f_splitting_into_two_fronts() -> dict:
    # Starts at (-42.5, -71.5), splits N and S by 1.5 km/day for 5 days -> ends 15 km apart
    dets = [_det(-42.500, -71.500, "2025-02-01", 500, frp=40.0)]
    base = datetime(2025, 2, 1, 5, 0, tzinfo=timezone.utc)
    for day in range(1, 6):
        dt = base + timedelta(days=day)
        dlat = (day * 1.5) / 111.195
        dets.append(_det(-42.500 + dlat, -71.500, dt.strftime("%Y-%m-%d"), 500, frp=40.0))
        dets.append(_det(-42.500 - dlat, -71.500, dt.strftime("%Y-%m-%d"), 500, frp=40.0))
    res = associate_detections(dets)
    ev = res.events[0]
    poly_utm = shapely_transform(shapely_wkt.loads(ev.thermal_envelope_wkt), lambda c: _TO_UTM19S.transform(c[:, 0], c[:, 1]) and __import__("numpy").column_stack(_TO_UTM19S.transform(c[:, 0], c[:, 1])))
    return {
        "events_canonical": len(res.events),
        "reported_thermal_envelope_km2": ev.thermal_envelope_km2,
        "stored_polygon_utm19s_km2": round(poly_utm.area / 1e6, 4),
        "inflation_ratio": round((poly_utm.area / 1e6) / ev.thermal_envelope_km2, 2),
    }


def exp_g_offnadir_modis_temporary_merge() -> dict:
    # Two fires 4.3 km apart; one gets an off-nadir MODIS detection (scan=2.5, track=1.5 -> rad = 0.5*sqrt(3.75) = 0.968 km -> threshold 4.468 km)
    dlat = 4.3 / 111.195
    f1 = _det(-42.500, -71.500, "2025-02-20", 430, frp=30.0)
    f2_viirs = _det(-42.500 + dlat, -71.500, "2025-02-20", 430, frp=30.0)
    f2_modis_offnadir = _det(
        -42.500 + dlat / 2.0, -71.500, "2025-02-20", 1415,
        sat="Terra", instr="MODIS", prod="MODIS_SP", conf=85, scan=2.5, track=1.5, frp=50.0,
    )
    # Without MODIS off-nadir
    r_viirs_only = associate_detections([f1, f2_viirs])
    # With MODIS off-nadir at midpoint? No, put MODIS at f2's exact location? 4.3 km > 3.5+0.968? 3.5+0.968 = 4.468 km!
    f2_modis_at_f2 = _det(
        -42.500 + dlat, -71.500, "2025-02-20", 1415,
        sat="Terra", instr="MODIS", prod="MODIS_SP", conf=85, scan=2.5, track=1.5, frp=50.0,
    )
    r_with_modis = associate_detections([f1, f2_viirs, f2_modis_at_f2])
    return {
        "fire_separation_km": 4.3,
        "viirs_only_canonical_events": sum(1 for e in r_viirs_only.events if e.canonical_event_id is None),
        "with_offnadir_modis_canonical_events": sum(1 for e in r_with_modis.events if e.canonical_event_id is None),
        "with_offnadir_modis_merges": len(r_with_modis.merges),
        "modis_footprint_radius_km": round(f2_modis_at_f2.footprint_radius_km, 4),
        "effective_assoc_radius_km": round(3.5 + f2_modis_at_f2.footprint_radius_km, 4),
    }


def exp_h_sensor_switching() -> dict:
    # H1: S-NPP & NOAA-20 in same 10-min bucket (0532 & 0537) -> collapsed to 1 overpass
    d_snpp = _det(-42.500, -71.500, "2025-02-20", 532, sat="N", prod="VIIRS_SNPP_SP")
    d_n20 = _det(-42.501, -71.501, "2025-02-20", 537, sat="N20", prod="VIIRS_NOAA20_SP")
    r_h1 = associate_detections([d_snpp, d_n20])

    # H2: S-NPP + NOAA-20 across different passes -> sensor_count==2, yet multi_sensor_corroborated ABSENT
    d_n20_later = _det(-42.501, -71.501, "2025-02-20", 615, sat="N20", prod="VIIRS_NOAA20_SP")
    r_h2 = associate_detections([d_snpp, d_n20_later])

    # H3: MODIS type=2 inside active VIIRS fire -> separate static_or_volcanic event
    d_modis_t2 = _det(-42.500, -71.500, "2025-02-20", 1415, sat="Terra", instr="MODIS", prod="MODIS_SP", conf=85, scan=1.0, track=1.0, ftype=2)
    r_h3 = associate_detections([d_snpp, d_n20_later, d_modis_t2])

    return {
        "h1_same_10min_bucket_snpp_and_n20_overpass_count": r_h1.events[0].overpass_count,
        "h1_evidence_tier": r_h1.events[0].evidence_tier,
        "h2_snpp_plus_n20_sensor_count": r_h2.events[0].sensor_count,
        "h2_uncertainty_flags": json.loads(r_h2.events[0].uncertainty_flags_json),
        "h2_missing_multi_sensor_corroborated_flag": "multi_sensor_corroborated" not in json.loads(r_h2.events[0].uncertainty_flags_json),
        "h3_viirs_plus_modis_type2_events_count": len(r_h3.events),
        "h3_event_tiers": [e.evidence_tier for e in r_h3.events],
    }


def exp_i_temporal_window_boundaries() -> dict:
    # I1: Single satellite pass 1 minute apart crossing 10-min boundary (05:39 and 05:40)
    d1 = _det(-42.500, -71.500, "2025-02-20", 539, frp=5.0, conf="n")
    d2 = _det(-42.503, -71.500, "2025-02-20", 540, frp=5.0, conf="n")
    r_i1 = associate_detections([d1, d2])

    # I2: Single pass crossing UTC midnight (23:59 and 00:00)
    m1 = _det(-42.500, -71.500, "2025-02-20", 2359, frp=5.0, conf="n")
    m2 = _det(-42.503, -71.500, "2025-02-21", 0, frp=5.0, conf="n")
    r_i2 = associate_detections([m1, m2])

    return {
        "i1_single_pass_0539_0540_overpass_count": r_i1.events[0].overpass_count,
        "i1_single_pass_0539_0540_evidence_tier": r_i1.events[0].evidence_tier,
        "i2_single_pass_utc_midnight_overpass_count": r_i2.events[0].overpass_count,
        "i2_single_pass_utc_midnight_evidence_tier": r_i2.events[0].evidence_tier,
    }


def exp_j_geographic_boundaries_and_antimeridian() -> dict:
    # J1: Antimeridian test (179.99 E and -179.99 W, 2.1 km apart at -17 deg lat)
    a1 = _det(-17.000, 179.990, "2025-02-20", 430, frp=30.0)
    a2 = _det(-17.000, -179.990, "2025-02-20", 1730, frp=30.0)
    r_anti = associate_detections([a1, a2])
    ev_anti = r_anti.events[0]

    return {
        "antimeridian_haversine_km": round(haversine_km(-17.0, 179.99, -17.0, -179.99), 3),
        "antimeridian_events_count": len(r_anti.events),
        "antimeridian_centroid_lon_arithmetic_mean": ev_anti.centroid_lon,
        "antimeridian_reported_km2": ev_anti.thermal_envelope_km2,
    }


def exp_merged_explain_event_check() -> dict:
    # Check explain_event on a merged child event in an isolated DB or via v1.0.0
    mrg = pd.read_parquet("data/platform/derived/v1.0.0/event_merges.parquet")
    ev = pd.read_parquet("data/platform/derived/v1.0.0/fire_events.parquet")
    lnk = pd.read_parquet("data/platform/derived/v1.0.0/event_detection_links.parquet")

    sum_all_158_det = int(ev["detection_count"].sum())
    sum_canon_140_det = int(ev[ev["lifecycle_status"] != "merged"]["detection_count"].sum())
    sum_all_158_frp = round(float(ev["frp_total_mw"].sum()), 2)
    sum_canon_140_frp = round(float(ev[ev["lifecycle_status"] != "merged"]["frp_total_mw"].sum()), 2)

    sample_merged_id = "EVT-20260126-4268S-7141W-5cbd6df5"
    links_for_merged = lnk[lnk["current_event_id"] == sample_merged_id]
    ev_row = ev[ev["event_id"] == sample_merged_id].iloc[0]

    return {
        "sum_detection_count_all_158_rows": sum_all_158_det,
        "sum_detection_count_140_canonical": sum_canon_140_det,
        "double_counted_detections_in_fire_events_table": sum_all_158_det - sum_canon_140_det,
        "sum_frp_all_158_rows": sum_all_158_frp,
        "sum_frp_140_canonical": sum_canon_140_frp,
        "double_counted_frp_mw": round(sum_all_158_frp - sum_canon_140_frp, 2),
        "sample_merged_event_id": sample_merged_id,
        "sample_merged_event_stored_detection_count": int(ev_row["detection_count"]),
        "sample_merged_event_links_with_current_event_id": int(len(links_for_merged)),
    }


if __name__ == "__main__":
    results = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "exp_a_two_nearby_fires": exp_a_two_nearby_independent_fires(),
        "exp_b_progressive_and_spatial_magnet": exp_b_progressive_expansion_and_spatial_magnet(),
        "exp_c_intermittent_120h_boundary": exp_c_intermittent_detections(),
        "exp_d_late_arriving_detections": exp_d_late_arriving_detections(),
        "exp_e_chaining_and_transitive_merge": exp_e_chaining_and_transitive_merge(),
        "exp_f_splitting_fronts_convex_hull": exp_f_splitting_into_two_fronts(),
        "exp_g_offnadir_modis_temporary_merge": exp_g_offnadir_modis_temporary_merge(),
        "exp_h_sensor_switching": exp_h_sensor_switching(),
        "exp_i_temporal_window_boundaries": exp_i_temporal_window_boundaries(),
        "exp_j_antimeridian": exp_j_geographic_boundaries_and_antimeridian(),
        "merged_event_double_counting_and_explain": exp_merged_explain_event_check(),
    }
    (OUT_DIR / "association_experiments.json").write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    print("Saved association_experiments.json")
