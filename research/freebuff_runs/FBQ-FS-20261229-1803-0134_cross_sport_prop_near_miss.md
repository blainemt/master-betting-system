# FBQ-FS-20261229-1803-0134 — other_research (ALL sports): cross-sport player-prop near-miss line inversion and inverse-side walk-forward study

**Verdict: NO EDGE / NOT DEPLOYABLE** (`EDGE=false`, `deployable=false`).
**Study:** FBQ-FS-20261229-1803-0134 (family `other_research`; focus sport ALL).
**Date (PT):** 2026-12-29. **Data cutoff (ET):** 2026-12-26. Research only: no bets/orders, no trading APIs, no SQLite/DB opened, no live model edits, no git commit/push.

**Strongest result first:** across NBA/NFL/NHL player-prop main lines, near-miss rows (`|actual − line| = 0.5`) are common — historical 37.95% overall (NBA 36.87%, NFL 19.77%, NHL 68.21%) and Dec-2026 F3 main 34.18% (NBA 26.73%, NHL 54.96%). By market on hist_all: 3PM 57.96%, SOG 48.97%, AST 45.43%, REC 42.79%, PTS 32.01%, REB 33.06%, rec_yds 4.39%, rush_yds 6.33%; F3 main: 3PM 46.89%, PTS 35.14%, AST 27.57%, REB 26.43%. The inverse side of a near-miss wins by construction, so its post-game conditional lookahead return is large (historical +82.05% post-fee; F3 main +123.47%; F3 all-rungs +155.66%), but that is a **post-game-selected diagnostic, not a tradable edge**. Every pregame-observable variant tested loses after vig and taker fees or is statistically insignificant: **418 hypothesis tests** across 16 near-miss follow/fade rules (x 6 splits x up to 4 sport scopes), GLM/HGB models (P(over) and P(near-miss)), 12 feature residuals, model-edge rules and 4 walk-forward direction gates. **Zero positive-ROI strategy rows survive global BH-FDR 5%** (7 positive-ROI rows; best q = 1.000). The 19 BH-significant rows are model/feature Brier degradations (worse than market/baseline), not positive edges. Canonical OOS `R1_inv` slice (n=27,986): post-fee **ROI −8.40%** (cluster 95% CI [−9.49%, −7.30%], p=1.0), Brier skill vs real ask **−0.29pp HGB / +0.10pp GLM / +0.31pp raw rule**. Extended inverse union (n=51,642): post-fee **ROI −8.77%** (CI [−9.55%, −7.93%]). Frozen evaluator logs all 4 canonical slices as `discard`; blind recompute returns **`REPRO_OK_NO_EDGE`** for all 4 (10/10 numeric claims reproduce, split CLEAN).

## 1. Hypothesis, data, coverage, and validation

