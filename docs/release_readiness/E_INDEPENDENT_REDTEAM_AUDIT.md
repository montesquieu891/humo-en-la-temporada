# Front E — Independent Red Team Integration Audit (`RR-E01`..`RR-E10`)

**Scope:** Independent cross-module integration stress testing (`tests/redteam/test_independent_integration_redteam.py`, tests `IR-01`..`IR-10`) using synthetic fixtures (`tests/redteam/rt_synth.py`) across `humo_platform.pipeline`, `humo_platform.engine.*`, `humo_platform.ingestion.normalizer`, `humo_platform.models.*`, and `humo_platform.storage.*`.  
**New Defects Uncovered in `humo_platform/`:** `0` (all 10 integration stress areas `IR-01`..`IR-10` passed without modifying `humo_platform/`).

---

## Summary Matrix

| ID | Stress Area | Test | Classification |
|---|---|---|---|
| `RR-E01` | `IR-01` Contradictory inherited evidence across merged children | `test_ir01_contradictory_inherited_evidence_across_merged_children` | `VERIFIED` |
| `RR-E02` | `IR-02` Mixed-quality evidence & conflicting `phenomenon_label` across merged family | `test_ir02_merged_events_mixed_quality_evidence_and_conflicting_labels` | `VERIFIED` |
| `RR-E03` | `IR-03` Event split with simultaneous incoming detections (RT-02 atomicity) | `test_ir03_event_split_aborts_atomically_with_zero_orphaned_detections` | `VERIFIED` |
| `RR-E04` | `IR-04` Wildfire near cataloged volcano (`legacy_v1_3` vs `proximity_free_v1` + mixed signal) | `test_ir04_wildfire_near_cataloged_volcano_policies_and_mixed_signal` | `VERIFIED` |
| `RR-E05` | `IR-05` Recurrent thermal site + verified wildfire document | `test_ir05_recurrent_thermal_site_with_verified_wildfire_document` | `VERIFIED` |
| `RR-E06` | `IR-06` Late documentary evidence & temporal consistency | `test_ir06_late_documentary_evidence_and_temporal_consistency` | `VERIFIED` |
| `RR-E07` | `IR-07` Geographically imprecise documentary records | `test_ir07_geographically_imprecise_documentary_records` | `VERIFIED` |
| `RR-E08` | `IR-08` Incomplete and malformed inputs | `test_ir08_incomplete_and_malformed_inputs` | `VERIFIED` |
| `RR-E09` | `IR-09` Multi-step supersession chains, cycles, & idempotent reprocessing | `test_ir09_supersession_chains_cycles_and_idempotent_reprocessing` | `VERIFIED` |
| `RR-E10` | `IR-10` Migrations, `init_schema` idempotency, ORM-vs-SQL parity, & GeoParquet round-trip | `test_ir10_migrations_schema_idempotency_and_geoparquet_roundtrip` | `VERIFIED` |

---

## Findings

### `RR-E01` — Contradictory Inherited Evidence Across Merged Children (`IR-01`)
1. **ID:** `RR-E01`
2. **Classification:** `VERIFIED`
3. **Severity:** High
4. **Affected Files & Symbols:**
   - `humo_platform/models/evidence_family.py`: `merge_family_evidence`, `annotate_inherited`
   - `humo_platform/engine/classifier.py`: `classify_event_evidence`, `tier_from_assessment`
   - `humo_platform/engine/product_text.py`: `describe_event`, `STATUS_LABELS_ES`, `WARNINGS_ES`
   - `humo_platform/storage/repository.py`: `EventRepository.explain_event`
5. **Problem:** Merging child event A (supporting `wildfire`) and child event B (refuting as `landfill_urban` via `non_wildfire_origin`) into a canonical event could silently drop one side, falsely promote to `externally_confirmed_wildfire`, or omit inherited provenance in `explain_event`.
6. **Fix:** No defect found. Canonical event transitioned to `external_confirmation_status == "conflicting"`, preserved its thermal tier (`probable_wildfire`, `!= "externally_confirmed_wildfire"`), and `explain_event` returned Spanish conflict wording (`"Sin conclusión: las fuentes externas se contradicen"` and `"Las fuentes externas se contradicen."`) alongside `inherited_external_evidence`.
7. **Verification:** `tests/redteam/test_independent_integration_redteam.py::test_ir01_contradictory_inherited_evidence_across_merged_children` (passed).
8. **Residual Risk / Notes:** None.

