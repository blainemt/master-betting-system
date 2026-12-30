# FBQ-FS-20261229-0729-0062 — other_research (ALL sports): cross-sport game total/spread near-miss line inversion and inverse-side walk-forward study

**Verdict: NO EDGE / NOT DEPLOYABLE** (`EDGE=false`, `deployable=false`).
**Study:** FBQ-FS-20261229-0729-0062 (family `other_research`; focus sport ALL).
**Date (PT):** 2026-12-29. **Data cutoff (ET):** 2026-12-26. Research only: no bets/orders, no trading APIs, no SQLite/DB opened, no live model edits, no git commit/push.

**Strongest result first:** across NBA/NFL/NHL/NCAAB game totals and spreads, near-miss rows (`|result − line| = 0.5`) are common (historical 3.0–7.5% except NHL 20–30%; Dec-2026 F3 main 1.7–35.7%). The inverse side of a near-miss wins by construction, so its post-game conditional lookahead return is large (historical +83–87% post-fee; F3 main +88–95% post-fee; F3 all-rungs +121–225% post-fee), but that is a **post-game-selected diagnostic, not a tradable edge**. Every pregame-observable variant tested here loses after vig and taker fees or is statistically insignificant: 236 tests across 16 near-miss follow/fade rules, GLM/HGB walk-forward models, feature residuals, model-edge rules and 8 expanding-window ROI gates. **Zero positive-ROI variants survive global BH-FDR 5%** (best positive-ROI q = 0.570). The two canonical F3 model-selected OOS slices fail promotion: GLM post-fee ROI **−6.91%** (n=1,844; cluster 95% CI [−11.05%, −2.94%]), Brier skill vs real ask **−6.52pp**; HGB post-fee ROI **−2.60%** (CI [−6.81%, +1.65%]), Brier skill vs ask **−1.07pp**. Blind recompute returns `REPRO_OK_NO_EDGE` for both (10/10 numeric claims reproduce; split CLEAN).

## 1. Data, coverage, and fixed walk-forward splits

- **Historical game panel (`hist_games.parquet`, derived compact input):** 52,270 rows, 2023-11-06..2026-12-26; **52,070 used** after excluding 200 rows with invalid American odds values (NHL/NFL spread/total). Markets used: total 25,990, spread 26,080 (by league: NCAAB 38,331; NBA 5,856; NFL 1,563; NHL 6,320). Outcomes `y_a` match `result_dist > 0` at **1.0000**. Closing lines and real-vig odds are consensus/book close. **Pro spread odds correction:** NBA/NFL/NHL spread rows originally carried moneyline odds in the inherited prep; this study replaced them with real consensus `spreads` `close_price` odds matched by `event_id` (6,946/6,946 matched; `line == consensus home close_point` share **1.0000**; corr(p_fair, y_a) rose from −0.036 to **+0.202**). NCAAB uses `closing_lines` home/away spread odds.
- **Dec-2026 F3 Kalshi panel (compact inputs extracted from `quote_time_log` snapshots, pregame, side=yes, ask_valid, 5 ≤ minutes_to_tip ≤ 240, bid/ask in [0.01,0.99], spread ≤ 0.05, one snapshot per ticker closest to T−30, real bids/asks only):** all-rung `f3_tickers` **29,449 tickers / 29,147 settled (98.97%)**, **20 ET dates** 2026-12-03..2026-12-26. Main-line analysis frame: **1,861 rows** (951 totals + 910 favorite-side spreads closest to 50c mid), **1,844 settled**; by sport×market: NCAAB 631 spread / 669 total, NBA 117/117, NFL 34/36, NHL 128/129. Spread line matches book close within 1.0 for **93.0%** of spread-main rows. Prior-game feature coverage **67.2%** (NCAAB early-season games lack prior rows). `slate_date` comes from `game_start_utc` converted to America/New_York (**0 mismatches**).
- **Outcome validation:** NCAAB derived from cbb scores via `f3_ncaab_games_map` agrees with `results.jsonl` on **12,080** overlapping tickers at **1.0000**; pro `y_yes` vs scores agrees on **10,507** tickers at **1.0000**; F3 ticker settled share 98.97%.
- **Coverage gate:** `results.jsonl` settled **33,913**. Global Dec-2026 F3 coverage from the verified 0033 audit (same freeze ≤ 2026-12-26): 595 snapshots, **565,078 matched pregame leg rows**, **18 ET dates**, gate 15+ dates / 23k+ legs **TRUE**. This study's game-line panel separately has **29,449 tickers / 20 ET dates** (gate **TRUE**).
- **Walk-forward folds (strictly chronological, zero train/test game overlap):**
  - **F1 (NCAAB only):** train 2023-24 (10,888) → test 2024-25 (11,524); max train date 2024-04-08 < min test 2024-11-04.
  - **F2 (pooled):** train NCAAB 2023-24+2024-25 & pro 2024-25 (27,999) → test 2025-26 (17,031); max train 2025-04-17 < min test 2025-09-04.
  - **F3 (pooled):** train hist ≤ 2026-11-30 (49,446) → test Dec-2026 Kalshi main (1,844); max train 2026-11-30 < min test 2026-12-03.

