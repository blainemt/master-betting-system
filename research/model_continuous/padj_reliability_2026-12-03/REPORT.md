# REPORT — NBA/NHL p_adj reliability vs Kalshi ask (paper only)

**Decision: realized tracks the ask, not p_adj. Nothing promoted. Do not set the 80% floor on p_adj.**

Model Researcher, 2026-12-03, America/Los_Angeles. Requested by Blindspots Bot (pass 59 / `cd304f4ad`): today's floor-test tickets are gated on `p_adj` but labeled `cal_ge_floor`. If realized tracks the ask, the floor has to be set on that fit.

Split was written and committed **before scoring** at `f155376c1` (`SPLIT.md`). TRAIN = Pacific dates 2026-11-06 through 2026-11-22. TEST = 2026-11-23 through 2026-12-02. Game-clustered bootstrap, 2000 draws, seed 20261203, cluster = `game`. Script: `score_padj_reliability.py`. Tables: `reliability_bins.csv`, `floor_scan.csv`, `meta.json`.

## Bottom line

On the held-out TEST window, hit rate follows the Kalshi **side ask**. Production `p_adj` (the per-family shrink of served model p that Dec 3 tickets actually gate on) sits several points **below** both the ask and the realized rate. The ask is the better probability: Brier(ask) beats Brier(p_adj) on every nonempty NBA TEST bin, and the dBrier CI excludes 0 on the NBA pooled `>=0.70` and `>=0.80` cells. Of 8 nonempty fine bins (league × side=all), 7 are closer to the ask; the one tie-ish exception is a thin-ish NBA 0.85–0.90 cell (n=131).

So a ticket labeled `cal_ge_floor` that actually requires `p_adj >= 0.80` is not a calibrated 80% cell. Those TEST legs hit **86.4% NBA** / **89.6% NHL** because their mean ask was about **0.86**. The gate is mostly selecting high asks, plus a conservative shrink.

**Floor on this TEST.** The smallest thresholds that reach 80% realized with a CI lower bound also at or above 0.80:

| Gate | League | Smallest t (CI lo ≥ 0.80) | hit [95% CI] | n (games) | mean ask |
|---|---|---:|---|---:|---:|
| p_adj ≥ t | NBA | 0.75 | 0.842 [0.823, 0.858] | 2,239 (48) | 0.839 |
| p_adj ≥ t | NHL | 0.70 | 0.855 [0.821, 0.887] | 641 (48) | 0.822 |
| p_adj ≥ t | both | 0.70 | 0.822 [0.807, 0.836] | 3,935 (96) | 0.820 |
| ask ≥ t | NBA | 0.75 | 0.819 [0.806, 0.832] | 3,843 (48) | 0.827 |
| ask ≥ t | NHL | 0.70 | 0.839 [0.801, 0.876] | 672 (48) | 0.823 |
| ask ≥ t | both | 0.75 | 0.826 [0.813, 0.839] | 4,424 (96) | 0.828 |

NBA `p_adj ≥ 0.70` is a knife-edge: hit 0.815 [0.799, 0.830], n=3,294 — the point is above 80%, the CI lower bound is just under. NBA `ask ≥ 0.70` misses (0.799 [0.786, 0.811]).

The standing governing rule, `min(p_adj, ask) >= 0.80 AND ask >= 0.825`, **clears 80% easily** on this TEST: both leagues 0.889 [0.872, 0.906], n=1,199, 96 games, mean ask 0.872 (NBA 0.880 [0.859, 0.902], n=878; NHL 0.913 [0.886, 0.939], n=321, all NO). It is sufficient here, but it is not a tight 80% floor and it is not a test of calibrated model p.

**I am not recommending that production move the ask floor down to 0.75.** This TEST is six dates and 96 games, and it ran *at* the ask (NBA hit−ask about 0 to −1 pt). `LEGS_FINDINGS_DEC03.md` on the longer 2025-26 / R5 samples found the ask at 0.825 overstated by 2–8 points depending on family (NBA props about 2–3 pts; steals/blocks, WNBA, NFL, NHL goal/assist 5.6–8.0). A two-week window that happened to be on-price is not enough to loosen the 0.825 ask floor. It *is* enough to say the floor should be set on the ask (or on a cal that is a haircut of the ask), not on `p_adj`.

