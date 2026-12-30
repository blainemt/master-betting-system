# FBQ-FS-20261229-1735-0123: NCAAB large spread favorite alt-spread cushions (85-95c) — full CBB grading + closing-line benchmark

**Verdict: FAIL (no deployable edge certified).** With full CBB-score grading (97.2% of NCAAB spread rows instead of results.jsonl-only settlement), the primary favorite-cushion 85-95c real-ask cell has positive point estimates but does not clear the promotion bar: n=285, hit 92.28%, mean ask 90.42c, post-fee ROI +0.97%, date-cluster t=0.44, 95% CI [-2.92%, +5.42%], global BH q=0.833. The new closing-line benchmark finds Kalshi asks are in line with closing-line fair on primary (ask - p_close = +0.11c, q=0.59), while the closing normal/Student-t model under-predicts realized cover rate by +3.8c (global q=0.024; Student-t +3.55c, q=0.033). That is a closing-model tail-calibration gap, not a Kalshi-vs-closing mispricing and not a deployable ROI edge. Near-miss lines and their inverse side lose after fees after multiplicity; inverse primary NO ROI is -39.2% (q=0.11), inverse 85-90 NO -46.8% (q=0.0034), inverse 95-98 NO -80.5% (q=0.0045). A closing-line-selected slice (V18) reaches ROI +6.37% (t=4.12, q=0.0045) but uses the final closing line not known at T-60 entry and is flagged retrospective lookahead only, not deployable. No maker-priced claim is made.

Artifacts (all new versioned files, no git-tracked study file overwritten):
- `FBQ-FS-20261229-1735-0123_large_spread_favorite_alt_spread_cushions.md` (this report)
- `FBQ-FS-20261229-1735-0123_results.json` (compact metrics, coverage, leakage, gate)
- `FBQ-FS-20261229-1735-0123_multiple_testing_ledger.csv` (177 rows: 156 formal p-tests + 8 insufficient-sample tests + 13 descriptive rows)
- `FBQ-FS-20261229-1735-0123_variant_summary.csv` (40 formal variants, wide view)
- `FBQ-FS-20261229-1735-0123_eval_primary.json` (frozen_evaluator primary output; logged to `experiment_log.jsonl`)
- `FBQ-FS-20261229-1735-0123_blind_recompute.json` (XRES-005 blind recompute)
- `FBQ-FS-20261229-1735-0123_build_panel.py`, `FBQ-FS-20261229-1735-0123_analyze.py`, `FBQ-FS-20261229-1735-0123_log_eval.py`
- Work dir `fbq_fs_20261229_1735_0123_work/`: `panel_meta.json`, `evals/eval_V01..V40.json`, `frozen_eval_summary.csv`, `multiplicity_frozen.json`, `blind_claims_primary.json`

## Data, cutoff, leakage, method

