# FBQ-FS-20261228-1901-0033 — Near-miss line inversion (NBA player props): independent replication and extension

**Verdict: NO EDGE / NOT DEPLOYABLE** (EDGE=false, deployable=false; high confidence for NO EDGE).
**Date:** 2026-12-28. **Holdout max used for fitting:** 2026-12-26. Research only: no bets/orders, no trading APIs, no database opened, no live model edits, no git commit/push. This study independently replicates and extends the earlier NBA near-miss study (FBQ-FS-20261228-0809-0009); its files are untouched.

**Strongest result first:** near-miss losses are common on half-point NBA player-prop lines — **36.92%** of all 2023-24..2025-26 legs (73,146) finish exactly 0.5 from the line (27,003 rows; 26,998 with a valid inverse ask), and **57.99%** of 3-pointers-made legs do. Conditional on a near-miss loss, the inverse side at the same line wins **100%** by construction and post-fee conditional ROI is **+82.33%** (hist) / **+131.86%** (Dec-2026 F3 main). That is a **post-game-selected mechanical diagnostic, not a tradable edge**. Every pregame-observable inversion rule tested (prior-game gap, tight-spread, last-2-game mean gap, repeat 2-game near-miss, ±1.5 gap, injury-flagged near-miss) shows some raw hit-rate tilt but the market ask premium and taker fees absorb it: primary canonical OOS slice n=19,578 gives hit rate **51.56%**, post-fee ROI **−8.46%** (game-cluster 95% CI [−9.67%, −7.17%], one-sided p=1.0); extended union OOS slice n=34,949 gives ROI **−8.11%** (CI [−9.14%, −7.15%], p=1.0). Blind recompute reproduces all claims exactly for HGB and GLM on both slices; HGB returns REPRO_OK_NO_EDGE, GLM's Brier is only +0.37%/+0.25% below the real ask (and only +0.06%/−0.03% vs no-vig fair), with ROI deeply negative. No strategy cell survives multiple testing (all strategy BH q ≥ 0.25).

## 1. Data, coverage, and fixed splits

- **Historical prop panel (`hist_panel.parquet`, 2023-24..2025-26):** 73,146 rows / 472 dates / 1,284 games; dates 2023-10-24..2026-04-12; seasons 2023-24 (24,582), 2024-25 (25,016), 2025-26 (23,548); markets pts 19,141, reb 18,938, ast 17,994, tpm 17,073; all half-point lines. Real-vig `consensus_main` prices: fair over `p_market = yes_ask/(yes_ask+no_ask)`; side prices used for betting are the real asks (`yes_ask` for over, `no_ask` for under). `y == (actual > line)` consistency **1.0000**; `fair_eq_ask_rate = 0.0` (no zero-vig synthetic-ask rows).
- **Dec-2026 F3 Kalshi prop panel (`f3_panel.parquet`):** 13,686 raw rows / 13,681 scored; 17 ET dates 2026-12-03..2026-12-25; 109 games; real Kalshi bids/asks/mids and ET `slate_date`. Actuals joined from `batch19_box.parquet` (preferred) and 2026-27 `box_compact.parquet` fallback, matched on `gid+pid` with box date equal to the leg ET slate date; DNP/min≤0 excluded. Exclusions: unmatched box 0, date mismatch 0, DNP 0, **outcome mismatch 5** (0.04%, Kalshi settlement vs box score; excluded); ET `slate_date` mismatch vs `game_start_ts` **0**. Main-line subset (per game+player+market, line closest to 50c mid): **5,239 rows**; all-rungs sensitivity: **13,681 rows**.
- **F3 coverage audit (`coverage_audit.json`):** `results.jsonl` settled 33,913 (NBA prop 16,644); `quote_time_log` Dec-2026 F3 global coverage: 595 snapshots, **565,078 matched pregame leg rows**, **18 ET dates** 2026-12-03..2026-12-26 → gate 15+ dates / 23k+ legs **TRUE**; NBA main prop series (`KXNBAPTS/KXNBAREB/KXNBAAST/KXNBA3PT`) 1,068,222 pregame-seen rows, 15,101 unique tickers, 117 games. Not a single-date `real_kalshi_combos.jsonl` slice.
- **Strictly-prior features:** last-5/10 game rolling stats, std, minutes, rest days, back-to-back, games-in-7-days, over rates at today's line, line gap/z-score, prior-minus-line, prior near-miss flags, starter rate, plus new **last-2-game mean gap, prior-2 gap, repeat 2-game near-miss, ±1.5 gap, minutes trend**, and **team pace / opponent-allowed rolling 10-game means**. All use only box games with ET date strictly before the leg's ET date (left `searchsorted`; **violations = 0**; 86,429 / 86,827 legs have a prior box row). Injury status is available only in F3 (13,440 Not listed; 204 Day-To-Day; 42 Questionable).
- **Walk-forward splits (strictly chronological):** F1 train 2023-24 → test 2024-25; F2 train 2023-24+2024-25 → test 2025-26; F3 train 2023-24..2025-26 → test Dec-2026 F3 main with **zero refit** (max train date 2026-04-12 ≤ 2026-12-26).

