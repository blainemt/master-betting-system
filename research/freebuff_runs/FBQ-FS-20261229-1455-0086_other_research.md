# FBQ-FS-20261229-1455-0086 — other_research (ALL sports): cross-sport near-miss v2 — streak/cross-market rules, line-move & Kalshi-vs-book value, price-bucket inverse side, extended-feature models

**Verdict: NO EDGE / NOT DEPLOYABLE** (`EDGE=false`, `deployable=false`).
**Study:** FBQ-FS-20261229-1455-0086 (family `other_research`; focus sport ALL).
**Date (PT):** 2026-12-29. **Data cutoff (ET):** 2026-12-26. Research only: no bets/orders, no trading APIs, no SQLite/DB opened, no live model edits, no git commit/push.

**Strongest result first:** No positive post-fee ROI variant survives global BH-FDR 5% (190 tests; 18 negative-ROI rows pass BH, 0 positive pass BH; best positive q = 0.123). The best new positive candidate is the **F3-only Kalshi-vs-book total line-value rule** (bet over when Kalshi total is ≥0.5/1.0 below book close, else under): `t05` n=507 post-fee ROI **9.37%** (p=0.018, q=0.127), `t10` n=436 **10.30%** (p=0.016, q=0.123) — not significant after multiplicity. Canonical F3 model-selected slices with true cross-market + 2nd-prior + streak features: GLM post-fee ROI **0.50%** (cluster 95% CI [-3.60%, 4.46%], Brier skill vs real ask +0.005pp, two-sided p=0.81); HGB **-0.87%** (CI [-5.09%, 3.18%], Brier skill -0.447pp). Blind recompute reproduces 10/10 claims exactly for both: GLM returns **PROMOTE_OK** (promotion_edge PASS) only because the Brier>0 gate is cleared by +0.005pp; HGB returns **REPRO_OK_NO_EDGE** (promotion_edge FAIL). Both frozen-eval rows are logged `discard`. Near-miss inverse-side conditional returns remain post-game lookahead diagnostics only.

## 1. Data, coverage, and fixed walk-forward splits

