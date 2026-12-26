# B1. Scar search without hotspots: pre-registration

Committed before any image of this experiment was read. Not an independent validation. Fire years 2017-2022 were already
inspected by earlier research (E6 looked at 29 of these events), so results on them are **already-inspected development data**.

**Question.** 43 of 118 mapped fires >= 10 ha have no hotspot. Can a blind comparison of two images on a small tile find
the scar, and how much false scar does it report where no fire is mapped?

**Hypotheses.**
H1. Region growing with a local background finds at least as many fires as a fixed dNBR threshold with less false area.
H2. Fires without hotspots are found about as often as fires with them (descriptive; no test planned, n is small).
H3. Growing beyond the thermal envelope reduces the underestimate of area (previous median ratio 0.54).

## Data
- Reference: Barbera et al. perimeters >= 10 ha (`lab.data.perimeters`). No licence: only aggregates are committed. The
  reference was itself drawn with Landsat, so **Landsat results are not independent of it**; Sentinel-2 is a different sensor
  but the omissions of the reference remain.
- Hard barrier: every search window and every returned scene date must be before 2023-07-01, or the script stops.
- DEV (parameters chosen here): Landsat 8, fires with t0 >= 2013-06 of split DEV. Random draw of 32, seed 20261225.
- TEST: Sentinel-2 L2A (Earth Search), all fires with t0 >= 2018-12-15 (41, a census; no choice of cases).
- Tiles: 6 x 6 km, UTM; centre = a point inside the perimeter + uniform offset of up to 1.5 km per axis, so the method
  never knows where the fire is. DEV at 30 m, TEST at 20 m.
- Controls: one per DEV fire and 27 for TEST (random subset of the fires), same dates as the paired fire, random point in the
  study area, >= 90 % inside it, no perimeter with an overlapping window in the tile, same dominant WorldCover 2020 class and
  mean elevation within 200 m (Copernicus DEM 90 m). A control may hold an unmapped or < 10 ha fire: "false" area is an upper bound.
- Scenes: `pre` = closest usable in [t0-60 d, t0-1 d]; `post1`, `post2` = the two closest usable in [t1+1 d, t1+60 d]. Usable =
  >= 60 % of the tile clear. Scenes with catalogue cloud cover >= 95 % are skipped. The dates come from the reference: an operational
  search does not have them, so this measures the image comparison, not a complete monitoring system.
- Budget: 480 MB, enforced in code. If it is reached, the remaining controls (in random order) are dropped and reported.

## Methods
| Id | Method |
|---|---|
| B-fixed | dNBR >= 0.27 on post1, components >= 2 ha |
| B-current | `s2_dnbr` rules (`scar_masks`, `decide`) with the tile minus a 600 m frame as envelope and the frame as ring |
| dNBR-g, RBR-g, z-g | seed/grow (hysteresis) on dNBR, RBR or robust z-score, minus the tile background |
| +NDVI | dNBR-g and dNDVI >= 0.05, DEV only (needs an extra band) |

DEV grid: seed and grow thresholds (dNBR .20/.27/.35 and .10/.15/.20; RBR .14/.20/.27 and .07/.10/.14; z 4/6/8 and 2/3/4),
background cap (.10 or none), pre-fire NBR >= (none, .1, .2), post rule (post1; post2 when it exists; both), minimum size 2 or 5 ha.

**Selection on DEV:** among configurations with a false scar in <= 10 % of evaluable controls, highest detection rate; ties by
median IoU, then lowest false area. If none qualifies, the lowest false rate. One configuration is frozen in `results/frozen.json` and committed
before TEST. Per-family winners are also reported on TEST.

## Metrics
- **Detected**: predicted scar covers >= 20 % of the reference area inside the tile and >= 2 ha. Reported by size class, by
  hotspot (VIIRS S-NPP within 750 m and window) and over all fires as well as over evaluable ones (>= 50 % of the reference valid).
- **Chance**: the same reference shape placed on the paired control.
- **False scar area** per 100 km2 of valid control surface, and share of controls with any.
- IoU and area ratio inside the tile. Interval coverage for fires entirely inside the tile.
- 95 % CI by bootstrap of complexes (fires) and tiles (controls), 2000 draws.

**Decision rule on TEST.** The frozen method replaces B-fixed as the search candidate only if (a) its false area is lower with a paired
bootstrap CI below 0, and (b) its detection rate is not more than 5 points lower. Otherwise it stays documented as not better. In any case
the result is EXPERIMENTAL.

## B2. Landsat as cloud fallback (same TEST tiles)
For each tile: share with a usable same-sensor pair with windows of 16, 30, 45 and 60 days, for Sentinel-2, Landsat 8/9, and either; and days to the
first usable post scene. Where Sentinel-2 has no pair at 45 days but Landsat has, the frozen method is run on Landsat.

## B3. Seeded delineation
On TEST fires with hotspots and entirely inside the tile: area inside the thermal envelope versus area after growing from scar pixels in the
envelope, both against the reference. Descriptive.

## B4. Mask check
Class given by SCL after the fire to pixels inside the reference, to measure how much burned surface the current mask (4, 5, 7) discards.
