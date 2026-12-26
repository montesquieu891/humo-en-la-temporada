"""Versioned GeoParquet 1.1 export and deterministic content-hash manifest generation."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely import wkt as shapely_wkt
from shapely.geometry import Point

from humo_platform.models.domain import (
    DetectionRecord,
    EventDetectionLinkRecord,
    EventMergeRecord,
    FireEventRecord,
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def _deterministic_content_sha256(df: pd.DataFrame, sort_cols: list[str], exclude_cols: set[str]) -> str:
    if df.empty:
        return hashlib.sha256(b"EMPTY").hexdigest()
    keep_cols = [c for c in df.columns if c not in exclude_cols]
    sub = df[keep_cols].copy()
    if sort_cols:
        sub = sub.sort_values(sort_cols).reset_index(drop=True)
    payload = sub.to_json(orient="records", date_format="iso", default_handler=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def export_versioned_geoparquet(
    base_derived_dir: Path,
    version_tag: str,
    detections: list[DetectionRecord],
    events: list[FireEventRecord],
    links: list[EventDetectionLinkRecord],
    merges: list[EventMergeRecord],
    engine_version: str,
    config_hash: str,
    overwrite: bool = False,
) -> Path:
    """Write versioned GeoParquet 1.1 datasets + manifest.json with file and deterministic content SHA-256.

    Everything is written to a temporary folder next to the final one and moved at the end, so an interruption leaves the
    previous version as it was.
    """
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", version_tag) or ".." in version_tag:
        raise ValueError(f"invalid version tag: {version_tag!r}. Use only letters, digits, dot, dash and underscore")
    final_dir = base_derived_dir / f"v{version_tag}"
    if final_dir.exists() and not overwrite:
        raise FileExistsError(
            f"Version directory {final_dir} already exists. Use a new version tag or pass overwrite=True explicitly."
        )
    out_dir = base_derived_dir / f".v{version_tag}.{uuid.uuid4().hex[:8]}.tmp"
    out_dir.mkdir(parents=True)
    try:
        _write_dataset(out_dir, version_tag, detections, events, links, merges, engine_version, config_hash)
        _replace_dir(out_dir, final_dir)
    except BaseException:
        shutil.rmtree(out_dir, ignore_errors=True)
        raise
    return final_dir


def _replace_dir(new: Path, final: Path) -> None:
    """Folders cannot be replaced in one step: the old one steps aside and comes back if the new one cannot take its place."""
    if not final.exists():
        new.rename(final)
        return
    old = final.with_name(f".{final.name}.{uuid.uuid4().hex[:8]}.old")
    final.rename(old)
    try:
        new.rename(final)
    except BaseException:
        old.rename(final)
        raise
    shutil.rmtree(old, ignore_errors=True)


def _write_dataset(
    out_dir: Path,
    version_tag: str,
    detections: list[DetectionRecord],
    events: list[FireEventRecord],
    links: list[EventDetectionLinkRecord],
    merges: list[EventMergeRecord],
    engine_version: str,
    config_hash: str,
) -> None:
    # 1. Detections GeoParquet
    det_rows = [d.model_dump() for d in sorted(detections, key=lambda x: (x.acq_datetime_utc, x.detection_uid))]
    det_df = pd.DataFrame(det_rows)
    if len(det_df):
        det_geom = [Point(lon, lat) for lon, lat in zip(det_df["longitude"], det_df["latitude"])]
    else:
        det_geom = []
    det_gdf = gpd.GeoDataFrame(det_df, geometry=det_geom, crs="EPSG:4326")
    det_path = out_dir / "detections.parquet"
    det_gdf.to_parquet(det_path, index=False, write_covering_bbox=True)

    # 2. Fire events GeoParquet (primary geometry = thermal_envelope_geom MultiPolygon)
    ev_rows = [e.model_dump() for e in sorted(events, key=lambda x: (x.first_seen_utc, x.event_id))]
    ev_df = pd.DataFrame(ev_rows)
    if len(ev_df):
        ev_geom = [shapely_wkt.loads(w) for w in ev_df["thermal_envelope_wkt"]]
        ev_df_nogeom = ev_df.drop(columns=["thermal_envelope_wkt"])
    else:
        ev_geom = []
        ev_df_nogeom = ev_df
    ev_gdf = gpd.GeoDataFrame(ev_df_nogeom, geometry=ev_geom, crs="EPSG:4326")
    ev_path = out_dir / "fire_events.parquet"
    ev_gdf.to_parquet(ev_path, index=False, write_covering_bbox=True)

    # 3. Links & merges Parquet
    links_df = pd.DataFrame([l.model_dump() for l in sorted(links, key=lambda x: x.detection_uid)])
    links_path = out_dir / "event_detection_links.parquet"
    links_df.to_parquet(links_path, index=False)

    merges_df = pd.DataFrame([m.model_dump() for m in sorted(merges, key=lambda x: x.merge_id)])
    merges_path = out_dir / "event_merges.parquet"
    merges_df.to_parquet(merges_path, index=False)

    # 4. Manifest with file SHA-256 + deterministic content SHA-256 (excluding volatile run timestamps)
    content_hashes = {
        "detections.parquet": _deterministic_content_sha256(
            det_df, ["detection_uid"], {"run_id", "ingested_at_utc"}
        ),
        "fire_events.parquet": _deterministic_content_sha256(
            ev_df, ["event_id"], {"updated_at_utc"}
        ),
        "event_detection_links.parquet": _deterministic_content_sha256(
            links_df, ["detection_uid"], set()
        ),
        "event_merges.parquet": _deterministic_content_sha256(
            merges_df, ["merge_id"], set()
        ),
    }

    files_meta = {}
    for p in [det_path, ev_path, links_path, merges_path]:
        files_meta[p.name] = {
            "bytes": p.stat().st_size,
            "sha256": _sha256_file(p),
            "content_sha256": content_hashes[p.name],
        }

    manifest = {
        "schema_version": "1.1.0",
        "dataset_version": f"v{version_tag}",
        "engine_version": engine_version,
        "config_hash": config_hash,
        "created_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "crs": "EPSG:4326",
        "geometry_semantics": "thermal_detection_envelope_not_burned_area",
        "geometry_representation": "multipolygon_sensor_footprint_union",
        "counts": {
            "detections": len(detections),
            "fire_events": len(events),
            "fire_events_canonical": sum(1 for e in events if e.lifecycle_status != "merged"),
            "event_detection_links": len(links),
            "event_merges": len(merges),
        },
        "files": files_meta,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
