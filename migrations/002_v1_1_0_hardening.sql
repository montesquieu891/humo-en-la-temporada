-- HUMO Wildfire Intelligence Platform — Phase 1.1: Non-Destructive Scientific Hardening
-- Schema version: 1.1.0

ALTER TABLE ingestion_runs
    ADD COLUMN IF NOT EXISTS records_updated INTEGER NOT NULL DEFAULT 0;

ALTER TABLE fire_events
    ALTER COLUMN thermal_envelope_geom TYPE GEOMETRY(MultiPolygon, 4326)
    USING ST_Multi(thermal_envelope_geom);

ALTER TABLE fire_events
    DROP CONSTRAINT IF EXISTS fire_events_evidence_tier_check;

ALTER TABLE fire_events
    ADD CONSTRAINT fire_events_evidence_tier_check CHECK (
        evidence_tier IN (
            'externally_confirmed_wildfire',
            'probable_wildfire',
            'suspected_wildfire',
            'thermal_detection',
            'volcanic_or_persistent_source',
            'other_thermal_anomaly',
            'unclassified'
        )
    );

ALTER TABLE fire_events
    ADD COLUMN IF NOT EXISTS thermal_persistence_tier TEXT NOT NULL DEFAULT 'single_detection',
    ADD COLUMN IF NOT EXISTS external_confirmation_status TEXT NOT NULL DEFAULT 'unverified',
    ADD COLUMN IF NOT EXISTS external_evidence_json TEXT NOT NULL DEFAULT '[]',
    ADD COLUMN IF NOT EXISTS pre_merge_detection_count INTEGER,
    ADD COLUMN IF NOT EXISTS pre_merge_frp_total_mw DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS frp_max_overpass_sum_mw DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    ADD COLUMN IF NOT EXISTS area_projection_epsg INTEGER NOT NULL DEFAULT 32719,
    ADD COLUMN IF NOT EXISTS geometry_representation TEXT NOT NULL DEFAULT 'multipolygon_sensor_footprint_union',
    ADD COLUMN IF NOT EXISTS corroboration_flags_json TEXT NOT NULL DEFAULT '[]',
    ADD COLUMN IF NOT EXISTS classification_rationale_json TEXT NOT NULL DEFAULT '{}';

CREATE INDEX IF NOT EXISTS ix_detections_geom ON detections USING GIST (geom);
CREATE INDEX IF NOT EXISTS ix_fire_events_centroid_geom ON fire_events USING GIST (centroid_geom);
CREATE INDEX IF NOT EXISTS ix_fire_events_envelope_geom ON fire_events USING GIST (thermal_envelope_geom);