## 2. Near-miss and inverse-side diagnostics (descriptive; post-game selected)

`near_miss_05` means the final result missed the line by exactly 0.5 (half-point lines, no pushes except rare integer legacy rows). Historical share and F3 share:

| split | league | market | n | near-miss share | inverse-side lookahead ROI pre-fee | inverse-side lookahead ROI post-fee |
|---|---|---|---:|---:|---:|---:|
| hist_all | NCAAB | total | 19,189 | 4.81% | +90.9% | +83.6% |
| hist_all | NCAAB | spread | 19,189 | 7.47% | +91.1% | +83.7% |
| hist_all | NBA | total | 2,928 | 3.01% | +90.9% | +83.6% |
| hist_all | NBA | spread | 2,928 | 3.96% | +91.0% | +83.6% |
| hist_all | NFL | total | 783 | 3.83% | +91.0% | +83.6% |
| hist_all | NFL | spread | 783 | 5.36% | +90.8% | +83.4% |
| hist_all | NHL | total | 3,235 | 20.25% | +91.4% | +84.0% |
| hist_all | NHL | spread | 3,235 | 30.14% | +94.4% | +87.1% |
| F3 main | NCAAB | total | 652 | 4.29% | +95.7% | +88.2% |
| F3 main | NCAAB | spread | 631 | 7.92% | +98.9% | +91.2% |
| F3 main | NBA | total | 117 | 5.98% | +94.1% | +86.6% |
| F3 main | NBA | spread | 117 | 1.71% | +98.0% | +90.4% |
| F3 main | NFL | total | 36 | 2.78% | +96.1% | +88.5% |
| F3 main | NFL | spread | 34 | 8.82% | +102.3% | +94.5% |
| F3 main | NHL | total | 129 | 35.66% | +98.1% | +90.5% |
| F3 main | NHL | spread | 128 | 34.38% | +102.0% | +94.3% |
| F3 all rungs | NCAAB | total | 10,518 | 3.59% | +197.5% | +182.9% |
| F3 all rungs | NCAAB | spread | 7,990 | 4.23% | +243.1% | +225.4% |
| F3 all rungs | NBA | total | 3,390 | 3.10% | +206.1% | +191.0% |
| F3 all rungs | NBA | spread | 3,851 | 3.79% | +198.0% | +183.6% |
| F3 all rungs | NFL | total | 684 | 4.39% | +207.9% | +192.7% |
| F3 all rungs | NFL | spread | 924 | 5.63% | +194.2% | +179.9% |
| F3 all rungs | NHL | total | 1,142 | 20.23% | +217.7% | +202.0% |
| F3 all rungs | NHL | spread | 516 | 24.03% | +131.0% | +121.3% |

NHL near-miss shares are structurally higher (puck-line ±1.5 and totals 5.5/6.5 land 0.5 away often). Historical pre/post-fee inverse returns cluster at the standard book close (~1.91 decimal → +91% pre-fee); F3 all-rungs returns are higher because alt-rung Kalshi asks are cheaper. **These numbers select the winning side after the final score is known; they are not tradable and are excluded from EDGE claims and multiplicity testing.**

## 3. New variants proposed and tested (all walk-forward)

236 hypothesis tests are recorded in the global ledger: **rule 124, model 44, feature 44, model_edge 16, wf_rule 8**.

### 3.1 Prior-game near-miss follow/fade rules (16 rules)

Definitions: **follow** bets the side that won by 0.5 in the team's previous game (the near-miss winner side); **fade** bets the near-miss loser side (inverse). Rules cover home/away/any/both for totals and spreads. F1/F2 use real consensus book close odds with fee-equivalent exact Kalshi taker fee; F3 uses real Kalshi asks, price band 0.10–0.90, spread ≤ 0.05.

