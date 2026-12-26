"""SQLAlchemy 2.0 ORM models with dual PostGIS (PostgreSQL) / WKT (SQLite) support."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from geoalchemy2 import Geometry
from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from humo_platform.time_utils import UTCDateTime


class Base(DeclarativeBase):
    pass


# Text base avoids SpatiaLite RecoverGeometryColumn DDL hooks on plain SQLite,
# while compiling to native PostGIS Geometry(POINT/MULTIPOLYGON, 4326) with GiST indexes on PostgreSQL.
PointGeom = Text().with_variant(Geometry("POINT", srid=4326, spatial_index=True), "postgresql")
MultiPolygonGeom = Text().with_variant(Geometry("MULTIPOLYGON", srid=4326, spatial_index=True), "postgresql")


class IngestionRunORM(Base):
    __tablename__ = "ingestion_runs"

    run_id: Mapped[str] = mapped_column(String, primary_key=True)
    started_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    finished_at_utc: Mapped[Optional[datetime]] = mapped_column(UTCDateTime(), nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False)
    mode: Mapped[str] = mapped_column(String, nullable=False)
    sources_json: Mapped[str] = mapped_column(Text, nullable=False)
    bbox: Mapped[str] = mapped_column(String, nullable=False)
    records_fetched: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_inserted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_updated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_deduplicated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_superseded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    engine_version: Mapped[str] = mapped_column(String, nullable=False)
    config_hash: Mapped[str] = mapped_column(String, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class DetectionORM(Base):
    __tablename__ = "detections"

    detection_uid: Mapped[str] = mapped_column(String, primary_key=True)
    run_id: Mapped[str] = mapped_column(String, ForeignKey("ingestion_runs.run_id"), nullable=False)
    source_product: Mapped[str] = mapped_column(String, nullable=False)
    sensor_family: Mapped[str] = mapped_column(String, nullable=False)
    satellite: Mapped[str] = mapped_column(String, nullable=False)
    instrument: Mapped[str] = mapped_column(String, nullable=False)
    processing_tier: Mapped[str] = mapped_column(String, nullable=False)
    version: Mapped[str] = mapped_column(String, nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    geom: Mapped[str] = mapped_column(PointGeom, nullable=False)
    acq_date: Mapped[str] = mapped_column(String, nullable=False)
    acq_time_hhmm: Mapped[str] = mapped_column(String, nullable=False)
    acq_datetime_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, index=True)
    acq_datetime_local: Mapped[str] = mapped_column(String, nullable=False)
    brightness_primary_k: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    brightness_secondary_k: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    frp_mw: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    scan_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    track_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    footprint_radius_km: Mapped[float] = mapped_column(Float, nullable=False)
    daynight: Mapped[str] = mapped_column(String, nullable=False)
    confidence_raw: Mapped[str] = mapped_column(String, nullable=False)
    confidence_tier: Mapped[str] = mapped_column(String, nullable=False)
    firms_type: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_class: Mapped[str] = mapped_column(String, nullable=False, index=True)
    superseded_by: Mapped[Optional[str]] = mapped_column(String, nullable=True, index=True)
    raw_file_or_url: Mapped[str] = mapped_column(Text, nullable=False)
    raw_metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    ingested_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)


class FireEventORM(Base):
    __tablename__ = "fire_events"

    event_id: Mapped[str] = mapped_column(String, primary_key=True)
    event_uuid: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    lifecycle_status: Mapped[str] = mapped_column(String, nullable=False, index=True)
    evidence_tier: Mapped[str] = mapped_column(String, nullable=False)
    thermal_persistence_tier: Mapped[str] = mapped_column(String, nullable=False, default="single_detection")
    external_confirmation_status: Mapped[str] = mapped_column(String, nullable=False, default="unverified")
    external_evidence_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    canonical_event_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("fire_events.event_id"), nullable=True)
    first_seen_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    last_seen_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, index=True)
    duration_hours: Mapped[float] = mapped_column(Float, nullable=False)
    detection_count: Mapped[int] = mapped_column(Integer, nullable=False)
    active_detection_count: Mapped[int] = mapped_column(Integer, nullable=False)
    pre_merge_detection_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    pre_merge_frp_total_mw: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    overpass_count: Mapped[int] = mapped_column(Integer, nullable=False)
    sensor_count: Mapped[int] = mapped_column(Integer, nullable=False)
    sensors_json: Mapped[str] = mapped_column(Text, nullable=False)
    nominal_high_count: Mapped[int] = mapped_column(Integer, nullable=False)
    low_conf_count: Mapped[int] = mapped_column(Integer, nullable=False)
    frp_total_mw: Mapped[float] = mapped_column(Float, nullable=False)
    frp_max_mw: Mapped[float] = mapped_column(Float, nullable=False)
    frp_mean_mw: Mapped[float] = mapped_column(Float, nullable=False)
    frp_max_overpass_sum_mw: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    centroid_lat: Mapped[float] = mapped_column(Float, nullable=False)
    centroid_lon: Mapped[float] = mapped_column(Float, nullable=False)
    centroid_geom: Mapped[str] = mapped_column(PointGeom, nullable=False)
    thermal_envelope_geom: Mapped[str] = mapped_column(MultiPolygonGeom, nullable=False)
    thermal_envelope_km2: Mapped[float] = mapped_column(Float, nullable=False)
    area_projection_epsg: Mapped[int] = mapped_column(Integer, nullable=False, default=32719)
    geometry_semantics: Mapped[str] = mapped_column(String, nullable=False)
    geometry_representation: Mapped[str] = mapped_column(String, nullable=False, default="multipolygon_sensor_footprint_union")
    nearest_locality_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    nearest_locality_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    uncertainty_flags_json: Mapped[str] = mapped_column(Text, nullable=False)
    corroboration_flags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    classification_rationale_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    engine_version: Mapped[str] = mapped_column(String, nullable=False)
    updated_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)


class EventDetectionLinkORM(Base):
    __tablename__ = "event_detection_links"

    detection_uid: Mapped[str] = mapped_column(String, ForeignKey("detections.detection_uid"), primary_key=True)
    initial_event_id: Mapped[str] = mapped_column(String, ForeignKey("fire_events.event_id"), nullable=False)
    current_event_id: Mapped[str] = mapped_column(String, ForeignKey("fire_events.event_id"), nullable=False, index=True)
    associated_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    association_distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    time_since_prev_hours: Mapped[float] = mapped_column(Float, nullable=False)
    association_reason: Mapped[str] = mapped_column(String, nullable=False)


class EventMergeORM(Base):
    __tablename__ = "event_merges"

    merge_id: Mapped[str] = mapped_column(String, primary_key=True)
    merged_event_id: Mapped[str] = mapped_column(String, ForeignKey("fire_events.event_id"), nullable=False)
    canonical_event_id: Mapped[str] = mapped_column(String, ForeignKey("fire_events.event_id"), nullable=False)
    merged_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    trigger_detection_uid: Mapped[str] = mapped_column(String, ForeignKey("detections.detection_uid"), nullable=False)
    merge_distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    reason: Mapped[str] = mapped_column(String, nullable=False)


class EventSnapshotORM(Base):
    __tablename__ = "event_snapshots"

    snapshot_id: Mapped[str] = mapped_column(String, primary_key=True)
    event_id: Mapped[str] = mapped_column(String, ForeignKey("fire_events.event_id"), nullable=False, index=True)
    run_id: Mapped[str] = mapped_column(String, ForeignKey("ingestion_runs.run_id"), nullable=False)
    captured_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    lifecycle_status: Mapped[str] = mapped_column(String, nullable=False)
    evidence_tier: Mapped[str] = mapped_column(String, nullable=False)
    detection_count: Mapped[int] = mapped_column(Integer, nullable=False)
    frp_total_mw: Mapped[float] = mapped_column(Float, nullable=False)
    thermal_envelope_km2: Mapped[float] = mapped_column(Float, nullable=False)


class ExternalEvidenceORM(Base):
    __tablename__ = "external_evidence"

    evidence_id: Mapped[str] = mapped_column(String, primary_key=True)
    event_id: Mapped[str] = mapped_column(String, ForeignKey("fire_events.event_id"), nullable=False, index=True)
    source_agency: Mapped[str] = mapped_column(String, nullable=False)
    record_id: Mapped[str] = mapped_column(String, nullable=False)
    evidence_type: Mapped[str] = mapped_column(String, nullable=False)
    verified_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    phenomenon_label: Mapped[str] = mapped_column(String, nullable=False, default="inconclusive")
    s2_scar_observed: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    s2_pre_item_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    s2_post_item_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    s2_dnbr_p90: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    s2_burned_area_ha: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    reported_burned_ha: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    stance: Mapped[str] = mapped_column(String, nullable=False, default="unverified")
    hypothesis: Mapped[str] = mapped_column(String, nullable=False, default="vegetation_fire")
    evidence_domain: Mapped[str] = mapped_column(String, nullable=False, default="documentary")
    verification_class: Mapped[str] = mapped_column(String, nullable=False, default="unverified_reference")
    observation_status: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    document_title: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    document_id: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    published_date: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    event_date_reported: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    claim: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verification_method: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    consulted_at_utc: Mapped[Optional[datetime]] = mapped_column(UTCDateTime(), nullable=True)
    archive_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    archive_sha256: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    temporal_match: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    spatial_match: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    spatial_distance_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    derived_from_satellite_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    independence_group: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    superseded_by_record_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    superseded_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)


class ExternalEvidenceHistoryORM(Base):
    """Append-only log: every distinct version of every evidence record that was ever attached."""

    __tablename__ = "external_evidence_history"

    history_id: Mapped[str] = mapped_column(String, primary_key=True)
    evidence_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    event_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    recorded_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    resulting_status: Mapped[Optional[str]] = mapped_column(String, nullable=True)