---

### `RR-E02` — Mixed-Quality Evidence & Conflicting Labels in Merged Family (`IR-02`)
1. **ID:** `RR-E02`
2. **Classification:** `VERIFIED`
3. **Severity:** Medium
4. **Affected Files & Symbols:**
   - `humo_platform/models/evidence_family.py`: `merge_family_evidence`
   - `humo_platform/storage/repository.py`: `EventRepository.attach_external_evidence`, `EventRepository.explain_event`
5. **Problem:** A newer `unverified_reference` stub on the canonical event sharing `(source_agency, record_id, evidence_type, stance, hypothesis, phenomenon_label)` with an older `verified_primary_source` on a merged child could overwrite the verified primary record; additionally, conflicting `phenomenon_label` values across merged family members could be collapsed.
6. **Fix:** No defect found. `merge_family_evidence` ranked verified records above unverified ones regardless of timestamp, confirming the canonical event as `externally_confirmed_wildfire`, and preserved both `"wildfire"` and `"landfill_urban"` labels when a conflicting record was attached to a merged child.
7. **Verification:** `tests/redteam/test_independent_integration_redteam.py::test_ir02_merged_events_mixed_quality_evidence_and_conflicting_labels` (passed).
8. **Residual Risk / Notes:** None.

---

### `RR-E03` — Event Split With Simultaneous Incoming Detections (`IR-03`)
1. **ID:** `RR-E03`
2. **Classification:** `VERIFIED`
3. **Severity:** High
4. **Affected Files & Symbols:**
   - `humo_platform/pipeline.py`: `HumoPipeline._process_normalized_batch`
   - `humo_platform/engine/associator.py`: `associate_detections`, `EventSplitCollisionError`
   - `humo_platform/storage/repository.py`: `EventRepository.validate_reconciliation_batch`
5. **Problem:** When a reprocessing batch causes an existing event to split while simultaneously introducing new incoming detections, inserting the new detections before aborting would leave orphaned rows in `detections`.
6. **Fix:** No defect found. `HumoPipeline._process_normalized_batch` raised `EventSplitCollisionError` during `associate_detections` (before `insert_detections_idempotent`), leaving `DetectionORM` and `FireEventORM` counts unchanged with zero orphaned detections.
7. **Verification:** `tests/redteam/test_independent_integration_redteam.py::test_ir03_event_split_aborts_atomically_with_zero_orphaned_detections` (passed).
8. **Residual Risk / Notes:** None.

---

### `RR-E04` — Wildfire Near Cataloged Volcano & Mixed Signal (`IR-04`)
1. **ID:** `RR-E04`
2. **Classification:** `VERIFIED`
3. **Severity:** Medium
4. **Affected Files & Symbols:**
   - `humo_platform/engine/classifier.py`: `classify_event_evidence`, `CLASSIFICATION_POLICIES`
   - `humo_platform/engine/reference_sources.py`: `REFERENCE_VOLCANO_CATALOG`, `match_reference_volcano`
5. **Problem:** Detections near a cataloged volcano (`Volcán Villarrica`, `GVP-357120`) must behave distinctly under `legacy_v1_3` vs `proximity_free_v1`, and mixed volcanic/vegetation detections must be flagged as ambiguous rather than misclassified.
6. **Fix:** No defect found. Under `legacy_v1_3`, vegetation-typed detections inside the edifice classified as `volcanic_or_persistent_source` (`R3_VOLCANIC_OR_STATIC_SOURCE`), whereas `proximity_free_v1` classified them as `probable_wildfire` with `proximity_to_cataloged_volcano_requires_verification`. Mixed volcanic + outside-caution vegetation detections classified as `unclassified` (`R3B_MIXED_VOLCANIC_AND_NON_VOLCANIC_AMBIGUOUS`) with `mixed_volcanic_and_vegetation_thermal_signal` under both policies.
7. **Verification:** `tests/redteam/test_independent_integration_redteam.py::test_ir04_wildfire_near_cataloged_volcano_policies_and_mixed_signal` (passed).
8. **Residual Risk / Notes:** None.