- **Question:** for player-prop main lines that barely missed (`|actual − line| = 0.5`), is the inverse side (and its fade) predictable pregame across all sports? New vs prior studies: NFL and NHL props added (NBA re-checked); both inverse and fade directions tested; last-2 / both-last-2 / ±1.5 / short-rest / mean-reversion-vs-momentum / B2B variants; walk-forward folds + models.
- **Historical panel (`hist_alt_panel.parquet`, main rungs):** 103,250 rows, 2023-09-07..2026-10-20; NBA 74,346, NFL 16,396, NHL 12,508. Real-vig consensus prices: fair de-vig vs real asks; `fair_eq_ask_rate = 0.0000` (no zero-vig synthetic-ask rows). `y == (actual > line)` consistency **1.0000**.
- **Dec-2026 F3 real Kalshi prop panel (`f3_alt_panel.parquet`):** 15,805 all-rungs rows / 7,569 main rows; 19 ET dates 2026-12-03..2026-12-26; 227 games; ET `slate_date` from `game_start_utc` converted to America/New_York (no UTC[:10] slicing). After joining box actuals: 15,743 all-rungs / 7,524 main used (NBA 5,537 / NHL 1,987 main); excluded 56 unmatched and 6 outcome mismatches. Real Kalshi yes/no asks, spread ≤ 0.05, asks 0.05–0.95 (prep filter); `fair_yes != ask_yes`.
- **F3 coverage gate (CoS-064):** quote_time_log Dec 3–26, 2026 filtered in ET: **3,087,642 pregame rows**, **68,254 unique legs**, **24 ET dates**; results.jsonl finalized **31,363** / 24 dates -> gate 15+ dates / 23k+ legs **TRUE**. Not a single-date slice.
- **Strictly-prior logs/features:** unified player-game log 420,488 rows / 6,459 keys from NBA box_compact+batch19, NHL box 2026-27 + hist NHL main rows (overlap agreement **0.9983**), NFL hist main rows; prior features use strictly earlier ET date (`searchsorted(left)-1`, **0 violations**; coverage 0.980).
- **Walk-forward folds (strictly chronological, zero train/test game overlap):** F1 train 2023-24 (31,297) -> test 2024-25 (727 games); F2 train 2023-24+2024-25 (65,820) -> test 2025-26; F3 train hist ≤ 2026-10-20 (103,250) -> test Dec-2026 F3 main/all. All `chronological_ok=true`, `gid_overlap=0`.
- **Validation guardrails:** no synthetic-ask (`translated_main_fair_used=false`, `fs_parlay_legs_used=false`); taker-only, no maker ROI/EDGE claim; real-vig consensus asks (hist) / real Kalshi asks (F3); exact Kalshi taker fee; data ≤ 2026-12-26; no SQLite opened; near-miss inverse diagnostics post-game selected and excluded from multiplicity.

## 2. Near-miss and inverse-side diagnostics (descriptive; post-game selected)

`near_miss_any` = `|actual − line| = 0.5`. Inverse conditional ROI: bet the inverse side of each near-miss loss at its real ask (post-game selected, hit=1 by construction; diagnostic only).

| split | sport | n | near-miss share | over-loss near-miss share | under-loss near-miss share | inverse cond. n | inverse cond. post-fee ROI |
|---|---|---:|---:|---:|---:|---:|---:|
| hist_all | ALL | 103,250 | 37.95% | 41.00% | 34.59% | 39,177 | +82.05% |
| hist_2023-24 | ALL | 31,297 | 36.95% | 39.77% | 33.89% | 11,560 | +82.53% |
| hist_2024-25 | ALL | 34,523 | 37.00% | 39.91% | 33.81% | 12,770 | +81.89% |
| hist_2025-26 | ALL | 33,584 | 35.94% | 38.39% | 33.22% | 12,069 | +82.60% |
| hist_oos | ALL | 68,107 | 36.48% | 39.16% | 33.52% | 24,839 | +82.24% |
| f3_main | ALL | 7,524 | 34.18% | 33.08% | 36.13% | 2,572 | +123.47% |
| f3_all | ALL | 15,743 | 25.97% | 24.95% | 27.59% | 4,088 | +155.66% |
| hist_all | NBA | 74,346 | 36.87% | 39.10% | 34.41% | 27,405 | +82.31% |
| hist_all | NFL | 16,396 | 19.77% | 21.16% | 18.32% | 3,242 | +81.76% |
| hist_all | NHL | 12,508 | 68.21% | 76.40% | 58.50% | 8,530 | +81.35% |
| hist_oos | NBA | 50,723 | 36.66% | 38.71% | 34.40% | 18,589 | +82.25% |
| hist_oos | NFL | 11,570 | 20.22% | 22.05% | 18.25% | 2,340 | +81.47% |
| hist_oos | NHL | 5,814 | 67.25% | 76.15% | 57.04% | 3,910 | +82.62% |
| f3_main | NBA | 5,537 | 26.73% | 24.80% | 29.37% | 1,480 | +129.92% |
| f3_main | NHL | 1,987 | 54.96% | 49.66% | 76.94% | 1,092 | +114.67% |
| f3_all | NBA | 13,443 | 21.56% | 19.84% | 23.93% | 2,898 | +169.65% |
| f3_all | NHL | 2,300 | 51.74% | 46.33% | 74.94% | 1,190 | +121.40% |

