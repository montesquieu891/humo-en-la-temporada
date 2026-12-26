# Front B — Evidence Policy & Persistence Audit (`RR-B01`..`RR-B08`)

**Scope:** Evidence governance (`evidence_policy.py`, `classifier.py`, `evidence_family.py`, `evidence/engine.py`) and persistence/pipeline atomicity (`storage/repository.py`, `pipeline.py`).  
**78-Event v1.3.1 vs v1.3.3 Policy Comparison (`research/swarm/evidence/compare_v1_3_1_78_events.py`):**
- Events compared: `78` (`220` external evidence records)
- CSV mismatches under `v1.3.1`: `0`
- Changed under `v1.3.3` (with `event_window` & `event_radius_km`): `0 / 78`
- Changed under `v1.3.3` (with `event_window` & `event_radius_km=0.0`): `0 / 78`
- Changed under `v1.3.3` (without `event_window` & `event_radius_km=None`): `0 / 78`

---

## Findings

### `RR-B01` — Event-Radius-Aware Spatial Tolerance (`EP-01`)
1. **ID:** `RR-B01`
2. **Classification:** `VERIFIED`
3. **Severity:** Medium
4. **Affected Files & Symbols:**
   - `humo_platform/engine/evidence_policy.py`: `MAX_LOCALITY_OFFSET_KM`, `MAX_STANDALONE_SPATIAL_KM`, `effective_stance`, `assess_external_evidence`
   - `humo_platform/engine/classifier.py`: `classify_event_evidence`
5. **Problem:** A flat `MAX_DOCUMENTARY_SPATIAL_KM = 50.0` was too permissive for small/point events while ignoring actual event spatial spread (`max_radius_from_centroid_km`) and failing to reject `NaN`/`inf` distances.
6. **Fix:** Replaced `MAX_DOCUMENTARY_SPATIAL_KM` with `MAX_LOCALITY_OFFSET_KM = 15.0` and `MAX_STANDALONE_SPATIAL_KM = 25.0`. Added `event_radius_km: Optional[float] = None` to `effective_stance` and `assess_external_evidence`, passed from `classify_event_evidence` using `max_radius_from_centroid_km`. Rejects `spatial_distance_km` if not `math.isfinite(...)`, `< 0`, or `> (event_radius_km + 15.0 if event_radius_km is not None else 25.0)`.
7. **Verification:** Covered by `test_ep01_spatial_tolerance_constants_and_bounds` and `test_ep01_classifier_passes_event_radius_km` in `tests/test_evidence_audit_fixes.py`, plus `compare_v1_3_1_78_events.py` (`0/78` status changes even at `event_radius_km=0.0`).
8. **Residual Risk / Notes:** None.

---

### `RR-B02` — Historical Fire Era Floor & Malformed Date Rejection (`EP-02`)
1. **ID:** `RR-B02`
2. **Classification:** `VERIFIED`
3. **Severity:** High
4. **Affected Files & Symbols:**
   - `humo_platform/engine/evidence_policy.py`: `_check_temporal_consistency`, `effective_stance`
5. **Problem:** `_check_temporal_consistency` enforced `too_old = verified_date - timedelta(days=3652)` when `event_window is None`, falsely rejecting 2012–2016 fires verified in 2026. Additionally, non-empty unparseable `event_date_reported` or `published_date` strings silently returned `None` from `_parse_date_window` and passed without rejection.
6. **Fix:** Removed `too_old` (3652-day cutoff). Added explicit rejection (`temporal_date_inconsistent`) when `event_date_reported` or `published_date` is non-empty after `.strip()` and `_parse_date_window` returns `None`. Enforced `dw[1] >= date(2000, 1, 1)` (Terra/MODIS floor) and `dw[0] <= verified_date + timedelta(days=1)` in **all** modes (with or without `event_window`).
7. **Verification:** Covered by `test_ep02_historical_2012_fire_verified_in_2026_is_accepted`, `test_ep02_invalid_or_out_of_era_dates_rejected_in_all_modes`, and `test_ep02_whitespace_date_is_treated_as_empty` in `tests/test_evidence_audit_fixes.py`.
8. **Residual Risk / Notes:** Legacy test `tests/test_v1_3_1_evidence_policy.py::test_defect_c_temporal_date_inconsistency_rejected` (line 209) asserts `published_date="2010-01-01"` is rejected against `NOW=2026-12-25` (testing the removed 3652-day rule); that unowned test fixture should be updated by the test owner.

