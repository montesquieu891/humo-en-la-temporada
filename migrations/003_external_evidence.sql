-- HUMO Wildfire Intelligence Platform — Phase 1.3: External Scientific Evidence Registry
-- Schema version: 1.3.0 (idempotent, non-destructive)

BEGIN;

CREATE TABLE IF NOT EXISTS external_evidence (
    evidence_id         TEXT PRIMARY KEY,
    event_id            TEXT NOT NULL REFERENCES fire_events(event_id),
    source_agency       TEXT NOT NULL CHECK (length(trim(source_agency)) > 0),
    record_id           TEXT NOT NULL CHECK (length(trim(record_id)) > 0),
    evidence_type       TEXT NOT NULL,
    verified_at_utc     TIMESTAMPTZ NOT NULL,
    status              TEXT NOT NULL CHECK (status IN ('confirmed', 'refuted', 'inconclusive')),
    phenomenon_label    TEXT NOT NULL CHECK (phenomenon_label IN (
                            'wildfire', 'volcanic', 'landfill_urban',
                            'agricultural_or_controlled_burn', 'false_positive',
                            'unverifiable_cloud_occluded', 'inconclusive'
                        )),
    s2_scar_observed    BOOLEAN,
    s2_pre_item_id      TEXT,
    s2_post_item_id     TEXT,
    s2_dnbr_p90         DOUBLE PRECISION,
    s2_burned_area_ha   DOUBLE PRECISION,
    reported_burned_ha  DOUBLE PRECISION,
    source_url          TEXT,
    notes               TEXT NOT NULL DEFAULT '',
    created_at_utc      TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_external_evidence_event ON external_evidence (event_id);

COMMIT;