- **Caveat:** inverse conditional numbers select rows after the final stat is known. They are diagnostics only, are excluded from EDGE claims and multiplicity testing, and cannot be traded.

## 3. Pregame-observable near-miss rules (16 rules x 6 splits x sport scopes)

All rules bet the selected side at the real ask, price band 0.10–0.90, flat-$1 exact Kalshi taker fee, cluster bootstrap by game. Rule definitions: `R1_inv` prior game stat = line − 0.5 -> under / + 0.5 -> over; `R1_fade` opposite; `R2_last2_inv/fade` any near-miss in last 2 games; `R3_both_inv/fade` both last 2 games near-miss same side; `R4_far15_inv/fade` prior at line ± 1.5; `R5_shortrest_inv/fade` prior near-miss and rest ≤ 4 days; `R6_meanrevert` prior near-miss against last-5 mean; `R6_momentum` prior near-miss with last-5 mean; `R7_b2b_inv/fade` prior near-miss and back-to-back; `ALWAYS_OVER/UNDER` baselines.

| variant | split | n | hit | mean fair | ROI pre-fee | ROI post-fee | p(ROI<=0) | BH q |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| R1_inv_hist_oos_ALL | hist_oos | 25,576 | 51.38% | 50.83% | -5.43% | -8.81% | 1.000 | 1.000 |
| R1_fade_hist_oos_ALL | hist_oos | 25,587 | 48.60% | 49.15% | -7.58% | -10.99% | 1.000 | 1.000 |
| R1_inv_F3_main_ALL | F3_main | 2,410 | 58.96% | 57.61% | -0.73% | -3.98% | 0.976 | 1.000 |
| R1_inv_F3_main_NBA | F3_main | 1,417 | 57.09% | 55.03% | +0.04% | -3.41% | 0.918 | 1.000 |
| R1_inv_F3_main_NHL | F3_main | 993 | 61.63% | 61.28% | -1.82% | -4.81% | 0.934 | 1.000 |
| R1_fade_F3_main_ALL | F3_main | 2,467 | 39.56% | 41.04% | -9.65% | -13.59% | 1.000 | 1.000 |
| R1_inv_F3_all_ALL | F3_all | 3,586 | 59.04% | 57.53% | +0.35% | -2.94% | 0.947 | 1.000 |
| R2_last2_inv_F3_main_ALL | F3_main | 3,657 | 57.72% | 57.12% | -3.12% | -6.33% | 1.000 | 1.000 |
| R3_both_inv_F3_main_ALL | F3_main | 660 | 67.27% | 64.04% | +4.17% | +1.19% | 0.364 | 1.000 |
| R4_far15_inv_F3_main_ALL | F3_main | 1,895 | 70.34% | 68.43% | +1.13% | -1.46% | 0.784 | 1.000 |

Top positive-ROI rule cells (all n ≥ 30, none significant or surviving BH): R5_shortrest_fade_F2_NFL n=45 +8.37% p=0.30; R3_both_inv_F3_main_NBA n=271 +3.69% p=0.29; R7_b2b_fade_F3_main_NHL n=104 +3.18% p=0.43; R6_momentum_F3_main_NBA n=865 +2.06% p=0.17; R6_momentum_F3_all_NBA n=1547 +1.79% p=0.12; R3_both_inv_F3_main_ALL n=660 +1.19% p=0.36.
- **Walk-forward direction gates (4):** direction chosen from hist_oos ROI and applied to F3_main; all negative post-fee (wf_R1_inv_dir_from_hist_oos n=2467 -13.59%; wf_R1_fade_dir_from_hist_oos n=2410 -3.98%; wf_R2_last2_inv_dir_from_hist_oos n=3747 -11.13%; wf_R3_both_inv_dir_from_hist_oos n=676 -18.72%).

## 4. Models, calibration, feature residuals, model-edge rules

