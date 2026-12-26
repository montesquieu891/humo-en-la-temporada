# Track 05: Evidence Intelligence — Hardening & 78-Event Comparison Report

## 1. Summary of Changes
1. **Evidence Intelligence (`humo_platform/evidence/`)**:
   - Added `humo_platform/evidence/source_registry_v1.json` (schema v1.0) covering 20 institutional, compiler, and regional press sources: SNMF, CONAF, APN, SPLIF Río Negro, SPMF Chubut, SPMF Neuquén, Defensa/Protección Civil, Bomberos Voluntarios, SENAPRED, SERNAGEOMIN/OVDAS, Municipalidades, NASA FIRMS, EFFIS/GWIS, and regional press outlets (`anbariloche.com.ar`, `cholilaonline.ar`, `diariojornada.com.ar`, `noticiasnqn.com.ar`, `rionegro.com.ar`, `elcordillerano.com.ar`, `diariodecuyo.com.ar`).
   - Added `humo_platform/evidence/engine.py` implementing `DocumentaryEvidenceEngine` (`engine_id="documentary_evidence"`), conforming to `humo_platform.intelligence.contracts.Finding` (`question="documentary_evidence"`, `epistemic_level="external_confirmation"`), using `trace()` and `independent_lines()` from `provenance.py` and `SourceRegistry` from `registry.py`.
   - Added `tests/test_evidence_provenance.py` covering `DateWindow.parse`, `canonical_url`, `is_specific_url`, `valid_sha256`, `SourceRegistry`, `trace`, `independent_lines` (relayed press, unattributed press, citation loops, satellite-only circularity, duplicate doc URL/SHA), and `DocumentaryEvidenceEngine`.

2. **Red-Team Confirmation Defect Fixes (`humo_platform/engine/evidence_policy.py` & `classifier.py`)**:
   - **Defect A (`invalid_archive_sha256`)**: `archive_sha256` must match `^[0-9a-fA-F]{64}$` (rejects placeholders such as `"TODO"`).
   - **Defect B (`spatial_distance_exceeds_tolerance`, `invalid_source_url`)**: `spatial_distance_km` must be in `[0, 50.0]` (`MAX_DOCUMENTARY_SPATIAL_KM = 50.0`); `source_url` must use `http://` or `https://` with a non-empty host.
   - **Defect C (`temporal_date_inconsistent`)**: Added optional `event_window: tuple[datetime, datetime] | None = None` to `effective_stance` and `assess_external_evidence` (passed as `(min(acq), max(acq))` from `classify_event_evidence`). When `event_window` is provided, rejects `event_date_reported` >30 days outside `[event_start, event_end]` or `published_date` before `event_start - 1 day`. Without `event_window`, rejects dates before `2000-01-01`, >10 years before `verified_at_utc`, or after `verified_at_utc + 1 day`.
   - **Defect D (`controlled_burn_cannot_confirm_wildfire` / `phenomenon_label_contradicts_wildfire_hypothesis`)**: Records with `hypothesis="vegetation_fire"`, `stance="supports"`, and `phenomenon_label` in `{"agricultural_or_controlled_burn", "volcanic", "landfill_urban", "false_positive"}` are rejected (`unverified`), while `hypothesis="non_wildfire_origin", stance="supports"` continues to refute wildfire cleanly.
   - Added `policy_version: Literal["v1.3.1", "v1.3.3"] = "v1.3.3"` to `effective_stance` and `assess_external_evidence`.

## 2. 78-Event Comparison (`data/platform/validation/v1_3_1/`, Read-Only)
- **Script**: `research/swarm/evidence/compare_v1_3_1_78_events.py`
- **Diff output**: `research/swarm/evidence/v1_3_1_policy_diff.json`
- **Dataset**: 78 events, 220 total records (156 satellite, 64 documentary).
- **Baseline distribution (`event_results_v1_3_1.csv`)**:
  - `unverified`: 36
  - `externally_confirmed`: 23
  - `burned_area_supported`: 13
  - `externally_refuted`: 5
  - `conflicting`: 1
- **Documentary record measurements**:
  - `archive_sha256`: 0 invalid checksums.
  - `spatial_distance_km`: 42 populated, range `[0.03, 11.26]` km (0 exceeding `50.0` km).
  - `source_url`: all 64 documentary records use `https://` with valid hosts.
  - `phenomenon_label` vs `hypothesis`: all 47 `vegetation_fire` records have `phenomenon_label="wildfire"`; all 17 non-wildfire records (`9` `landfill_urban`, `8` `volcanic`) use `hypothesis="non_wildfire_origin"`.
- **Comparison result**:
  - CSV mismatches under `policy_version="v1.3.1"`: **0**
  - Events changed under `policy_version="v1.3.3"` (with `event_window`): **0 / 78**
  - Events changed under `policy_version="v1.3.3"` (without `event_window`): **0 / 78**

All 78 previously analyzed events preserve their exact confirmation status, balance, and rule ID under the hardened `v1.3.3` policy.