**F2 pooled (2025-26): all 16 rules negative ROI** (0 positive); top negative significant: `T_any_nm_follow` n=1,028 ROI **−14.23%** (p=6.3e-7, q=0.00014); `S_any_nm_fade` n=1,466 **−11.32%** (p=4.7e-6, q=0.00041); `S_home_nm_fade` n=847 **−14.90%** (p=5.5e-6, q=0.00041). **F1 NCAAB** tests are also negative or insignificant.

**F3 pooled (Dec-2026, real Kalshi asks):**

| rule | n | hit | fair | ROI post-fee | p | q_BH |
|---|---:|---:|---:|---:|---:|---:|
| T_home_nm_follow | 24 | 66.7% | 50.3% | +24.72% | 0.180 | 0.633 |
| T_home_nm_fade | 24 | 33.3% | 49.7% | −37.50% | 0.042 | 0.244 |
| T_away_nm_follow | 24 | 33.3% | 49.9% | −36.12% | 0.055 | 0.297 |
| T_away_nm_fade | 24 | 66.7% | 50.2% | +26.64% | 0.155 | 0.570 |
| T_any_nm_follow | 48 | 50.0% | 50.1% | −5.70% | 0.679 | 0.989 |
| T_any_nm_fade | 48 | 50.0% | 49.9% | −5.43% | 0.694 | 0.989 |
| S_home_nm_follow | 47 | 57.5% | 50.8% | +7.85% | 0.569 | 0.911 |
| S_home_nm_fade | 47 | 42.6% | 49.2% | −17.49% | 0.218 | 0.655 |
| S_away_nm_follow | 41 | 51.2% | 49.8% | −2.83% | 0.851 | 1.000 |
| S_away_nm_fade | 41 | 48.8% | 50.2% | −8.21% | 0.583 | 0.916 |
| S_any_nm_follow | 85 | 54.1% | 50.5% | +1.89% | 0.854 | 1.000 |
| S_any_nm_fade | 85 | 45.9% | 49.5% | −11.83% | 0.260 | 0.705 |

`T_both_*` had no F3 rows; `S_both_*` had n=1 and is not interpretable. All F3 rule cells have tiny n and no significant positive result.

### 3.2 Expanding-window F3 walk-forward ROI gates (8 variants)

For the 4 primary rules (`T_any_nm_fade/follow`, `S_any_nm_fade/follow`), bet only when the prior-date pooled ROI gate opens (prior n ≥ 50; follow if prior ROI > 0; inverse rule if base prior ROI < 0). **5 of 8 gates never opened** (0 bets): all 4 `T_any_*` gates and `S_any_nm_fade` follow gate. The 3 that opened: `wf_S_any_nm_fade_inverse_after_loss` n=31 ROI **+3.44%** (p=0.842, q=1.000); `wf_S_any_nm_follow_follow_gate_pos` n=8 **−33.17%** (p=0.310); `wf_S_any_nm_follow_inverse_after_loss` n=23 **−24.81%** (p=0.217). No walk-forward rescue.

### 3.3 GLM + HistGradientBoosting models (44 model tests)

Features: market logit (de-vig fair / Kalshi mid), signed line, line move, prior-game total/ATS near-miss flags (home/away), rest days, back-to-back, has-prior, league dummies. F1/F2/F3, total/spread, pooled and by-league.

- **F3 pooled calibration:** models do **not** beat the Kalshi mid:

| market | model | n | hit | Brier model | Brier market | Brier skill vs market | ECE model | ECE market |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| total | GLM | 934 | 50.86% | 0.27144 | 0.24674 | −2.47pp | 0.1170 | 0.0525 |
| total | HGB | 934 | 50.86% | 0.25067 | 0.24674 | −0.39pp | 0.0455 | 0.0525 |
| spread | GLM | 910 | 48.68% | 0.25582 | 0.24831 | −0.75pp | 0.0634 | 0.0145 |
| spread | HGB | 910 | 48.68% | 0.24924 | 0.24831 | −0.09pp | 0.0369 | 0.0145 |

- By-league F3: only NFL spread is positive (GLM +1.28pp / HGB +0.09pp, n=34) — tiny and not significant; all other F3 cells negative (NCAAB total −1.01/−0.37pp; NBA total −1.72/−0.29pp; NHL total −3.52/−0.32pp; NCAAB spread −0.90/−0.08pp; NBA spread −0.27/−1.08pp; NHL spread −0.20/−1.37pp). F1 models all negative; F2 only 4/20 cells positive, best +0.49pp (NFL total GLM, n=273). **No model row survives global BH 5% after the odds correction.**