Features: market fair logit, line, prior-game stat/gap, prior/last-2/both near-miss flags, ±1.5 flags, last3/5/10 means and stds, rest days, B2B, games-in-7d, over-rate at line, line gap vs last-5, sport×market one-hots. F1/F2/F3 pooled + F3 by-sport.

| fold/frame | target | model | n | Brier | baseline | ΔBrier | skill vs base | p(ΔBrier) | ECE |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | P(over) | GLM | 34,523 | 0.24652 | 0.24496 | +0.001553 | -0.0063 | 0.0020 | 0.0124 |
| F1 | P(over) | HGB | 34,523 | 0.24651 | 0.24496 | +0.001550 | -0.0063 | 0.0020 | 0.0189 |
| F1 | P(near-miss) | GLM | 34,523 | 0.18957 | 0.18336 | +0.006216 | -0.0339 | 0.0020 | 0.0142 |
| F1 | P(near-miss) | HGB | 34,523 | 0.23813 | 0.18336 | +0.054775 | -0.2987 | 0.0020 | 0.0690 |
| F2 | P(over) | GLM | 33,584 | 0.24537 | 0.24546 | -0.000094 | 0.0004 | 0.4336 | 0.0067 |
| F2 | P(over) | HGB | 33,584 | 0.24528 | 0.24546 | -0.000179 | 0.0007 | 0.1159 | 0.0064 |
| F2 | P(near-miss) | GLM | 33,584 | 0.18582 | 0.18034 | +0.005482 | -0.0304 | 0.0020 | 0.0165 |
| F2 | P(near-miss) | HGB | 33,584 | 0.23405 | 0.18034 | +0.053706 | -0.2978 | 0.0020 | 0.0768 |
| F3_main | P(over) | GLM | 7,524 | 0.16912 | 0.16909 | +0.000025 | -0.0001 | 0.9710 | 0.0149 |
| F3_main | P(over) | HGB | 7,524 | 0.17753 | 0.16909 | +0.008434 | -0.0499 | 0.0020 | 0.0604 |
| F3_main | P(near-miss) | GLM | 7,524 | 0.21852 | 0.19168 | +0.026843 | -0.1400 | 0.0020 | 0.1259 |
| F3_main | P(near-miss) | HGB | 7,524 | 0.22062 | 0.19168 | +0.028943 | -0.1510 | 0.0020 | 0.0328 |
| F3_all | P(over) | GLM | 15,743 | 0.14159 | 0.14144 | +0.000154 | -0.0011 | 0.3157 | 0.0140 |
| F3_all | P(over) | HGB | 15,743 | 0.15935 | 0.14144 | +0.017913 | -0.1266 | 0.0020 | 0.0988 |
| F3_all | P(near-miss) | GLM | 15,743 | 0.19596 | 0.18628 | +0.009678 | -0.0520 | 0.0020 | 0.1383 |
| F3_all | P(near-miss) | HGB | 15,743 | 0.20170 | 0.18628 | +0.015420 | -0.0828 | 0.0020 | 0.1125 |

- **F3 pooled calibration:** market fair ECE 0.0144 / Brier 0.16909 (P(over)), near-miss market×line base ECE 0.0668 / Brier 0.19168. HGB P(over) degrades calibration (ECE 0.0604, Brier skill −4.99pp, p=0.002); GLM P(over) ties market (skill −0.02pp, p=0.97). Near-miss models are worse than the smoothed market×line base (skill −14.0pp GLM / −15.1pp HGB pooled; NHL −60.4pp / −51.2pp).
- **Feature residuals (36):** best dbrier is −0.000016 (`feat_line_gap5_F1`, p=0.18, q=1.0); no near-miss feature gives a meaningful residual gain. Two feature rows are BH-significant only because they degrade Brier (`feat_rest_days_F1` +0.001653, `feat_over_rate5_F3_main` +0.000005).
- **Model-edge rules (6, F3_main):** all post-fee ROI negative (GLM follow 2c −1.92%, GLM fade 2c −14.75%, HGB follow 2c −12.38%, HGB fade 2c −3.96%, HGB follow 5c −14.69%, HGB fade 5c −1.83%).

