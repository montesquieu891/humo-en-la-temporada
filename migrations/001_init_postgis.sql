-- HUMO Wildfire Intelligence Platform — Phase 1: PostGIS Data Foundation
-- Schema version: 1.0.0

CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS ingestion_runs (
    run_id              TEXT PRIMARY KEY,
    started_at_utc      TIMESTAMPTZ NOT NULL,
    finished_at_utc     TIMESTAMPTZ,
    status              TEXT NOT NULL CHECK (status IN ('running', 'completed', 'failed')),
    mode                TEXT NOT NULL CHECK (mode IN ('incremental', 'historical_backfill', 'multisensor_pilot')),
    sources_json        TEXT NOT NULL,
    bbox                TEXT NOT NULL,
    records_fetched     INTEGER NOT NULL DEFAULT 0,
    records_inserted    INTEGER NOT NULL DEFAULT 0,
    records_deduplicated INTEGER NOT NULL DEFAULT 0,
    records_superseded  INTEGER NOT NULL DEFAULT 0,
    engine_version      TEXT NOT NULL,
    config_hash         TEXT NOT NULL,
    error_message       TEXT
);

CREATE TABLE IF NOT EXISTS detections (
    detection_uid       TEXT PRIMARY KEY,
    run_id              TEXT NOT NULL REFERENCES ingestion_runs(run_id),
    source_product      TEXT NOT NULL,
    sensor_family       TEXT NOT NULL,
    satellite           TEXT NOT NULL,
    instrument          TEXT NOT NULL,
    processing_tier     TEXT NOT NULL CHECK (processing_tier IN ('SP', 'NRT')),
    version             TEXT NOT NULL,
    latitude            DOUBLE PRECISION NOT NULL,
    longitude           DOUBLE PRECISION NOT NULL,
    geom                GEOMETRY(Point, 4326) NOT NULL,
    acq_date            TEXT NOT NULL,
    acq_time_hhmm       TEXT NOT NULL,
    acq_datetime_utc    TIMESTAMPTZ NOT NULL,
    acq_datetime_local  TEXT NOT NULL,
    brightness_primary_k DOUBLE PRECISION,
    brightness_secondary_k DOUBLE PRECISION,
    frp_mw              DOUBLE PRECISION NOT NULL,
    scan_km             DOUBLE PRECISION,
    track_km            DOUBLE PRECISION,
    footprint_radius_km DOUBLE PRECISION NOT NULL,
    daynight            TEXT NOT NULL,
    confidence_raw      TEXT NOT NULL,
    confidence_tier     TEXT NOT NULL CHECK (confidence_tier IN ('low', 'nominal', 'high')),
    firms_type          INTEGER,
    source_class        TEXT NOT NULL CHECK (source_class IN (
                            'presumed_vegetation', 'active_volcano', 'other_static',
                            'offshore_water', 'unknown_nrt'
                        )),
    superseded_by       TEXT,
    raw_file_or_url     TEXT NOT NULL,
    raw_metadata_json   TEXT NOT NULL DEFAULT '{}',
    ingested_at_utc     TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_detections_geom ON detections USING GIST (geom);
CREATE INDEX IF NOT EXISTS ix_detections_acq_dt ON detections (acq_datetime_utc);
CREATE INDEX IF NOT EXISTS ix_detections_source_class ON detections (source_class);
CREATE INDEX IF NOT EXISTS ix_detections_superseded ON detections (superseded_by);

CREATE TABLE IF NOT EXISTS fire_events (
    event_id                TEXT PRIMARY KEY,
    event_uuid              TEXT NOT NULL UNIQUE,
    lifecycle_status        TEXT NOT NULL CHECK (lifecycle_status IN (
                                'candidate', 'active', 'cooling', 'closed', 'merged'
                            )),
    evidence_tier           TEXT NOT NULL CHECK (evidence_tier IN (
                                'confirmed_wildfire', 'probable_wildfire',
                                'low_confidence_anomaly', 'static_or_volcanic',
                                'single_detection_unconfirmed'
                            )),
    canonical_event_id      TEXT REFERENCES fire_events(event_id),
    first_seen_utc          TIMESTAMPTZ NOT NULL,
    last_seen_utc           TIMESTAMPTZ NOT NULL,
    duration_hours          DOUBLE PRECISION NOT NULL,
    detection_count         INTEGER NOT NULL,
    active_detection_count  INTEGER NOT NULL,
    overpass_count          INTEGER NOT NULL,
    sensor_count            INTEGER NOT NULL,
    sensors_json            TEXT NOT NULL,
    nominal_high_count      INTEGER NOT NULL,
    low_conf_count          INTEGER NOT NULL,
    frp_total_mw            DOUBLE PRECISION NOT NULL,
    frp_max_mw              DOUBLE PRECISION NOT NULL,
    frp_mean_mw             DOUBLE PRECISION NOT NULL,
    centroid_lat            DOUBLE PRECISION NOT NULL,
    centroid_lon            DOUBLE PRECISION NOT NULL,
    centroid_geom           GEOMETRY(Point, 4326) NOT NULL,
    thermal_envelope_geom   GEOMETRY(Polygon, 4326) NOT NULL,
    thermal_envelope_km2    DOUBLE PRECISION NOT NULL,
    geometry_semantics      TEXT NOT NULL DEFAULT 'thermal_detection_envelope_not_burned_area',
    nearest_locality_name   TEXT,
    nearest_locality_km     DOUBLE PRECISION,
    uncertainty_flags_json  TEXT NOT NULL,
    engine_version          TEXT NOT NULL,
    updated_at_utc          TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_fire_events_centroid_geom ON fire_events USING GIST (centroid_geom);
CREATE INDEX IF NOT EXISTS ix_fire_events_envelope_geom ON fire_events USING GIST (thermal_envelope_geom);
CREATE INDEX IF NOT EXISTS ix_fire_events_status ON fire_events (lifecycle_status);
CREATE INDEX IF NOT EXISTS ix_fire_events_last_seen ON fire_events (last_seen_utc);

CREATE TABLE IF NOT EXISTS event_detection_links (
    detection_uid           TEXT PRIMARY KEY REFERENCES detections(detection_uid),
    initial_event_id        TEXT NOT NULL REFERENCES fire_events(event_id),
    current_event_id        TEXT NOT NULL REFERENCES fire_events(event_id),
    associated_at_utc       TIMESTAMPTZ NOT NULL,
    association_distance_km DOUBLE PRECISION NOT NULL,
    time_since_prev_hours   DOUBLE PRECISION NOT NULL,
    association_reason      TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_links_current_event ON event_detection_links (current_event_id);

CREATE TABLE IF NOT EXISTS event_merges (
    merge_id                TEXT PRIMARY KEY,
    merged_event_id         TEXT NOT NULL REFERENCES fire_events(event_id),
    canonical_event_id      TEXT NOT NULL REFERENCES fire_events(event_id),
    merged_at_utc           TIMESTAMPTZ NOT NULL,
    trigger_detection_uid   TEXT NOT NULL REFERENCES detections(detection_uid),
    merge_distance_km       DOUBLE PRECISION NOT NULL,
    reason                  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS event_snapshots (
    snapshot_id             TEXT PRIMARY KEY,
    event_id                TEXT NOT NULL REFERENCES fire_events(event_id),
    run_id                  TEXT NOT NULL REFERENCES ingestion_runs(run_id),
    captured_at_utc         TIMESTAMPTZ NOT NULL,
    lifecycle_status        TEXT NOT NULL,
    evidence_tier           TEXT NOT NULL,
    detection_count         INTEGER NOT NULL,
    frp_total_mw            DOUBLE PRECISION NOT NULL,
    thermal_envelope_km2    DOUBLE PRECISION NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_snapshots_event ON event_snapshots (event_id);