---

### `RR-E05` — Recurrent Thermal Site + Verified Wildfire Document (`IR-05`)
1. **ID:** `RR-E05`
2. **Classification:** `VERIFIED`
3. **Severity:** Medium
4. **Affected Files & Symbols:**
   - `humo_platform/engine/site_history.py`: `SiteHistory`
   - `humo_platform/engine/classifier.py`: `classify_event_evidence`
   - `humo_platform/storage/repository.py`: `EventRepository.attach_external_evidence`, `EventRepository.explain_event`
5. **Problem:** A verified wildfire document attached to an event at a recurrent thermal site (3+ distinct prior months) must confirm `externally_confirmed_wildfire` without suppressing the `recurrent_heat_site_requires_verification` warning.
6. **Fix:** No defect found. `attach_external_evidence` preserved `site_history` from `classification_rationale_json`, promoted the event to `externally_confirmed_wildfire`, and retained `recurrent_heat_site_requires_verification` in `what_remains_uncertain` and Spanish warnings.
7. **Verification:** `tests/redteam/test_independent_integration_redteam.py::test_ir05_recurrent_thermal_site_with_verified_wildfire_document` (passed).
8. **Residual Risk / Notes:** None.

---

### `RR-E06` — Late Documentary Evidence & Temporal Consistency (`IR-06`)
1. **ID:** `RR-E06`
2. **Classification:** `VERIFIED`
3. **Severity:** High
4. **Affected Files & Symbols:**
   - `humo_platform/engine/evidence_policy.py`: `_check_temporal_consistency`, `effective_stance`, `assess_external_evidence`
5. **Problem:** Historical fires (e.g. 2013) verified in 2026 and annual yearbooks published months after the fire must be accepted, while pre-event publications and unparseable date strings must be rejected.
6. **Fix:** No defect found. A 2013 fire verified in 2026 with `published_date="2013-11-15"` (9 months post-fire) was accepted as `supports`, while pre-event `published_date="2013-02-10"` and unparseable `event_date_reported`/`published_date` strings were rejected as `unverified` (`temporal_date_inconsistent`).
7. **Verification:** `tests/redteam/test_independent_integration_redteam.py::test_ir06_late_documentary_evidence_and_temporal_consistency` (passed).
8. **Residual Risk / Notes:** None.

---

### `RR-E07` — Geographically Imprecise Documentary Records (`IR-07`)
1. **ID:** `RR-E07`
2. **Classification:** `VERIFIED`
3. **Severity:** Medium
4. **Affected Files & Symbols:**
   - `humo_platform/engine/evidence_policy.py`: `MAX_LOCALITY_OFFSET_KM`, `MAX_STANDALONE_SPATIAL_KM`, `effective_stance`
   - `humo_platform/engine/classifier.py`: `classify_event_evidence`
5. **Problem:** Spatial tolerance must adapt to `event_radius_km + 15 km` when event detections are present, fall back to `25 km` standalone, and reject negative, `NaN`, or `inf` distances.
6. **Fix:** No defect found. For an event with ~2.0 km radius, `16.5 km` confirmed `externally_confirmed_wildfire` while `17.5 km` was rejected; standalone `24.5 km` was accepted while `25.5 km`, `-0.1 km`, `NaN`, and `inf` were rejected as `spatial_distance_exceeds_tolerance`.
7. **Verification:** `tests/redteam/test_independent_integration_redteam.py::test_ir07_geographically_imprecise_documentary_records` (passed).
8. **Residual Risk / Notes:** None.

---