## 5. Frozen evaluator and blind recompute (canonical OOS slices)

Canonical slices: OOS F1 (2024-25) + F2 (2025-26) + F3_main (Dec-2026), real ask as `p_market`, exact taker fee, cluster by game. `p_model` = HGB probability of the chosen side; GLM variant uses `--col p_model=p_model_glm`; raw rule uses fair probability.

| slice | model | n | hit [Wilson 95%] | Brier | Brier market | Brier skill vs market | ECE | ROI pre-fee | ROI post-fee [cluster 95%] | p(ROI<=0) |
|---|---|---:|---|---:|---:|---:|---:|---:|---|---:|
| R1_inv | HGB | 27,986 | 52.03% [51.45, 52.62] | 0.23921 | 0.23853 | -0.29pp | 0.0118 | -5.03% | **-8.40%** [-9.49%, -7.30%] | 1.000 |
| R1_inv | GLM | 27,986 | 52.03% [51.45, 52.62] | 0.23828 | 0.23853 | +0.10pp | 0.0101 | -5.03% | **-8.40%** [-9.49%, -7.30%] | 1.000 |
| extended | HGB | 51,642 | 52.08% [51.64, 52.51] | 0.23878 | 0.23836 | -0.18pp | 0.0109 | -5.42% | **-8.77%** [-9.55%, -7.93%] | 1.000 |
| extended | GLM | 51,642 | 52.08% [51.64, 52.51] | 0.23798 | 0.23836 | +0.16pp | 0.0079 | -5.42% | **-8.77%** [-9.55%, -7.93%] | 1.000 |

Raw-rule canonical metrics (fair probability): R1_inv n=27,986 hit 52.03%, Brier 0.23778 vs market 0.23853 (skill +0.31pp), post-fee ROI −8.40%; extended n=51,642 Brier 0.23752 vs 0.23836 (skill +0.35pp), post-fee ROI −8.77%.
- **Frozen evaluator (`frozen_evaluator/1.0.1`):** all 4 rows logged as `discard` to `experiment_log.jsonl`; label sanity OK; 0 unparseable dates. SHA-256: R1_inv `2cf27725431edb650a48a54da3deee7de835b6dea9454237e266d04f24af004e`, extended `afa1b025b7c55ad70c26e4c228e450a58c225f117c03181d4bc9e9181d1c698a`.
- **Blind recompute (`blind_recompute.py`):** all 4 **`REPRO_OK_NO_EDGE`**, `reproduction_ok=true`, `promotion_edge=FAIL`, 10/10 numeric claims MATCH, split CLEAN (dates 2024-09-05..2026-12-26).
- Raw canonical prediction parquet dumps were **deleted after frozen_evaluator and blind_recompute** per disk hygiene (not EDGE winners); hashes recorded in `fbq_fs_20261229_1803_0134_work/canonical_sha256.txt`.

## 6. Multiple testing, calibration, and leakage checks

- **Ledger:** `FBQ-FS-20261229-1803-0134_multiple_testing_ledger.csv` (425 rows; 418 hypothesis tests, 7 diagnostic rows excluded from multiplicity; 4 insufficient-n cells). Families: near_miss_diagnostic=7, prop_near_miss_canonical=6, prop_near_miss_feature=36, prop_near_miss_model_edge=6, prop_near_miss_model_near_miss_any=12, prop_near_miss_model_side_hit_over=12, prop_near_miss_rule=346.
- **Global BH-FDR / Holm:** 19 rows BH q≤0.05, 0 Holm p≤0.05. All 19 BH-significant rows are model/feature Brier degradations (no positive-ROI strategy row). Positive-ROI rows: 7, BH-significant positive: 0; best positive-ROI q = 1.000.
- **Calibration:** F3 pooled market fair ECE 0.0144 (P(over)), near-miss market×line base ECE 0.0668; GLM P(over) ECE 0.0149, HGB P(over) ECE 0.0604. Canonical OOS calibration: R1_inv HGB ECE 0.0118 slope 1.200; GLM ECE 0.0101 slope 0.895.
- **Leakage / validation:** data ≤ 2026-12-26; ET `slate_date` via America/New_York; folds strictly chronological with 0 gid overlap; prior features strictly earlier date (0 violations); hist y consistency 1.0; F3 outcome mismatches excluded 6; no synthetic ask (`fair_eq_ask_rate=0.0`); taker-only (no maker claim); no SQLite opened.

