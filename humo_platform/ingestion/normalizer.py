"""Normalization of heterogeneous FIRMS VIIRS and MODIS detections."""
from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import datetime, timedelta, timezone
from typing import Optional

import pandas as pd

from humo_platform.models.domain import ConfidenceTier, DetectionRecord, ProcessingTier, SourceClass

_SOURCE_PRODUCT_DEFAULTS = {
    "N": "VIIRS_SNPP",
    "SNPP": "VIIRS_SNPP",
    "N20": "VIIRS_NOAA20",
    "NOAA-20": "VIIRS_NOAA20",
    "N21": "VIIRS_NOAA21",
    "NOAA-21": "VIIRS_NOAA21",
    "T": "MODIS_TERRA",
    "TERRA": "MODIS_TERRA",
    "A": "MODIS_AQUA",
    "AQUA": "MODIS_AQUA",
}

_SATELLITE_ALIASES = {
    "N": "SNPP",
    "SNPP": "SNPP",
    "S-NPP": "SNPP",
    "SUOMI-NPP": "SNPP",
    "NPP": "SNPP",
    "1": "NOAA-20",  # FIRMS VIIRS 375 m attribute table: "N = Suomi NPP, 1 = NOAA-20 (designated JPSS-1)"
    "N20": "NOAA-20",
    "NOAA-20": "NOAA-20",
    "NOAA20": "NOAA-20",
    "J1": "NOAA-20",
    "N21": "NOAA-21",
    "NOAA-21": "NOAA-21",
    "NOAA21": "NOAA-21",
    "J2": "NOAA-21",
    "T": "TERRA",
    "TERRA": "TERRA",
    "A": "AQUA",
    "AQUA": "AQUA",
}


def canonicalize_satellite(raw_sat: object) -> str:
    s = str(raw_sat).strip().upper()
    key = re.sub(r"[\s_]+", "-", s.removesuffix(".0"))
    return _SATELLITE_ALIASES.get(key, s)


def legacy_uid(rec: DetectionRecord) -> Optional[str]:
    """Identifier that versions before 1.3.3 gave to the same row, when they read satellite code 1 as Suomi NPP."""
    if rec.satellite != "NOAA-20" or json.loads(rec.raw_metadata_json).get("satellite_raw", "").removesuffix(".0") != "1":
        return None
    return compute_detection_uid("SNPP", rec.instrument, rec.processing_tier, rec.acq_date, rec.acq_time_hhmm, rec.latitude, rec.longitude)


def reread_satellite(d: DetectionRecord) -> Optional[DetectionRecord]:
    """The stored row with its satellite corrected, if a version before 1.3.3 read code 1 as Suomi NPP; None if it is right."""
    if d.satellite != "SNPP" or json.loads(d.raw_metadata_json).get("satellite_raw", "").removesuffix(".0") != "1":
        return None
    return d.model_copy(update={"satellite": "NOAA-20", "source_product": d.source_product.replace("SNPP", "NOAA20")})


def normalize_confidence(raw_val: object, sensor_family: str = "VIIRS") -> tuple[str, ConfidenceTier]:
    """
    Normalize FIRMS confidence by sensor specification:
    - VIIRS: categorical l/n/h
    - MODIS (Collection 6.1): numeric 0-29 (low), 30-79 (nominal), 80-100 (high)
    """
    s = str(raw_val).strip().lower()
    if s in {"h", "high"}:
        return str(raw_val), "high"
    if s in {"n", "nominal"}:
        return str(raw_val), "nominal"
    if s in {"l", "low"}:
        return str(raw_val), "low"
    try:
        num = float(s)
        if not 0.0 <= num <= 100.0:
            return str(raw_val), "unknown"
        if num >= 80.0:
            return str(raw_val), "high"
        nominal_min = 30.0 if sensor_family.upper() == "MODIS" else 50.0
        if num >= nominal_min:
            return str(raw_val), "nominal"
        return str(raw_val), "low"
    except ValueError:
        return str(raw_val), "unknown"  # a code that is not understood is not a statement of low confidence