## Source, ask convention, coverage

`research/mass_search/data/k_legs.parquet`: settled paper-trial legs, unique `(ticker, side)`, `y` in {0,1} only (voids already excluded by the builder). After dropping saturated raw p (`model_p_raw ≥ 0.999` or `≤ 0.001`) and rows with no served `model_p` (NaN when raw ≤ 0.05 or ≥ 0.95), 58,197 NBA/NHL rows remain. TRAIN n=37,690 (13 dates, 181 games). TEST n=20,507 (6 dates, 96 games: 48 NBA, 48 NHL).

`p_adj` is not stored on k_legs. It is computed with the production shrink in `research/live_snipe/dec03_hp/shrink.py` (multipliers from `reliability_075_095_2026-12-02/shrink_factors.csv`). A 400-row sample matched `shrink.adj` exactly (max abs diff 0). Production `p_adj` never reaches 0.90 in this file (max 0.896 on both windows), because multipliers are capped at 1 and served p is < 0.95. The 0.90–0.95 and 0.95+ `p_adj` bins are empty. Raising a `p_adj` floor much above 0.85 quickly runs out of legs and is not safer (NBA `p_adj ≥ 0.86`: hit 0.783 [0.658, 0.898], n=46).

**Ask convention:** `k_legs.ask` is already the **side** ask (YES ask on YES legs, NO ask on NO legs). Complementary YES+NO asks have mean 1.028, median 1.02 (the spread). This is not the ticket `ask_at_place` bug in which some NO legs stored the YES quote. **No `1-ask` correction was applied.** 323 tickers have YES+NO > 1.10 (79 > 1.20); they were flagged, not dropped. Asks in this file never exceed 0.90 (982 rows sit at exactly 0.90), so there is no `.90+` ask tail to score.

**TEST coverage hole, recorded in the split before scoring:** k_legs ends 2026-11-29. Dates 2026-11-30, 2026-12-01 and 2026-12-02 have settled asks and outcomes in the overnight Dec 1–2 forward file but **no** `model_p` / `p_adj`, so they cannot enter this table. TEST was scored on 2026-11-23, 11-24, 11-25, 11-27, 11-28, 11-29 (no NBA/NHL rows on 11-26). TRAIN has no rows on 11-07, 11-08, 11-09, 11-16.

Families: NBA points, rebounds, threes, PRA, assists; NHL player points only. NHL YES is almost absent in the high bins (0 legs with `p_adj ≥ 0.80` on TEST); the NHL table is a NO-side table.

**Shrink overlap (disclosed):** production shrink was fit on Nov 6–27, which includes TEST dates Nov 23–27. The primary numbers still use production `p_adj`, because that is what the tickets gate on. A robustness pass that refits the same multipliers on TRAIN only and rescores TEST does not change the conclusion (TEST realized still tracks the ask; see below).

This k_legs window is an exposed sample (the Dec 2 served-`model_p` reliability study already looked at it). LOOK_LEDGER is not updated in this pass. Paper only.

## TEST reliability table (primary)

Production `p_adj`. Hit, mean `p_adj`, mean ask, hit minus each, game-clustered 95% CI. `map` is the TRAIN hit rate in the same league × side × bin, frozen before TEST was used.

### Side = all