### `RR-E08` — Incomplete & Malformed Inputs (`IR-08`)
1. **ID:** `RR-E08`
2. **Classification:** `VERIFIED`
3. **Severity:** Medium
4. **Affected Files & Symbols:**
   - `humo_platform/ingestion/normalizer.py`: `normalize_firms_dataframe`
   - `humo_platform/engine/evidence_policy.py`: `effective_stance`
   - `humo_platform/models/domain.py`: `ExternalEvidenceRecord`
   - `humo_platform/storage/repository.py`: `EventRepository.explain_event`
5. **Problem:** Unparseable dates, missing required columns, label/hypothesis contradictions, and corrupt JSON must fail explicitly or be rejected as `unverified` rather than silently succeeding.
6. **Fix:** No defect found. `normalize_firms_dataframe` raised `ValueError` on unparseable `acq_date` and `KeyError` on missing `latitude`; `effective_stance` rejected non-wildfire labels on `vegetation_fire` and wildfire/inconclusive labels on `non_wildfire_origin`; corrupt JSON raised `ValidationError` / `json.JSONDecodeError`.
7. **Verification:** `tests/redteam/test_independent_integration_redteam.py::test_ir08_incomplete_and_malformed_inputs` (passed).
8. **Residual Risk / Notes:** None.

---

### `RR-E09` — Supersession Chains, Cycles, & Idempotent Reprocessing (`IR-09`)
1. **ID:** `RR-E09`
2. **Classification:** `VERIFIED`
3. **Severity:** Medium
4. **Affected Files & Symbols:**
   - `humo_platform/engine/evidence_policy.py`: `assess_external_evidence`
   - `humo_platform/pipeline.py`: `HumoPipeline._process_normalized_batch`
   - `humo_platform/storage/repository.py`: `EventRepository.explain_event`
5. **Problem:** Multi-step supersession chains (`R1 -> R2 -> R3`) must keep `R1` superseded, cycles (`C1 <-> C2`) must not hang or falsely supersede, and repeated idempotent pipeline runs must preserve inherited confirmation status without snapshot bloat.
6. **Fix:** No defect found. `R1 -> R2 -> R3` left `R1` and `R2` in `not_counted` while `R3` confirmed; `C1 <-> C2` terminated immediately as `conflicting`; two idempotent re-runs produced `0` new `EventSnapshotORM` rows and preserved `externally_confirmed_wildfire` and `inherited_external_evidence`.
7. **Verification:** `tests/redteam/test_independent_integration_redteam.py::test_ir09_supersession_chains_cycles_and_idempotent_reprocessing` (passed).
8. **Residual Risk / Notes:** None.

---

### `RR-E10` — Migrations, Schema Idempotency, & GeoParquet Round-Trip (`IR-10`)
1. **ID:** `RR-E10`
2. **Classification:** `VERIFIED`
3. **Severity:** Medium
4. **Affected Files & Symbols:**
   - `humo_platform/storage/repository.py`: `EventRepository.init_schema`
   - `humo_platform/models/orm.py`: `Base`
   - `migrations/001_init_postgis.sql` .. `migrations/004_v1_3_1_evidence_governance.sql`
   - `humo_platform/storage/geoparquet.py`: `export_versioned_geoparquet`
5. **Problem:** `init_schema()` must be idempotent, every ORM table and column must match the SQL migrations, and GeoParquet 1.1 exports containing merged + conflicting inherited events must round-trip cleanly with valid CRS and metadata.
6. **Fix:** No defect found. Repeated `init_schema()` succeeded; all 8 ORM tables and their columns were present in `migrations/*.sql`; GeoParquet reload confirmed `EPSG:4326` CRS, `conflicting` status and `probable_wildfire` tier on the canonical event, and non-empty `MULTIPOLYGON` geometry on canonical events (`MULTIPOLYGON EMPTY` on merged children).
7. **Verification:** `tests/redteam/test_independent_integration_redteam.py::test_ir10_migrations_schema_idempotency_and_geoparquet_roundtrip` (passed).
8. **Residual Risk / Notes:** None.
