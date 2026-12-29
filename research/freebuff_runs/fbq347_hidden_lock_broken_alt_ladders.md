# FBQ-347: Hidden Lock Detector #4 — Broken Alt-Line Ladders

**Verdict:** NO EDGE  |  **EDGE=False**  |  **DEPLOYABLE_FIX=False**

## Hypothesis
Kalshi's thin individual prop-ladder orderbooks post broken rungs in the 35-65c band: strict monotonicity violations (`ask(k+1) >= ask(k)`), extreme convexity kinks, or 35-65c rungs sitting >=8-15pp below the Breeden-Litzenberger / rest-of-ladder interpolated fair value.

## Data & fixed split (chronological, zero gid overlap, Nov 28-29 excluded)
- F1: train 2023-24 -> test 2024-25
- F2: train 2023-24..2024-25 -> test 2025-26
- Ladders reconstructed from `fs_nba_base.parquet` NBA book-snapshot alt lines: each `(gid, player, stat)` = main line + up to 6 concurrent alt lines (`alt_line_yes_1..6` / `p_implied_yes_1..6` ask, `hit_yes_1..6` outcome). Ladder requires >= 3 rungs.
- `p_ladder(k)` = leave-one-rung-out logit-linear interpolation of the snapshot's own adjacent rungs (Breeden-Litzenberger-style rest-of-ladder fair value). No train-set parameters -> no train/test leakage; folds define the chronological OOS test seasons.
- `ask` = `p_implied_yes_j` for alt rungs / `po` for the main line (price to buy the over). Mispricing(k) = p_ladder(k) - ask(k).
- CoS-058 liquidity gate: bid-ask spread `po + pu - 1 <= 0.05` on the main market (sensitivity 0.06).
- Exact Kalshi fees: taker `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`.

## Ladder census (all NBA, both seasons)
- n_ladders_ge3: 51316
- n_rungs_total: 277956
- n_rungs_in_band: 97863
- n_rungs_liquid: 303
- n_rungs_band_liquid: 111
- n_monotonicity_violations_band: 56
- mono_violation_rate_band: 0.0005722285235482255
- mean_ask_band: 0.5598526168075401
- mean_ask_liq_band: 0.5629744326318071
- mean_kink_band: 0.144082666927138
- max_kink_band: 1.2846725767350335
- extreme_convexity_kinks_band: 0

## odds_hist.db structural monotonicity audit (read-only, no outcomes)
- n_prop_lines: 682340
- n_ladders_ge3: 0
- n_rungs_in_band: 0
- n_monotonicity_violations_in_band: 0
- n_ladders_with_band_violation: 0
- n_ladders_extreme_convexity_kink: 0
- violation_rate_per_ladder: 0.0

## OOS results by fold
### F1 (test ['2024-25'])
| cell | n | mean(ask) | mean(p_ladder) | hit rate | hit-ask | hit-model | ROI taker | ROI maker | ROI fade | dBrier |
|---|---|---|---|---|---|---|---|---|---|---|
| F1_th5pp_long | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a  CIdate=n/a |
| F1_th5pp_fade | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a  CIdate=n/a |
| F1_th10pp_long | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a  CIdate=n/a |
| F1_th10pp_fade | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a  CIdate=n/a |
| F1_th15pp_long | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a  CIdate=n/a |
| F1_th15pp_fade | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a  CIdate=n/a |

### F2 (test ['2025-26'])
| cell | n | mean(ask) | mean(p_ladder) | hit rate | hit-ask | hit-model | ROI taker | ROI maker | ROI fade | dBrier |
|---|---|---|---|---|---|---|---|---|---|---|
| F2_th5pp_long | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a  CIdate=n/a |
| F2_th5pp_fade | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a  CIdate=n/a |
| F2_th10pp_long | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a  CIdate=n/a |
| F2_th10pp_fade | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a  CIdate=n/a |
| F2_th15pp_long | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a  CIdate=n/a |
| F2_th15pp_fade | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a  CIdate=n/a |

## Multiplicity (BH + Holm, full family)
- tests: 0
- BH q<=0.05 count: 0
- Holm q<=0.05 count: 0
- min BH q: 1.000000
- min Holm q: 1.000000

## Gates
- EDGE replicated cells: []
- DEPLOYABLE FIX replicated cells: []
- EDGE=False, DEPLOYABLE_FIX=False -> NO EDGE

## F3 Dec-2026 Kalshi forward sanity (single-leg; NOT a multi-rung ladder)
- n_dec2026_legs: 0

## Conclusion / verdict
- NO EDGE
- EDGE rule: positive post-fee OOS ROI (date-clustered 95% CI > 0) in BOTH F1 and F2, BH q <= 0.05 -> False
- DEPLOYABLE FIX rule: p_ladder beats raw ask on OOS Brier (delta Brier date-clustered CI < 0) in BOTH F1 and F2 -> False

## Limitations
- Dec-2026 Kalshi sources (`real_kalshi_combos.jsonl`, `real_bets/*_legs.json`) are single-leg combo props, not multi-rung alt-line ladders for the same `(player, stat)`; a true Kalshi ladder audit is not reconstructable from the read-only sources. F3 is a single-leg descriptive forward sanity check only.
- Alt-line asks `p_implied_yes_j` are treated as the rung ask; if they are no-vig/mid rather than the with-vig ask, true post-fee ROI is lower (results are therefore conservative vs claiming edge).
- `p_ladder` is a within-ladder structural interpolant (no train parameters); folds provide chronological OOS test seasons but no train-set fitting.
