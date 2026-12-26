# Track 08 — Scientific Validation & Protocol Report

> **Epistemic Status:** All 2012–2022 data analyzed in `reanalysis.json` is **already-inspected development data, not independent validation**. The protocol in `humo_platform/validation/protocol/` enforces this separation programmatically for future prospective/reserved evaluations.

## 1. Evaluation Protocol (`humo_platform/validation/protocol/`)

- **`splits.py` (`Registry`, `Split`, `SplitError`):** Enforces a one-way split lifecycle (`unopened` → `inspected` or `spent`). `DEV` and `VALIDATION` splits can never be opened for confirmatory use; `RESERVED` splits require `purpose="confirmatory"`, a non-developer identity, and `HUMO_RESERVED_AUDIT=1`. Overlapping date ranges in the same region are rejected, and log/state tampering is detected.
- **`prereg.py` (`make_lock`, `verify_lock`, `LockError`):** SHA-256 locks protocol documents, code (CRLF-normalized), config, split, and decision rule; `require_commit=True` requires a clean committed git SHA.
- **`run.py` (`confirm`):** Verifies the lock, spends the split before executing the evaluation (even if it raises), and returns a three-way verdict (`confirmed` / `refuted` / `inconclusive`) via `decide`.
- **`intervals.py` (`cluster_ci`, `widest_ci`, `decide`):** Computes percentile bootstrap (2,000 reps) and linearised t-intervals (`G-1` df), taking the widest CI across clustering dimensions (e.g., site, complex, fire year), and refuses CIs with `< 5` clusters.
- **`bounds.py`, `calibration.py`, `selective.py`, `power.py`:** No-assumption bounds (`bounds`), Rogan-Gladen misclassification correction (`rogan_gladen`), calibration/Brier comparison (`calibration_report`), risk-coverage (`risk_coverage`), and cluster power simulation (`simulate_power`, `required_units`).
- **Interval Calibration (`sim_intervals.json`):** Across 48 Monte Carlo scenarios (`clusters` ∈ {6, 10, 20, 40}, `mean_size` ∈ {1, 5, 20}, `p` ∈ {0.5, 0.85}, `icc` ∈ {0.1, 0.4}), naive `wilson_events` coverage drops as low as `0.352` (`clusters=6, mean_size=20, icc=0.4`), whereas the clustered interval (`cluster_ci`; `widest_ci` itself was not simulated) maintains `0.912–1.000` coverage.

## 2. Adversarial Re-analysis R1–R12 (`reanalysis.json`, `REANALYSIS.md`)

Verdicts follow the pre-committed rule (`HOLDS`, `WEAKENS`, `FALLS` using widest cluster CIs across site/complex/year):

