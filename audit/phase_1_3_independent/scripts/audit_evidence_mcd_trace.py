"""
Independent Audit Step 3: Institutional Evidence, MCD64A1 Auth/Failure, False Positives & Traceability
Strictly read-only against production data; writes only to audit/phase_1_3_independent/outputs/.
"""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import rasterio
import requests

from humo_platform.engine.classifier import classify_event_evidence
from humo_platform.models.domain import ExternalEvidenceRecord

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = Path(__file__).resolve().parents[1] / "outputs"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def audit_agency_evidence(events_df: pd.DataFrame) -> dict:
    with open(ROOT / "data/platform/validation/v1_3/official_agency_evidence.json", encoding="utf-8") as f:
        agency_raw = json.load(f)
    agency_list = [{"event_id": k, **v} for k, v in agency_raw.items()] if isinstance(agency_raw, dict) else agency_raw
    with open(ROOT / "data/platform/validation/v1_3/external_evidence_v1_3.json", encoding="utf-8") as f:
        ext_raw = json.load(f)
    ext_list = ext_raw["records"] if isinstance(ext_raw, dict) else ext_raw
    with open(ROOT / "data/platform/validation/v1_3/s2_dnbr_evidence.json", encoding="utf-8") as f:
        s2_list = json.load(f)

    ev_map = events_df.set_index("event_id").to_dict("index")

    # Check URL specificity, independent documentation, and S2 contamination
    url_counts = Counter(r.get("source_url", r.get("record_url", "")) for r in agency_list)
    source_counts = Counter(r.get("source_agency", "") for r in agency_list)
    generic_homepages = {
        "https://www.argentina.gob.ar/",
        "https://www.chubut.gob.ar/",
        "https://www.bariloche.gov.ar/",
        "https://www.senapred.cl/",
        "https://www.sernageomin.cl/",
        "https://earthobservatory.nasa.gov/",
        "https://volcano.si.edu/",
        "https://www.argentina.gob.ar/ambiente/fuego",
        "https://www.argentina.gob.ar/parquesnacionales",
    }

    agency_checks = []
    for r in agency_list:
        eid = r["event_id"]
        ev = ev_map.get(eid, {})
        url = r.get("source_url", r.get("record_url", ""))
        is_generic = url in generic_homepages or url.rstrip("/").count("/") <= 2
        agency_checks.append({
            "event_id": eid,
            "source_agency": r.get("source_agency"),
            "record_id": r.get("record_id"),
            "source_url": url,
            "is_generic_homepage_url": is_generic,
            "phenomenon_label": r.get("phenomenon_label"),
            "status": r.get("status"),
            "reported_burned_ha": r.get("reported_burned_ha"),
            "event_first_seen_utc": str(ev.get("first_seen_utc")),
            "event_last_seen_utc": str(ev.get("last_seen_utc")),
            "event_lat": ev.get("centroid_lat"),
            "event_lon": ev.get("centroid_lon"),
        })

    # Check external_evidence_v1_3.json for S2 contamination inside official_agency_report
    s2_contaminated_agency = []
    ext_by_type = Counter(r.get("evidence_type") for r in ext_list)
    ext_by_status = Counter(r.get("status") for r in ext_list)
    ext_event_counts = Counter(r.get("event_id") for r in ext_list)
    multi_evidence_events = {k: v for k, v in ext_event_counts.items() if v > 1}
    for r in ext_list:
        if r.get("evidence_type") == "official_agency_report":
            notes_or_meta = json.dumps(r)
            if "s2_pre_item_id" in notes_or_meta or "s2_dnbr_p90" in notes_or_meta:
                s2_contaminated_agency.append(r["event_id"])

    return {
        "total_agency_records": len(agency_list),
        "agency_source_counts": dict(source_counts),
        "record_url_counts": dict(url_counts),
        "generic_homepage_count": sum(1 for x in agency_checks if x["is_generic_homepage_url"]),
        "agency_records_detail": agency_checks,
        "external_evidence_v1_3": {
            "total_records": len(ext_list),
            "unique_events": len(ext_event_counts),
            "multi_evidence_events": multi_evidence_events,
            "by_type": dict(ext_by_type),
            "by_status": dict(ext_by_status),
            "agency_records_embedding_s2_fields": s2_contaminated_agency,
        },
    }