---

### `RR-B03` — Event Window Overlap & Late Evidence Allowance (`EP-03`)
1. **ID:** `RR-B03`
2. **Classification:** `VERIFIED`
3. **Severity:** Medium
4. **Affected Files & Symbols:**
   - `humo_platform/engine/evidence_policy.py`: `_check_temporal_consistency`
5. **Problem:** Temporal window checks needed explicit verification that `event_date_reported` overlaps `[ev_start - 30d, ev_end + 30d]` while `published_date` allows late post-event publication (months/years later) and rejects pre-event publication (`pd[1] < ev_start - 1d`).
6. **Fix:** Unified `_check_temporal_consistency` so era/future bounds run in all modes and `event_window` enforces `ed` overlap with `[ev_start - 30d, ev_end + 30d]` and `pd[1] >= ev_start - timedelta(days=1)`.
7. **Verification:** Covered by `test_ep03_late_publication_allowed_and_pre_event_rejected` in `tests/test_evidence_audit_fixes.py` and `0/78` changes in `compare_v1_3_1_78_events.py`.
8. **Residual Risk / Notes:** None.

---

### `RR-B04` — Category & Hypothesis Coherence (`EP-04`)
1. **ID:** `RR-B04`
2. **Classification:** `VERIFIED`
3. **Severity:** High
4. **Affected Files & Symbols:**
   - `humo_platform/engine/evidence_policy.py`: `effective_stance`
5. **Problem:** `vegetation_fire` + `supports` only checked `_NON_WILDFIRE_LABELS`, allowing `"inconclusive"` or `"unverifiable_cloud_occluded"` `phenomenon_label` to confirm a wildfire. `non_wildfire_origin` + `supports` did not reject `"wildfire"`, `"inconclusive"`, or `"unverifiable_cloud_occluded"`.
6. **Fix:** Required `phenomenon_label == "wildfire"` when `hypothesis == "vegetation_fire"` and `stance == "supports"` (rejecting `"agricultural_or_controlled_burn"` as `"controlled_burn_cannot_confirm_wildfire"` and any other non-wildfire/inconclusive label as `"phenomenon_label_contradicts_wildfire_hypothesis"`). Rejected `phenomenon_label in {"wildfire", "inconclusive", "unverifiable_cloud_occluded"}` when `hypothesis == "non_wildfire_origin"` and `stance == "supports"` as `"phenomenon_label_contradicts_non_wildfire_hypothesis"`.
7. **Verification:** Covered by `test_ep04_hypothesis_phenomenon_coherence` and `test_ep04_valid_non_wildfire_origin_accepted` in `tests/test_evidence_audit_fixes.py`, plus `0/78` changes in `compare_v1_3_1_78_events.py`.
8. **Residual Risk / Notes:** Pre-existing unowned tests in `tests/test_data_rt01_rt02_repository.py` (`test_rt01_attach_to_child_after_merge_updates_canonical_and_explain`, `test_rt01_attach_before_merge_and_contradiction_preserved`, `test_rt01_event_without_detections_uses_assessment_and_annotate_inherited`) construct `_ext(...)` with `stance="supports"` without setting `phenomenon_label="wildfire"` (defaulting to `"inconclusive"`), so those 3 fixtures now fail until updated to specify `phenomenon_label="wildfire"`.

---

### `RR-B05` — Transitive Supersession Chains & Cycle Detection (`EP-05`)
1. **ID:** `RR-B05`
2. **Classification:** `VERIFIED`
3. **Severity:** Medium
4. **Affected Files & Symbols:**
   - `humo_platform/engine/evidence_policy.py`: `assess_external_evidence`
5. **Problem:** Supersession only checked 1-hop (`r.superseded_by_record_id in usable`), failing on multi-step chains (`A -> B -> C`) and lacking explicit cycle detection.
6. **Fix:** Implemented `_is_superseded(r)` in `assess_external_evidence` to walk `superseded_by_record_id` transitively with a `visited` set for cycle detection, marking `r` superseded iff the chain reaches a non-superseded record whose own `effective_stance` is `supports` or `refutes` without hitting a cycle.
7. **Verification:** Covered by `test_ep05_transitive_supersession_and_cycles` in `tests/test_evidence_audit_fixes.py`.
8. **Residual Risk / Notes:** None.