## 7. Artifacts and reproducibility

All new files are inside `research/freebuff_runs/`:
- Report: `FBQ-FS-20261229-1803-0134_cross_sport_prop_near_miss.md` (this file)
- Compact results: `fbq_fs_20261229_1803_0134_cross_sport_prop_near_miss.json`
- Ledger: `FBQ-FS-20261229-1803-0134_multiple_testing_ledger.csv`
- Work dir: `fbq_fs_20261229_1803_0134_work/`
  - `results.json`, `multiple_testing_ledger.csv`, `calibration_summary.csv`, `near_miss_diagnostics.csv`, `leakage_checks.json`, `canonical_sha256.txt`, `agent37_run.log`, `agent37_out/` metadata
  - `evals/eval_{canon_r1inv,canon_ext}_{hgb,glm}.json`, `evals/blind_claims_*.json`, `evals/blind_result_*.json`
  - `inputs/` compact input copies + `coverage_audit.json`, `meta.json`
- Scripts: `fbq_fs_20261229_1803_0134_prep.py`, `fbq_fs_20261229_1803_0134_compute.py`, `fbq_fs_20261229_1803_0134_finalize.py`
- Commands run:
  - Prep: `python3 research/freebuff_runs/fbq_fs_20261229_1803_0134_prep.py`
  - Agent37 compute: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_1803_0134_compute.py --input research/freebuff_runs/fbq_fs_20261229_1803_0134_work/inputs --pip numpy --pip pandas --pip scikit-learn --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261229_1803_0134_work/agent37_out`
  - Frozen eval + blind recompute: commands in `fbq_fs_20261229_1803_0134_work/evals/` (canonical parquets deleted after certification; regenerate via compute script if needed)
  - Finalize: `python3 research/freebuff_runs/fbq_fs_20261229_1803_0134_finalize.py`

## 8. Limitations

- F3 Dec-2026 holdout has 19 ET dates and 7,524 settled main-line rows (NBA 5,537, NHL 1,987); no NFL F3 prop panel exists, so NFL is historical-only (F1/F2).
- F3 prop ladder panel pre-filtered to real Kalshi bids/asks with spread <= 0.05 and asks 0.05-0.95; 56 unmatched rows and 6 outcome mismatches excluded (NHL box name match 98.3%).
- Historical panel has real-vig consensus asks (fair != ask; fair_eq_ask=0.0) but no bid/ask spread column, so no spread<=0.05 filter was applied; exact Kalshi taker fee applied as conservative sensitivity.
- Historical NHL 2023-24..2025-26 prior game logs come from hist main-line rows (games with a main prop line offered); NBA uses full box_compact/batch19 box scores.
- Near-miss inverse conditional returns select rows after the final stat is known; they are diagnostics only, excluded from alpha and multiplicity tests.
- No live execution, CLV, lineup/news/injury features, or maker fill simulation (taker-only study; no maker ROI/EDGE claim).

## 9. Verdict

**NO EDGE / NOT DEPLOYABLE.** Cross-sport player-prop near-miss line inversion and its inverse/fade side show no pregame-observable edge after vig and exact taker fees. All significant multiplicity-adjusted rows are Brier degradations; no positive-ROI strategy cell survives global BH-FDR 5%; canonical OOS slices lose post-fee and do not beat the market Brier; blind recompute confirms reproduction but `REPRO_OK_NO_EDGE` with promotion edge FAIL.