- **Historical game panel (`hist_games.parquet`, compact derived copy from 0062):** 52,270 rows, 2023-11-06..2026-12-26; **52,070 used** after excluding 200 rows with invalid American odds. Markets: total/spread across NCAAB/NBA/NFL/NHL; real-vig consensus/book closing odds (`p_fair_a` de-vig; real `book_odds_a/b`); pro spread odds already corrected to consensus `spreads` close_price. `y_a` matches `result_dist > 0` at **1.0**.
- **True cross-market prior features rebuilt (new in 0086):** team-level `tot_nm` and `ats_nm` history had been market-split in 0062 (so cross-market columns were zero on the other market's rows). 0086 recomputes both from full team history with strict earlier-date `searchsorted(left)-1`: rebuilt flags agree with stored 0062 same-market flags at **1.0000** (away total 0.99996), **0 prior violations**; streak (`last-2 same-direction near-miss`) and 2nd-prior flags are populated on both markets.
- **Dec-2026 F3 Kalshi main panel:** **1,861 rows** ({'total': 951, 'spread': 910}), **1,844 settled**, **20 ET dates** 2026-12-03..2026-12-26; by sport×market: NCAAB 631 spread / 669 total, NBA 117/117, NFL 34/36, NHL 128/129. One snapshot per ticker closest to T−30, side=yes, real bids/asks, 5 ≤ minutes_to_tip ≤ 240, bid/ask in [0.01,0.99], spread ≤ 0.05. Spread main = favorite-side ticker closest to 50c mid. Spread line matches book close within 1.0 for **93.0%**.
- **F3 all-rungs panel:** **29,449 tickers / 29,147 settled** (98.97%), **20 ET dates**. All-rung spread tickers are Kalshi team-wins-by-over-line markets (yes = ticker team margin > line). Prior-game feature coverage: main 98.0%, all-rungs 97.9%.
- **Outcome validation / ET dates:** `slate_date` comes from `game_start_utc` converted to America/New_York (no UTC[:10] slicing); **0 mismatches**. NCAAB derived from cbb scores agrees with `results.jsonl` on 12,080 tickers at **1.0000**; pro `y_yes` agrees on 10,507 tickers at **1.0000**.
- **Coverage gate:** global Dec-2026 F3 coverage from verified 0033 scan (same freeze ≤ 2026-12-26): 595 snapshots, **565,078 matched pregame leg rows**, **18 ET dates**, gate 15+ dates / 23k+ legs **TRUE**; `results.jsonl` settled 33,913. This study's game-line panel separately has 29,449 tickers / 20 ET dates.
- **Walk-forward folds (strictly chronological, zero train/test game overlap):**
  - **F1 (NCAAB only):** train 2023-24 (10,888) → test 2024-25 (11,524); max train 2024-04-08 < min test 2024-11-04.
  - **F2 (pooled):** train NCAAB 2023-24+2024-25 & pro 2024-25 (27,999) → test 2025-26 (17,031); max train 2025-04-17 < min test 2025-09-04.
  - **F3 (pooled):** train hist ≤ 2026-11-30 (49,446) → test Dec-2026 Kalshi main (1,844); max train 2026-11-30 < min test 2026-12-03.

## 2. Near-miss and inverse-side diagnostics (descriptive; post-game selected)

`near_miss_05` = final result missed the half-point line by exactly 0.5. The inverse side wins these rows by construction, so the conditional lookahead return is mechanical; it is excluded from EDGE claims and multiplicity.

| split | league | market | n | near-miss n | share | inverse-side lookahead ROI pre-fee | post-fee |
|---|---|---|---|---|---|---|---|
| hist_all | NCAAB | total | 19189 | 923 | 4.81% | 90.93% | 83.59% |
| hist_all | NCAAB | spread | 19189 | 1434 | 7.47% | 91.06% | 83.71% |
| hist_all | NBA | total | 2928 | 88 | 3.01% | 90.91% | 83.57% |
| hist_all | NBA | spread | 2928 | 116 | 3.96% | 90.95% | 83.60% |
| hist_all | NFL | total | 783 | 30 | 3.83% | 90.97% | 83.63% |
| hist_all | NFL | spread | 783 | 42 | 5.36% | 90.78% | 83.44% |
| hist_all | NHL | total | 3235 | 655 | 20.25% | 91.37% | 84.04% |
| hist_all | NHL | spread | 3235 | 975 | 30.14% | 94.39% | 87.08% |
| F3_test_main | NCAAB | total | 652 | 28 | 4.29% | 95.73% | 88.20% |
| F3_test_all_rungs | NCAAB | total | 10518 | 378 | 3.59% | 197.48% | 182.94% |
| F3_test_main | NCAAB | spread | 631 | 50 | 7.92% | 98.87% | 91.22% |
| F3_test_all_rungs | NCAAB | spread | 7990 | 338 | 4.23% | 243.10% | 225.43% |
| F3_test_main | NBA | total | 117 | 7 | 5.98% | 94.05% | 86.59% |
| F3_test_all_rungs | NBA | total | 3390 | 105 | 3.10% | 206.10% | 190.96% |
| F3_test_main | NBA | spread | 117 | 2 | 1.71% | 98.04% | 90.42% |
| F3_test_all_rungs | NBA | spread | 3851 | 146 | 3.79% | 198.04% | 183.64% |
| F3_test_main | NFL | total | 36 | 1 | 2.78% | 96.08% | 88.54% |
| F3_test_all_rungs | NFL | total | 684 | 30 | 4.39% | 207.94% | 192.68% |
| F3_test_main | NFL | spread | 34 | 3 | 8.82% | 102.33% | 94.54% |
| F3_test_all_rungs | NFL | spread | 924 | 52 | 5.63% | 194.15% | 179.88% |
| F3_test_main | NHL | total | 129 | 46 | 35.66% | 98.12% | 90.52% |
| F3_test_all_rungs | NHL | total | 1142 | 231 | 20.23% | 217.67% | 201.95% |
| F3_test_main | NHL | spread | 128 | 44 | 34.38% | 102.02% | 94.27% |
| F3_test_all_rungs | NHL | spread | 516 | 124 | 24.03% | 131.00% | 121.25% |

**New near-miss clustering diagnostic (pregame-observable, descriptive):** a team's prior-game near-miss raises the probability that today's game also lands 0.5 from the line (e.g., hist_F2 spread 14.83% vs 8.50%, lift +6.33%). This is a near-miss *frequency* tilt, not a priced edge; the rule tests below show the inverse-side selection is absorbed by vig/fees.

| split | market | n | prior NM share | today NM share given prior NM | today NM share given no prior NM | lift |
|---|---|---|---|---|---|---|
| hist_F2 | total | 8505 | 12.79% | 12.22% | 6.03% | 6.20% |
| hist_F2 | spread | 8526 | 17.87% | 14.83% | 8.50% | 6.33% |
| hist_F3train | total | 24684 | 12.02% | 10.48% | 5.87% | 4.62% |
| hist_F3train | spread | 24762 | 17.75% | 15.56% | 8.55% | 7.01% |
| F3_main | total | 934 | 12.42% | 17.24% | 7.58% | 9.66% |
| F3_main | spread | 910 | 19.78% | 15.56% | 9.73% | 5.83% |
| F3_allrungs | total | 15819 | 9.16% | 9.11% | 4.26% | 4.85% |
| F3_allrungs | spread | 13328 | 13.51% | 7.11% | 4.61% | 2.50% |

## 3. New variants proposed and tested (all walk-forward)

**190 tests** in the global ledger: rule 112, model 44, feature 32, canonical_oos 2. Rows with n<20 or <5 clusters keep ROI but get p=NaN (28 rows; avoids degenerate tiny-n p=0).

### 3.1 Group A — near-miss streak (last-2) and true cross-market near-miss rules (44 tests)

Rules: `T/S_any_nm2_follow/fade` (team's last two games both near-miss same direction), `T/S_home_nm2_*`, `T_prevats_any_*` (prior-game ATS near-miss predicts today's total), `S_prevtot_any_*` (prior-game total near-miss predicts today's spread side). Evaluated F1 NCAAB, F2 pooled, F3 main pooled (all 12) and F3 all-rungs (8 primary). F3 main pooled rows by p:

| Group A variant | scope | n | hit | fair | ROI post-fee | p | q_BH |
|---|---|---|---|---|---|---|---|
| rule_T_prevats_any_fade_F3_ALL | pooled | 176 | 48.30% | 49.67% | -8.16% | 0.2570 | 0.6406 |
| rule_S_any_nm2_follow_F3_allrungs | allrungs | 98 | 46.94% | 48.58% | -17.64% | 0.3727 | 0.8271 |
| rule_S_any_nm2_fade_F3_allrungs | allrungs | 97 | 48.45% | 47.73% | -14.30% | 0.4377 | 0.8976 |
| rule_S_prevtot_any_fade_F3_allrungs | allrungs | 724 | 46.82% | 48.68% | -7.44% | 0.4654 | 0.9084 |
| rule_S_prevtot_any_fade_F3_ALL | pooled | 107 | 48.60% | 50.69% | -6.69% | 0.4827 | 0.9303 |
| rule_T_prevats_any_fade_F3_allrungs | allrungs | 1918 | 46.56% | 46.97% | -4.91% | 0.5267 | 0.9696 |
| rule_T_any_nm2_follow_F3_allrungs | allrungs | 109 | 39.45% | 47.64% | -18.32% | 0.5717 | 0.9984 |
| rule_T_prevats_any_follow_F3_ALL | pooled | 176 | 51.70% | 50.33% | -2.85% | 0.6883 | 1.0000 |
| rule_T_any_nm2_fade_F3_allrungs | allrungs | 107 | 55.14% | 46.42% | 11.60% | 0.7107 | 1.0000 |
| rule_T_prevats_any_follow_F3_allrungs | allrungs | 1909 | 48.19% | 47.43% | -2.54% | 0.7400 | 1.0000 |
| rule_S_prevtot_any_follow_F3_ALL | pooled | 107 | 51.40% | 49.31% | 1.12% | 0.9152 | 1.0000 |
| rule_S_prevtot_any_follow_F3_allrungs | allrungs | 731 | 50.21% | 48.40% | -0.65% | 0.9505 | 1.0000 |
| rule_T_any_nm2_follow_F3_ALL | pooled | 12 | 50.00% | 52.58% | -10.14% | NA | NA |
| rule_T_any_nm2_fade_F3_ALL | pooled | 12 | 50.00% | 47.42% | -0.25% | NA | NA |
| rule_S_any_nm2_follow_F3_ALL | pooled | 15 | 53.33% | 51.93% | 1.46% | NA | NA |
| rule_S_any_nm2_fade_F3_ALL | pooled | 15 | 46.67% | 48.07% | -1.55% | NA | NA |

F2 significant negative rows (all negative; no walk-forward rescue):

| F2 rule | n | ROI post-fee | p | q_BH |
|---|---|---|---|---|
| pricebucket_total_histF2_0.50_0.70 | 5873 | -8.93% | 5.19e-14 | 6.17e-12 |
| pricebucket_spread_histF2_0.50_0.70 | 5077 | -9.34% | 7.61e-14 | 6.17e-12 |
| pricebucket_total_histF2_0.30_0.50 | 2540 | -11.00% | 2.88e-09 | 1.56e-07 |
| pricebucket_spread_histF2_0.30_0.50 | 3423 | -9.83% | 8.13e-09 | 3.29e-07 |
| rule_S_lm_fade_t05_F2_ALL | 1251 | -11.87% | 3.51e-06 | 1.14e-04 |
| rule_T_lm_fade_t05_F2_ALL | 1565 | -9.16% | 7.72e-05 | 0.0018 |

Group A F3 pooled cells are mostly small-n or negative; the best positive rows are F1 NCAAB small cells (`S_home_nm2_follow` n=25 +17.9% p=0.32; `S_any_nm2_follow` n=39 +13.5% p=0.35) and vanish on F2/F3. F3 all-rung cells: `T_any_nm2_fade` n=107 +11.6% (p=0.71), all other positive small.

### 3.2 Group B — line-move and Kalshi-vs-book line value (20 tests)

  - **Open→close line-move follow/fade (8 rules, F2 pooled + F3 main):** F2 `follow`/`fade` are negative; significant after BH: `rule_S_lm_fade_t05_F2_ALL` n=1,251 ROI -11.87% (p=3.5e-6, q=0.00011), `rule_T_lm_fade_t05_F2_ALL` n=1,565 -9.16% (p=7.7e-5, q=0.0017), `rule_T_lm_fade_t10_F2_ALL` n=1,096 -10.73% (q=0.0019), `rule_T_lm_follow_t05_F2_ALL` n=1,565 -7.32% (q=0.021). F3 main line-move cells are insignificant: total follow t05 n=160 +1.6% (p=0.84), follow t10 n=107 +2.5% (p=0.78), fade negative; spread follow t05 n=114 +7.1% (p=0.44), follow t10 n=86 +8.2% (p=0.44), fade negative (n=114/86).
- **F3 Kalshi-vs-book line value (4 rules, F3 main only — no historical Kalshi line panel):** totals `t05` n=507 **+9.37%** (p=0.018, q=0.124), `t10` n=436 **+10.30%** (p=0.016, q=0.120); spread value rules are negative/insignificant (n small). Totals line-value is the best positive candidate but does not pass global BH 5% and has no historical walk-forward validation; treat as hypothesis for a future pre-registered F3 study, not an edge.

### 3.3 Group C — price-bucket favorite/longshot rules and inverse side (48 tests)

6 buckets [0.05,0.15),[0.15,0.30),[0.30,0.50),[0.50,0.70),[0.70,0.85),[0.85,0.95) on side A/target for hist F2 and F3 main, and YES/NO sides for F3 all-rungs. Main-line F2 cells in 0.30–0.50 and 0.50–0.70 are negative and strongly significant (e.g., total 0.50–0.70 n=5,873 -8.93% q=6e-12; spread 0.50–0.70 n=5,077 -9.34% q=6e-12). F3 all-rungs inverse-side (NO) on cheap YES asks `spread 0.05–0.15` n=335 -59.27% (q=0.00034); all-rung YES cheap longshots also negative. Only positive F3 main bucket is total 0.50–0.70 +5.35% n=494 (p=0.19, q=0.56). No significant positive bucket rule.

### 3.4 Group D — extended-feature GLM/HGB and feature residuals (76 tests)

Models use 23 features: market logit, signed line, line move, **true cross-market prior total/ATS near-miss** (home/away), 2nd-prior flags, last-2 streak flags, rest, B2B, has-prior, league dummies. F3 pooled calibration vs Kalshi mid:

| market | model | n | Brier model | Brier market | Brier skill vs market | ECE model | ECE market |
|---|---|---|---|---|---|---|---|
| total | glm | 934 | 0.24649 | 0.24674 | +0.025pp | 0.0464 | 0.0525 |
| total | hgb | 934 | 0.24869 | 0.24674 | -0.195pp | 0.0317 | 0.0525 |
| spread | glm | 910 | 0.24792 | 0.24831 | +0.039pp | 0.0105 | 0.0144 |
| spread | hgb | 910 | 0.24807 | 0.24831 | +0.023pp | 0.0263 | 0.0144 |

F3 by-league best is NFL spread GLM n=34 +0.178pp (tiny), NCAAB spread GLM n=631 +0.065pp; all other F3 league cells are negative or near zero. F2/F1 models are negative or insignificant (only 1 of 44 F1/F2 model cells positive: NFL total GLM n=273 +0.191pp); no model survives BH. New-feature GLM residual tests (base = market logit + league dummies) are all non-significant after BH:

| feature residual | n | Brier improvement | p | q_BH |
|---|---|---|---|---|
| feat_away_ats_streak_total_F3 | 934 | +0.0017pp | 0.0415 | 0.2316 |
| feat_home_prev_ats_nm_spread_F2 | 8512 | +0.0047pp | 0.0695 | 0.3216 |
| feat_away_prev_ats_nm_spread_F3 | 910 | +0.0103pp | 0.1255 | 0.4518 |
| feat_away_prev_ats_nm_total_F3 | 934 | +0.0013pp | 0.1926 | 0.5572 |
| feat_away_prev_total_nm_total_F2 | 8413 | +0.0041pp | 0.1994 | 0.5668 |
| feat_home_prev_ats_nm_spread_F3 | 910 | +0.0100pp | 0.2387 | 0.6191 |
| feat_away_prev_total_nm_spread_F3 | 910 | +0.0099pp | 0.3173 | 0.7558 |
| feat_away_prev_ats_nm_spread_F2 | 8512 | +0.0009pp | 0.4107 | 0.8790 |

## 4. Frozen evaluator and blind recompute (canonical F3 OOS slices)

Canonical slice: F3 settled main rows, one model-selected side per game×market (GLM or HGB trained on hist ≤ 2026-11-30 with zero refit, 23 features), real Kalshi ask as `p_market`, exact taker fee, cluster by game.

| model | n | hit | Brier skill vs ask | ECE | ROI pre-fee | ROI post-fee [cluster 95% CI] | p(ROI<=0) |
|---|---|---|---|---|---|---|---|
| GLM | 1844 | 55.64% | 0.00005 | 0.0265 | 4.45% | 0.50% [-3.60%, 4.46%] | 0.410 |
| HGB | 1844 | 54.39% | -0.00447 | 0.0240 | 3.04% | -0.87% [-5.09%, 3.18%] | 0.674 |

- **Frozen evaluator (`frozen_evaluator/1.0.1`):** both rows logged as `discard` to `experiment_log.jsonl`; label sanity OK; 0 unparseable dates; 0 invalid prices. SHA-256: GLM `a0ade117…6390c3`, HGB `579a6d39…1448aa`.
- **Blind recompute (`blind_recompute.py`):** GLM **`PROMOTE_OK`** (reproduction OK, promotion_edge PASS, 10/10 claims MATCH, split CLEAN): the mechanical Pass-178 Brier>0 gate passes only because Brier skill vs real ask is +0.005pp (rounded to 5 decimals 0.00005), statistically/economically negligible; HGB **`REPRO_OK_NO_EDGE`** (reproduction OK, promotion_edge FAIL, 10/10 claims MATCH, split CLEAN). Both frozen-eval rows were logged as `discard`.

| model | result | reproduction_ok | promotion_edge | n claims | all MATCH | split |
|---|---|---|---|---|---|---|
| GLM | PROMOTE_OK | True | PASS | 10 | True | CLEAN |
| HGB | REPRO_OK_NO_EDGE | True | FAIL | 10 | True | CLEAN |

Raw canonical prediction parquets were **deleted after frozen_evaluator and blind_recompute** per disk hygiene (not an EDGE winner); hashes are recorded in `fbq_fs_20261229_1455_0086_work/canonical_sha256.txt`.

## 5. Multiple testing, calibration, and leakage checks

- **Multiple-testing ledger:** `FBQ-FS-20261229-1455-0086_multiple_testing_ledger.csv` (190 rows; rule 112, model 44, feature 32, canonical_oos 2; global BH-FDR and Holm over all finite p-values). **18 rows BH q<0.05 and 10 rows Holm p<0.05 — all negative-ROI rules.** **Zero positive-ROI rows survive BH 5%.** 21 rows have positive ROI; best positive q = **0.123** (`rule_T_kalshi_total_value_t10_F3_ALL`, n=436, ROI 10.30%, p=0.0159). 32 small-n rows have inference suppressed (p=NaN); diagnostics/clustering/price-bucket tables are excluded from multiplicity.
- **Calibration:** F3 pooled ECE market 0.0525 (total) / 0.0145 (spread); model ECE (GLM 0.0464/0.0105, HGB 0.0317/0.0263) is not better in Brier skill (F3 total GLM +0.025pp, spread GLM +0.039pp; HGB total −0.195pp, spread HGB +0.023pp) — no material calibration edge.
- **Leakage / validation:**

| check | value |
|---|---|
| Data cutoff ET | 2026-12-26 |
| Hist rows used | 52,070 |
| F3 main rows (settled) | 1861 (1844) |
| F3 all-rungs tickers (settled) | 29449 (29147) |
| F3 dates (main/all-rungs) | 20 / 20 (2026-12-03..2026-12-26) |
| F3 ET recheck mismatches | 0 |
| Outcome agreement NCAAB / pro | 1.0 (12080) / 1.0 (10507) |
| Prior feature violations hist / F3 | 0 / 0 |
| Rebuilt hist prior-flag agreement (matching market) | {'total_home_prev_total_nm': 1.0, 'total_away_prev_total_nm': 0.9999615236629473, 'ats_home_prev_ats_nm': 1.0, 'ats_away_prev_ats_nm': 1.0} |
| Fold train_max < test_min (F1/F2/F3) | True/True/True |
| Fold train/test game overlap (F1/F2/F3) | 0/0/0 |
| Global F3 coverage gate (15+ dates, 23k+ legs) | True (565,078 legs, 18 ET dates) |

- No synthetic `translated_main_fair` rows (`translated_main_fair_used=false`); taker only — no maker/maker-fee ROI or EDGE claim, so the maker adverse-selection simulator does not apply; no SQLite/DB opened; no bets/orders/APIs; no live code edits; no git push.
- **Full F3 coverage:** multi-date quote_time_log + results.jsonl global gate TRUE (565,078 legs / 18 ET dates); not a single-date real_kalshi_combos slice.

## 6. Limitations

- F3 holdout is 20 ET dates (Dec 3–26, 2026) and 1,844 settled main rows; per-league NFL/NBA main cells are tiny (n=34–129).
- F3 spread main frame uses favorite-side Kalshi ticker closest to 50c mid (910 rows); all-rung spread tickers are team-wins-by-over-line markets, many correlated rungs per game (clustered by game×market).
- Historical totals odds are mostly standard −110 (little price variation); pro spread odds were corrected in the inherited compact input.
- The Kalshi-vs-book total line-value rule is F3-only with no historical line panel, so it lacks a walk-forward fit/test history and remains a candidate only.
- Inverse-side conditional ROI on near-miss rows is mechanically positive and post-game selected; it is not tradable and was not counted as alpha.
- No live execution, CLV, lineup/news, or in-game features.

## 7. Artifacts and reproducibility

All new files are inside `research/freebuff_runs/`:

- Report: `FBQ-FS-20261229-1455-0086_other_research.md` (this file)
- Compact results: `fbq_fs_20261229_1455_0086_other_research.json`
- Ledger: `FBQ-FS-20261229-1455-0086_multiple_testing_ledger.csv` (190 rows)
- Work dir: `fbq_fs_20261229_1455_0086_work/`
  - `results.json`, `multiple_testing_ledger.csv`, `calibration_summary.csv`, `near_miss_diagnostics.csv`, `near_miss_clustering.csv`, `price_bucket_diagnostics.csv`, `leakage_checks.json`, `coverage_audit.json`, `canonical_sha256.txt`
  - `evals/eval_glm.json`, `evals/eval_hgb.json`, `evals/blind_claims_glm.json`, `evals/blind_claims_hgb.json`, `evals/blind_result_glm.json`, `evals/blind_result_hgb.json`
  - `agent37_run.log`, `agent37_out/` logs and summary; `inputs/` compact input copies
- Scripts:
  - `fbq_fs_20261229_1455_0086_other_research_compute.py` (Agent37 main compute)
  - `fbq_fs_20261229_1455_0086_finalize.py` (compact JSON + ledger + coverage audit + report)
- Commands:
  - Compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_1455_0086_other_research_compute.py --input research/freebuff_runs/fbq_fs_20261229_1455_0086_work/inputs --pip numpy --pip pandas --pip scikit-learn --pip pyarrow --memory 8 --type performance --timeout 1200 --output-dir research/freebuff_runs/fbq_fs_20261229_1455_0086_work/agent37_out`
  - Frozen eval: `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <canonical parquet> --study-id FBQ-FS-20261229-1455-0086 --variant-id oos_canonical_model_selected_glm_v2 --family other_research --status discard --liquidity taker --stake dollar --bootstrap 2000 --log research/freebuff_runs/experiment_log.jsonl --out research/freebuff_runs/fbq_fs_20261229_1455_0086_work/evals/eval_glm.json` (repeat for hgb; final logged variant ids carry `_v2` because the earlier pre-fix run also logged discard rows)
  - Blind recompute: `python3 research/freebuff_runs/blind_recompute.py --preds <canonical parquet> --claimed research/freebuff_runs/fbq_fs_20261229_1455_0086_work/evals/blind_claims_glm.json --json` (repeat for hgb)
  - Finalize: `python3 research/freebuff_runs/fbq_fs_20261229_1455_0086_finalize.py`
  - Re-running frozen_evaluator/blind_recompute requires regenerating the canonical prediction parquets via the compute script (they were deleted after certification per disk hygiene).

## 8. Verdict

**NO DEPLOYABLE EDGE.** Cross-sport near-miss v2 (streak/cross-market rules, line-move & Kalshi-vs-book value, price-bucket inverse side, extended-feature models) shows no reliable pregame-observable edge after vig and exact taker fees. All significant multiplicity-adjusted results are negative-ROI rules; no positive-ROI variant survives global BH-FDR 5%. The canonical GLM OOS slice is post-fee ROI 0.50% (cluster 95% CI [-3.60%, 4.46%], two-sided p=0.813) with Brier skill vs ask +0.005pp; its blind gate is `PROMOTE_OK` (promotion_edge PASS) only through the razor-thin positive Brier>0 threshold, and the frozen evaluator logged it `discard`. HGB is `REPRO_OK_NO_EDGE` (post-fee ROI -0.87%, Brier skill -0.447pp). The F3-only Kalshi-vs-book total line-value candidate (+9.4%/+10.3% post-fee, q≈0.12) needs external pre-registered confirmation before any promotion.
