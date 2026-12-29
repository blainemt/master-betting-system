# FBQ-227 — Multi-game confirmed-absence injury cascades vs closing-book prop redistribution

Pillar: correlations. Domain: multigame_confirmed_absence_cascades. Parent: FBQ-198.
Research only. No SQLite opened, no live Kalshi/quote/order calls, no bets, no secrets.

## Verdict

**NO EDGE.** No regime shows a positive post-fee ROI with a date-clustered CI above zero in either fold. The literal DEPLOYABLE FIX condition (dBrier < 0 in both folds) is met by a single cell (EB, first-game-return stratum d), but only on point estimates with n=220 / n=206, BH q = 0.57 / 0.90 and CIs spanning zero, so it is not promoted. Frozen evaluator: 54 runs, all rc 0. Blind recompute: 18 of 18 PROMOTE_OK.

Why it missed: the closing no-vig line already prices teammate redistribution. Learned residuals add noise rather than signal (GBDT is significantly worse than the close in the healthy regime too, so the harm is generic model noise, not cascade mis-pricing). The pregame-known multi-game absence regime, and the rare first-game-return regime, are too thin in the fold windows to separate a sub-1-point Brier effect from zero.

Next hypothesis: test the cascade on true pregame status with official injury-report timestamps (requires a historical injury-status feed for 2023-26, which the repo lacks) and restrict to stars whose minutes are non-trivial at the close, then bet only the teammate AST/PTS legs the book has not moved since open.

## Pre-registered deviations (stated up front)

1. **"Misses t" is not pregame-knowable.** The brief's stratum requires absence in game t, which is an ex-post label. The primary, executable regime is **c_pre** (teammate missed t-2 and t-1, status at t unknown). The t-absent subset is reported as **c_out**, an ex-post diagnostic that is not EDGE-eligible.
2. **First-game return (d) is conditioned on playing t.** The prop panel contains only players who logged minutes (every row has min > 0; no DNP rows exist). So d = "core player missed t-2 and t-1 and played t" is selected on participation. d is reported but its ROI is not treated as executable.
3. **F3 (2026-27 real-ask forward check) is not estimable.** The box file has 2 team games for 2026-27 and the prop panel ends 2026-04-12. Not run.
4. **Prices are proxies.** Sportsbook closing best prices (`best_po`, `best_pu`) stand in for Kalshi asks. The exact Kalshi fee formula is applied to them. Historical Kalshi asks do not exist in this repo for these rows.
5. **Two ROI conventions.** Primary = per-contract, `ceil(rate*p*(1-p)*100)/100` added to the ask (user formula), ROI = sum(profit)/sum(cost). The frozen evaluator uses a flat-$1 stake with fees on that notional; its numbers are reported in the frozen JSON files and agree in sign and approximate size (F1 GBDT c_pre taker: per-contract -5.62%, frozen flat-$1 -5.58%).

## Data and construction

- Prop panel: `research/freebuff_runs/fs_nba_base.parquet`, 73,943 rows (one per main line, over side). Nov 28-29 excluded (797 rows), 73,146 remain, of which 68,381 are modelled (3,423 dropped for fewer than 12 prior team games; 1,342 dropped for a season-boundary crossing in the k-2..k window).
- Participation: `data/nba_factors/player_features.pkl` (read-only; 79,146 player-team-game rows, 2,462 team-games per season). Every prop row joins to it with exact minutes and stat agreement (checked).
- Core player (pregame): appeared in >=7 of the 10 team games k-12..k-3 and averaged >=24 minutes in those appearances. The window ends at k-3, so it precedes the absence test.
- Absence: a core player not in the team's box score for k-1 (miss) and k-2 (miss). M2 = both missed, M1 = exactly one missed. Same-season consecutive games required.
- Regimes (pregame labels; precedence d > c > b > a): a = healthy; b = one-game absence; c = another core teammate in M2; d = the player himself is core, missed k-2 and k-1, and plays k.
- Pregame features: stat code, regime, n_M2 other, n_M1 other, own core, own miss count, vacated per-game stat and minutes from M2 teammates (window averages, absences counted as 0), own window average stat and minutes, logit of closing no-vig, line. No game-k participation is used by any model.
- Regime counts (modelled rows): a 28,048; b 19,832; c 19,877; d 624. Test folds: F1 test a 9,418 / b 7,239 / c 7,452 / d 220 (of which c_out 6,230 ex-post); F2 test a 9,442 / b 6,716 / c 6,529 / d 206 (c_out 5,379).
- Folds: F1 train 2023-24 (21,159 rows) -> test 2024-25 (24,329); F2 train 2023-24..2024-25 (45,488) -> test 2025-26 (22,893). Zero gid overlap (asserted), chronology asserted.