| # | Claim Attacked | Verdict | Key Numbers & Widest Cluster CIs |
|---|---|---|---|
| **R1** | Detection of mapped fires (E1) | **WEAKENS** | Overall `75/118` (`0.636`, CI `[0.526, 0.727]`, chance-corrected `0.624`); `>=100 ha` `36/40` (`0.900`, CI `[0.748, 0.977]`), `25-100 ha` `24/40` (`0.600`, CI `[0.431, 0.748]`), `10-25 ha` `15/38` (`0.395`, CI `[0.237, 0.563]`). Confounded by `datesrc`: `all\|hotspot` `38/40` (`0.950`, CI `[0.796, 1.0]`) vs `all\|other` `37/78` (`0.474`, CI `[0.339, 0.602]`); `47.8%` of TEST fires are in 2021. |
| **R2** | `probable_wildfire` 47% mapped (E2/E8) | **WEAKENS** | `18/38` (`0.474`, widest CI `[0.208, 0.740]`). With `52.6%` unresolved, no-assumption `is_vegetation_fire` bounds are `[0.474, 1.0]` (CI `[0.208, 1.0]`); E8 scar sample since `2018-12-15` (`4/8`) gives `0.766` (sampling range `[0.551, 1.0]`). |
| **R3** | Signal model beats tier & is calibrated (E4) | **HOLDS** | Beats tier on Brier in all honest folds: `leave_year_out` `-0.027` (CI `[-0.039, -0.015]`, slope `1.053`, intercept `0.063`), `leave_latitude_block_out` `-0.028` (CI `[-0.042, -0.015]`), `dev_to_test` `-0.024` (CI `[-0.045, -0.004]`). *(2012–2022 dev data only.)* |
| **R4** | "13 of 15" prototype statement | **WEAKENS** | `13/15` (`0.867`, widest site CI `[0.518, 1.0]`, only 3 years so year CI omitted; 9 complexes). Sensitive to threshold (`0.3`: `18/25`, `0.5`: `13/15`, `0.7`: `9/10`). |
| **R5** | TEST is independent of DEV | **FALLS** | `120/173` (`69.4%`) TEST events are within 5 km of a DEV event (`22/54` sites shared; `34/38` recurrent TEST events at 1 site). On the `53` new-place TEST events, `brier_diff_new_places = -0.035` with widest CI `[-0.080, 0.010]` (includes `0`). Spatial residual correlation persists out to 20 km (`0-1 km` `r=0.128, p=0.008`). |
| **R6** | Recurrence marks 0 fires (E3) | **WEAKENS** | Full 36-month history starts `2015-02-18` (`105/220` DEV events, `32/54` ref). `0/32` DEV_full and `0/30` TEST ref flagged, but upper 95% CI bound is `[0.0, 0.088]`; non-ref flagging rises from `5.4%` (`DEV_truncated`) to `13.7%` (`DEV_full`) to `25.9%` (`TEST`, CI `[0.0, 0.683]`). |
| **R7** | Scar test 24/29 and 1/28 (E6) | **WEAKENS** | `fire` `24/29` (`0.828`, CI `[0.534, 1.0]`), `control_minus_1y` `1/28` (`0.036`, CI `[0.0, 0.267]`), only 4 years. Unconditional chain (`detected AND scar_found`) is `17/36` (`0.472`, CI `[0.306, 0.640]`). |
| **R8** | 12/40 unreferenced scars, 0/11 recurrent (E8) | **WEAKENS** | Bounds `[0.300, 0.350]` (CI `[0.105, 0.621]`), Rogan-Gladen corrected `0.334` (`true_scar_share_given_test_errors` `[0.0, 1.0]`). Recurrent `0/11` is from `1` site (`clusters=1`, CI omitted; Fisher `p=0.017` vs `12/29`). |
| **R9** | No algorithm beats production (E2) | **WEAKENS** | DEV `2km - prod = +0.051` (CI `[0.010, 0.095]`, MDD `0.057`); TEST `-0.012` (CI `[-0.034, 0.010]`, MDD `0.030 > 0.02` margin; only `3/20` complexes differ). |
| **R10** | Area interval fails coverage (E5) | **WEAKENS** *(corrected 2026-12-26)* | `13/19` (`0.684`, widest CI `[0.419, 0.895]`). The registered interval is nominal `0.90` with an acceptance range of `0.80-0.97`, not `0.95`. The clustered interval includes `0.80`, so failure is likely but not shown. Withdrawing the hectares estimate still stands: nothing shows that it works. |
| **R11** | Signal "does not transfer" to Chile | **WEAKENS** | Chile has lower ref rate at every `n` bin (`>=25`: `0.366` vs `0.886`), `16.1%` recurrent sites, `86/201` non-ref `>=25` events; region, matching rule, and label definitions are confounded. |
| **R12** | MCD64A1 "almost blind" `<100 ha` (E7) | **HOLDS** | `<100 ha`: `2/78` (`0.026`, widest CI `[0.0, 0.100]`) vs `>=100 ha`: `31/40` (`0.775`, widest CI `[0.548, 0.914]`). |

The totals are therefore 2 HOLD (R3, inside development data, and R12), 9 WEAKEN and 1 FALLS.

**Limits found by the independent verification.** No split registry is committed, so the protocol does not enforce anything yet. One
of the 58 fire complexes has events in both splits.

## Verification

- `python -m pytest tests/test_science_protocol.py -q --tb=short`: **23 passed**.
