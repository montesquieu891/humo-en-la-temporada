"""
Independent Audit Step 1: Sampling Representativeness & Statistical Reanalysis
Strictly read-only against production data; writes only to audit/phase_1_3_independent/outputs/.
"""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = Path(__file__).resolve().parents[1] / "outputs"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    margin = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)) / denom
    return (round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4))


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def cluster_spatial_sites(df: pd.DataFrame, radius_km: float = 5.0) -> list[list[str]]:
    """Connected components of events within radius_km."""
    rows = df[["event_id", "centroid_lat", "centroid_lon"]].to_dict("records")
    n = len(rows)
    visited = [False] * n
    comps = []
    for i in range(n):
        if visited[i]:
            continue
        stack = [i]
        visited[i] = True
        comp = []
        while stack:
            u = stack.pop()
            comp.append(rows[u]["event_id"])
            for v in range(n):
                if not visited[v]:
                    if (
                        haversine_km(
                            rows[u]["centroid_lat"],
                            rows[u]["centroid_lon"],
                            rows[v]["centroid_lat"],
                            rows[v]["centroid_lon"],
                        )
                        <= radius_km
                    ):
                        visited[v] = True
                        stack.append(v)
        comps.append(comp)
    return comps


def main() -> None:
    events_df = pd.read_parquet(ROOT / "data/platform/derived/v1.1.1/fire_events.parquet")
    canonical_df = events_df[events_df["lifecycle_status"] != "merged"].copy()
    det_df = pd.read_parquet(ROOT / "data/platform/derived/v1.1.1/detections.parquet")
    links_df = pd.read_parquet(ROOT / "data/platform/derived/v1.1.1/event_detection_links.parquet")

    with open(ROOT / "data/platform/validation/v1_3/benchmark_sample.json", encoding="utf-8") as f:
        sample_list = json.load(f)
    with open(ROOT / "data/platform/validation/v1_3/validation_metrics.json", encoding="utf-8") as f:
        val_metrics = json.load(f)
    with open(ROOT / "data/platform/validation/v1_3/s2_dnbr_evidence.json", encoding="utf-8") as f:
        s2_list = json.load(f)

    sample_ids = {e["event_id"] for e in sample_list}
    canonical_df["in_sample"] = canonical_df["event_id"].isin(sample_ids)

    # 1. Universe vs Sample comparison
    cls_universe = canonical_df["evidence_tier"].value_counts().to_dict()
    cls_sample = canonical_df[canonical_df["in_sample"]]["evidence_tier"].value_counts().to_dict()
    cls_comparison = {}
    for cls, u_cnt in sorted(cls_universe.items()):
        s_cnt = cls_sample.get(cls, 0)
        cls_comparison[cls] = {
            "universe_count": int(u_cnt),
            "universe_pct": round(100.0 * u_cnt / len(canonical_df), 2),
            "sample_count": int(s_cnt),
            "sample_pct": round(100.0 * s_cnt / len(sample_list), 2),
            "sampling_fraction_pct": round(100.0 * s_cnt / u_cnt, 2) if u_cnt else 0.0,
        }

    # Detection count bins
    def det_bin(x: int) -> str:
        if x == 1:
            return "1"
        if x <= 4:
            return "2-4"
        if x <= 9:
            return "5-9"
        return ">=10"

    canonical_df["det_bin"] = canonical_df["detection_count"].apply(det_bin)
    bin_comparison = {}
    for b in ["1", "2-4", "5-9", ">=10"]:
        u_sub = canonical_df[canonical_df["det_bin"] == b]
        s_sub = u_sub[u_sub["in_sample"]]
        bin_comparison[b] = {
            "universe": int(len(u_sub)),
            "sample": int(len(s_sub)),
            "sampling_fraction_pct": round(100.0 * len(s_sub) / len(u_sub), 2) if len(u_sub) else 0.0,
        }

    # Numeric distributions: sample vs unsampled vs universe
    def stats_summary(s: pd.Series) -> dict:
        return {
            "count": int(len(s)),
            "min": round(float(s.min()), 2),
            "p25": round(float(s.quantile(0.25)), 2),
            "median": round(float(s.median()), 2),
            "mean": round(float(s.mean()), 2),
            "p75": round(float(s.quantile(0.75)), 2),
            "max": round(float(s.max()), 2),
        }

    dist_comparison = {}
    for col in ["detection_count", "frp_max_mw", "frp_total_mw", "thermal_envelope_km2", "overpass_count"]:
        if col in canonical_df.columns:
            dist_comparison[col] = {
                "universe": stats_summary(canonical_df[col]),
                "sample": stats_summary(canonical_df[canonical_df["in_sample"]][col]),
                "unsampled": stats_summary(canonical_df[~canonical_df["in_sample"]][col]),
            }

    # Sensor composition in universe vs sample
    merged_links = links_df.merge(
        det_df[["detection_uid", "sensor_family", "processing_tier"]], on="detection_uid", how="left"
    )
    sample_links = merged_links[merged_links["current_event_id"].isin(sample_ids)]
    sensor_universe = merged_links["sensor_family"].value_counts(dropna=False).to_dict()
    sensor_sample = sample_links["sensor_family"].value_counts(dropna=False).to_dict()

    # Spatial clustering of sample (effective independent sites)
    sample_df = canonical_df[canonical_df["in_sample"]].copy()
    comps_5km = cluster_spatial_sites(sample_df, radius_km=5.0)
    comps_10km = cluster_spatial_sites(sample_df, radius_km=10.0)
    multi_event_clusters_5km = [
        {
            "size": len(c),
            "event_ids": c,
            "mean_lat": round(float(sample_df[sample_df["event_id"].isin(c)]["centroid_lat"].mean()), 4),
            "mean_lon": round(float(sample_df[sample_df["event_id"].isin(c)]["centroid_lon"].mean()), 4),
        }
        for c in comps_5km
        if len(c) > 1
    ]

    # Temporal distribution
    canonical_df["year"] = pd.to_datetime(canonical_df["first_seen_utc"]).dt.year
    year_comp = {
        str(y): {
            "universe": int((canonical_df["year"] == y).sum()),
            "sample": int(((canonical_df["year"] == y) & canonical_df["in_sample"]).sum()),
        }
        for y in sorted(canonical_df["year"].unique())
    }

    # 2. Independent recomputation of validation_metrics.json
    # Find the per-event records key in val_metrics
    ev_records = val_metrics.get("events", val_metrics.get("per_event_results", []))
    # Check all keys of val_metrics
    val_keys = list(val_metrics.keys())
    if not ev_records:
        for k, v in val_metrics.items():
            if isinstance(v, list) and v and isinstance(v[0], dict) and "ground_truth_label" in v[0]:
                ev_records = v
                break

    ev_df = pd.DataFrame(ev_records)
    gt_counts = ev_df["final_phenomenon_label"].value_counts().to_dict()
    verifiable_mask = ~ev_df["final_phenomenon_label"].isin(["unverifiable_cloud_occluded", "inconclusive"])
    n_total = len(ev_df)
    n_verif = int(verifiable_mask.sum())
    n_unverif = n_total - n_verif

    # Confusion matrix: HUMO pre_evidence_tier vs final_phenomenon_label
    conf_matrix = defaultdict(Counter)
    for _, r in ev_df.iterrows():
        conf_matrix[r["pre_evidence_tier"]][r["final_phenomenon_label"]] += 1

    # Conditional precision for probable_wildfire + suspected_wildfire
    ps_df = ev_df[ev_df["pre_evidence_tier"].isin(["probable_wildfire", "suspected_wildfire"])]
    ps_verif = ps_df[~ps_df["final_phenomenon_label"].isin(["unverifiable_cloud_occluded", "inconclusive"])]
    ps_tp = int((ps_verif["final_phenomenon_label"] == "wildfire").sum())
    ps_fp = int((ps_verif["final_phenomenon_label"] != "wildfire").sum())
    ps_total_all = len(ps_df)  # includes unverifiable

    # Per-class precision (both verifiable-only and conservative all-in-denominator)
    per_class_metrics = {}
    for cls in sorted(ev_df["pre_evidence_tier"].unique()):
        sub = ev_df[ev_df["pre_evidence_tier"] == cls]
        sub_v = sub[~sub["final_phenomenon_label"].isin(["unverifiable_cloud_occluded", "inconclusive"])]
        wf_v = int((sub_v["final_phenomenon_label"] == "wildfire").sum())
        per_class_metrics[cls] = {
            "total": int(len(sub)),
            "verifiable": int(len(sub_v)),
            "unverifiable": int(len(sub) - len(sub_v)),
            "wildfire": wf_v,
            "landfill_urban": int((sub_v["final_phenomenon_label"] == "landfill_urban").sum()),
            "volcanic": int((sub_v["final_phenomenon_label"] == "volcanic").sum()),
            "wildfire_precision_verifiable": round(wf_v / len(sub_v), 4) if len(sub_v) else None,
            "wildfire_precision_verifiable_ci": list(wilson_ci(wf_v, len(sub_v))) if len(sub_v) else None,
            "wildfire_rate_conservative_all": round(wf_v / len(sub), 4) if len(sub) else None,
            "wildfire_rate_conservative_ci": list(wilson_ci(wf_v, len(sub))) if len(sub) else None,
        }

    # Sensitivity analyses for H1, H2, H3 & conditional precision
    # H1: probable_wildfire with detection_count >= 10
    h1_df = ev_df[(ev_df["pre_evidence_tier"] == "probable_wildfire") & (ev_df["detection_count"] >= 10)]
    h1_wf = int((h1_df["final_phenomenon_label"] == "wildfire").sum())

    # H2: Villarrica volcanic
    h2_df = ev_df[ev_df["pre_evidence_tier"] == "volcanic_or_persistent_source"]
    h2_volc = int((h2_df["final_phenomenon_label"] == "volcanic").sum())

    # H3: small periurban suspected_wildfire (look at stratum == suspected_wildfire)
    h3_df = ev_df[ev_df["stratum"] == "suspected_wildfire"]
    h3_verif = h3_df[~h3_df["final_phenomenon_label"].isin(["unverifiable_cloud_occluded", "inconclusive"])]
    h3_non_wf = int((h3_verif["final_phenomenon_label"] != "wildfire").sum())
    h3_wf = int((h3_verif["final_phenomenon_label"] == "wildfire").sum())

    # Check S2 anomalies in ev_df joined with s2_dnbr_evidence.json
    s2_map = {r["event_id"]: r for r in s2_list}
    s2_joined = []
    for _, r in ev_df.iterrows():
        s2 = s2_map.get(r["event_id"], {})
        s2_joined.append(
            {
                "event_id": r["event_id"],
                "classification": r["pre_evidence_tier"],
                "stratum": r["stratum"],
                "gt": r["final_phenomenon_label"],
                "dnbr_p90": s2.get("dnbr_p90"),
                "dnbr_p95": s2.get("dnbr_p95"),
                "dnbr_bg_median": s2.get("dnbr_bg_median"),
                "s2_burned_area_ha": s2.get("s2_burned_area_ha"),
                "s2_status": s2.get("status"),
            }
        )
    s2_jdf = pd.DataFrame(s2_joined)
    neg_p90_wildfires = s2_jdf[(s2_jdf["gt"] == "wildfire") & (s2_jdf["dnbr_p90"].notna()) & (s2_jdf["dnbr_p90"] <= 0)]
    extreme_p95 = s2_jdf[s2_jdf["dnbr_p95"].notna() & (s2_jdf["dnbr_p95"] > 2.0)]

    # Area ratios check
    ratios = val_metrics.get("envelope_vs_s2_area_ratios", [])
    ratio_vals = [r["ratio_env_to_s2"] for r in ratios if r.get("ratio_env_to_s2") is not None]
    ratio_wildfire_only = [
        r["ratio_env_to_s2"]
        for r in ratios
        if r.get("ratio_env_to_s2") is not None
        and ev_df.set_index("event_id").loc[r["event_id"], "final_phenomenon_label"] == "wildfire"
    ]

    # Site-deduplicated conditional precision (collapsing Bariloche landfill cluster into 1 site)
    bariloche_ids = set(
        sample_df[(sample_df["centroid_lat"].between(-41.25, -41.10)) & (sample_df["centroid_lon"].between(-71.45, -71.25))][
            "event_id"
        ]
    )
    ps_verif_bariloche_collapsed = ps_verif.copy()
    ps_verif_bariloche_collapsed["is_bari"] = ps_verif_bariloche_collapsed["event_id"].isin(bariloche_ids)
    # Keep only 1 Bariloche landfill FP if multiple exist
    bari_fps = ps_verif_bariloche_collapsed[
        ps_verif_bariloche_collapsed["is_bari"] & (ps_verif_bariloche_collapsed["final_phenomenon_label"] == "landfill_urban")
    ]

    output = {
        "universe_summary": {
            "total_rows_fire_events": int(len(events_df)),
            "canonical_events": int(len(canonical_df)),
            "merged_events": int((events_df["lifecycle_status"] == "merged").sum()),
            "total_detections": int(len(det_df)),
            "sample_size": int(len(sample_list)),
            "sample_pct_of_canonical": round(100.0 * len(sample_list) / len(canonical_df), 2),
        },
        "classification_sampling": cls_comparison,
        "detection_bin_sampling": bin_comparison,
        "distribution_comparison": dist_comparison,
        "year_comparison": year_comp,
        "sensor_counts_detections": {
            "universe_links": {str(k): int(v) for k, v in sensor_universe.items()},
            "sample_links": {str(k): int(v) for k, v in sensor_sample.items()},
        },
        "spatial_independence": {
            "effective_sites_5km": len(comps_5km),
            "effective_sites_10km": len(comps_10km),
            "multi_event_clusters_5km": multi_event_clusters_5km,
            "bariloche_cluster_event_ids": sorted(bariloche_ids),
        },
        "recomputed_metrics": {
            "validation_metrics_top_keys": val_keys,
            "total": n_total,
            "verifiable": n_verif,
            "unverifiable": n_unverif,
            "verifiability_rate": round(n_verif / n_total, 4),
            "verifiability_wilson_ci": list(wilson_ci(n_verif, n_total)),
            "ground_truth_counts": {str(k): int(v) for k, v in gt_counts.items()},
            "confusion_matrix": {k: dict(v) for k, v in conf_matrix.items()},
            "probable_plus_suspected": {
                "total": int(ps_total_all),
                "verifiable": int(len(ps_verif)),
                "true_wildfires": ps_tp,
                "false_positives": ps_fp,
                "unverifiable": int(ps_total_all - len(ps_verif)),
                "conditional_precision_verifiable": round(ps_tp / len(ps_verif), 4),
                "conditional_precision_verifiable_ci": list(wilson_ci(ps_tp, len(ps_verif))),
                "conservative_precision_all_unverif_as_fp": round(ps_tp / ps_total_all, 4),
                "conservative_precision_all_ci": list(wilson_ci(ps_tp, ps_total_all)),
                "bariloche_landfill_fps_in_ps": int(len(bari_fps)),
                "site_dedup_precision_1_bari_fp": round(ps_tp / (len(ps_verif) - max(0, len(bari_fps) - 1)), 4)
                if len(bari_fps) > 1
                else round(ps_tp / len(ps_verif), 4),
            },
            "per_class_metrics": per_class_metrics,
            "hypotheses_recomputed": {
                "H1_probable_ge10": {
                    "confirmed": h1_wf,
                    "total": int(len(h1_df)),
                    "rate": round(h1_wf / len(h1_df), 4),
                    "ci": list(wilson_ci(h1_wf, len(h1_df))),
                },
                "H2_villarrica_volcanic": {
                    "volcanic": h2_volc,
                    "total": int(len(h2_df)),
                    "rate": round(h2_volc / len(h2_df), 4),
                    "ci": list(wilson_ci(h2_volc, len(h2_df))),
                    "note": "All 5 events are at the exact same volcano (-39.42S, -71.93W): effective independent site N=1.",
                },
                "H3_suspected_wildfire_actual": {
                    "total_in_stratum": int(len(h3_df)),
                    "verifiable": int(len(h3_verif)),
                    "non_wildfire": h3_non_wf,
                    "wildfire": h3_wf,
                    "reported_rate_in_json": val_metrics["hypotheses"]["H3_small_periurban_non_wildfire_rate"],
                    "actual_non_wildfire_rate_among_verifiable": round(h3_non_wf / len(h3_verif), 4) if len(h3_verif) else None,
                    "actual_non_wildfire_rate_among_total": round(h3_non_wf / len(h3_df), 4) if len(h3_df) else None,
                    "actual_non_wildfire_ci_verifiable": list(wilson_ci(h3_non_wf, len(h3_verif))) if len(h3_verif) else None,
                    "actual_non_wildfire_ci_total": list(wilson_ci(h3_non_wf, len(h3_df))) if len(h3_df) else None,
                },
            },
            "s2_anomalies_in_sample": {
                "wildfires_with_nonpositive_dnbr_p90": neg_p90_wildfires.to_dict("records"),
                "events_with_dnbr_p95_gt_2": extreme_p95.to_dict("records"),
            },
            "envelope_vs_s2_ratios": {
                "count": len(ratio_vals),
                "min": min(ratio_vals) if ratio_vals else None,
                "max": max(ratio_vals) if ratio_vals else None,
                "wildfire_only_count": len(ratio_wildfire_only),
                "wildfire_only_min": min(ratio_wildfire_only) if ratio_wildfire_only else None,
                "wildfire_only_max": max(ratio_wildfire_only) if ratio_wildfire_only else None,
            },
        },
    }

    out_path = OUT_DIR / "sampling_and_stats_audit.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"Wrote {out_path}")
    print("Universe vs Sample:", json.dumps(output["universe_summary"], indent=2))
    print("Probable+Suspected:", json.dumps(output["recomputed_metrics"]["probable_plus_suspected"], indent=2))
    print("H3 mismatch check:", json.dumps(output["recomputed_metrics"]["hypotheses_recomputed"]["H3_suspected_wildfire_actual"], indent=2))
    print("Area ratios:", json.dumps(output["recomputed_metrics"]["envelope_vs_s2_ratios"], indent=2))


if __name__ == "__main__":
    main()