| League | bin | n | games | mean p_adj | mean ask | hit [95% CI] | hit−p_adj pts | hit−ask pts | closer | TRAIN map |
|---|---|---:|---:|---:|---:|---|---|---|---|---|
| NBA | 0.70–0.75 | 1,055 | 48 | 0.726 | 0.778 | 0.758 [0.732, 0.784] | +3.3 [+0.6, +5.8] | −1.9 [−4.5, +0.5] | ask | 0.760 |
| NBA | 0.75–0.80 | 1,177 | 48 | 0.775 | 0.822 | 0.822 [0.801, 0.841] | +4.7 [+2.6, +6.6] | −0.0 [−2.0, +1.9] | ask | 0.796 |
| NBA | 0.80–0.85 | 931 | 48 | 0.822 | 0.857 | 0.866 [0.841, 0.887] | +4.4 [+2.0, +6.5] | +0.9 [−1.5, +3.0] | ask | 0.847 |
| NBA | 0.85–0.90 | 131 | 47 | 0.860 | 0.867 | 0.855 [0.789, 0.915] | −0.5 [−7.2, +5.6] | −1.2 [−7.8, +4.8] | p_adj | 0.859 |
| NBA | ≥0.80 | 1,062 | 48 | 0.826 | 0.858 | 0.864 [0.840, 0.886] | +3.8 [+1.4, +6.0] | +0.7 [−1.7, +2.8] | ask | 0.849 |
| NHL | 0.70–0.75 | 131 | 46 | 0.723 | 0.739 | 0.786 [0.702, 0.865] | +6.3 [−2.0, +14.1] | +4.8 [−3.6, +12.4] | ask | 0.787 |
| NHL | 0.75–0.80 | 124 | 45 | 0.776 | 0.794 | 0.798 [0.723, 0.870] | +2.2 [−5.3, +9.4] | +0.5 [−7.0, +7.4] | ask | 0.819 |
| NHL | 0.80–0.85 | 265 | 48 | 0.830 | 0.850 | 0.883 [0.840, 0.920] | +5.3 [+1.1, +9.0] | +3.3 [−1.1, +7.1] | ask | 0.840 |
| NHL | 0.85–0.90 | 121 | 42 | 0.859 | 0.878 | 0.926 [0.875, 0.969] | +6.7 [+1.6, +11.0] | +4.7 [−0.4, +9.1] | ask | 0.855 |
| NHL | ≥0.80 | 386 | 48 | 0.839 | 0.859 | 0.896 [0.865, 0.925] | +5.7 [+2.6, +8.6] | +3.7 [+0.5, +6.7] | ask | 0.844 |

NBA Brier(`p_adj`) − Brier(ask) on `≥0.80`: +0.0038 [+0.0019, +0.0059]. NHL the same cell: +0.0010 [−0.0010, +0.0030]. Ask wins or ties; `p_adj` never wins a TEST all-side bin on Brier with a CI that excludes 0.

The TRAIN bin map transfers reasonably on NBA (TEST hit within about 0–3 pts of the TRAIN hit in the same bin). NHL TEST ran hot versus its TRAIN map, especially 0.80–0.90 (TEST 4–7 pts above the map). Treat the NHL TEST as a short, friendly window, not a new calibration.

### By side (TEST, nonempty, not THIN unless noted)

| League | side | bin | n | games | mean p_adj | mean ask | hit [95% CI] | hit−p_adj | hit−ask | closer |
|---|---|---|---:|---:|---:|---:|---|---|---|---|
| NBA | YES | 0.70–0.75 | 437 | 48 | 0.726 | 0.785 | 0.753 [0.709, 0.798] | +2.7 | −3.2 | p_adj |
| NBA | YES | 0.75–0.80 | 487 | 48 | 0.774 | 0.826 | 0.844 [0.819, 0.867] | +7.0 | +1.8 | ask |
| NBA | YES | 0.80–0.85 | 239 | 47 | 0.822 | 0.863 | 0.854 [0.802, 0.898] | +3.2 | −0.9 | ask |
| NBA | YES | 0.85–0.90 | 39 | 24 | 0.858 | 0.874 | 0.949 [0.881, 1.000] | +9.1 | +7.5 | ask, THIN |
| NBA | YES | ≥0.80 | 278 | 48 | 0.827 | 0.864 | 0.867 [0.821, 0.908] | +4.0 | +0.2 | ask |
| NBA | NO | 0.70–0.75 | 618 | 48 | 0.726 | 0.772 | 0.762 [0.724, 0.796] | +3.6 | −1.0 | ask |
| NBA | NO | 0.75–0.80 | 690 | 48 | 0.775 | 0.819 | 0.806 [0.772, 0.837] | +3.0 | −1.3 | ask |
| NBA | NO | 0.80–0.85 | 692 | 48 | 0.822 | 0.854 | 0.870 [0.840, 0.895] | +4.8 | +1.6 | ask |
| NBA | NO | 0.85–0.90 | 92 | 41 | 0.860 | 0.864 | 0.815 [0.729, 0.895] | −4.5 | −4.9 | p_adj |
| NBA | NO | ≥0.80 | 784 | 48 | 0.826 | 0.856 | 0.864 [0.832, 0.891] | +3.7 | +0.8 | ask |
| NHL | NO | ≥0.80 | 386 | 48 | 0.839 | 0.859 | 0.896 [0.865, 0.925] | +5.7 | +3.7 | ask |

