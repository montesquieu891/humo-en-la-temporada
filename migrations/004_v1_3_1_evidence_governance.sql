-- HUMO Wildfire Intelligence Platform — Phase 1.3.1: evidence governance
-- Schema version: 1.3.1 (idempotent, non-destructive: only adds columns, one table and CHECK constraints)

BEGIN;

CREATE TABLE IF NOT EXISTS external_evidence_history (
    history_id        TEXT PRIMARY KEY,
    evidence_id       TEXT NOT NULL,
    event_id          TEXT NOT NULL,
    recorded_at_utc   TIMESTAMPTZ NOT NULL,
    payload_json      TEXT NOT NULL,
    resulting_status  TEXT
);
CREATE INDEX IF NOT EXISTS ix_external_evidence_history_evidence_id ON external_evidence_history (evidence_id);
CREATE INDEX IF NOT EXISTS ix_external_evidence_history_event_id ON external_evidence_history (event_id);

-- Keep the exact state of every pre-existing row before v1.3.1 can overwrite it (no-op on new or already migrated databases).
INSERT INTO external_evidence_history (history_id, evidence_id, event_id, recorded_at_utc, payload_json, resulting_status)
SELECT md5('pre-1.3.1|' || e.evidence_id), e.evidence_id, e.event_id, e.created_at_utc, row_to_json(e)::text, f.external_confirmation_status
  FROM external_evidence e JOIN fire_events f USING (event_id)
 WHERE NOT EXISTS (SELECT 1 FROM external_evidence_history h WHERE h.evidence_id = e.evidence_id)
ON CONFLICT (history_id) DO NOTHING;

ALTER TABLE external_evidence
    ADD COLUMN IF NOT EXISTS stance                      TEXT NOT NULL DEFAULT 'unverified',
    ADD COLUMN IF NOT EXISTS hypothesis                  TEXT NOT NULL DEFAULT 'vegetation_fire',
    ADD COLUMN IF NOT EXISTS evidence_domain             TEXT NOT NULL DEFAULT 'documentary',
    ADD COLUMN IF NOT EXISTS verification_class          TEXT NOT NULL DEFAULT 'unverified_reference',
    ADD COLUMN IF NOT EXISTS observation_status          TEXT,
    ADD COLUMN IF NOT EXISTS document_title              TEXT,
    ADD COLUMN IF NOT EXISTS document_id                 TEXT,
    ADD COLUMN IF NOT EXISTS published_date              TEXT,
    ADD COLUMN IF NOT EXISTS event_date_reported         TEXT,
    ADD COLUMN IF NOT EXISTS claim                       TEXT,
    ADD COLUMN IF NOT EXISTS verification_method         TEXT,
    ADD COLUMN IF NOT EXISTS consulted_at_utc            TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS archive_path                TEXT,
    ADD COLUMN IF NOT EXISTS archive_sha256              TEXT,
    ADD COLUMN IF NOT EXISTS temporal_match              BOOLEAN,
    ADD COLUMN IF NOT EXISTS spatial_match               BOOLEAN,
    ADD COLUMN IF NOT EXISTS spatial_distance_km         DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS derived_from_satellite_only BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS independence_group          TEXT,
    ADD COLUMN IF NOT EXISTS superseded_by_record_id     TEXT,
    ADD COLUMN IF NOT EXISTS superseded_reason           TEXT;

-- v1.3.0 rows keep stance `unverified`: their URLs were generic (documents) or their radiometry was wrong (Sentinel-2).
UPDATE external_evidence
   SET evidence_domain = 'satellite', hypothesis = 'burned_surface', verification_class = 'satellite_observation'
 WHERE evidence_type IN ('sentinel2_dnbr', 'modis_mcd64a1') AND evidence_domain = 'documentary';

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'external_evidence_stance_check') THEN
        ALTER TABLE external_evidence
            ADD CONSTRAINT external_evidence_stance_check CHECK (stance IN ('supports', 'refutes', 'inconclusive', 'unverified')),
            ADD CONSTRAINT external_evidence_hypothesis_check CHECK (hypothesis IN ('vegetation_fire', 'burned_surface', 'non_wildfire_origin')),
            ADD CONSTRAINT external_evidence_domain_check CHECK (evidence_domain IN ('documentary', 'satellite')),
            ADD CONSTRAINT external_evidence_class_check CHECK (verification_class IN (
                'verified_primary_source', 'verified_secondary_source', 'unverified_reference', 'invalid_reference', 'satellite_observation')),
            ADD CONSTRAINT external_evidence_satellite_scope_check CHECK (
                evidence_domain <> 'satellite' OR (hypothesis = 'burned_surface' AND stance <> 'refutes')),
            ADD CONSTRAINT external_evidence_verified_trace_check CHECK (
                verification_class NOT IN ('verified_primary_source', 'verified_secondary_source')
                OR (source_url IS NOT NULL AND archive_sha256 IS NOT NULL AND consulted_at_utc IS NOT NULL)),
            ADD CONSTRAINT external_evidence_superseded_check CHECK (superseded_by_record_id IS NULL OR superseded_reason IS NOT NULL);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fire_events_external_status_check') THEN
        ALTER TABLE fire_events
            ADD CONSTRAINT fire_events_external_status_check CHECK (external_confirmation_status IN (
                'unverified', 'externally_confirmed', 'externally_refuted', 'burned_area_supported', 'conflicting'));
    END IF;
END $$;

COMMIT;
