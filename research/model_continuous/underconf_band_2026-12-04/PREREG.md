# PREREG: IDEA-239 — do raw LIVE p in [.75, .80) hit >=.80 in Exp 183's underconfident buckets? (written Fri Dec 4 2026, before any scoring)
Paper only. Read-only on live code/data. No promotion, no live-code change. Commit this file BEFORE scoring.
Prompted by Strategy Lab Exp 183 (commit 93d34308e, research/strategy_lab/exp183_SUMMARY.txt) via Grok Bot. Uses the Model Researcher floor-path replica (commits 62843f83d / d9245a3fc; research/model_continuous/floor_path_rescore_2026-12-04).

## 0. Question
Exp 183 (LIVE_shipped, 2025-26 holdout, own p>=.80): points main 10-15 -3.17pp, 15-20 -6.11pp, rebounds -2.67, assists -3.94, 3PM -3.16; points main<10 +2.66pp. IDEA-239: can we admit raw LIVE .75-.80 legs in the underconfident buckets if they actually hit >=.80 (or after a TRAIN-only bucket map they calibrate at p>=.80)?

## 1. Leg set
Same construction as Exp 182 / the replica: data/nba_factors/contracts.pkl, half-line mains, alts d=2..8 below main (alt line >=.5), anchor = market_p (cross-book mean de-vig). k = alt_line + .5; y = actual > alt_line. Main line for bucketing is the contracts.pkl / Exp 182 `main` already on each alt leg.
quotes_nba.pkl modal (gid, pid, market) lines agree with contracts.pkl on 75,286 of 75,614 keys (328 differ); primary uses the replica's contracts.pkl main so Exp 183 cells remain comparable. Agreement count is reported; no silent swap.
Universe = all such alts with a prior-only mu (same feats() as the replica; <3 prior games dropped and counted).
TRAIN = dates 2024-07-01 .. 2025-06-30 (2024-25). TEST = dates 2025-07-01 .. 2026-04-12 (2025-26, same window as Exp 182/183).

## 2. LIVE p (pre-game only)
Replica of scripts/daily_plan.py list_a: mu from player_features.pkl (date-strict prior; running prior league rates); p_floor = floor_cal.probability or coef-r fallback; book_nb from main + market_p; p_LIVE = 0.5 p_floor + 0.5 book_nb. Same caveats as the replica (mean-devig anchor, mu from the pickle not live Runtime box history, no injury/spread/quote-age flags, no Kalshi asks).
Three constant sets, all frozen before looking at TEST outcomes in the maps:
- LIVE_pre24 (PRIMARY for the recalibration path): floor r, coef r, book size fit only on dates <= 2024-06-30 (before TRAIN). Feasible: 2023-24 box and mains are on the box. Same fitting procedures as the replica's LIVE_clean (floor_cal.fit_r, coef grid {2,4,8,15,30,60,1000} on every 3rd pseudo-line row, KA.fit_dispersion on half-line mains).
- LIVE_shipped: shipped artifacts (what Exp 183 used). Leakage: those constants were chosen with data overlapping TRAIN and TEST. Used for the Exp-183-comparable raw-hit view.
- LIVE_clean: constants fit on dates <= 2025-06-30 (includes TRAIN, excludes TEST). Sensitivity only.
Primary RAW-HIT pass/fail (section 6) is reported for LIVE_shipped (the path Exp 183 named) AND for LIVE_pre24 (no constant leakage into TEST). If they disagree on the pass rule, REPORT says so; the labelled primary for "does the live path's .75-.80 band hit .80?" is LIVE_shipped; the labelled primary for "would a pre-2024-25 map work forward?" is LIVE_pre24.

## 3. Buckets (fixed now)
Underconfident (confirmatory family):
- pts_10_15: points, 10 <= main < 15
- pts_15_20: points, 15 <= main < 20
- pts_ge20: points, main >= 20
- reb: all rebounds alts
- ast: all assists alts
- threes: all 3PM alts
Control (reported, NOT in the pass family or Holm family):
- pts_lt10: points, main < 10
No further sub-buckets. A leg belongs to exactly one points bucket or to one of reb/ast/threes.