## 2. Near-miss and inverse-side diagnostics (descriptive; post-game selected)

Half-point lines have no pushes. Definitions: over-side near-miss loss = `actual = line − 0.5` (`y=0` → inverse under wins); under-side near-miss loss = `actual = line + 0.5` (`y=1` → inverse over wins). The inverse side at the same line wins **100%** of near-miss rows by construction; its conditional ROI is computed from the real inverse ask.

| Split | n | Near-miss any | Over-loss near-miss | Under-loss near-miss | Inverse cond. n | Inverse cond. post-fee ROI |
|---|---:|---:|---:|---:|---:|---:|
| hist_all | 73,146 | 36.92% | 39.21% | 34.40% | 26,998 | +82.33% |
| hist_2023-24 | 24,582 | 37.35% | 39.87% | 34.58% | 9,180 | +82.31% |
| hist_2024-25 | 25,016 | 37.31% | 39.61% | 34.80% | 9,330 | +81.92% |
| hist_2025-26 | 23,548 | 36.05% | 38.10% | 33.80% | 8,488 | +82.80% |
| oos_hist (24-25+25-26) | 48,564 | 36.70% | 38.88% | 34.31% | 17,818 | +82.34% |
| f3_main | 5,239 | 26.74% | 24.70% | 29.58% | 1,401 | +131.86% |
| f3_all | 13,681 | 20.44% | 18.20% | 23.85% | 2,795 | +179.17% |

- **By market (hist_all / f3_main near-miss share):** pts 13.95% / 9.46%; reb 33.08% / 26.63%; ast 45.39% / 27.36%; tpm 57.99% / 46.78%.
- **Highest near-miss lines (hist_all):** tpm 0.5 (n=4,652) 80.70%; ast 0.5 (n=1,803) 73.99%; ast 1.5 (n=5,279) 55.18%; tpm 1.5 (n=7,885) 53.63%.
- **Caveat:** these inverse-conditional numbers select rows after the final stat is known. They are diagnostics only, are excluded from EDGE claims and from multiplicity testing, and cannot be traded.

## 3. Pregame-observable inverse rules (R1 replication + new R2-R5)

All rules bet the inverse side at the same line at the real ask, price band 0.10–0.90, spread ≤ 0.05, flat-$1 exact Kalshi taker fee, cluster bootstrap by game (B=1500). Definitions: **R1** prior played-game stat = today's line − 0.5 → under, or + 0.5 → over; **R1t** same with spread ≤ 0.03; **R2** last-2-game mean stat = line ± 0.5; **R3** both of last two games at line ± 0.5 on the same side; **R4** prior stat = line ± 1.5; **R5** R1 and F3 injury flag (Day-To-Day/Questionable) = 1.