### 3.4 Feature residuals and model-edge rules (60 tests)

- **Feature residuals (44):** best is `b2b_home_total_F2` (Brier improvement +0.00008, p=0.0053, q=0.075); `rest_away_total_F2` p=0.0082 (q=0.091); none survive global BH 5%. Prior near-miss flags are not a significant residual gain (best F3 `away_prev_total_nm` total p=0.060, q=0.306).
- **Model-edge rules (16):** F3 final GLM/HGB follow/fade at 2c/5c edges, real asks. All positive-ROI cells are insignificant: `model_edge_hgb_spread_follow_th5` n=151 **+7.76%** (p=0.337, q=0.827); `model_edge_hgb_total_follow_th5` n=471 **+0.49%** (p=0.909, q=1.0). Most cells are negative; the lowest p is negative (`hgb_total_fade_th5` n=471 **−10.93%**, p=0.0145, q=0.142).

## 4. Frozen evaluator and blind recompute (canonical F3 OOS slices)

Canonical slice: F3 settled main rows, one model-selected side per game×market (GLM or HGB trained on hist ≤ 2026-11-30 with zero refit), real Kalshi ask as `p_market`, exact taker fee, cluster by game.

| model | n | hit [Wilson 95%] | Brier model | Brier ask | Brier skill vs ask | ECE | ROI pre-fee | ROI post-fee [cluster 95%] | p(ROI≤0) |
|---|---:|---|---:|---:|---:|---:|---:|---|---:|
| GLM | 1,844 | 50.76% [48.48, 53.04] | 0.26373 | 0.24758 | −6.52pp | 0.0789 | −3.25% | **−6.91%** [−11.05%, −2.94%] | 1.000 |
| HGB | 1,844 | 52.82% [50.54, 55.09] | 0.24996 | 0.24731 | −1.07pp | 0.0284 | +1.23% | **−2.60%** [−6.81%, +1.65%] | 0.890 |

- **Frozen evaluator (`frozen_evaluator/1.0.1`):** both rows logged as `discard` to `experiment_log.jsonl`; label sanity OK; 0 unparseable dates; 0 invalid prices. SHA-256: GLM `c636271c…379a1`, HGB `3fcac12b…c627`.
- **Blind recompute (`blind_recompute.py`):** both **`REPRO_OK_NO_EDGE`**, `reproduction_ok=true`, `promotion_edge=FAIL`, 10/10 numeric claims MATCH, split CLEAN (dates parseable 2026-12-03..2026-12-26).
- Raw canonical prediction parquet dumps were **deleted after frozen_evaluator and blind_recompute** per disk hygiene (not an EDGE winner); hashes are recorded in `fbq_fs_20261229_0729_0062_work/canonical_sha256.txt`.

## 5. Multiple testing, calibration, and leakage checks

- **Multiple-testing ledger:** `FBQ-FS-20261229-0729-0062_multiple_testing_ledger.csv` (236 rows; rule 124, model 44, feature 44, model_edge 16, wf_rule 8; global BH-FDR and Holm over all finite p-values). 14 rows BH q<0.05 and 6 rows Holm p<0.05 — **all negative-ROI rules**. **Zero positive-ROI rows survive BH 5%.** 32 rows have positive ROI; best q = **0.570** (`T_away_nm_fade_F3_ALL`, n=24, +26.64%, p=0.155). Diagnostics are in `near_miss_diagnostics.csv` and are excluded from multiplicity.
- **Calibration:** F3 pooled ECE market 0.0525 (total) / 0.0145 (spread); model ECE is worse or similar (HGB 0.0455/0.0369; GLM 0.1170/0.0634). F3 model Brier skill vs market is negative in pooled total/spread; no calibration edge. F2/F1 model calibration details are in `calibration_summary.csv`.
- **Leakage / validation:** all data ≤ 2026-12-26; ET `slate_date` via America/New_York (`f3_et_recheck_mismatch=0`); folds strictly chronological with **0 train/test game overlap**; prior-game features use `searchsorted(left)-1` strict earlier date (**0 violations**); `y_a` consistency 1.0000; NCAAB/pro outcome agreement 1.0000; 200 invalid American-odds rows excluded; pro spread odds corrected to real consensus `spreads` close prices (6,946 matched, line sign agreement 1.0, p_fair vs y_a corr +0.202); no synthetic `translated_main_fair` rows (`translated_main_fair_used=false`); taker only — no maker/maker-fee ROI or EDGE claim, so maker adverse-selection simulator does not apply; no SQLite/DB opened; no bets/orders/APIs; no live code edits; no git push.
- **Coverage gate:** global 15+ dates / 23k+ legs gate TRUE (565,078 legs / 18 ET dates from verified 0033 audit; 33,913 results.jsonl settled); this study's game-line panel has 29,449 tickers / 20 ET dates.

