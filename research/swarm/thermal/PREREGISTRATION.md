# T02 pre-registration (committed before any run on 2017-2022 or any Chile decomposition)

Written 2026-12-25. TEST (fire years 2017-2022) and Chile **were already inspected** by earlier research: whatever comes out is
already-inspected development data, not validation. The outcome everywhere is "the event overlaps a mapped fire >= 10 ha";
its complement is never "no fire". Seed 20261225. Intervals: percentile bootstrap by unit (events within 5 km or in one complex)
and by fire year; the **wider** one decides.

## What was seen before writing this
DEV only for T1 and T4 (all variants listed below). For Chile: the published E4 table, plus base rates by month, latitude and
fire year, and the number of reference events at recurrent sites (51 to fire year 2016, 32 later).

## T1. Open events: does recalibrating by elapsed time beat the frozen model fed with the partial count?
- Unit of analysis: online fragment alive h = 6, 12, 24, 48, 72 h after its first detection, with only what was known then
  (`landmarks.py`; later merges are not used). Domain of use: study area, not a recurrent site, not typed as static by FIRMS.
- Variants tried on DEV (5-fold CV by unit, equal weight per horizon). Brier difference against the final-count model refitted
  inside each fold: shift per horizon -0.008; log n + log h -0.007; with interaction -0.007; + FRP -0.004; + quiet hours -0.010;
  + overpasses -0.007; all -0.005. **Every DEV interval includes 0.** Simplest within one SE: **one intercept shift per horizon,
  frozen slope** (5 numbers, fitted on DEV).
- Primary metric: Brier difference (candidate - frozen on partial count), mean of the 5 horizons, on TEST.
- **Adopt only if** (a) the upper limit of its 95% interval is < 0, (b) the same against a constant DEV rate per horizon, and
  (c) |observed - mean predicted| is smaller than the frozen model's. Otherwise: discard, and the engine abstains on open events.
- Expected: about 30 reference events, so a real gain of 0.01 can easily be missed. A failure is "not shown", not "no effect".

## T3. Why does the model fail in Chile? (descriptive, no adoption)
Excess log-loss of the frozen model over the best monotone function of the count (isotonic, in sample), split in sequence:
intercept only (base rate) -> intercept + slope (count means something else) -> remainder.
- H3a: the intercept alone removes >= 80% of the excess. H3b: after it, the slope is still < 1 (interval excludes 1).
- Matching rule: apply Chile's rule (random point inside the perimeter, 1 km + equal-area radius, -1/+3 days) to Argentine fires
  and measure the change in base rate; in Chile, widen radius (+2, +5 km) and window (+-7 d), with a control shifted by a year.
  H3c: the rule explains less than half of the base-rate ratio.
- Density: observed/expected by quartile of event density (events within 10 km per year) and inside/outside the March-May burning season;
  then only Chilean events with a density inside the Argentine 5-95% range.
- Minimum reference fires for a new region: sample 10-km cells of Chile until m reference events, fit (i) intercept only, (ii) intercept
  + slope, compare with the full-data curve. Sufficient m = the smallest with >= 90% of draws having observed/expected in
  [0.8, 1.25] and |error of p at 25 detections| <= 0.10. Repeated with the Argentine events as the population.

## T4. Unusual events at recurrent sites (>= 3 distinct months of heat within 1 km in the previous 36 months)
- Causal history: past events ended before this one, centroid <= 2 km, 36 months. Baseline: the event exceeds the site's own past
  maximum in count or peak FRP (score: larger of the two log ratios).
- Variants tried on DEV (Chile, 50 reference events, 862 others): AUC count ratio 0.763; FRP ratio 0.733; larger of both 0.769;
  raw count 0.808; raw FRP 0.818; **distance beyond previous heat 0.830**; detections beyond 1 km 0.831; count + distance 0.843.
  Operating rules tried: exceed count, FRP, either, both, twice, rank <= 0.1, >= 5, >= 10, 1/2/3/5 detections beyond, and combinations.
- Candidate: `beyond_km` = greatest distance from an event detection to any detection of the previous 36 months; flag if > 1 km.
- Evaluation: Chile fire years 2017-2018 (32 reference events) and all recurrent-site events of the Argentine AOI, 2017-2022 (alarms only:
  **no reference fire ever overlapped a recurrent site there, so the hit rate in Argentina cannot be estimated**).
- **Adopt as an annotation only if** the AUC difference against the baseline in Chile has a 95% interval above 0 and the alarm rate is
  <= 10% in both places. Also reported: difference against the raw count. "Alarm" = flagged without a reference fire; it may be a real fire < 10 ha.

## Descriptive, no decision by significance
- D1 sensor mix: mean predicted p and observed rate if NOAA-20 or MODIS detections are added to the count (from 2018-04).
- D2 near-duplicate pixels: share of same-overpass pairs closer than half a pixel, by scan size, and the effect of removing them on DEV Brier.
- D3 calibration of the frozen model inside the domain of use (it was fitted with recurrent sites included).