def normalize_source_class(firms_type: Optional[int]) -> SourceClass:
    if firms_type is None:
        return "unknown_nrt"
    mapping: dict[int, SourceClass] = {
        0: "presumed_vegetation",
        1: "active_volcano",
        2: "other_static",
        3: "offshore_water",
    }
    return mapping.get(firms_type, "unknown_nrt")


def infer_processing_tier(source_product: str) -> ProcessingTier:
    return "NRT" if "NRT" in source_product.upper() else "SP"


def infer_sensor_family(instrument: str, source_product: str) -> str:
    txt = f"{instrument} {source_product}".upper()
    if "MODIS" in txt:
        return "MODIS"
    return "VIIRS"


def compute_detection_uid(
    satellite: str,
    instrument: str,
    processing_tier: str,
    acq_date: str,
    acq_time_hhmm: str,
    latitude: float,
    longitude: float,
) -> str:
    sat_canon = canonicalize_satellite(satellite)
    key = (
        f"{sat_canon}|{instrument.strip().upper()}|{processing_tier.upper()}|"
        f"{acq_date.strip()}|{acq_time_hhmm.strip()}|{latitude:.5f}|{longitude:.5f}"
    )
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]


def _measure(value: object, low: float, high: float) -> tuple[Optional[float], bool]:
    """(value, discarded). A missing, infinite or impossible number is absent: it is never turned into a measurement."""
    if value is None or pd.isna(value):
        return None, False
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None, True
    return (x, False) if low <= x <= high and math.isfinite(x) else (None, True)