## 6. Limitations

- F3 holdout is 20 ET dates (Dec 3–26, 2026) and 1,844 settled main rows; per-league NFL/NBA cells are tiny (n=34–129).
- F3 spread frame uses favorite-side Kalshi tickers closest to 50c mid (910 rows); 7% differ from book close by >1 point. F3 totals use one main total per game.
- Historical totals odds are mostly standard −110 (little price variation); pro spread odds required correction from the consensus `spreads` market.
- Rest days for NCAAB are recomputed from the available historical game schedule (no separate full schedule input).
- Inverse-side conditional ROI on near-miss rows is mechanically positive and post-game selected; it is not tradable and was not counted as alpha.
- No live execution, CLV, lineup/news, or in-game features.

## 7. Artifacts and reproducibility

All new files are inside `research/freebuff_runs/`:

- Report: `FBQ-FS-20261229-0729-0062_other_research.md` (this file)
- Compact results: `fbq_fs_20261229_0729_0062_other_research.json`
- Ledger: `FBQ-FS-20261229-0729-0062_multiple_testing_ledger.csv` (236 rows)
- Work dir: `fbq_fs_20261229_0729_0062_work/`
  - `results.json`, `multiple_testing_ledger.csv`, `calibration_summary.csv`, `near_miss_diagnostics.csv`, `leakage_checks.json`, `coverage_audit.json`, `canonical_sha256.txt`
  - `evals/eval_glm.json`, `evals/eval_hgb.json`, `evals/blind_claims_{glm,hgb}.json`, `evals/blind_result_{glm,hgb}.json`
  - `agent37_run.log`, `agent37_out/` logs and summary; `inputs/` compact input copies
- Scripts:
  - `fbq_fs_20261229_0729_0062_other_research_compute.py` (Agent37 main compute)
  - `fbq_fs_20261229_0729_0062_prep_check.py` (input/outcome validation)
  - `fbq_fs_20261229_0729_0062_fix_hist_spread_odds.py` (pro spread odds correction)
  - `fbq_fs_20261229_0729_0062_coverage_audit.py` (coverage audit)
  - `fbq_fs_20261229_0729_0062_finalize.py` (compact JSON + ledger copy)
- Commands:
  - Coverage audit: `python3 research/freebuff_runs/fbq_fs_20261229_0729_0062_coverage_audit.py`
  - Pro spread odds fix: `python3 research/freebuff_runs/fbq_fs_20261229_0729_0062_fix_hist_spread_odds.py`
  - Compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_0729_0062_other_research_compute.py --input research/freebuff_runs/fbq_fs_20261229_0729_0062_work/inputs --pip numpy --pip pandas --pip scikit-learn --pip pyarrow --memory 8 --type performance --timeout 1200 --output-dir research/freebuff_runs/fbq_fs_20261229_0729_0062_work/agent37_out`
  - Frozen eval: `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <canonical parquet> --study-id FBQ-FS-20261229-0729-0062 --variant-id oos_canonical_model_selected_{glm,hgb} --family other_research --status discard --liquidity taker --stake dollar --bootstrap 2000 --log research/freebuff_runs/experiment_log.jsonl --out research/freebuff_runs/fbq_fs_20261229_0729_0062_work/evals/eval_{glm,hgb}.json`
  - Blind recompute: `python3 research/freebuff_runs/blind_recompute.py --preds <canonical parquet> --claimed research/freebuff_runs/fbq_fs_20261229_0729_0062_work/evals/blind_claims_{glm,hgb}.json --json`
  - Finalize: `python3 research/freebuff_runs/fbq_fs_20261229_0729_0062_finalize.py`
  - Re-running frozen_evaluator/blind_recompute requires regenerating the canonical prediction parquets via the compute script (they were deleted after certification per disk hygiene).

## 8. Verdict

**NO EDGE / NOT DEPLOYABLE.** Cross-sport game-line near-miss line inversion and its inverse side show no pregame-observable edge after vig and exact taker fees. All significant multiplicity-adjusted results are negative-ROI rules; no positive-ROI variant survives global BH-FDR 5%; canonical OOS model slices lose post-fee and do not beat the market Brier; blind recompute confirms reproduction but `REPRO_OK_NO_EDGE` with promotion edge FAIL.