| Rule / split | n | Hit | Fair | Ask | Hit−fair | Post-fee ROI | p(ROI≤0) |
|---|---:|---:|---:|---:|---:|---:|---:|
| R1_low OOS_hist | 10,055 | 53.17% | 51.07% | 54.58% | +2.09 pp | −6.16% | 1.0 |
| R1_high OOS_hist | 8,201 | 48.69% | 50.05% | 53.49% | −1.36 pp | −12.28% | 1.0 |
| R1_any OOS_hist | 18,256 | 51.16% | 50.62% | 54.09% | +0.54 pp | −8.91% | 1.0 |
| R1_low F3_main | 715 | 62.52% | 59.35% | 60.32% | +3.17 pp | +1.07% | 0.37 |
| R1_high F3_main | 607 | 50.91% | 49.73% | 50.68% | +1.17 pp | −6.25% | 0.93 |
| R1_any F3_main | 1,322 | 57.19% | 54.93% | 55.89% | +2.25 pp | −2.30% | 0.80 |
| R1_low F3_all | 1,246 | 60.91% | 59.42% | 60.40% | +1.49 pp | −2.84% | 0.84 |
| R1t_tight_low F3_main (new) | 630 | 63.17% | 59.65% | 60.46% | +3.53 pp | +2.87% | 0.23 |
| R2_last2_low F3_main (new) | 412 | 68.69% | 66.37% | 67.33% | +2.32 pp | −2.05% | 0.72 |
| R2_last2_high F3_main (new) | 341 | 54.55% | 50.49% | 51.44% | +4.06 pp | +0.76% | 0.44 |
| R3_both_low F3_main (new) | 160 | 70.00% | 63.87% | 64.84% | +6.13 pp | +6.23% | 0.19 |
| R3_both_any F3_main (new) | 253 | 65.61% | 60.42% | 61.42% | +5.19 pp | +3.49% | 0.30 |
| R4_far15_low F3_main (new) | 702 | 70.09% | 68.79% | 69.73% | +1.30 pp | −1.83% | 0.75 |
| R5_injury_nm_any F3_main (new) | 21 | 61.90% | 45.40% | 46.52% | +16.50 pp | +39.11% | 0.04 |
| R5_injury_nm_any F3_all (new) | 39 | 69.23% | 54.03% | 55.13% | +15.20 pp | +22.76% | 0.053 |

- **Replication:** R1 results reproduce FBQ-FS-20261228-0809-0009 exactly (OOS_hist and F3_main cells, canonical row count and ROI). The earlier conclusion stands.
- **New rules:** all R1/R1t/R2/R3/R4 OOS_hist cells are negative (ROI −14.7% to −5.9%). On F3_main a few small cells are positive post-fee (R3_both_low +6.23% n=160 p=0.19; R1t_tight_low +2.87% n=630 p=0.23; R3_both_any +3.49% n=253 p=0.30; R2_last2_high +0.76% n=341 p=0.44), but none is significant, none survives multiple testing, and each has a negative OOS_hist counterpart. R5 injury cells are tiny (F3_main n<30 flagged insufficient; F3_all any n=39) and cannot be fitted historically because injury status exists only in F3.
- **Differential tests vs rest of same split:** raw hit-rate differences are large and often BH-significant (e.g., OOS_hist last2_low +2.80 pp CI [1.45, 4.06]; F3_all far15_low +18.40 pp, far15_high +24.92 pp) because these rules select legs whose line sits near the prior stat's mode. These are unadjusted for price; after the real ask and fee, every corresponding OOS_hist rule cell loses.
- **Subgroup tests:** F3 injury × prior_nm_low interaction −5.38 pp (n=12 vs 733, p=0.55); injury × prior_nm_high +9.25 pp (n=10, p=0.50); B2B × prior_nm_low OOS_hist +0.68 pp (p=0.64), B2B × prior_nm_high −0.83 pp (p=0.66), F3 B2B × prior_nm_low −2.71 pp (p=0.71). No reliable subgroup effect.

## 4. Pregame predictability models, calibration, and OOS

Models (walk-forward, fit only on prior seasons): GLM logistic (standardized, L2) and HistGradientBoostingClassifier (150 iters, CalibratedClassifierCV cv=3 sigmoid); extended features (last-2 gap, repeat near-miss, ±1.5 gap, minutes trend, team pace, opponent allowed). Targets: `side_hit_over` (P(over wins)) and `near_miss_any` (P(|actual−line|=0.5)). Baselines: market fair for side hit; smoothed market×line empirical (alpha=20) for near-miss.