## 4. Primary metric
On TEST, per bucket: legs with raw LIVE p in [.75, .80). Report n, n_games, n_players, n_dates, hit, mean raw p, game-clustered bootstrap 95% CI of the hit rate (B=2000, seed 20261203, cluster=gid; also player-clustered CI). One-sided bootstrap p for H0: hit < .80 (share of draws with hit < .80, plus 1/(B+1) floor). Holm adjustment across the 6 underconfident buckets (LIVE_shipped raw-hit family). The LIVE_pre24 raw-hit family is Holm-adjusted separately and reported as such (two families, labelled).
TOO THIN label if n < 100 or n_games < 50; still reported; a TOO THIN cell cannot PASS.

## 5. Recalibration (secondary)
Per bucket, on TRAIN legs with raw LIVE_pre24 p in [.60, .95] (the decision neighbourhood; extremes excluded so the map is not dominated by p near 0/1):
- Isotonic (PRIMARY map): sklearn IsotonicRegression(increasing=True, out_of_bounds='clip', y_min=1e-6, y_max=1-1e-6) of y on raw p.
- Platt (sensitivity): floor_cal.fit_posthoc (ridge 10, identity prior) on the same TRAIN window.
If TRAIN n in the window < 200, that bucket's map is not fit (TOO THIN); no TEST claim for that map.
Apply the frozen TRAIN map to TEST (no refit). Secondary questions, per bucket:
(a) On TEST legs with mapped p >= .80: n, hit, mean mapped p, gap = mean mapped p - hit (pp), game-clustered 95% CI of the gap. "Holds" if |gap| <= 1.5pp OR the CI contains 0; otherwise "miscalibrated".
(b) Promotion count: TEST legs with raw p in [.75, .80) AND mapped p >= .80 (these are the new admits). Their hit and CI. Also TEST legs with raw p >= .80 that the map demotes below .80 (count and hit), so pruning is visible.
(c) Slate-equivalent: TEST unique dates and games (expected ~143 dates, ~432 games). Report admits in (b) per date and per 10-game slate (10 * n_admits / n_games). Same for the raw [.75,.80) pool size before the map (how many raw candidates exist).
A LIVE_shipped map (leaky constants, same TRAIN window) is a labelled sensitivity, not the secondary primary.

## 6. Decision rule (fixed now)
PASS if, in at least one underconfident bucket that is not TOO THIN, the LIVE_shipped TEST hit-rate 95% game-clustered CI lower bound is >= .78 for raw p in [.75, .80).
FAIL otherwise.
The same rule applied to LIVE_pre24 is reported alongside and does not change the LIVE_shipped pass/fail label.
A PASS is a candidate for a FORWARD LOG only (paper; do not promote, do not change live selection). Even on PASS, do not admit .75-.80 legs live without a sealed forward look.
Control pts_lt10 is expected NOT to pass (Exp 183 overconfident above .80); if it does, that is a caution against the whole idea, reported, not a pass.

## 7. Robustness: Kalshi-rung-only
Repeat the primary raw-hit table and the LIVE_pre24 isotonic secondary on the subset of legs whose integer k is a Kalshi rung observed in our receipts: points {5,10,15,20,25,30,35,40}, rebounds {2,4,6,8,10,12,14,16}, assists {2,4,6,8,10,12}, 3PM {1,2,3,4,5}. Exp 183 found LIVE p>=.80 on points rungs at -1.99pp. This cut is confirmatory for the same pass rule (reported separately, not pooled with the all-alts family). If a rung cell is TOO THIN, say so.

## 8. V-239a NHL
Only if a historical LIVE-path replica already exists for NHL skater legs (alt or floor) with pregame mu, a main-line book anchor, and 2024-25 / 2025-26 splits. If none exists, state that and skip (do not invent a half-replica in this round).

## 9. Reporting
REPORT.md leads with counterarguments; confidence labelled high/moderate/low/unknown; n, CIs, Holm, pass/fail, map holdout calibration, slate-equivalent counts, recommendation as a forward-log candidate only. Look 1 of this question; no variants added after seeing results. Post-hoc splits, if any, are labelled and cannot change the pass/fail.
