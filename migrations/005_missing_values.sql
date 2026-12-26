-- HUMO Wildfire Intelligence Platform: a value that FIRMS does not report is stored as absent, not as 0 or "low".
-- Idempotent and non-destructive: it only relaxes two constraints. NOT YET RUN on PostGIS outside CI.

BEGIN;

ALTER TABLE detections ALTER COLUMN frp_mw DROP NOT NULL;

ALTER TABLE detections DROP CONSTRAINT IF EXISTS detections_confidence_tier_check;
ALTER TABLE detections
    ADD CONSTRAINT detections_confidence_tier_check CHECK (confidence_tier IN ('low', 'nominal', 'high', 'unknown'));

COMMIT;