| Fold | Target | Model | n | Brier | Baseline Brier | ΔBrier | p(ΔBrier) | ECE | Cal slope |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | side_hit_over | GLM | 25,016 | 0.24507 | 0.24477 | +0.000308 | 0.155 | 0.0123 | 0.880 |
| F1 | side_hit_over | HGB | 25,016 | 0.24534 | 0.24477 | +0.000575 | 0.0027 | 0.0062 | 1.103 |
| F2 | side_hit_over | GLM | 23,548 | 0.24530 | 0.24538 | −0.000079 | 0.677 | 0.0072 | 0.909 |
| F2 | side_hit_over | HGB | 23,548 | 0.24511 | 0.24538 | −0.000271 | 0.077 | 0.0045 | 1.012 |
| F3_main | side_hit_over | GLM | 5,239 | 0.17938 | 0.17900 | +0.000383 | 0.075 | 0.0160 | 1.087 |
| F3_main | side_hit_over | HGB | 5,239 | 0.19266 | 0.17900 | +0.013660 | 0.0013 | 0.0914 | 1.791 |
| F3_all | side_hit_over | GLM | 13,681 | 0.13641 | 0.13499 | +0.001419 | 0.0013 | 0.0300 | 1.191 |
| F3_all | side_hit_over | HGB | 13,681 | 0.16743 | 0.13499 | +0.032438 | 0.0013 | 0.1555 | 2.375 |
| F1 | near_miss_any | GLM | 25,016 | 0.20061 | 0.19572 | +0.004891 | 0.0013 | 0.0105 | 0.992 |
| F1 | near_miss_any | HGB | 25,016 | 0.19518 | 0.19572 | −0.000537 | 0.0053 | 0.0082 | 1.046 |
| F2 | near_miss_any | GLM | 23,548 | 0.20033 | 0.19486 | +0.005471 | 0.0013 | 0.0201 | 0.938 |
| F2 | near_miss_any | HGB | 23,548 | 0.19456 | 0.19486 | −0.000304 | 0.0333 | 0.0058 | 1.014 |
| F3_main | near_miss_any | GLM | 5,239 | 0.17941 | 0.18181 | −0.002406 | 0.129 | 0.0262 | 0.825 |
| F3_main | near_miss_any | HGB | 5,239 | 0.18235 | 0.18181 | +0.000536 | 0.466 | 0.0803 | 0.877 |
| F3_all | near_miss_any | GLM | 13,681 | 0.15499 | 0.17657 | −0.021580 | 0.0013 | 0.0380 | 0.718 |
| F3_all | near_miss_any | HGB | 13,681 | 0.17293 | 0.17657 | −0.003638 | 0.0013 | 0.1353 | 0.802 |

- **Side hit is not predictable beyond the market.** GLM tracks market fair with good F3 calibration (ECE 0.016, slope 1.087) but slightly worse Brier in F1/F3 and only tiny-better in F2 (p=0.68). HGB fails out-of-sample in F3 (+0.0137 Brier, ECE 0.091, slope 1.79).
- **Near-miss occurrence has weak statistical signal, not direction.** HGB improves near-miss Brier slightly in F1/F2 (−0.00054/−0.00030) but is flat/worse in F3_main; GLM is worse in F1/F2 but better in F3_main/F3_all, where the historical market×line baseline overpredicts the lower Dec-2026 near-miss rate (main 26.7% vs 36.9% historical). It does not identify which side wins.
- **Candidate feature residual tests (120):** injury_flag is constant in training folds and skipped with p=1.0. Six global-BH hits, all economically negligible: `near_miss_any` rest_days F1 worse (+0.001065), both_nm_high F1 (+0.000070 worse), last2_nm_low F3 (−0.000175), both_nm_low F3 (−0.000194), team_pace10 F3 (+0.000006); the rest are model rows. No robust actionable feature.

## 5. Strategy variants and frozen evaluator results

**Strategy ledger:** 120 cells = 18 simple inverse rule variants × 5 splits + 6 model-edge rule variants × 5 splits. Price band 0.10–0.90, spread ≤ 0.05, flat-$1 exact Kalshi taker fee, game-cluster bootstrap. All strategy cells have global BH q ≥ 0.25. Best cells by post-fee ROI:

| Strategy cell | Split | n | Hit | Mean ask | Post-fee ROI | p(ROI≤0) | BH q |
|---|---|---:|---:|---:|---:|---:|---:|
| R5_injury_nm_any | F3_all | 39 | 69.23% | 0.5513 | +22.76% | 0.053 | 0.314 |
| R3_both_low | F3_main | 160 | 70.00% | 0.6484 | +6.23% | 0.188 | 0.707 |
| R3_both_any | F3_main | 253 | 65.61% | 0.6142 | +3.49% | 0.297 | 0.867 |
| R3_nmhigh_glm_edge0 | F1 | 154 | 59.74% | 0.5518 | +3.16% | 0.296 | 0.867 |
| R1t_tight_low | F3_main | 630 | 63.17% | 0.6046 | +2.87% | 0.229 | 0.775 |
| R3_nmhigh_glm_edge0 | OOS_hist | 158 | 58.86% | 0.5527 | +1.44% | 0.404 | 1.0 |
| R1_low | F3_main | 715 | 62.52% | 0.6032 | +1.07% | 0.366 | 0.987 |