- **Cutoff:** only data dated <= **2026-12-26** ET; max slate date used is **2026-12-23**. No holdout breach.
- **Entry panel:** read-only derived `fbq_fs_20261228_1733_0019_work/entry_panel.parquet`: one T-60 snapshot per game (10-120 min to tip, closest to 60), side width <= 5c, real Kalshi yes/no bid/ask. NCAAB spread rows: **8,097 rows, 671 games, 17 ET dates (2026-12-03..2026-12-23)**. Full entry panel: 20 ET dates / 30,408 graded rows (passes 15-date / 23k-leg gate). Quote-time-log NCAAB spread pregame coverage: **19 ET dates, 10,371 tickers, 774 games**.
- **Outcomes / full grading:** Kalshi team titles mapped to canonical CBB `game_id` on the ET slate date (America/New_York from `game_start_utc`, never raw UTC slicing; Nov 28-29 excluded). **7,873 / 8,097 rows graded (97.2%), 663 games**; `y` vs canonical CBB final margin agrees **1.000000** (7,871/7,871); `y` vs `results.jsonl` agrees **1.000000** (5,562/5,562). Settlement-only share of favorite-cushion YES quotes is 56.2% (same bias as prior refills).
- **Mapping audit:** 670/671 games and 8,095/8,097 rows matched; one unmatched game `NCAAB|26DEC10UHHHAW` (2 rows, no closing/score match). No synthetic asks (`translated_main_fair` absent from panel; real asks only).
- **Closing benchmark:** `data/cbb/closing_lines.parquet` (DraftKings explicit_close) attached by `game_id`; 99.44% of graded rows (7,829/7,873) and 643 games covered. Capture lag `fetched_at - start_utc` median 253.6 min because ESPN explicit_close is retrieved retrospectively; used only as a pregame closing benchmark, not as a live signal. Favorite agreement with closing favorite is 97.84% (633/647 games with both a Kalshi main and closing favorite; 14 disagreements are all `main_line=1.5` pick'em games where the line crossed zero; `main_line>=3.5` has 100% agreement; median `main_line - abs(closing spread)` = 0, exact 42.0%).
- **Closing-line model (fit strictly before 2026-12-01):** closing_lines x games final scores, n=18,213, max fit date 2026-11-30. Residual `home_margin + home_spread`: normal sigma=11.2542, bias=-0.0444; Student-t df=27.56, loc=-0.0565, scale=10.8384. `p_close = P(team margin > line)`; Student-t sensitivity uses `p_close_t`.
- **ROI / fees:** flat-$1 taker stake, exact Kalshi fee `ceil(0.07 * (1/p) * p * (1-p) * 100)/100` per $1; `roi_post_fee = sum((y-p)/p - fee) / sum(1 + fee)` matching `frozen_evaluator.py`. For NO side, p=no_ask and y=1-y_yes. No maker fills, no synthetic asks.
- **Inference / multiplicity:** date-cluster robust t (df = ET dates - 1), game-cluster t, 2,000x cluster bootstrap percentile CIs. Promotion bar: ROI>0 AND t_date>=3.0 AND global BH q<0.05 AND n>=30 AND dates>=6 AND not retrospective lookahead. BH/Holm applied globally over all 156 formal p-values, plus within metric families.
- **Leakage checks:** max slate date 2026-12-23 <= cutoff 2026-12-26; closing fit max date 2026-11-30; entry T-60; selection not outcome-based; closing-line-selected V18-V21 are explicitly flagged as using future information relative to T-60 and excluded from deployable candidates.

## Primary result (V01): favorite cushion, main_line>=10, real YES ask 85-95

Favorite cushion = favorite team (Kalshi `is_main`/rank-1 rung, 4 fallback games) with alternate line below the main line (`line < main_line`); `main>=10`; all CBB-graded rows.

| Metric | Value |
|---|---:|
| Rows / games / dates | 285 / 208 / 17 |
| Hit rate | 0.9228 (Wilson 95% 0.8859..0.9485) |
| Mean YES ask | 0.9042 |
| Mean fee per $1 | 0.0110 |
| Hit - ask | +0.0186 (p=0.387, global q=0.623) |
| ROI pre-fee | +0.0208 |
| ROI post-fee | **+0.0097** |
| ROI 95% CI date / game | [-0.0292, +0.0542] / [-0.0381, +0.0506] |
| ROI t_date / p_date / global q | 0.44 / 0.662 / 0.833 |
| Verdict | **NO_EDGE** |

**Reconciliation with prior refills:** 0027/0051/0075 (T-30, width<=6c, results.jsonl-only settlement) had n=248, hit 92.74%, ask 90.72%, post-fee ROI +1.12%, CI crossing zero, NO EDGE. This study's T-60/full-CBB-graded primary gives n=285, hit 92.28%, ask 90.42%, ROI +0.97%, same conclusion. Restricting to the 241 primary rows settled in `results.jsonl` gives hit 92.12%, ask 90.73%, ROI +0.42% (V17; q=0.941), so full grading does not expose a hidden edge.

**Closing-covered subset (274 rows):** 11 primary rows across 6 games (Dec-04 JARVPV; Dec-22 CGGAST, HTUUTSA, NUMTST, SMWCSEMO, TASODU) lack DraftKings explicit_close rows and had 5/11 hits. The 274 closing-covered rows have hit 94.16%, mean ask 90.49%, ROI post-fee +2.97% (date CI [0.12%, 5.56%], game CI [-0.69%, 5.93%], t_date=2.17, p=0.046, global q=0.121) — still below the promotion bar (t<3, q>0.05). The closing-gap estimates below apply to this covered subset.

## Calibration gaps vs closing lines

| Primary closing-covered subset | n | Value | Date 95% CI | t_date | p_date | Global q | Verdict |
|---|---:|---:|---|---:|---:|---:|---|
| Hit - p_close (normal) | 274 | +0.0379 | [+0.0138, +0.0608] | 3.16 | 0.0061 | 0.0238 | GAP_VS_CLOSING_POS |
| Ask - p_close (normal) | 274 | +0.0011 | [-0.0011, +0.0037] | 0.95 | 0.356 | 0.5915 | ASK_IN_LINE_WITH_CLOSING |
| Hit - p_close_t (Student-t) | 274 | +0.0355 | [+0.0121, +0.0581] | 2.96 | 0.0092 | 0.0332 | GAP_VS_CLOSING_POS |
| Ask - p_close_t (Student-t) | 274 | -0.0012 | [-0.0033, +0.0014] | -1.04 | 0.313 | 0.5543 | ASK_IN_LINE_WITH_CLOSING |
| Brier(ask) - Brier(p_close) | 274 | +0.00056 | [-0.00075, +0.00179] | 0.88 | 0.392 | 0.6239 | CLOSING_MODEL_NOT_BETTER_BRIER |

- Primary Brier: ask 0.05574 vs p_close 0.05518 (skill +1.0% on 274; +0.76% on all 285 with p_model=ask fallback on missing rows); log-loss is essentially tied (0.2658). The Brier skill difference is not significant.
- **Read:** Kalshi asks at 85-95c already track the closing-line fair value (+0.11c mean). The +3.8c realized hit excess is against the closing spread + normal/Student-t residual model, meaning the closing model (and the market prices built on it) under-predicts high-probability favorite alt covers (favorite-longshot/tail shape). It does not create a Kalshi ask gap; post-fee ROI vs ask is not significant.
- **Full-CBB diagnostic (all 7,829 graded NCAAB spread rows with closing line, all lines/prices):** hit 30.25%, ask 30.77%, p_close 29.53%; hit-ask -0.53c, hit-p_close +0.72c, ask-p_close +1.25c; Brier ask 0.13334 vs p_close 0.13358. The closing model under-predicts realized hit overall by ~0.7c; favorite-cushion large-spread rows are a stronger tail expression of that.
- **Larger main spreads:** V07 (main>=18) ask-p_close -0.57c (global q=1.3e-5), hit-p_close +5.53c (q=0.0029); V08 (>=21) ask-p_close -0.77c, hit-p_close +6.03c; V09 (>=25) ask-p_close -1.24c, hit-p_close +5.60c. Kalshi asks are slightly below closing fair there, but ROI post-fee is +2.2% to +3.4% with t=0.7-1.2 and global q>0.47 — NO EDGE.

## Variant results (real Kalshi asks, flat-$1 post-fee)

### A. Favorite-cushion bands, tiers, depth, time (YES side)

| Variant | Rule | n | Hit | Ask | Hit-ask | Hit-p_close | Ask-p_close | ROI post-fee | ROI date CI | t_date | p_date | q_global | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|
| V02 | main>=10, ask 80-85 | 112 | 0.8304 | 0.8225 | +0.0079 | -0.0009 | -0.0072 | -0.0089 | [-0.1362, 0.0836] | -0.16 | 0.876 | 0.941 | NO_EDGE |
| V03 | main>=10, ask 85-90 | 110 | 0.9091 | 0.8673 | +0.0418 | +0.0584 | +0.0032 | +0.0344 | [-0.0057, 0.0786] | 1.59 | 0.131 | 0.291 | NO_EDGE (closing gap q=0.015) |
| V04 | main>=10, ask 90-95 | 175 | 0.9314 | 0.9274 | +0.0041 | +0.0253 | -0.0001 | -0.0059 | [-0.0578, 0.0500] | -0.21 | 0.839 | 0.941 | NO_EDGE |
| V05 | main>=10, ask 95-98 | 96 | 0.9896 | 0.9610 | +0.0285 | +0.0284 | +0.0000 | +0.0196 | [-0.0057, 0.0314] | 1.87 | 0.082 | 0.208 | NO_EDGE |
| V06 | main>=15, ask 85-95 | 259 | 0.9344 | 0.9075 | +0.0268 | +0.0455 | -0.0016 | +0.0193 | [-0.0204, 0.0683] | 0.82 | 0.422 | 0.653 | NO_EDGE |
| V07 | main>=18, ask 85-95 | 218 | 0.9450 | 0.9088 | +0.0361 | +0.0553 | -0.0057 | +0.0298 | [-0.0215, 0.0813] | 1.05 | 0.310 | 0.554 | NO_EDGE |
| V08 | main>=21, ask 85-95 | 193 | 0.9482 | 0.9086 | +0.0396 | +0.0603 | -0.0077 | +0.0336 | [-0.0171, 0.0874] | 1.17 | 0.259 | 0.475 | NO_EDGE |
| V09 | main>=25, ask 85-95 | 141 | 0.9362 | 0.9068 | +0.0294 | +0.0560 | -0.0124 | +0.0223 | [-0.0303, 0.0892] | 0.71 | 0.486 | 0.714 | NO_EDGE |
| V10 | primary cushion 10-13.5 | 81 | 0.8765 | 0.8669 | +0.0096 | +0.0415 | +0.0109 | -0.0018 | [-0.0603, 0.0599] | -0.06 | 0.953 | 0.978 | NO_EDGE |
| V11 | primary cushion 14-16.5 | 90 | 0.9222 | 0.9027 | +0.0196 | +0.0393 | +0.0013 | +0.0125 | [-0.0511, 0.0835] | 0.35 | 0.732 | 0.869 | NO_EDGE |
| V12 | primary cushion >=17 | 114 | 0.9561 | 0.9318 | +0.0243 | +0.0341 | -0.0059 | +0.0157 | [-0.0318, 0.0604] | 0.69 | 0.499 | 0.714 | NO_EDGE |
| V13 | primary home favorite | 282 | 0.9255 | 0.9042 | +0.0213 | +0.0405 | +0.0008 | +0.0126 | [-0.0267, 0.0555] | 0.58 | 0.570 | 0.760 | NO_EDGE |
| V14 | primary away favorite | 3 | 0.6667 | 0.9000 | -0.2333 | -0.2046 | +0.0288 | -0.2651 | [-0.4734, 0.1513] | -1.18 | 0.448 | 0.678 | INSUFFICIENT |
| V15 | primary early (<=12-12) | 139 | 0.9568 | 0.9035 | +0.0534 | +0.0530 | +0.0003 | +0.0471 | [+0.0045, 0.0775] | 2.45 | 0.037 | 0.106 | NO_EDGE (hit>ask q=0.040) |
| V16 | primary late (>=12-16) | 136 | 0.8824 | 0.9049 | -0.0226 | +0.0161 | +0.0016 | -0.0350 | [-0.0672, 0.0224] | -1.42 | 0.214 | 0.422 | NO_EDGE |
| V17 | primary settled-only | 241 | 0.9212 | 0.9073 | +0.0139 | +0.0366 | +0.0009 | +0.0042 | [-0.0429, 0.0532] | 0.16 | 0.875 | 0.941 | NO_EDGE |

- Early vs late instability is material: early ROI +4.71% (t=2.45, q=0.106) vs late -3.50% (t=-1.42, q=0.422). Early hit-ask +5.34c is globally significant (q=0.040) and early hit-pclose +5.30c has q=0.031, but ROI fails t>=3 and global q<0.05; do not deploy on the early slice.
- The 85-90 band carries the 85-95 closing-model gap (+5.84c, q=0.015) and the best point ROI (+3.44%), but n=110 and t=1.59 / q=0.291; it is not self-sufficient evidence.

### B. Near-miss lines and inverse side

Near bucket = Kalshi rank 2-5 rungs; near-main = `|line - main_line| <= 1.5`.

| Variant | Rule | Side | n | Hit | Mean ask | Hit-ask | Hit-p_close | Ask-p_close | ROI post-fee | Date CI | t_date | p_date | q_global | Verdict |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|
| V22 | near bucket all | YES | 2497 | 0.4369 | 0.4387 | -0.0018 | +0.0080 | +0.0103 | -0.0614 | [-0.1172, 0.0131] | -1.85 | 0.082 | 0.208 | NO_EDGE |
| V23 | near bucket all | NO | 2497 | 0.5631 | 0.5738 | -0.0107 | -0.0080 | +0.0021 | -0.0622 | [-0.1164, -0.0173] | -2.47 | 0.025 | 0.075 | NO_EDGE |
| V24 | near & main>=10 | YES | 1021 | 0.4946 | 0.5004 | -0.0058 | +0.0023 | +0.0094 | -0.0711 | [-0.1694, 0.0427] | -1.28 | 0.219 | 0.425 | NO_EDGE |
| V25 | near & main>=10 | NO | 1021 | 0.5054 | 0.5125 | -0.0071 | -0.0023 | +0.0031 | -0.0725 | [-0.1878, 0.0270] | -1.33 | 0.202 | 0.403 | NO_EDGE |
| V26 | near & favorite team | YES | 2072 | 0.4575 | 0.4618 | -0.0043 | +0.0019 | +0.0069 | -0.0670 | [-0.1226, -0.0062] | -2.21 | 0.042 | 0.113 | NO_EDGE |
| V27 | near & favorite team | NO | 2072 | 0.5425 | 0.5507 | -0.0082 | -0.0019 | +0.0055 | -0.0622 | [-0.1199, -0.0092] | -2.22 | 0.041 | 0.112 | NO_EDGE |
| V28 | near & underdog team | YES | 425 | 0.3365 | 0.3260 | +0.0104 | +0.0373 | +0.0268 | -0.0344 | [-0.1571, 0.1644] | -0.41 | 0.685 | 0.848 | NO_EDGE |
| V29 | near & underdog team | NO | 425 | 0.6635 | 0.6861 | -0.0226 | -0.0373 | -0.0146 | -0.0621 | [-0.1537, -0.0063] | -1.62 | 0.125 | 0.287 | NO_EDGE |
| V30 | near-main <=1.5 | YES | 1064 | 0.4295 | 0.4273 | +0.0022 | +0.0118 | +0.0124 | -0.0590 | [-0.0957, -0.0048] | -2.49 | 0.024 | 0.074 | NO_EDGE |
| V31 | near-main <=1.5 | NO | 1064 | 0.5705 | 0.5854 | -0.0149 | -0.0118 | -0.0001 | -0.0585 | [-0.1076, -0.0199] | -2.55 | 0.021 | 0.068 | NO_EDGE |
| V32 | near bucket ask 85-95 | YES | 4 | 0.2500 | 0.8725 | -0.6225 | n/a | n/a | -0.7169 | n/a | n/a | n/a | n/a | INSUFFICIENT (dates=1) |
| V33 | near bucket ask 85-95 | NO | 4 | 0.7500 | 0.1600 | +0.5900 | n/a | n/a | +3.5213 | n/a | n/a | n/a | n/a | INSUFFICIENT (dates=1) |
| V34 | near bucket ask 75-95 | YES | 101 | 0.7723 | 0.7727 | -0.0004 | +0.0280 | +0.0044 | -0.0168 | [-0.1027, 0.0940] | -0.34 | 0.741 | 0.869 | NO_EDGE |
| V35 | near bucket ask 75-95 | NO | 101 | 0.2277 | 0.2414 | -0.0137 | -0.0280 | +0.0089 | -0.0671 | [-0.4434, 0.2124] | -0.40 | 0.694 | 0.853 | NO_EDGE |

- Near lines are roughly calibrated vs price and closing fair; there is no near-miss gap. Near 85-95c has only 4 rows on 1 date (insufficient; do not cite the V33 ROI).
- **Inverse of favorite-cushion YES asks (NO side):** V36 (primary 85-95) n=285, NO hit 7.72% at 11.40c, ROI -39.2% (t=-2.25, p=0.039, q=0.111); V37 (80-85) n=112 ROI -14.2% (q=0.754); V38 (85-90) n=110 hit 9.09% at 15.07c, ROI -46.8% (t=-4.30, p=0.00055, q=0.0034, significant negative); V39 (90-95) n=175 ROI -34.5% (q=0.399); V40 (95-98) n=96 hit 1.04% at 5.71c, ROI -80.5% (t=-4.25, p=0.0008, q=0.0045, significant negative). Fading the favorite cushion loses after fees; no inverse edge.

### C. Closing-line-selected slices (retrospective only — NOT implementable at T-60)

| Variant | Rule | Side | n | Hit | Ask | ROI post-fee | Date CI | t_date | p_date | Global q | Status |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| V18 | primary & ask<=p_close | YES | 141 | 0.9716 | 0.9046 | +0.0637 | [+0.0267, +0.0876] | 4.12 | 0.0008 | 0.0045 | RETROSPECTIVE_ONLY_LOOKAHEAD_SELECTION |
| V19 | primary & ask-p_close<=-1c | YES | 80 | 0.9625 | 0.9034 | +0.0556 | [+0.0012, +0.0920] | 2.35 | 0.034 | 0.101 | NO_EDGE |
| V20 | primary & ask-p_close>=+2c | NO | 44 | 0.1136 | 0.1223 | -0.1913 | [-0.8438, +0.4958] | -0.57 | 0.580 | 0.760 | NO_EDGE |
| V21 | primary & ask-p_close>=+2c | YES | 44 | 0.8864 | 0.8945 | -0.0198 | [-0.1463, +0.0865] | -0.34 | 0.738 | 0.869 | NO_EDGE |

V18 meets the raw ROI bar because the closing-line move (ask below final closing fair) is correlated with the realized outcome, but the final closing line is only known after the T-60 entry and is not a live signal. Its ask-p_close tests are circular by selection. Do not deploy; testing this requires a live T-60 sportsbook line snapshot, which is not in the local data.

### D. Calibration by ask band — favorite cushion, main>=10 (all asks, descriptive)

| Ask band | n | n closing | Hit | Mean ask | Mean p_close | Hit-ask | Hit-p_close | Ask-p_close |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| D01 [0.50,0.60) | 88 | 88 | 0.5795 | 0.5755 | 0.5686 | +0.0041 | +0.0109 | +0.0068 |
| D02 [0.60,0.70) | 216 | 214 | 0.6528 | 0.6404 | 0.6400 | +0.0124 | +0.0095 | +0.0004 |
| D03 [0.70,0.80) | 220 | 217 | 0.7727 | 0.7415 | 0.7440 | +0.0312 | +0.0302 | -0.0024 |
| D04 [0.80,0.85) | 112 | 111 | 0.8304 | 0.8225 | 0.8298 | +0.0079 | -0.0009 | -0.0072 |
| D05 [0.85,0.90) | 110 | 104 | 0.9091 | 0.8673 | 0.8647 | +0.0418 | +0.0584 | +0.0032 |
| D06 [0.90,0.95] | 175 | 170 | 0.9314 | 0.9274 | 0.9277 | +0.0041 | +0.0253 | -0.0001 |
| D07 [0.95,1.00] | 241 | 236 | 0.9917 | 0.9749 | 0.9718 | +0.0168 | +0.0197 | +0.0029 |
| D08 all asks | 1134 | 1112 | 0.8192 | 0.8027 | 0.8012 | +0.0165 | +0.0207 | +0.0003 |

Favorite cushion main>=10 across all asks shows hit > ask by +1.65c and hit > p_close by +2.07c, while ask ≈ p_close (+0.03c). The favorite-longshot/tail gap is broad across cushions, largest in 70-80 and 85-90 bands; it is not unique to the 85-95 primary and does not survive post-fee variance at 85-95.

### E. Near-miss / primary outcome dilations (descriptive, no p-tests)

| Slice | n | Bare cover (0 < excess <= 1.5) | Bare miss (-1.5 <= excess < 0) | Exact -0.5 miss | Exact +0.5 cover | Push 0 | Mean excess |
|---|---:|---:|---:|---:|---:|---:|---:|
| Primary 85-95 | 285 | 9 (3.2%) | 5 (1.8%) | 4 (1.4%) | 5 (1.8%) | 0 | +16.21 |
| All fav cushion main>=10 | 1133 | 60 (5.3%) | 53 (4.7%) | 32 (2.8%) | 29 (2.6%) | 0 | +12.52 |
| Near bucket all | 2497 | 176 (7.0%) | 149 (6.0%) | 73 (2.9%) | 84 (3.4%) | 0 | -1.65 |
| Near & main>=10 | 1021 | 74 (7.2%) | 64 (6.3%) | 31 (3.0%) | 36 (3.5%) | 0 | +0.59 |
| Near-main <=1.5 | 1063 | 83 (7.8%) | 66 (6.2%) | 30 (2.8%) | 36 (3.4%) | 0 | -2.45 |

No near-miss clustering or bad-beat bias beyond chance; only 4/285 primary exact-half-point misses. The near-bucket mean hit (43.69%) is slightly below mean ask (43.87%) and p_close (42.68%); the inverse NO hit (56.31%) is slightly below no_ask (57.38%). Both sides lose ~6c post-fee.

## Multiple-testing ledger

- **Formal variants tested:** 40 (V01-V40). **Formal p-value tests:** 156 across `roi_post_fee`, `hit_minus_price`, `hit_minus_pclose`, `ask_minus_pclose`, plus primary sensitivity `hit_minus_pclose_t`, `ask_minus_pclose_t`, `brier_skill_pclose_vs_ask`, `roi_post_fee_closing_subset`. **Descriptive rows:** 13 (8 calibration bands + 5 dilation slices). **Total ledger rows:** 177. Eight V32/V33 rows are insufficient sample (n=4, dates=1; no p-value).
- **Global BH at q<0.05:** 45 of 156 tests; **Holm:** 22. Many are mechanical or expected: ask_minus_pclose on selection-defined V18-V21 is circular (marked CIRCULAR_BY_SELECTION); inverse-side ask_minus_pclose is the complement of YES-side price; near-bucket ask_minus_pclose significance is mostly the ~1c Kalshi bid-ask spread (near all ask-p_close +1.03c, hit_pclose +0.80c p=0.733).
- **Positive ROI tests globally significant:** only **V18**, the retrospective closing-line-selected slice (excluded from deployable candidates). **No deployable candidate meets the promotion bar.** Significant negative ROI: V38 (inverse 85-90 NO, -46.8%) and V40 (inverse 95-98 NO, -80.5%).
- **Positive non-ROI global findings:** (1) primary hit-p_close +3.79c and Student-t +3.55c (closing-model underpricing); (2) band 85-90 hit-pclose +5.84c; main>=15/18/21/25 hit-pclose +4.6c to +6.0c and ask below closing fair for main>=18; (3) early Dec-03..12 hit-ask +5.34c / hit-pclose +5.30c; (4) V18 retrospective hit-ask/hit-pclose. None is a deployable Kalshi real-ask ROI edge.

## Frozen evaluator and blind recompute

- **Frozen evaluator:** all 40 real-ask variants logged to `experiment_log.jsonl` under study `FBQ-FS-20261229-1735-0123`, family `ncaab_spread_fav_cushion_20261229`, status **discard** for all 40 (0 keep, 0 crash); per-variant compact outputs in `fbq_fs_20261229_1735_0123_work/evals/`. Primary frozen ROI +0.009680 matches the ledger exactly; label sanity OK on 27, SKIPPED on 13 (small/short cells). `frozen_evaluator.py multiplicity --study-id ... --scope study` reports 40 rows, 40 variants tried, 40 discard.
- **Blind recompute (primary V01):** claims reproduced (`reproduction_ok=true`, label_sanity=OK, split CLEAN, n=285, tol 0.005); result string `PROMOTE_OK` because XRES-005's harness-level `promotion_edge` only checks `brier_skill_vs_market > 0`. Here the closing model's Brier is marginally lower than the Kalshi ask (+0.76% skill on 285 rows; p=0.392, not significant). **This harness flag does not overturn the study verdict:** primary ROI is +0.97% with t_date=0.44 and global BH q=0.833; the study promotion bar is NOT met and no variant is marked keep. (Note: blind was run with top-level metrics claims only; nested calibration_bins keys were excluded after an initial run misread them as top-level n/hit_rate claims.)
- **No maker-priced claim:** no `maker_fill_simulator.py` run, no maker ROI/EDGE claim.

## Gate evaluation and caveats

- **EDGE: FAIL.** No deployable candidate; primary and all slices fail ROI>0 + t_date>=3 + global BH q<0.05 after 40 variants / 156 tests. F2 historical 2025-26 alt-ladder replication remains missing (as in prior refills 0027/0051/0075). Do not deploy.
- **Calibration finding:** At 85-95c favorite cushions, realized cover rate exceeds the closing-line normal/Student-t model by ~3.5-3.8c on closing-covered primary rows (global q<0.05), but Kalshi asks are in line with closing fair (+0.11c). The gap is in the closing-model tail probability, not a Kalshi mispricing; Kalshi post-fee ROI vs ask is not significant, and the early positive / late negative split blocks any temporal claim. Larger main spreads (>=18) show Kalshi asks slightly below closing fair (-0.6 to -1.2c) and positive point ROI (+2.2% to +3.4%), but t=0.7-1.2 and global q>0.47.
- **Caveats:** (1) `closing_lines` explicit_close is a retrospective ESPN capture fetched median 254 min after start; used as pregame closing benchmark only, not as live signal. (2) 11 primary rows / 6 games lack DraftKings close; excluding them raises hit to 94.16% and ROI to +2.97% (t=2.17, q=0.121) — still below bar. (3) 14 of 647 games with both a Kalshi main and closing favorite disagree (633/647 = 97.84% agreement), all `main_line=1.5` pick'em line-crossing games; no mapping errors (names matched exactly, main>=3.5 100% agree). (4) Near-miss 85-95c cell has n=4 on 1 date; insufficient. (5) Small F3 multi-date sample (17 ET dates, 208 games primary) and high favorite hit rates give wide ROI CIs; early/late instability is evident. (6) Research only: no bets/orders, no DB writes, no live model edits, no git commit/push.

## Disk hygiene / cleanup

- All temporary prediction CSVs (`tmp_preds_*.csv`) were deleted immediately after each `frozen_evaluator.py` / `blind_recompute.py` call. Intermediate `panel.parquet` and `kalshi_team_titles.csv` under the 0123 work dir are removed after analysis; the build script regenerates them from shared read-only inputs. Kept compact artifacts: report, results JSON, ledger CSV, variant summary CSV, primary eval JSON, blind JSON, scripts, work-dir `panel_meta.json`, 40 compact `evals/eval_*.json`, `frozen_eval_summary.csv`, `multiplicity_frozen.json`, `blind_claims_primary.json`. No shared inputs or other studies' files were modified or deleted.