---

### `RR-B06` — Merge Family Evidence Deduplication (`EP-06`)
1. **ID:** `RR-B06`
2. **Classification:** `VERIFIED`
3. **Severity:** Medium
4. **Affected Files & Symbols:**
   - `humo_platform/models/evidence_family.py`: `merge_family_evidence`
5. **Problem:** Deduplication key omitted `phenomenon_label` and compared only `verified_at_utc`, allowing a newer unverified record to overwrite an older verified record with the same `(source_agency, record_id, evidence_type, stance, hypothesis)`.
6. **Fix:** Added `r.phenomenon_label` to deduplication key `k` and ranked `(r.verification_class in verified_classes, r.verified_at_utc)` so verified primary/secondary records always beat unverified records before comparing `verified_at_utc`. Kept `evidence_family.py` imports restricted to `humo_platform.models`.
7. **Verification:** Covered by `test_ep06_merge_family_dedup_keeps_different_phenomenon_and_prefers_verified` in `tests/test_evidence_audit_fixes.py` and `tests/test_module_contracts.py`.
8. **Residual Risk / Notes:** None.

---

### `RR-B07` — Repository No-Detection Path, `explain_event`, & Pipeline Pre-Flight Atomicity (`EP-07`)
1. **ID:** `RR-B07`
2. **Classification:** `VERIFIED`
3. **Severity:** High
4. **Affected Files & Symbols:**
   - `humo_platform/storage/repository.py`: `EventRepository.attach_external_evidence`, `EventRepository.explain_event`, `EventRepository.validate_reconciliation_batch`
   - `humo_platform/pipeline.py`: `HumoPipeline._process_normalized_batch`
5. **Problem:**
   - `attach_external_evidence` `else:` branch (no detections) called `assess_external_evidence(family_ext)` without `event_window` and did not reset `evidence_tier = "unclassified"` when `status == "conflicting"` on an `"externally_confirmed_wildfire"` event.
   - `explain_event` omitted `external_status`, `lifecycle_status`, and `last_seen_utc` when calling `describe_event(...)`.
   - `HumoPipeline._process_normalized_batch` wrote detections (`insert_detections_idempotent`, `apply_provider_updates`, `mark_nrt_superseded`) before running `associate_detections` and RT-02 validation, leaving orphaned detections in the DB if reconciliation failed.
6. **Fix:**
   - Passed `event_window=(ensure_utc(canon_ev.first_seen_utc), ensure_utc(canon_ev.last_seen_utc))` in `attach_external_evidence` `else:` branch and reset `canon_ev.evidence_tier = "unclassified"` when `assessment.status == "conflicting"` and `canon_ev.evidence_tier == "externally_confirmed_wildfire"`.
   - Passed `external_status=ev.external_confirmation_status`, `lifecycle_status=ev.lifecycle_status`, `last_seen_utc=ensure_utc(ev.last_seen_utc)` to `describe_event(...)` in `explain_event`.
   - Added public `EventRepository.validate_reconciliation_batch(events, links)` and updated `HumoPipeline._process_normalized_batch` to build the combined detection list in memory, run `associate_detections` + `validate_reconciliation_batch` **before** any DB detection writes.
7. **Verification:** Covered by `test_ep07_attach_no_detections_uses_event_window_and_resets_conflicting_tier` and `test_ep07_pipeline_preflight_validation_leaves_zero_orphaned_detections` in `tests/test_evidence_audit_fixes.py`.
8. **Residual Risk / Notes:** None.

---

### `RR-B08` — Documentary Evidence Engine Maturity (`EP-08`)
1. **ID:** `RR-B08`
2. **Classification:** `VERIFIED`
3. **Severity:** Low
4. **Affected Files & Symbols:**
   - `humo_platform/evidence/engine.py`: `DocumentaryEvidenceEngine.assess`
5. **Problem:** `DocumentaryEvidenceEngine.assess` hardcoded `maturity="verified"` even when `"undetermined_origin"` was present in `limitations`.
6. **Fix:** Set `maturity="partially_verified" if "undetermined_origin" in limitations else "verified"`.
7. **Verification:** Covered by `test_ep08_documentary_engine_maturity_for_undetermined_origin` in `tests/test_evidence_audit_fixes.py` and `tests/test_evidence_provenance.py`.
8. **Residual Risk / Notes:** None.