All 18 simple rules on OOS_hist have negative post-fee ROI except the tiny model-assisted R3_nmhigh_glm_edge0 cell above (+1.44%, n=158, p=0.40). No EDGE.

**Frozen evaluator canonical primary (R1 low/high inverse, OOS F1+F2+F3_main, real ask, taker fees, n=19,578 / 972 games / 337 dates):**

| Metric | HGB | GLM |
|---|---:|---:|
| Hit rate | 51.56% | 51.56% |
| Brier | 0.240907 | 0.239841 |
| Brier market (ask) | 0.240720 | 0.240720 |
| Brier skill vs ask | −0.078% | +0.365% |
| Brier skill vs no-vig fair (0.239976) | −0.388% | +0.057% |
| Log loss | 0.67460 | 0.67207 |
| ECE (10 bins) | 0.0091 | 0.0084 |
| ROI pre-fee | −5.07% | −5.07% |
| ROI post-fee | −8.46% | −8.46% |
| Cluster 95% CI post-fee | [−9.67%, −7.17%] | [−9.67%, −7.17%] |
| p(ROI≤0) | 1.0 | 1.0 |

**Frozen evaluator canonical extended (union R1/R2/R3/R4, one bet per leg, n=34,949 / 972 games / 337 dates):**

| Metric | HGB | GLM |
|---|---:|---:|
| Hit rate | 52.55% | 52.55% |
| Brier | 0.241069 | 0.240186 |
| Brier market (ask) | 0.240788 | 0.240788 |
| Brier skill vs ask | −0.117% | +0.250% |
| Brier skill vs no-vig fair (0.240103) | −0.402% | −0.034% |
| ROI pre-fee | −4.75% | −4.75% |
| ROI post-fee | −8.11% | −8.11% |
| Cluster 95% CI post-fee | [−9.14%, −7.15%] | [−9.14%, −7.15%] |
| p(ROI≤0) | 1.0 | 1.0 |

- **Blind recompute:** all 4 claims sets reproduce exactly (10/10 numeric claims each; split status CLEAN). HGB returns `REPRO_OK_NO_EDGE` on both slices (`promotion_edge FAIL`, Brier skill vs ask negative). GLM returns `PROMOTE_OK` because its Brier is slightly below the real ask Brier, but versus no-vig fair the skill is only +0.057% (primary) / −0.034% (extended), and post-fee ROI is −8.46% / −8.11% with cluster CI strictly below 0 and p=1.0. This is not an economic edge. Frozen evaluator appended four discard rows for this study id to `research/freebuff_runs/experiment_log.jsonl`.

## 6. Multiple testing, calibration, and leakage checks

- **Multiple-testing ledger (`multiple_testing_ledger.csv`):** 327 rows total = 286 hypothesis tests + 41 diagnostics. Families: feature_candidates 120, strategy_rules 120, model_oos 16, prior_gap_tests 24, prior_gap_subgroups 6, near_miss_diagnostic 41 (diagnostics excluded from multiplicity but listed). Global BH q≤0.05: 34 rows (mostly raw differential hit-rate tests and known worse model rows); global Holm q≤0.05: 15. Zero strategy-rule cells significant (min strategy global BH q = 0.254).
- **Calibration (`calibration_summary.csv`):** market fair is well calibrated on side hit in F3 (ECE 0.014, slope 1.028); GLM ECE 0.016, slope 1.087; HGB F3 ECE 0.091, slope 1.79 (overfit). Side-hit model gains do not survive calibration and do not beat market fair.
- **Leakage checks:** all dates ≤ 2026-12-26 (hist max 2026-04-12, F3 max 2026-12-25); folds strictly chronological with zero train/test game-id overlap; prior-box violations 0/86,827 legs; team pace/opponent-allowed use only team games strictly before the leg date; F3 outcome mismatches excluded 5 (0.04%); F3 ET date mismatch vs `game_start_ts` 0; hist outcome consistency 1.0000; no synthetic/translated_main_fair rows (`fair_eq_ask_rate = 0.0`); no maker-priced claim so maker adverse-selection simulator not applicable; no SQLite database opened.

## 7. Limitations