## Models

- **MKT**: closing no-vig `nv_over` (reference, not a tested hypothesis).
- **EB**: empirical-Bayes additive probability shift per (stat x regime x vacated-minute tercile) from train residuals, with method-of-moments tau^2 (tau^2 = 0.00083 in F1, 0.00065 in F2; mean shrink 0.62 / 0.71). Groups with fewer than 30 rows get no shift.
- **GBDT**: LightGBM binary, init_score = logit(nv), 200 rounds, lr 0.03, 31 leaves, min_child 200, full pregame features.
- **GBDT_base**: same GBDT with no absence features (control).

## Results (date-clustered 95% bootstrap CI, B=1000; dBrier = model - market, lower is better)

| Fold | Model | Stratum | n | dBrier [CI] | BH q | ROI taker (per-contract) [CI] | ROI maker |
|---|---|---|---|---|---|---|---|
| F1 | EB | c_pre | 7,452 | +0.00015 [-0.00031, +0.00055] | 0.689 | -4.4% [-11.3, +3.1] | -5.4% |
| F1 | EB | d | 220 | -0.00082 [-0.00266, +0.00093] | 0.574 | +11.7% [-51.6, +68.2] (13 bets) | +10.9% |
| F1 | EB | all | 24,329 | -0.00012 [-0.00033, +0.00010] | 0.546 | -2.8% [-6.9, +1.4] | -3.1% |
| F1 | GBDT | c_pre | 7,452 | +0.00340 [+0.00219, +0.00475] | 0.018 | -5.6% [-8.4, -3.0] | -4.6% |
| F1 | GBDT | d | 220 | +0.00283 [-0.00223, +0.00817] | 0.479 | -15.4% [-31.2, +0.4] | -8.6% |
| F1 | GBDT_base | c_pre | 7,452 | +0.00179 [+0.00041, +0.00310] | 0.070 | -4.8% [-7.8, -1.8] | -4.0% |
| F2 | EB | c_pre | 6,529 | -0.00021 [-0.00058, +0.00017] | 0.537 | -4.2% [-16.8, +8.5] | +3.5% |
| F2 | EB | d | 206 | -0.00030 [-0.00266, +0.00212] | 0.898 | -6.3% [-100, +73] (7 bets) | +9.4% |
| F2 | EB | all | 22,893 | -0.00025 [-0.00047, -0.00002] | 0.149 | +1.1% [-4.7, +6.6] | +1.2% |
| F2 | GBDT | c_pre | 6,529 | +0.00127 [+0.00016, +0.00240] | 0.111 | -4.7% [-8.2, -1.4] | -3.7% |
| F2 | GBDT | d | 206 | -0.00163 [-0.01104, +0.00671] | 0.868 | +1.2% [-16.7, +21.1] | +0.4% |
| F2 | GBDT_base | c_pre | 6,529 | +0.00061 [-0.00036, +0.00165] | 0.476 | -3.9% [-7.8, -0.1] | -2.6% |

Pooled cells for context: GBDT all-rows dBrier +0.00206 (F1) and +0.00071 (F2), both significantly worse than the close; GBDT_base is similarly worse in the healthy regime (a: +0.00169 F1, +0.00100 F2). Stratum c_out (ex-post t-absence, diagnostic): EB dBrier +0.00014 (F1) / -0.00036 (F2); no ROI CI above zero.

