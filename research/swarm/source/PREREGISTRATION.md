# Source Intelligence: pre-registered choices

Written before running S1-S4. Data: FIRMS VIIRS S-NPP 2012-01-20 to 2022-12-31 in the lab AOI (no later data exists in the lab).
DEV = detections before 2016-07-01. TEST = later. **TEST was already inspected by earlier research** (experiment E3 published the
places with most active months over the whole period, and I read that list before writing this), so TEST numbers are development data, not validation.
There is no complete list of non-fire sources. Reported quantities are flag rates and agreement, never precision.

## S1. Rule R3 (descriptive, no choice to make)
Count events labelled `volcanic_or_persistent_source` with FIRMS static share <= 0.5, and what they become under `proximity_free_v1`.
Default policy must give the same SHA-256 over all serialized results as the code at `swarm/base`.

## S2. Site history: does a real fire make its own site "recurrent"?
- Hypothesis: `site-history-1` (>= 3 calendar months within 1 km) flags the ground of a long fire after it ends.
- Unit: reference-fire complex (Barbera 2012-2022) with at least one detection. Contaminated = any of its own detection points is
  `recurrent` 31 days after its last detection, using only the archive up to then.
- `site-history-2`: >= 3 calendar months AND (>= 3 episodes separated by >= G days without detections OR one episode >= 180 days long).
- G in {15, 30, 60} days, chosen on DEV: smallest G with contamination <= 2 %, or the lowest contamination if none reaches it.
- Adopt for the new source engine if DEV contamination drops, no reference-fire event is flagged at its own start, and at least 80 % of the
  non-reference events flagged by rule 1 stay flagged. Otherwise keep rule 1. The production default stays rule 1 either way.
- Same events, archive S-NPP only against S-NPP + NOAA-20 (+ MODIS): descriptive, events from 2019-04 on.

## S3. Volcano handling in the associator (descriptive, for T10)
Compare event groups with and without the volcano anchor.

## S4. Discovery of recurrent sites
Unit: site = 8-connected group of flagged 1 km UTM cells. Methods, fitted on DEV detections only:
- **M0 baseline**: months with detections >= K, K in {4, 6, 9, 12}.
- **M1 episodes**: >= E episodes (30-day gaps) in >= Y years; E in {3, 4, 6}, Y in {3, 4}.
- **M2 literature, as published** (Remote Sensing 2026, 18, 904): 0.004 deg cells, year active with >= 10 hit-days, active in >= 2/3 of years,
  mean annual hit-days >= P60, month entropy >= 0.60, 4-connected groups of >= 2 cells. Not tuned.
- **M3 adapted**: M1 plus normalized month entropy >= 0.60.
- Selection on DEV: the setting with most sites whose flagged cells touch <= 2 % of DEV reference complexes (a complex is touched when one
  of its own detections lies in a flagged cell; the fire itself is inside the data, which is the hard case).
- Primary comparison: at equal number of sites (the N of the selected M0, each method ranked by its own score), share of sites with >= 3
  active months within 1 km in TEST. Difference with 95 % bootstrap CI over sites. An alternative replaces M0 only if that CI is above 0,
  or if it touches fewer reference complexes without the CI falling below 0. Otherwise M0 stays.
- Secondary: controls = unflagged cells with the same detection count; share of sites within 1.5 km of an independently documented source
  (OSM landfill, works, sawmill, thermal plant; GVP volcano) against the same share for controls; documented sources that are flagged, by kind.
- Seasonality: share of active months in the busiest 3 consecutive calendar months. >= 0.8 is reported as "seasonal" and is not called a
  static source. FIRMS alone cannot tell crop, slash, pasture and sawmill-waste burning apart.
