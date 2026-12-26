# Track 02: thermal intelligence

> **All data here were already inspected (2012-2022). Nothing in this file is independent validation.**

**Correction (2026-12-26).** The first version of this report took its T1, T3 and T4 numbers from `results/*_dry.json`. Those
runs shuffle the TEST and Chile labels on purpose, to exercise the code: they say nothing about the engine. An independent
verifier found it and ran the same scripts, unchanged, with the real labels (`results/{t1_elapsed,t3_transfer,t4_site_anomaly}.json`).
That was the single look registered for these data. The three decisions do not change; the numbers and several readings do.

**Order.** `PREREGISTRATION.md` says that it was committed before any run. Git cannot show it: plan, scripts and shuffled results
entered in the same commit (`b1d2d52`). The real-label runs are later than the plan.

## T1. Open events: recalibrating by elapsed time

Decision: **not adopted**. Criterion (a) fails, (b) and (c) pass.

| Primary metric, TEST: 135 events, 30 on mapped fires, 48 units | Value | 95% interval (widest) |
|---|---|---|
| Brier, `shift_per_horizon` - frozen model on the partial count | -0.0105 | [-0.0249, 0.0054] |
| Brier, `shift_per_horizon` - constant rate per horizon | -0.0476 | [-0.0757, -0.0178] |
| Gap between observed and predicted | 0.013 (frozen: 0.077) | |

The estimate favours the candidate, and the interval includes zero: the gain is **not shown**, which is not the same as absent.
The plan said that a gain of 0.01 could be missed with 30 reference events. The plan's consequence is that the engine should not
give a probability for open events; **no code enforces it yet** (the signal model is not connected to the pipeline).
93 of the 135 TEST events share a 5 km unit with a DEV event, and the domain filter uses final-event data in 27 of 1,990 rows.

Final count inside the domain of use: TEST n = 135, observed 0.222, predicted 0.190, difference interval [-0.044, 0.096].

## T3. Why the signal model fails in Chile (descriptive)

- **H3a holds in sample:** moving the intercept alone removes 97% of the excess loss [92%, 98%]. The model predicts 0.180 and 0.048
  of the events overlap a mapped fire.
- **H3b not shown:** slope 0.93 in the domain of use, interval [0.73, 1.02].
- **H3c holds:** with Chile's matching rule, Argentina goes from 0.214 to 0.181. The odds ratio between countries is 5.4, so the
  rule explains about 11% of the gap on the log scale.
- **Season matters:** in March-May (burning season) observed/expected is 0.12; in the rest of the year, 0.51.
- **Event density:** median 1.35 events per year within 10 km in Argentina and 224 in Chile. It is a median per event, and the two
  countries were grouped with different code, so the ratio is only an order of magnitude.
- **Reference fires for a new region:** with Argentina as the population, 75 (intercept) or 100 (intercept and slope). With Chile,
  **300 were not enough** (0.80 and 0.83 of the draws, 0.90 required). A new region has no known safe minimum.

## T4. Unusual events at recurrent sites

Decision: **`beyond_1km` not adopted**. The alarm rate meets the limit (4.9% in Chile 2017-2018, 2.1% in Argentina 2017-2022), but the
AUC advantage over the site's own past maximum is not shown: +0.065 [-0.099, 0.213]. There are 32 reference events in only 4 units.
In Argentina **no** mapped fire overlaps a recurrent site, so the hit rate there cannot be estimated.

## Tests

`tests/test_thermal_research_helpers.py` checks causal history: no future events, detections or merges.