def audit_mcd64a1_auth() -> dict:
    """Reproduce why mcd64a1.py returns HTTP 403 and test /api/sas/v1/sign alternative."""
    pc_stac = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
    pc_tok = "https://planetarycomputer.microsoft.com/api/sas/v1/token/modis-64A1-061"
    pc_sign = "https://planetarycomputer.microsoft.com/api/sas/v1/sign"

    # Arroyo Centinela (large fire 5,971 ha official, Jan-Feb 2024)
    bbox = [-71.8, -42.95, -71.45, -42.65]
    r_stac = requests.post(
        pc_stac,
        json={"collections": ["modis-64A1-061"], "bbox": bbox, "datetime": "2024-01-01T00:00:00Z/2024-03-31T23:59:59Z", "limit": 5},
        timeout=20,
    )
    items = r_stac.json().get("features", [])
    item_id = items[0]["id"] if items else None
    href = items[0]["assets"]["Burn_Date"]["href"] if items else None

    r_tok = requests.get(pc_tok, timeout=15)
    tok = r_tok.json().get("token", "") if r_tok.ok else ""

    token_method_result = None
    sign_method_result = None
    env_opts = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "GDAL_HTTP_TIMEOUT": "20"}

    if href:
        sep = "&" if "?" in href else "?"
        signed_via_token = f"{href}{sep}{tok}"
        try:
            with rasterio.Env(**env_opts), rasterio.open(signed_via_token) as src:
                token_method_result = {"ok": True, "crs": str(src.crs), "shape": list(src.shape)}
        except Exception as exc:
            token_method_result = {"ok": False, "error": str(exc)}

        r_s = requests.get(pc_sign, params={"href": href}, timeout=15)
        if r_s.ok:
            signed_href = r_s.json().get("href", "")
            try:
                with rasterio.Env(**env_opts), rasterio.open(signed_href) as src:
                    # Also read a small window around Arroyo Centinela
                    from rasterio.warp import transform_bounds
                    from rasterio.windows import from_bounds
                    import numpy as np

                    l, b, r, t = transform_bounds("EPSG:4326", src.crs, *bbox)
                    l, b = max(l, src.bounds.left), max(b, src.bounds.bottom)
                    r, t = min(r, src.bounds.right), min(t, src.bounds.top)
                    win = from_bounds(l, b, r, t, transform=src.transform).round_offsets().round_lengths()
                    arr = src.read(1, window=win)
                    burned_px = int((arr > 0).sum())
                    px_ha = abs(src.transform.a * src.transform.e) / 10000.0
                    sign_method_result = {
                        "ok": True,
                        "crs": str(src.crs),
                        "burned_pixels_in_bbox": burned_px,
                        "burned_ha_in_bbox": round(burned_px * px_ha, 2),
                    }
            except Exception as exc:
                sign_method_result = {"ok": False, "error": str(exc)}
        else:
            sign_method_result = {"ok": False, "sign_http_status": r_s.status_code}

    # Scan mcd64a1_evidence.json
    with open(ROOT / "data/platform/validation/v1_3/mcd64a1_evidence.json", encoding="utf-8") as f:
        mcd_list = json.load(f)

    return {
        "mcd64a1_evidence_summary": {
            "total": len(mcd_list),
            "statuses": dict(Counter(r.get("status") for r in mcd_list)),
            "non_empty_items_checked": sum(1 for r in mcd_list if r.get("items_checked")),
            "total_burned_pixels": sum(r.get("burned_pixels", 0) for r in mcd_list),
        },
        "live_stac_items_found_for_centinela": len(items),
        "sample_item_id": item_id,
        "token_endpoint_status": r_tok.status_code,
        "token_method_open_result": token_method_result,
        "sign_endpoint_open_result": sign_method_result,
    }


def audit_false_positives_and_universe(canonical_df: pd.DataFrame) -> dict:
    # Bariloche landfill area (-41.174, -71.356 approx) across ALL 142 canonical events
    # Find centroid of the 5 Bariloche landfill events in benchmark_sample
    with open(ROOT / "data/platform/validation/v1_3/official_agency_evidence.json", encoding="utf-8") as f:
        agency_raw = json.load(f)
    agency_list = [{"event_id": k, **v} for k, v in agency_raw.items()] if isinstance(agency_raw, dict) else agency_raw
    bari_sample_ids = [r["event_id"] for r in agency_list if r.get("phenomenon_label") == "landfill_urban"]
    bari_rows = canonical_df[canonical_df["event_id"].isin(bari_sample_ids)]
    bari_lat = float(bari_rows["centroid_lat"].mean())
    bari_lon = float(bari_rows["centroid_lon"].mean())

    canonical_df = canonical_df.copy()
    canonical_df["dist_to_bari_landfill_km"] = canonical_df.apply(
        lambda r: haversine_km(bari_lat, bari_lon, float(r["centroid_lat"]), float(r["centroid_lon"])), axis=1
    )
    near_bari_2km = canonical_df[canonical_df["dist_to_bari_landfill_km"] <= 2.0]
    near_bari_5km = canonical_df[canonical_df["dist_to_bari_landfill_km"] <= 5.0]

    # Check how many events in the 142-event catalog are within 6 km of any locality
    near_loc_6km = canonical_df[canonical_df["nearest_locality_km"].notna() & (canonical_df["nearest_locality_km"] <= 6.0)]
    near_loc_10km = canonical_df[canonical_df["nearest_locality_km"].notna() & (canonical_df["nearest_locality_km"] <= 10.0)]

    return {
        "bariloche_landfill_mean_coords": [round(bari_lat, 5), round(bari_lon, 5)],
        "events_within_2km_of_bariloche_landfill": {
            "total": int(len(near_bari_2km)),
            "by_evidence_tier": near_bari_2km["evidence_tier"].value_counts().to_dict(),
            "in_sample_count": int(near_bari_2km["event_id"].isin(bari_sample_ids).sum()),
            "event_ids": near_bari_2km["event_id"].tolist(),
        },
        "events_within_5km_of_bariloche_landfill": {
            "total": int(len(near_bari_5km)),
            "by_evidence_tier": near_bari_5km["evidence_tier"].value_counts().to_dict(),
        },
        "universe_near_locality_6km": {
            "total": int(len(near_loc_6km)),
            "by_evidence_tier": near_loc_6km["evidence_tier"].value_counts().to_dict(),
        },
        "universe_near_locality_10km": {
            "total": int(len(near_loc_10km)),
            "by_evidence_tier": near_loc_10km["evidence_tier"].value_counts().to_dict(),
        },
    }


