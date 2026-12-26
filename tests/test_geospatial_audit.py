"""Release-readiness geospatial audit tests (Front D)."""
from __future__ import annotations

import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import numpy as np
import pyarrow.parquet as pq
import pyproj
import pytest
from shapely import wkt as shapely_wkt
from shapely.geometry import MultiPolygon

from humo_platform.engine.geo import (
    Footprint,
    compute_footprint_envelope,
    compute_thermal_envelope,
    haversine_km,
    haversine_vec_km,
)
from humo_platform.models.domain import (
    DetectionRecord,
    EventDetectionLinkRecord,
    EventMergeRecord,
    FireEventRecord,
)
from humo_platform.storage.geoparquet import export_versioned_geoparquet
from humo_platform.territory.checks import load as load_territory, run_controls
from humo_platform.territory.sources import LAYERS


def _assert_valid_wgs84_multipolygon(wkt_str: str, area_km2: float, expected_min_parts: int = 1) -> MultiPolygon:
    geom = shapely_wkt.loads(wkt_str)
    assert isinstance(geom, MultiPolygon), f"Expected MultiPolygon, got {geom.geom_type}"
    assert geom.is_valid, "Geometry must be valid"
    assert not geom.is_empty, "Geometry must be non-empty"
    assert math.isfinite(area_km2) and area_km2 > 0.0, f"Area must be finite and positive, got {area_km2}"
    assert len(geom.geoms) >= expected_min_parts
    minx, miny, maxx, maxy = geom.bounds
    assert -180.0 <= minx <= maxx <= 180.0, f"Longitude out of bounds: {geom.bounds}"
    assert -90.0 <= miny <= maxy <= 90.0, f"Latitude out of bounds: {geom.bounds}"
    return geom


def test_haversine_vs_wgs84_geodesic_patagonia():
    """Haversine error vs WGS84 geodesic across -39..-44 lat and 0.5..100 km is <= 0.6%."""
    geod = pyproj.Geod(ellps="WGS84")
    lats = np.linspace(-44.0, -39.0, 11)
    dists_km = [0.5, 2.0, 10.0, 25.0, 50.0, 100.0]
    azimuths = [0.0, 45.0, 90.0, 135.0, 180.0, 270.0]

    max_rel_err = 0.0
    for lat1 in lats:
        for d_km in dists_km:
            target_lats = []
            target_lons = []
            for az in azimuths:
                lon2, lat2, _ = geod.fwd(-71.5, float(lat1), az, d_km * 1000.0)
                target_lats.append(lat2)
                target_lons.append(lon2)
                d_scalar = haversine_km(float(lat1), -71.5, lat2, lon2)
                rel = abs(d_scalar - d_km) / d_km
                max_rel_err = max(max_rel_err, rel)
                assert rel <= 0.006, f"lat={lat1}, d={d_km}, az={az}: rel_err={rel:.5f} > 0.006"

            d_vec = haversine_vec_km(
                float(lat1),
                -71.5,
                np.asarray(target_lats, dtype=float),
                np.asarray(target_lons, dtype=float),
            )
            rel_vec = np.abs(d_vec - d_km) / d_km
            assert np.all(rel_vec <= 0.006)

    assert max_rel_err <= 0.006


@pytest.mark.parametrize(
    "case_name,points,min_parts",
    [
        (
            "patagonia_single_cluster",
            [(-41.133, -71.310, 0.375), (-41.135, -71.308, 0.375)],
            1,
        ),
        (
            "patagonia_discontinuous_clusters",
            [(-41.133, -71.310, 0.375), (-42.911, -71.319, 0.5)],
            2,
        ),
        (
            "antimeridian_crossing",
            [(-41.0, 179.95, 10.0), (-41.0, -179.95, 10.0)],
            2,
        ),
    ],
)
def test_compute_thermal_envelope_valid_multipolygon(case_name, points, min_parts):
    wkt_str, area_km2, epsg_used = compute_thermal_envelope(points)
    _assert_valid_wgs84_multipolygon(wkt_str, area_km2, expected_min_parts=min_parts)
    if case_name == "antimeridian_crossing":
        assert epsg_used == 0
    else:
        assert epsg_used in (32718, 32719)


@pytest.mark.parametrize(
    "footprints,min_parts",
    [
        (
            [
                Footprint(-41.133, -71.310, 0.375, 0.375, 10.0),
                Footprint(-41.136, -71.307, 0.375, 0.375, 10.0),
            ],
            1,
        ),
        (
            [
                Footprint(-41.133, -71.310, 0.375, 0.375, 10.0),
                Footprint(-42.911, -71.319, 0.500, 0.500, 15.0),
            ],
            2,
        ),
        (
            [
                Footprint(-41.0, 179.95, 1.0, 1.0, 10.0),
                Footprint(-41.0, -179.95, 1.0, 1.0, 10.0),
            ],
            2,
        ),
    ],
)
def test_compute_footprint_envelope_valid_multipolygon(footprints, min_parts):
    env = compute_footprint_envelope(footprints)
    _assert_valid_wgs84_multipolygon(env.wkt, env.area_km2, expected_min_parts=min_parts)
    assert env.parts >= min_parts
    assert -90.0 <= env.representative_lat <= 90.0
    assert -180.0 <= env.representative_lon <= 180.0


