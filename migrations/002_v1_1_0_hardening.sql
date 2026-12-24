-- HUMO Wildfire Intelligence Platform — Phase 1.1 / 1.1.1: Non-Destructive, Idempotent Scientific Hardening
-- Schema version: 1.1.1 (compatible with empty DB after 001, populated v1.0.0 DB, and re-runs)

BEGIN;

ALTER TABLE ingestion_runs
    ADD COLUMN IF NOT EXISTS records_updated INTEGER NOT NULL DEFAULT 0;

ALTER TABLE fire_events
    ALTER COLUMN thermal_envelope_geom TYPE GEOMETRY(MultiPolygon, 4326)
    USING ST_Multi(thermal_envelope_geom);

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

-- Non-destructive reconciliation of legacy v1.0.0 rows before enforcing v1.1.0+ CHECK constraint.
-- Drop legacy v1.0.0 CHECK constraint first so mapped values can be written safely, then enforce v1.1.0+ CHECK.
ALTER TABLE fire_events
    DROP CONSTRAINT IF EXISTS fire_events_evidence_tier_check;

-- Zero rows are deleted; original v1.0.0 tier and engine_version are preserved in classification_rationale_json.
UPDATE fire_events
SET
    classification_rationale_json = json_build_object(
        'migrated_from_schema', '1.0.0',
        'legacy_evidence_tier', evidence_tier,
        'legacy_engine_version', engine_version,
        'migration_script', '002_v1_1_0_hardening.sql',
        'migration_note', 'Non-destructive mapping to v1.1.0+ taxonomy; no external confirmation assumed'
    )::text,
    evidence_tier = CASE evidence_tier
        WHEN 'confirmed_wildfire' THEN 'probable_wildfire'
        WHEN 'static_or_volcanic' THEN 'volcanic_or_persistent_source'
        WHEN 'single_detection_unconfirmed' THEN 'thermal_detection'
        WHEN 'low_confidence_anomaly' THEN 'other_thermal_anomaly'
        WHEN 'externally_confirmed_wildfire' THEN 'externally_confirmed_wildfire'
        WHEN 'probable_wildfire' THEN 'probable_wildfire'
        WHEN 'suspected_wildfire' THEN 'suspected_wildfire'
        WHEN 'thermal_detection' THEN 'thermal_detection'
        WHEN 'volcanic_or_persistent_source' THEN 'volcanic_or_persistent_source'
        WHEN 'other_thermal_anomaly' THEN 'other_thermal_anomaly'
        WHEN 'unclassified' THEN 'unclassified'
        ELSE 'unclassified'
    END
WHERE evidence_tier NOT IN (
    'externally_confirmed_wildfire',
    'probable_wildfire',
    'suspected_wildfire',
    'thermal_detection',
    'volcanic_or_persistent_source',
    'other_thermal_anomaly',
    'unclassified'
)
OR (engine_version LIKE '1.0.%' AND classification_rationale_json = '{}');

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

CREATE INDEX IF NOT EXISTS ix_detections_geom ON detections USING GIST (geom);
CREATE INDEX IF NOT EXISTS ix_fire_events_centroid_geom ON fire_events USING GIST (centroid_geom);
CREATE INDEX IF NOT EXISTS ix_fire_events_envelope_geom ON fire_events USING GIST (thermal_envelope_geom);

COMMIT;