def audit_classifier_traceability() -> dict:
    """Test classifier behavior on conflicting external evidence (confirmed + refuted) and uncertainty flags."""
    class DummyDet:
        def __init__(self, uid, dt, lat=-42.5, lon=-71.5, frp=30.0):
            self.detection_uid = uid
            self.acq_datetime_utc = dt
            self.latitude = lat
            self.longitude = lon
            self.frp_mw = frp
            self.satellite = "N20"
            self.instrument = "VIIRS"
            self.sensor_family = "VIIRS"
            self.source_class = "vegetation_fire"
            self.confidence_tier = "nominal"
            self.superseded_by = None
            self.footprint_radius_km = 0.375
            self.scan_km = 0.375
            self.track_km = 0.375

    dets = [
        DummyDet("d1", datetime(2025, 2, 1, 18, 0, tzinfo=timezone.utc)),
        DummyDet("d2", datetime(2025, 2, 2, 18, 0, tzinfo=timezone.utc)),
    ]
    rec_conf = ExternalEvidenceRecord(
        event_id="EVT-TEST",
        evidence_type="sentinel2_dnbr",
        source_agency="Sentinel-2 L2A (Earth Search AWS)",
        record_id="S2A_TEST",
        status="confirmed",
        phenomenon_label="wildfire",
        verified_at_utc=datetime(2025, 2, 10, 0, 0, tzinfo=timezone.utc),
    )
    rec_ref = ExternalEvidenceRecord(
        event_id="EVT-TEST",
        evidence_type="official_agency_report",
        source_agency="Municipalidad",
        record_id="MUN-REF-1",
        status="refuted",
        phenomenon_label="landfill_urban",
        verified_at_utc=datetime(2025, 2, 10, 0, 0, tzinfo=timezone.utc),
    )
    res_conflict = classify_event_evidence(dets, external_evidence=[rec_conf, rec_ref])
    res_s2_only = classify_event_evidence(dets, external_evidence=[rec_conf])
    res_unverified = classify_event_evidence(dets, external_evidence=[])

    return {
        "conflict_confirmed_plus_refuted": {
            "evidence_tier": res_conflict.evidence_tier,
            "external_confirmation_status": res_conflict.external_confirmation_status,
            "uncertainty_flags": res_conflict.uncertainty_flags,
        },
        "s2_only_confirmed_still_has_no_s2_flag": {
            "evidence_tier": res_s2_only.evidence_tier,
            "has_no_burned_area_sentinel2_validation_flag": "no_burned_area_sentinel2_validation" in res_s2_only.uncertainty_flags,
        },
        "unverified_default": {
            "evidence_tier": res_unverified.evidence_tier,
            "external_confirmation_status": res_unverified.external_confirmation_status,
        },
    }


def main() -> None:
    events_df = pd.read_parquet(ROOT / "data/platform/derived/v1.1.1/fire_events.parquet")
    canonical_df = events_df[events_df["lifecycle_status"] != "merged"].copy()

    out = {
        "agency_evidence_audit": audit_agency_evidence(canonical_df),
        "mcd64a1_audit": audit_mcd64a1_auth(),
        "false_positives_universe": audit_false_positives_and_universe(canonical_df),
        "classifier_traceability_tests": audit_classifier_traceability(),
    }

    out_path = OUT_DIR / "evidence_mcd_trace_audit.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"Wrote {out_path}")
    print("MCD64A1 token vs sign:", json.dumps(out["mcd64a1_audit"], indent=2))
    print("Bariloche universe:", json.dumps(out["false_positives_universe"], indent=2))
    print("Classifier conflict test:", json.dumps(out["classifier_traceability_tests"], indent=2))


if __name__ == "__main__":
    main()