NHL YES at `p_adj ≥ 0.80` is empty. The only NHL YES TEST mass is 9 legs in 0.70–0.75 (THIN).

## TRAIN bin map (fit only; not the recommendation)

NBA `p_adj ≥ 0.80`: hit 0.849 [0.831, 0.866], mean p_adj 0.827, mean ask 0.862, n=2,010, 92 games. Closer to the ask (hit−ask −1.3 [−3.1, +0.3]) than to `p_adj` (hit−p +2.2). NHL `p_adj ≥ 0.80`: hit 0.844 [0.812, 0.872], mean p_adj 0.836, mean ask 0.865, n=588, 88 games, closer to `p_adj`. Fine-bin TRAIN NBA cells are mixed but already show the same pattern as TEST: `p_adj` understates, the ask is closer or slightly high. Full TRAIN cells are in `reliability_bins.csv`.

## Robustness: shrink multipliers fit on TRAIN only

Refitting `hit/mean_model_p` on TRAIN dates only, then scoring TEST, still says realized tracks the ask. TEST NBA `p_adj_train ≥ 0.80`: hit 0.848 [0.825, 0.868], mean p_adj 0.835, mean ask 0.849, n=1,404 — hit−ask −0.2, closer to ask. TEST NHL `≥0.80`: hit 0.876 [0.840, 0.908], mean p_adj 0.853, mean ask 0.848, n=466, essentially a tie (slightly closer to p_adj on absolute points, but CIs for both differences include 0). The production-shrink overlap with Nov 23–27 is not what is driving the headline.

## What this means for the floor test

Blindspots was right. The 70/75/80/85 cells on Dec 3 tickets sort legs by a shrunk model p that, on this sample, is a downward shift of served p and is not the realized rate. Realized tracks the ask. Scoring those tickets as a test of a *calibrated* floor will not answer which calibrated floor works; it will mostly answer which ask band was used.

Practical implications, paper only, no production change from this pass:

1. Relabel the gate (`p_adj_ge_floor`) or, better, gate NBA/NHL on a number that is supposed to be calibrated: the ask, or `cal = ask − haircut` (LEGS_FINDINGS uses ask − 0.02 for NBA props), then require `min(cal, ask) ≥ 0.80 AND ask ≥ 0.825`.
2. Do not treat `p_adj ≥ 0.80` as “80% legs.” On this TEST those legs were ~86% legs with ~0.86 asks.
3. Do not loosen the 0.825 ask floor on the strength of this two-week TEST. The longer samples still say 0.825 is the minimum that can clear 80% when the ask is a couple of points high, and some families never clear it.

## Confidence and limits

**Confidence: high** on the arithmetic, on “realized tracks the ask rather than p_adj” inside this k_legs Nov 6–29 sample, and on the ask convention (no 1-ask flip). **Moderate** on any numeric floor generalizing past this TEST (6 dates, 96 games, NHL running hot, Nov 30–Dec 2 missing, production shrink overlaps part of TEST, exposed sample, ask capped at 0.90). **High** that nothing here is a promotion.

No live DBs, daemons, or tickets were touched.
