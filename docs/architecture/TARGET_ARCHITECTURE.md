# HUMO Target Architecture

## 1. Reconstructed Current Architecture (`measure.py` Metrics)

Measured from `docs/architecture/measure.py` (saved in `docs/architecture/architecture_metrics.json`):

- **Codebase size**: 48 modules, 6,416 total lines, of which 4,499 lines (70.1%) are reachable from CLI entry points.
- **Unreachable from entry points (13 modules, 1,917 lines)**:
  - `humo_platform.epistemic.*`: `fire_events` (115), `identity` (85), `registry` (99), `rules` (72), `types` (205)
  - `humo_platform.intelligence.*`: `contracts` (105), `resolver` (234)
  - `humo_platform.validation.*`: `legacy_metrics_v1_3` (121), `mcd64a1` (189), `metrics` (160), `s2_dnbr` (377), `s2_radiometry` (68), `sampling` (72)
- **Dependency cycles**: `[]` (acyclic package graph).
- **Top fan-in**: `humo_platform.time_utils` (9), `humo_platform.models.domain` (9), `humo_platform.engine.geo` (6), `humo_platform.epistemic.types` (5), `humo_platform.territory.sources` (4), `humo_platform.config` (2).
- **Top fan-out**: `humo_platform.pipeline` (10), `humo_platform.storage.repository` (6), `humo_platform.engine.associator` (6), `humo_platform.territory.__main__` (4), `humo_platform.ingestion.deduplicator` (4), `humo_platform.engine.classifier` (4).
- **Longest functions**:
  - `humo_platform.engine.associator.associate_detections` (402 lines)
  - `humo_platform.engine.classifier.classify_event_evidence` (227 lines)
  - `humo_platform.pipeline._process_normalized_batch` (141 lines)
  - `humo_platform.intelligence.resolver.resolve` (119 lines)
  - `humo_platform.validation.legacy_metrics_v1_3.compute_validation_metrics` (109 lines)
  - `humo_platform.storage.repository.explain_event` (106 lines)
  - `humo_platform.ingestion.normalizer.normalize_firms_dataframe` (105 lines)
  - `humo_platform.ingestion.deduplicator.deduplicate_and_reconcile` (103 lines)
  - `humo_platform.storage.geoparquet.export_versioned_geoparquet` (96 lines)
  - `humo_platform.cli.main` (86 lines)

## 2. Coupling and Dead-Code Findings

1. **Implicit configuration outside `config_hash`**:
   While `config_hash` covers 12 parameters (`base_assoc_km`, `bbox`, `close_hours`, `cooling_hours`, `engine_version`, `firms_sources`, `local_tz_offset_hours`, `max_gap_hours`, `nrt_sp_dist_tol_km`, `nrt_sp_modis_dist_tol_km`, `nrt_sp_time_tol_sec`, `overpass_gap_minutes`), 7 modules reached by the pipeline hold behavioral constants outside `config_hash`:
   - `humo_platform.engine.evidence_policy` (`VERIFIED`)
   - `humo_platform.engine.geo` (`EARTH_RADIUS_KM`, `PATAGONIA_REFERENCE_LOCALITIES`)
   - `humo_platform.engine.product_text` (`LABELS_ES`, `COVERAGE_NOTE_ES`, `NO_AREA_ES`)
   - `humo_platform.engine.reference_sources` (`REFERENCE_VOLCANO_CATALOG`, `KNOWN_EMISSION_POINTS`)
   - `humo_platform.engine.site_history` (`RULE_VERSION`, `RADIUS_KM`, `WINDOW_DAYS`, `LAG_DAYS`, `MIN_MONTHS`, `DAY`)
   - `humo_platform.ingestion.firms_client` (`FIRMS_AREA_URL`, `SUPPORTED_FIRMS_SOURCES`)
   - `humo_platform.ingestion.normalizer` (`_SOURCE_PRODUCT_DEFAULTS`, `_SATELLITE_ALIASES`)
2. **Defined and unused inside `humo_platform` (15 symbols)**:
   Includes the new epistemic/intelligence layer (`epistemic.fire_events.adapt_event`, `epistemic.identity.record_draft`, `epistemic.registry.core_methods`, `epistemic.rules.check_publishable`, `intelligence.contracts.Engine`, `intelligence.contracts.Resolver`, `intelligence.resolver.resolve`), validation entry points (`validation.mcd64a1.verify_event_mcd64a1`, `validation.s2_dnbr.verify_event_s2_dnbr`, `validation.metrics.compute_validation_report`, `validation.legacy_metrics_v1_3.compute_validation_metrics`, `validation.sampling.assign_sites`, `validation.sampling.draw_prospective_sample`), `engine.geo.haversine_min_vec`, and `storage.repository.reconstruct_detection_state`.
3. **Pipeline monolith concentration**: `pipeline._process_normalized_batch` (fan-out 10) and `engine.associator.associate_detections` (402 lines) + `engine.classifier.classify_event_evidence` (227 lines) concentrate grouping, classification, and persistence coupling.