Brier levels: F1 c_pre market 0.2457 vs EB 0.2458 vs GBDT 0.2491; F2 c_pre market 0.2447 vs EB 0.2445 vs GBDT 0.2460 (full table in the JSON).

Frozen evaluator (harness canonical, flat-$1 stake), F1 c_pre GBDT: Brier 0.24905 vs market 0.24565 (dBrier +0.00340, matches the per-row calculation); taker ROI -5.58%, maker ROI -3.72%.

## Multiplicity

- 672 tests (folds x models {EB, GBDT, GBDT_base} x strata {all, a, b, c_pre, c_out, d} x stats {all, pts, reb, ast, tpm} x metrics {dBrier, dLogLoss, ROI taker, ROI maker}; cells with fewer than 30 rows/bets not counted; MKT excluded).
- Date-clustered p-values, BH: 55 at q <= 0.05; Holm: 0 at 0.05 (min Holm 0.67; min BH q 0.018).
- **All 55 BH-significant results are adverse**: 12 dBrier > 0 cells and 13 dLogLoss > 0 cells (GBDT / GBDT_base degrade the close), plus 20 taker and 10 maker negative ROI cells. Zero significant positive ROI cells.
- One cell is significant and negative but does not replicate: EB, c_pre, rebounds, maker, F1 ROI -8.2% (q = 0.018) vs F2 +4.2% (283 bets, CI spans zero).

## Gate

- **EDGE**: FAIL. No regime or model has positive post-fee ROI with a date-clustered CI > 0 in both folds at BH q <= 0.05. Several cells have positive point-estimate ROI (EB in the all, a, b and d strata; GBDT d in F2), but every such CI spans zero.
- **DEPLOYABLE FIX, literal** (dBrier < 0 in both folds, point estimates): met only by EB on d (F1 -0.00082, F2 -0.00030). Not promoted: n = 220 / 206, BH q 0.57 / 0.90, CIs cross zero.
- **DEPLOYABLE FIX, strict** (dBrier < 0 both folds AND BH q <= 0.05 both folds AND CI upper < 0): FAIL. No cell qualifies.
- **Verdict: NO EDGE.**

## Validation

- Regime labels checked by an independent recomputation on 160 sampled rows (40 each from d, c, b, a): 0 mismatches.
- `frozen_evaluator.py eval`: 54 runs (prob and bet tables for EB/GBDT/GBDT_base x {c_pre, d, all} x folds, taker and maker), all rc 0; each appended one row to the shared append-only `experiment_log.jsonl` (harness-intended).
- `blind_recompute.py --train <train rows> --claimed <json>`: 18 of 18 PROMOTE_OK (n, Brier model and market match within tol 0.005; chronology clean).
- Clustered CIs are game- and date-clustered; p-values are date-clustered for BH/Holm.
- JSON artifact is strict (no NaN/Inf).

## Limits

- Prop panel is conditional on players having played; absent players are invisible, so d and the t-absent diagnostic carry selection.
- Book prices are proxies; no real Kalshi asks for these rows, and no maker-fill assumption is verified.
- F3 (2026-27) was not estimable.
- Absence is inferred from box-score non-appearance (no injury-report status history in the repo for 2023-26); rest and DNP-coach decisions are counted as absence.
- Windows are short (d n about 200 per fold), so the first-return question is under-powered rather than refuted.

## Artifacts

- Script: `research/freebuff_runs/fbq227_multigame_confirmed_absence_cascades.py`
- Report: `research/freebuff_runs/fbq227_multigame_confirmed_absence_cascades.md`
- Metrics: `research/freebuff_runs/fbq227_multigame_confirmed_absence_cascades.json`
- Harness outputs (compact JSON only): `research/freebuff_runs/fbq227_work/eval/` (frozen evaluator metrics, blind recompute outputs, claimed JSONs). Raw prediction CSVs and per-row parquet were deleted after evaluation.