def _record(row: dict, run_id: str, raw_file_or_url: str, source_product: Optional[str], local_tz_offset_hours: int, now_utc: datetime) -> DetectionRecord:
    lat = float(row["latitude"])
    lon = float(row["longitude"])
    acq_date = str(row["acq_date"]).strip()
    acq_time_hhmm = str(int(float(row["acq_time"]))).zfill(4)
    acq_dt_utc = datetime.strptime(f"{acq_date} {acq_time_hhmm}", "%Y-%m-%d %H%M").replace(tzinfo=timezone.utc)
    if acq_dt_utc > now_utc + timedelta(days=1):
        raise ValueError(f"acquisition date in the future: {acq_date}")
    acq_dt_local = (acq_dt_utc + timedelta(hours=local_tz_offset_hours)).strftime("%Y-%m-%dT%H:%M:%S")

    sat_raw = str(row.get("satellite", "UNKNOWN")).strip()
    sat = canonicalize_satellite(sat_raw)
    instr = str(row.get("instrument", "VIIRS")).strip().upper()

    prod = source_product
    if not prod:
        base = _SOURCE_PRODUCT_DEFAULTS.get(sat_raw.upper(), _SOURCE_PRODUCT_DEFAULTS.get(sat, f"{instr}_{sat}".upper()))
        ver = str(row.get("version", ""))
        tier_guess = "NRT" if "NRT" in ver.upper() or "type" not in row or pd.isna(row.get("type")) else "SP"
        prod = f"{base}_{tier_guess}"

    tier = infer_processing_tier(prod)
    sensor_family = infer_sensor_family(instr, prod)

    # Brightness temperatures differ between VIIRS (bright_ti4/bright_ti5) and MODIS (brightness/bright_t31)
    has_ti4 = pd.notna(row.get("bright_ti4"))
    b_prim = row.get("bright_ti4") if has_ti4 else row.get("brightness")
    b_sec = row.get("bright_ti5") if pd.notna(row.get("bright_ti5")) else row.get("bright_t31")
    bright_primary_k = float(b_prim) if b_prim is not None and pd.notna(b_prim) else None
    bright_secondary_k = float(b_sec) if b_sec is not None and pd.notna(b_sec) else None

    # Limits: the widest pixel edge is about 4.8 km (MODIS); no FIRMS fire reaches 100,000 MW in one pixel.
    limits = {"frp": (0.0, 1e5), "scan": (1e-3, 10.0), "track": (1e-3, 10.0)}
    measured = {k: _measure(row.get(k), *lim) for k, lim in limits.items()}
    frp_mw, scan_km, track_km = (measured[k][0] for k in limits)
    discarded = {k: str(row.get(k)) for k, (_, bad) in measured.items() if bad}

    # Equal-area circle radius: pi * r^2 == scan_km * track_km
    if scan_km and track_km and scan_km > 0 and track_km > 0:
        footprint_radius_km = math.sqrt((scan_km * track_km) / math.pi)
    else:
        footprint_radius_km = math.sqrt((1.0 * 1.0) / math.pi) if sensor_family == "MODIS" else math.sqrt((0.375 * 0.375) / math.pi)

    conf_raw, conf_tier = normalize_confidence(row.get("confidence"), sensor_family=sensor_family)

    raw_type = row.get("type")
    firms_type = int(raw_type) if raw_type is not None and pd.notna(raw_type) else None
    source_class = normalize_source_class(firms_type)

    uid = compute_detection_uid(sat, instr, tier, acq_date, acq_time_hhmm, lat, lon)
    meta = {
        "version": str(row.get("version", "")),
        "raw_source_product": prod,
        "satellite_raw": sat_raw,
        "nominal_resolution_km": 1.0 if sensor_family == "MODIS" else 0.375,
        "brightness_primary_band": "VIIRS_I4" if has_ti4 else "MODIS_B21_22",
        "brightness_secondary_band": "VIIRS_I5" if pd.notna(row.get("bright_ti5")) else "MODIS_B31",
    }
    if discarded:
        meta["discarded_values"] = discarded

    return (
        DetectionRecord(
            detection_uid=uid,
            run_id=run_id,
            source_product=prod,
            sensor_family=sensor_family,
            satellite=sat,
            instrument=instr,
            processing_tier=tier,
            version=str(row.get("version", "")),
            latitude=lat,
            longitude=lon,
            acq_date=acq_date,
            acq_time_hhmm=acq_time_hhmm,
            acq_datetime_utc=acq_dt_utc,
            acq_datetime_local=acq_dt_local,
            brightness_primary_k=bright_primary_k,
            brightness_secondary_k=bright_secondary_k,
            frp_mw=frp_mw,
            scan_km=scan_km,
            track_km=track_km,
            footprint_radius_km=footprint_radius_km,
            daynight=str(row.get("daynight", "U")).strip(),
            confidence_raw=conf_raw,
            confidence_tier=conf_tier,
            firms_type=firms_type,
            source_class=source_class,
            superseded_by=None,
            raw_file_or_url=raw_file_or_url,
            raw_metadata_json=json.dumps(meta),
            ingested_at_utc=now_utc,
        )
    )


def normalize_firms_dataframe(
    df: pd.DataFrame,
    run_id: str,
    raw_file_or_url: str,
    source_product: Optional[str] = None,
    local_tz_offset_hours: int = -3,
    rejected: Optional[list[str]] = None,
) -> list[DetectionRecord]:
    """Convert raw FIRMS CSV DataFrame (VIIRS or MODIS, SP or NRT) into validated DetectionRecords.

    A row without a usable place or date raises ValueError. With `rejected`, the row is described there and the others go on.
    """
    if df.empty:
        return []

    now_utc = datetime.now(timezone.utc)
    records: list[DetectionRecord] = []

    for i, row in enumerate(df.to_dict(orient="records"), start=1):
        try:
            records.append(_record(row, run_id, raw_file_or_url, source_product, local_tz_offset_hours, now_utc))
        except (KeyError, OverflowError, TypeError, ValueError) as exc:
            if rejected is None:
                exc.add_note(f"row {i}")
                raise
            rejected.append(f"row {i}: {str(exc).splitlines()[0][:120]}")
    return records