def _build_sample_records(run_id: str, ts: datetime):
    wkt_str, area_km2, epsg = compute_thermal_envelope(
        [(-41.133, -71.310, 0.375), (-42.911, -71.319, 0.375)]
    )
    det = DetectionRecord(
        detection_uid="det_001",
        run_id=run_id,
        source_product="VIIRS_SNPP_NRT",
        sensor_family="VIIRS",
        satellite="Suomi-NPP",
        instrument="VIIRS",
        processing_tier="NRT",
        version="2.0NRT",
        latitude=-41.133,
        longitude=-71.310,
        acq_date="2025-01-15",
        acq_time_hhmm="1800",
        acq_datetime_utc=datetime(2025, 1, 15, 18, 0, tzinfo=timezone.utc),
        acq_datetime_local="2025-01-15T15:00:00-03:00",
        frp_mw=12.5,
        footprint_radius_km=0.375,
        daynight="D",
        confidence_raw="n",
        confidence_tier="nominal",
        source_class="presumed_vegetation",
        raw_file_or_url="memory://test",
        ingested_at_utc=ts,
    )
    ev = FireEventRecord(
        event_id="evt_001",
        event_uuid="uuid-evt-001",
        lifecycle_status="active",
        evidence_tier="probable_wildfire",
        first_seen_utc=datetime(2025, 1, 15, 18, 0, tzinfo=timezone.utc),
        last_seen_utc=datetime(2025, 1, 15, 18, 0, tzinfo=timezone.utc),
        duration_hours=0.0,
        detection_count=1,
        active_detection_count=1,
        overpass_count=1,
        sensor_count=1,
        sensors_json='["VIIRS"]',
        nominal_high_count=1,
        low_conf_count=0,
        frp_total_mw=12.5,
        frp_max_mw=12.5,
        frp_mean_mw=12.5,
        centroid_lat=-41.133,
        centroid_lon=-71.310,
        thermal_envelope_wkt=wkt_str,
        thermal_envelope_km2=area_km2,
        area_projection_epsg=epsg,
        uncertainty_flags_json="[]",
        engine_version="1.3.2",
        updated_at_utc=ts,
    )
    link = EventDetectionLinkRecord(
        detection_uid="det_001",
        initial_event_id="evt_001",
        current_event_id="evt_001",
        associated_at_utc=datetime(2025, 1, 15, 18, 0, tzinfo=timezone.utc),
        association_distance_km=0.0,
        time_since_prev_hours=0.0,
        association_reason="seed",
    )
    merge = EventMergeRecord(
        merge_id="mrg_001",
        merged_event_id="evt_002",
        canonical_event_id="evt_001",
        merged_at_utc=datetime(2025, 1, 15, 19, 0, tzinfo=timezone.utc),
        trigger_detection_uid="det_001",
        merge_distance_km=0.5,
        reason="proximity",
    )
    return [det], [ev], [link], [merge]


def test_geoparquet_roundtrip_crs_bbox_and_deterministic_hash(tmp_path: Path):
    """export_versioned_geoparquet preserves EPSG:4326, valid geometry, covering bbox, and deterministic content_sha256."""
    dets1, evs1, links1, merges1 = _build_sample_records(
        "run_alpha", datetime(2025, 1, 15, 18, 5, tzinfo=timezone.utc)
    )
    dets2, evs2, links2, merges2 = _build_sample_records(
        "run_beta", datetime(2025, 1, 16, 9, 0, tzinfo=timezone.utc)
    )

    out1 = export_versioned_geoparquet(
        tmp_path, "1.0.0-a", dets1, evs1, links1, merges1, engine_version="1.3.2", config_hash="cfg1"
    )
    out2 = export_versioned_geoparquet(
        tmp_path, "1.0.0-b", dets2, evs2, links2, merges2, engine_version="1.3.2", config_hash="cfg1"
    )

    m1 = json.loads((out1 / "manifest.json").read_text(encoding="utf-8"))
    m2 = json.loads((out2 / "manifest.json").read_text(encoding="utf-8"))

    assert m1["crs"] == "EPSG:4326"
    for fname in ("detections.parquet", "fire_events.parquet", "event_detection_links.parquet", "event_merges.parquet"):
        assert m1["files"][fname]["content_sha256"] == m2["files"][fname]["content_sha256"]

    for fname in ("detections.parquet", "fire_events.parquet"):
        p = out1 / fname
        gdf = gpd.read_parquet(p)
        assert gdf.crs is not None and gdf.crs.to_epsg() == 4326
        assert bool(gdf.geometry.is_valid.all())
        pf = pq.ParquetFile(p)
        assert "bbox" in pf.schema_arrow.names
        geo_meta = json.loads(pf.schema_arrow.metadata[b"geo"].decode("utf-8"))
        primary = geo_meta["primary_column"]
        assert "covering" in geo_meta["columns"][primary]


_CONTROL_LAYERS = [layer for layer in LAYERS if layer.controls]


@pytest.mark.parametrize("layer", _CONTROL_LAYERS, ids=[layer.key for layer in _CONTROL_LAYERS])
def test_territory_phase41_real_controls(layer):
    """Run real Phase 4.1 control-point checks against HUMO_TERRITORY_DATA when set."""
    data_dir_env = os.environ.get("HUMO_TERRITORY_DATA")
    if not data_dir_env:
        pytest.skip("HUMO_TERRITORY_DATA is not set; skipping real Phase 4.1 control-point checks.")
    data_dir = Path(data_dir_env)
    gdf = load_territory(layer.key, data_dir)
    assert gdf.crs is not None and gdf.crs.to_epsg() == 4326
    assert bool(gdf.geometry.is_valid.all())
    results = run_controls(layer, gdf)
    failed = [r for r in results if not r["ok"]]
    assert not failed, f"Control-point failures for {layer.key}: {failed}"