## 3. Evaluation of Intelligence Engines and Resolver

### Existing Engines (`humo_platform.engine.*`)
- **Thermal / Event Grouping (`associator.py`, `geo.py`, `classifier.py`)**: Tightly coupled to `models.domain` and `storage`. `associate_detections` (402 lines) mixes spatial/temporal clustering with event attribute synthesis. `geo.py` defaults to circular thermal envelopes (not burned area).
- **Site Context (`site_history.py`, `reference_sources.py`)**: Static constants (`RADIUS_KM`, `WINDOW_DAYS`, `REFERENCE_VOLCANO_CATALOG`, `KNOWN_EMISSION_POINTS`) sit outside `config_hash`.
- **Evidence Policy (`evidence_policy.py`)**: Encodes classification rules and verification gating inline rather than emitting typed epistemic findings.
- **Burn / Validation (`validation/s2_dnbr.py`, `validation/mcd64a1.py`)**: Unreachable from CLI; historically conflated access errors with clouds or lacked explicit coverage semantics.

### New Intelligence Contract & Resolver (`humo_platform.intelligence.*` & `epistemic.*`)
- **Contract 1.1 (`intelligence/contracts.py`)**: Enforces single-question `Finding` objects (`event_grouping`, `site_context`, `thermal_signal`, `burned_surface`, `documentary_evidence`) with strict `epistemic_level` (`inference`, `estimate`, `external_confirmation`), `result_status`, `stance` (`supports`, `contradicts`, `contested`, `neutral`), `inputs` (`InputRef` with `content_sha256`), and `maturity`.
- **Key epistemic invariants**:
  - Simulations/forecasts cannot enter `Finding.inputs`.
  - Non-`value` results (`missing`, `failed`, `verified_absence`) must take `neutral` stance.
  - Only `documentary_evidence` can take `contradicts` or `contested` stances (and must cite at least one `external_record`).
  - `site_context` with a value must declare `recurrent_or_static`.
- **Resolver (`intelligence/resolver.py`, `RESOLVER_VERSION = "0.1"`)**:
  - Deterministic, order-independent resolution (`resolve(findings, subject)`), deduplicating by content-addressed `finding_id` (`FND-<24hex>`).
  - Deduplicates independent evidence lines via `_independent_lines` using non-`detection_set` `InputRef` keys.
  - Applies ordered policy rules `R1`–`R7` (`contradictory_evidence`, `documented_fire`, `documented_other_origin`, `burned_surface_observed`, `recurrent_source_to_verify`, `signal_consistent_with_fire`, `insufficient_information`), placing obsolete `thermal_signal` findings on older `detection_set` versions into `set_aside`.
  - Currently `experimental` / off the default pipeline (`NotQuantified(reason="resolution_rules_not_validated")`).
- **Epistemic Core (`epistemic/registry.py`, `rules.py`, `fire_events.py`)**:
  - `registry.py` defines `PREDICATES`, `METHOD_OF`, `VALID_RANGE`, and classifies every stored field in `DETECTION_FIELD_CLASS` and `EVENT_FIELD_CLASS`.
  - `rules.py` (`check_publishable`) enforces `E-01` through `E-10` gates; all methods default to `gate_status="pending"` until Scientific Gate approval.
  - `fire_events.py` (`adapt_event`) bridges stored events to 5 draft assertions in memory.

## 4. Target Architecture Contracts

1. **Engine Isolation**: Each intelligence engine implements `Engine.assess(subject, **data) -> Finding` for exactly one `Question`. Engines never read each other's `Finding`s.
2. **Versioned Inputs & Config**: All behavioral constants (site history windows, reference catalogs, radiometric thresholds) must be hashed into `InputRef.content_sha256` or `config_hash` so findings are reproducible.
3. **Resolver Boundary**: Only `intelligence.resolver.resolve` combines `Finding`s into a `Conclusion` with explicit `decisive`, `contradictions`, `set_aside`, `missing`, `caveats`, and `independent_support_lines`.
4. **Publication Gate**: Draft assertions produced by `epistemic.fire_events.adapt_event` (or future engine adapters) must pass `epistemic.rules.check_publishable` before leaving memory or entering public exports.

## 5. Components to Retire / Refactor

- **Retire / archive**:
  - `humo_platform.validation.legacy_metrics_v1_3` (superseded by current validation/epistemic metrics).
  - Unused helper `humo_platform.engine.geo.haversine_min_vec` (if no external caller requires it).
- **Refactor / decouple**:
  - Split `humo_platform.engine.associator.associate_detections` (402 lines) and `classifier.classify_event_evidence` (227 lines) into smaller, single-responsibility functions emitting `Finding`s.
  - Wire `humo_platform.intelligence.resolver` and `epistemic.rules.check_publishable` behind an explicit opt-in CLI/pipeline stage once Scientific Gate approval (`gate_status`) is granted.