- Half-point NBA player-prop lines only; no whole-number/push lines or NBA team markets.
- F3 holdout is 17 ET dates (Dec 3–25, 2026; 109 games; 5,239 main lines / 13,681 all rungs), not a full season.
- Near-miss rate shifted lower in Dec-2026 F3 (main 26.74%, all 20.44% vs historical 36.92%); historical market×line baseline overpredicts there, so model near-miss gains partly reflect distribution shift.
- Injury status exists only in F3 (246 Day-To-Day/Questionable); injury-conditional cells are tiny and cannot be trained historically.
- Team pace / opponent-allowed features are noisy proxies and cover ~95–100% of legs (box coverage ends 2026-12-23; some late F3 games lack opponent mapping).
- No lineup/news/odds-movement/closing-line features; no live execution.
- Post-game inverse-conditional ROI is mechanically 100% hit and not tradable.
- For GLM only, blind recompute's promotion-edge flag is PASS because Brier is slightly below ask; vs no-vig fair skill is ~0 and ROI is strongly negative. Verdict remains NO EDGE.

## 8. Artifacts and reproducibility

All new files are inside `research/freebuff_runs/`:

- Report: `FBQ-FS-20261228-1901-0033_near_miss_line_inversion.md`
- Compact results: `FBQ-FS-20261228-1901-0033_near_miss_line_inversion.json`
- Work dir: `fbq_fs_20261228_1901_0033_work/`
  - `run_all.py` (Agent37 main analysis), `coverage_audit.py`, `build_compact_results.py`
  - `results.json`, `multiple_testing_ledger.csv`, `calibration_summary.csv`, `coverage_audit.json`, `coverage_audit.log`, `agent37_run.log`
  - `fbq_fs_20261228_1901_0033_work/evals/eval_hgb.json`, `fbq_fs_20261228_1901_0033_work/evals/eval_glm.json`, `fbq_fs_20261228_1901_0033_work/evals/eval_ext_hgb.json`, `fbq_fs_20261228_1901_0033_work/evals/eval_ext_glm.json`
  - `fbq_fs_20261228_1901_0033_work/evals/blind_claims_hgb.json`, `fbq_fs_20261228_1901_0033_work/evals/blind_claims_glm.json`, `fbq_fs_20261228_1901_0033_work/evals/blind_claims_ext_hgb.json`, `fbq_fs_20261228_1901_0033_work/evals/blind_claims_ext_glm.json`
  - `fbq_fs_20261228_1901_0033_work/evals/blind_result_hgb.json`, `fbq_fs_20261228_1901_0033_work/evals/blind_result_glm.json`, `fbq_fs_20261228_1901_0033_work/evals/blind_result_ext_hgb.json`, `fbq_fs_20261228_1901_0033_work/evals/blind_result_ext_glm.json`
  - `inputs/` snapshot copies of the 4 derived input parquets (`hist_panel.parquet`, `f3_panel.parquet`, `box_compact.parquet`, `batch19_box.parquet`)
- Commands:
  - Coverage audit: `python3 research/freebuff_runs/fbq_fs_20261228_1901_0033_work/coverage_audit.py`
  - Full compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261228_1901_0033_work/run_all.py --input research/freebuff_runs/fbq_fs_20261228_1901_0033_work/inputs --pip numpy --pip pandas --pip scikit-learn --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261228_1901_0033_work/agent37_out`
  - Frozen eval (primary HGB): `python3 research/freebuff_runs/fbq667_work/frozen_evaluator.py eval --preds <canonical dump> --study-id FBQ-FS-20261228-1901-0033 --variant-id oos_canonical_r1_prior_nm_hgb --family nba_near_miss_line_inversion --status discard --liquidity taker --stake dollar --bootstrap 2000 --log research/freebuff_runs/experiment_log.jsonl --out research/freebuff_runs/fbq_fs_20261228_1901_0033_work/evals/eval_hgb.json` (GLM adds `--col p_model=p_model_glm`; extended variants use `oos_canonical_extended_*` and `eval_ext_*`).
  - Blind: `python3 research/freebuff_runs/fbq667_work/blind_recompute.py --preds <canonical dump> --claimed research/freebuff_runs/fbq_fs_20261228_1901_0033_work/evals/blind_claims_hgb.json --json`
  - Raw canonical prediction dumps were deleted after frozen_evaluator and blind_recompute per disk hygiene; their SHA-256 values are recorded in the four discard rows of `research/freebuff_runs/experiment_log.jsonl`.
