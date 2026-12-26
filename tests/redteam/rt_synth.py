"""Synthetic fixtures for the red-team tests. Every detection, date, document and event here is INVENTED."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd

from humo_platform.config import Settings
from humo_platform.engine.associator import associate_detections
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.models.domain import ExternalEvidenceRecord
from humo_platform.pipeline import HumoPipeline

UTC = timezone.utc
T0 = datetime(2014, 1, 10, 5, 0, tzinfo=UTC)  # invented; inside the allowed 2012-2022 window
LAT, LON = -42.300, -71.300  # open terrain, away from catalogued volcanoes
KM = 1 / 111.195  # degrees of latitude per km


def row(north_km=0.0, hours=0.0, east_km=0.0, lat=LAT, lon=LON, sat="N", conf="n", typ=0, frp=10.0, version="2", instrument="VIIRS", **extra) -> dict:
    t = T0 + timedelta(hours=hours)
    r = {"latitude": round(lat + north_km * KM, 5), "longitude": round(lon + east_km * KM / 0.74, 5), "bright_ti4": 330.0, "bright_ti5": 290.0,
         "scan": 0.4, "track": 0.4, "acq_date": t.strftime("%Y-%m-%d"), "acq_time": int(t.strftime("%H%M")), "satellite": sat,
         "instrument": instrument, "confidence": conf, "version": version, "frp": frp, "daynight": "N", "type": typ}
    r.update(extra)
    return {k: v for k, v in r.items() if v is not ...}


def dets(rows, product="VIIRS_SNPP_SP"):
    return normalize_firms_dataframe(pd.DataFrame(rows), run_id="rt", raw_file_or_url="synthetic", source_product=product)


def events(rows, product="VIIRS_SNPP_SP", **kw):
    return associate_detections(dets(rows, product), **kw)


def canonical(out):
    return [e for e in out.events if e.lifecycle_status != "merged"]


def pipeline(tmp_path, name="rt.db", **kw) -> HumoPipeline:
    return HumoPipeline(Settings(database_url=f"sqlite:///{(tmp_path / name).as_posix()}", data_dir=tmp_path / "data", firms_key=None, **kw))


def run(pipe, rows, product="VIIRS_SNPP_SP", **kw):
    recs = dets(rows, product) if rows and isinstance(rows[0], dict) else list(rows)
    return pipe._process_normalized_batch(recs, mode="incremental", sources=[product], bbox=pipe.settings.bbox, **kw)


def document(**kw) -> ExternalEvidenceRecord:
    d = dict(source_agency="Agencia Inventada", record_id="DOC-1", evidence_type="official_report", verified_at_utc=T0, stance="supports",
             hypothesis="vegetation_fire", phenomenon_label="wildfire", verification_class="verified_primary_source", source_url="https://example.org/doc",
             archive_sha256="a" * 64, temporal_match=True, spatial_match=True)
    d.update(kw)
    return ExternalEvidenceRecord(**d)
