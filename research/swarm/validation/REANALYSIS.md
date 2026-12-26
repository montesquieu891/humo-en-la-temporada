# Adversarial re-analysis of the engine-recovery research

> Not a validation. Data 2012 to 2022, all of it already inspected. Same data, harder questions.

## 1. Plan (committed before running anything below)

**Known when writing:** every published result of `research/autonomous_engine_recovery`, counts of reference fires per year (TEST: 22 of 46 in one season) and the values of `datesrc` (40 of 118 fires carry `modis_hotspot`). No other re-computation had been done.

**Rule.** A claim is
- `HOLDS` if its stated threshold stays outside the *widest* of the intervals by site, by complex and by fire year, and it does not depend on an untested assumption;
- `WEAKENS` if the widest interval includes the threshold, or bounds over unlabelled units include it, or a subgroup defined below contradicts it;
- `FALLS` if the corrected point estimate is on the other side of the threshold, or if the quantity is not identified.

Intervals: cluster bootstrap (2,000 reps, seed 20261225) and a linearised t interval with G-1 degrees of freedom; the wider one is reported. Fire year has 6 clusters in TEST and 10 overall, so year intervals are themselves rough.

| # | Claim attacked | Check |
|---|---|---|
| R1 | "Sees 9/10 fires >= 100 ha, 6/10 of 25-100, 4/10 of 10-25" (E1) | Split by date source: fires dated with MODIS hotspots cannot be missed by construction of the window. Detection by window width; margins 0, 7, 15 days; chance rate per size class and correction (p-c)/(1-c); clusters by complex and year |
| R2 | "'Probable wildfire' coincides with a mapped fire in less than half the cases (47 %)" and its use as "it is wrong more than half the time" | Clustered intervals; worst/best-case bounds on "is a vegetation fire" for the events without perimeter; use the E8 random sample (scar) with and without the false-scar rate of E6 |
| R3 | Signal model beats the current label (Brier) and is calibrated (E4) | Difference by site, complex, year; leave-one-year-out and leave-one-spatial-block-out over 2012-2022; calibration slope and intercept with intervals |
| R4 | "13 of 15" for the prototype statement | Units = complexes; order of decisions (was the 0.5 threshold pre-registered?) |
| R5 | TEST is independent of DEV | Share of TEST events whose 5 km site already appears in DEV; performance on new sites only; within-site and within-year correlation of residuals |
| R6 | Recurrence marks 0 fires; "other events" flagged 9 % in DEV and 26 % in TEST (E3) | Left truncation: VIIRS starts 2012-01-20, so events before 2015-02 have incomplete 36-month histories |
| R7 | Scar test: 24/29 and 1/28 (E6) | Clusters by complex and year; unconditional chain (detected AND scar); dependence between reference (Landsat NBR) and test (Sentinel-2 dNBR) |
| R8 | 12/40 unreferenced events have a scar; 0/11 at recurrent sites (E8) | Bounds with not-evaluable; clusters; Rogan-Gladen correction with E6 rates; exact test for recurrence |
| R9 | No algorithm beats production (E2) | Minimum detectable difference; equivalence at the pre-registered 0.02 margin |
| R10 | Area interval fails coverage (E5) | Clustered interval for 13/19 |
| R11 | Signal "does not transfer" to Chile | Are label, matching rule and region changed together? |
| R12 | MCD64A1 "almost blind" below 100 ha (E7) | Clustered interval |

Order of decisions is checked from git history only.
