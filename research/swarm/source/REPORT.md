# Track 04 — Source Intelligence Report

> **Epistemic Status:** All S1–S3 runs use 2012–2022 FIRMS VIIRS S-NPP lab data, which is **already-inspected development data, not independent validation**. Reported quantities are flag rates and policy agreement, never precision (no complete catalogue of non-fire sources exists).

## S1 — Rule R3 Audit & `proximity_free_v1` Policy (`results/s1_r3_audit.json`)

- **Default policy unchanged:** Over all `1,922` lab events, the SHA-256 digest of serialized `classify_event_evidence` outputs under the default policy (`2a16cfbce7055234f4790644f467252b65fb167a7eac9c5d9f00dc713fc55abb`) is **identical** (`default_unchanged: true`) to `swarm/base` (`3e46420`).
- **Proximity-only decisions:** Of `256` events receiving the legacy `volcanic_or_persistent_source` label, **`35`** (`13.7%`) were decided by proximity alone (`static_share <= 0.5`):
  - All **`35`** are at **Volcán Villarrica**.
  - `22` of the `35` have `static_share == 0` (no static FIRMS type at all).
  - Site history breakdown: `30` `recurrent`, `5` `insufficient_history`.
  - Detections per event: min `1`, median `2`, max `174`.
- **Effect of opt-in `proximity_free_v1`:**
  - The `35` Villarrica proximity-only events reclassify to: `thermal_detection` (`16`), `unclassified` (`8`), `suspected_wildfire` (`6`), `probable_wildfire` (`5`).
  - **All `35`** retain the `proximity_to_cataloged_volcano_requires_verification` uncertainty flag.
  - (`1` additional event moved from `unclassified` to `probable_wildfire`.)

- **What this does not show (added 2026-12-26).** Removing the proximity rule is not an improvement by itself. The 11 events that become
  `probable_wildfire` or `suspected_wildfire` are weak detections at the volcano (2 to 4 detections, FRP below 6 MW), 10 of them at sites
  with recurrent heat, and none overlaps a mapped fire. For them the volcanic label is the more plausible one. The policy stays off by
  default. Events labelled by proximity alone now carry the flag `source_label_by_proximity_only`.

## S2a — Natural Site Silence (not pre-registered)

The registered S2 experiment (a revised site-history rule) was never run. S2a is descriptive and was added later.

## S2a results: Natural Site Silence in DEV (`results/s2a_silence.json`)

- Across `1,017` sites in DEV (`t < 2016-07-01`), the distribution of longest silence (days) `[p50, p90, p95, p99, max]` by search radius is:
  - **50 km:** `[159, 318, 350, 562, 718]` days
  - **100 km:** `[96, 163, 167, 179, 210]` days
  - **200 km:** `[25, 79, 79, 79, 96]` days

## S3 — Volcano Anchor Impact in Associator (`results/s3_associator_volcano.json`)

- Re-running `associate_detections` with vs without `match_reference_volcano`:
  - Total events: `1,922` with anchor vs `1,918` without anchor.
  - Changed event groups: **`6`** events with anchor vs **`2`** events without anchor.
  - Detections involved: `328` (`256` FIRMS type `0`, `72` FIRMS type `1`), localized to `lat [-39.43883, -39.39914]`, `lon [-71.99226, -71.89973]` (Volcán Villarrica).
  - `33` events were founded within `2 km` of a catalogued volcano by a vegetation-type (`firms_type == 0`) detection.

## S4 — Recurrent-Site Discovery Status

- Pre-registered in `PREREGISTRATION.md` (comparing M0 month-count baseline against M1 episodes, M2 published Remote Sensing 2026 method, M3 entropy-filtered episodes, OSM/GVP secondary checks, and `>= 0.80` seasonality filter), **not yet executed** (no `s4_*.py` or `s4_*.json` artifacts present).

## Verification

- `python -m pytest tests/test_source_classifier_policy.py -q --tb=short`: **4 passed**.
