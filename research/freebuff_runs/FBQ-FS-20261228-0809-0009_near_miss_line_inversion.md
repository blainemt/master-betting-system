# FBQ-FS-20261228-0809-0009 — Near-miss line inversion (NBA player props): inverse-side hit rate, pregame predictability, and prior-game near-miss gap rule

**Verdict: NO EDGE / NOT DEPLOYABLE** (EDGE=false, deployable=false; high confidence for NO EDGE).
**Date:** 2026-12-28. **Holdout max used for fitting:** 2026-12-26. Research only: no bets/orders, no trading APIs, no database opened, no live model edits, no git commit/push.

**Strongest result first:** near-miss losses are common on half-point NBA player-prop lines — **36.92%** of all 2023-24..2025-26 legs (73,146) finish exactly 0.5 from the line (27,003 rows; 26,998 with a valid inverse ask), and **57.99%** of 3-pointers-made legs do. Conditional on a near-miss loss, the inverse side at the same line wins **100%** by construction and the post-fee conditional ROI is **+82.33%** (hist) / **+131.86%** (Dec-2026 F3 main). That is a **post-game-selected, mechanical diagnostic, not a tradable edge**. The pregame-observable version (prior played-game stat landed exactly 0.5 from today's line → bet the inverse side) has a mild hit-rate tilt vs market fair, but market asks and fees absorb it: on 19,578 pooled OOS rows the frozen evaluator gives hit rate **51.56%**, post-fee ROI **−8.46%** (game-cluster 95% CI [−9.67%, −7.17%], one-sided p=1.0), and Brier skill vs market ask **−0.153%** (HGB) / **+0.376%** (GLM; only **+0.068%** vs no-vig fair). Blind recompute reproduces all 10 claims exactly and returns **REPRO_OK_NO_EDGE** with promotion edge FAIL.

## 1. Data, coverage, and fixed splits

- **Historical prop panel (`hist_panel.parquet`, 2023-24..2025-26):** 73,146 rows / 472 dates / 1,284 games; dates 2023-10-24..2026-04-12; seasons 2023-24 (24,582), 2024-25 (25,016), 2025-26 (23,548); markets pts 19,141, reb 18,938, ast 17,994, tpm 17,073; all half-point lines. Real-vig `consensus_main` prices: fair over `p_market = yes_ask/(yes_ask+no_ask)`; side prices used for betting are the real asks (`yes_ask` for over, `no_ask` for under). `y == (actual > line)` consistency **1.0000**; `fair_eq_ask_rate = 0.0` (no zero-vig synthetic-ask rows).
- **Dec-2026 F3 Kalshi prop panel (`f3_panel.parquet`):** 13,686 raw rows / 13,681 scored; 17 ET dates 2026-12-03..2026-12-25; 109 games; real Kalshi bids/asks/mids and ET `slate_date`. Actuals joined from `batch19_box` (preferred) and 2026-27 `box_compact` fallback, matched on `gid+pid` with the box date required to equal the leg ET slate date; DNP/min≤0 excluded. Exclusions: unmatched box 0, date mismatch 0, DNP 0, **outcome mismatch 5** (0.04%, Kalshi settlement vs box score; excluded); ET `slate_date` mismatch vs `game_start_ts` **0**. Main-line subset (per game+player+market, line closest to 50c mid): **5,239 rows**; all-rungs sensitivity: **13,681 rows**.
- **F3 coverage audit (`coverage_audit.json`):** `results.jsonl` settled 33,913 (NBA prop 16,644); `quote_time_log` Dec-2026 F3 global coverage: 592 snapshots, **565,078 matched pregame leg rows**, **18 ET dates** 2026-12-03..2026-12-26 → gate 15+ dates / 23k+ legs **TRUE**; NBA main prop series (`KXNBAPTS/KXNBAREB/KXNBAAST/KXNBA3PT`) 1,066,998 pregame-seen rows, 15,101 unique tickers, 117 games. Not a single-date `real_kalshi_combos.jsonl` slice.
- **Strictly-prior box features:** last-5/10 game rolling stats, std, minutes, rest days, back-to-back, games-in-7-days, over rates at today's line, line gap/z-score, prior-minus-line, prior near-miss flags, starter rate — computed only from box dates strictly before the leg's ET date (left `searchsorted`; **violations = 0**; 86,429 / 86,827 legs have a prior box row).
- **Walk-forward splits (strictly chronological):** F1 train 2023-24 → test 2024-25; F2 train 2023-24+2024-25 → test 2025-26; F3 train 2023-24..2025-26 → test Dec-2026 F3 main with **zero refit** (max train date 2026-04-12 ≤ 2026-12-26).

## 2. Near-miss and inverse-side diagnostics (descriptive; post-game selected)

Half-point lines have no pushes. Definitions: over-side near-miss loss = `actual = line − 0.5` (`y=0` → inverse under wins); under-side near-miss loss = `actual = line + 0.5` (`y=1` → inverse over wins). The inverse side at the same line therefore wins **100%** of near-miss rows by construction; its conditional ROI is computed from the real inverse ask.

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
- **Caveat:** these inverse-conditional numbers select rows after the final stat is known. They are diagnostics only, are excluded from EDGE claims and from multiplicity testing, and cannot be traded. F3's higher conditional ROI reflects a heavier tail of extreme-price near-miss rows in the main-line subset (mean inverse ask 0.56; Jensen gap from cheap longshot inverse contracts) — still mechanical, still not tradable.

## 3. Pregame-observable inversion rule R1 (prior-game near-miss gap)

Pregame-observable rule: **R1_low** = prior played-game stat equals today's line − 0.5 → bet **under** today; **R1_high** = prior stat equals today's line + 0.5 → bet **over** today; **R1_any** = either. Price band 0.10–0.90, spread ≤ 0.05, real ask, flat-$1 exact Kalshi taker fee, cluster bootstrap by game.

| Split / rule | n | Hit | Fair | Ask | Hit−fair | Post-fee ROI | 95% cluster CI | p(ROI≤0) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| OOS_hist low | 10,055 | 53.17% | 51.07% | 54.58% | +2.09 pp | −6.16% | [−7.84, −4.42] | 1.0 |
| OOS_hist high | 8,201 | 48.69% | 50.05% | 53.49% | −1.36 pp | −12.28% | [−14.25, −10.23] | 1.0 |
| OOS_hist any | 18,256 | 51.16% | 50.62% | 54.09% | +0.54 pp | −8.91% | [−10.26, −7.58] | 1.0 |
| F3_main low | 715 | 62.52% | 59.35% | 60.32% | +3.17 pp | +1.07% | [−5.22, +7.97] | 0.36 |
| F3_main high | 607 | 50.91% | 49.73% | 50.68% | +1.17 pp | −6.25% | [−13.89, +1.83] | 0.93 |
| F3_main any | 1,322 | 57.19% | 54.93% | 55.89% | +2.25 pp | −2.30% | [−7.53, +2.73] | 0.81 |
| F3_all low | 1,246 | 60.91% | 59.42% | 60.40% | +1.49 pp | −2.84% | [−8.53, +2.89] | 0.82 |
| F3_all high | 1,140 | 54.56% | 52.11% | 53.09% | +2.45 pp | −1.03% | [−8.50, +6.46] | 0.60 |
| F3_all any | 2,386 | 57.88% | 55.93% | 56.91% | +1.95 pp | −1.97% | [−6.94, +2.99] | 0.78 |

- Raw differential tests vs the rest of the same split: OOS_hist low n=10,322 diff **+1.76 pp** (CI [0.71, 2.90], p<0.001), high n=8,322 **+1.10 pp** (CI [−0.12, 2.29], p=0.081); F3_main low n=745 **+6.41 pp** (p=0.0013), high n=611 **+10.21 pp** (p<0.001); F3_all low n=1,465 **+4.92 pp** (p<0.001), high n=1,275 **+17.23 pp** (p<0.001). These are raw hit-rate differences (lines near the prior stat's mode vs all other legs); they do **not** adjust for price.
- **Interpretation:** the rule does have a small pregame hit-rate tilt, positive in the `low`/under branch (and in F3 both branches), but the market is already aligned. OOS_hist: hit−fair is only +0.54 pp pooled (+2.09 pp low, −1.36 pp high) while ask exceeds fair by ~2–3.5 pp, so all OOS_hist R1 cells lose after fees. F3_main: hit−fair is +2.25 pp pooled (+3.17 pp low), ask premium is smaller (~1 pp), giving pre-fee +4.35% low / +1.19% any, but post-fee ROI is +1.07% (n=715, p=0.36, CI spans 0) low and −2.30% any. No robust tradable edge; F3 is 17 dates / 109 games. F1/F2 are in the ledger and behave like OOS_hist (negative post-fee).

## 4. Pregame predictability models, calibration, and OOS

Models (walk-forward, fit only on prior seasons): GLM logistic (standardized, L2) and HistGradientBoostingClassifier (150 iters, CalibratedClassifierCV cv=3 sigmoid). Targets: `side_hit_over` (P(over wins)) and `near_miss_any` (P(|actual−line|=0.5)). Baselines: market fair for side hit; smoothed empirical market×line near-miss rate (alpha=20) for near-miss.

| Fold | Target | Model | n | Brier | Baseline Brier | ΔBrier | p(ΔBrier) | ECE | Cal slope |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | side_hit_over | GLM | 25,016 | 0.24500 | 0.24477 (fair) | +0.000236 | 0.284 | 0.0104 | 0.888 |
| F1 | side_hit_over | HGB | 25,016 | 0.24500 | 0.24477 | +0.000239 | 0.172 | 0.0038 | 1.028 |
| F2 | side_hit_over | GLM | 23,548 | 0.24522 | 0.24538 | −0.000164 | 0.305 | 0.0071 | 0.922 |
| F2 | side_hit_over | HGB | 23,548 | 0.24513 | 0.24538 | −0.000251 | 0.109 | 0.0030 | 1.005 |
| F3_main | side_hit_over | GLM | 5,239 | 0.17931 | 0.17900 | +0.000315 | 0.133 | 0.0156 | 1.086 |
| F3_main | side_hit_over | HGB | 5,239 | 0.19711 | 0.17900 | +0.018113 | 0.0013 | 0.1121 | 1.975 |
| F3_all | side_hit_over | GLM | 13,681 | 0.13634 | 0.13499 | +0.001354 | 0.0013 | 0.030 | — |
| F3_all | side_hit_over | HGB | 13,681 | 0.17494 | 0.13499 | +0.039953 | 0.0013 | 0.180 | — |
| F1 | near_miss_any | GLM | 25,016 | 0.20073 | 0.19572 | +0.005018 | 0.0013 | 0.0120 | 0.995 |
| F1 | near_miss_any | HGB | 25,016 | 0.19520 | 0.19572 | −0.000512 | 0.0040 | 0.0064 | 1.036 |
| F2 | near_miss_any | GLM | 23,548 | 0.20025 | 0.19486 | +0.005391 | 0.0013 | 0.0218 | 0.941 |
| F2 | near_miss_any | HGB | 23,548 | 0.19475 | 0.19486 | −0.000116 | 0.437 | 0.0067 | 1.015 |
| F3_main | near_miss_any | GLM | 5,239 | 0.18004 | 0.18181 | −0.001776 | 0.260 | 0.0293 | 0.809 |
| F3_main | near_miss_any | HGB | 5,239 | 0.17915 | 0.18181 | −0.002665 | 0.0013 | 0.0660 | 0.910 |
| F3_all | near_miss_any | GLM | 13,681 | 0.15547 | 0.17657 | −0.021099 | 0.0013 | 0.038 | — |
| F3_all | near_miss_any | HGB | 13,681 | 0.16641 | 0.17657 | −0.010165 | 0.0013 | 0.116 | — |

- **Side hit is not predictable beyond the market.** GLM tracks market fair closely and is well calibrated (F3 ECE 0.0156, slope 1.086), but its Brier is slightly worse than fair in F1/F3 (+0.00024/+0.00032) and tiny-better in F2 (−0.00016, p=0.305). HGB is worse in F3 (+0.0181, ECE 0.112, slope 1.975 — overfit/extrapolation failure) and worse on all-rungs.
- **Near-miss occurrence has weak statistical predictability, not tradable direction.** HGB improves near-miss Brier in F1 (−0.00051; relative skill 0.26%, p=0.004, global BH q=0.029), is ~flat in F2 (−0.00012, p=0.437), and improves in F3_main (−0.00267; skill 1.47%, p=0.0013, global BH q=0.012) and F3_all (−0.0102; skill 5.8%). GLM is worse than the baseline in F1/F2 (+0.0050/+0.0054) but better in F3_all (−0.0211; skill 11.9%) and F3_main (−0.0018, p=0.260). F3 near-miss rates shifted lower (main 26.74%, all 20.44% vs historical 36.92%); the historical market×line baseline overpredicts in F3 (main mean 0.3427 vs hit 0.2674, ECE 0.0752, slope 0.868), so part of the F3 model "gain" is correcting that shift/distribution (especially extreme rungs). It does not identify which side wins.
- **Candidate feature residual tests (48):** only 3 global-BH hits: `near_miss_any` rest_days F1 (ΔBrier +0.001065, worse), `near_miss_any` r10_std F1 (ΔBrier −0.000043, tiny better), `near_miss_any` prior_nm_low F3 (ΔBrier −0.000130, tiny better). No robust, economically meaningful feature.

## 5. Strategy variants (OOS fee-adjusted ROI) and canonical frozen evaluation

**Strategy ledger:** 45 cells (9 rules × 5 splits: F1, F2, F3_main, F3_all, OOS_hist); 41 with n≥30; 4 with n<30 flagged insufficient (p=1.0 in BH). Rules: R2 model side edge (GLM/HGB, edge thresholds 0 and 0.03 after exact fee); R3 near-miss-high × model edge (top-decile train-predicted near-miss risk × positive side edge); plus R1 low/high/any across splits. Price band 0.10–0.90, spread ≤ 0.05, flat-$1 exact Kalshi taker fee, game-cluster bootstrap.

| Strategy cell | Split | n | Hit | Mean ask | Post-fee ROI | p(ROI≤0) |
|---|---|---:|---:|---:|---:|---:|
| R1_low_inverse | F3_main | 715 | 62.52% | 0.6032 | **+1.07%** | 0.360 |
| R3_nmhigh_glm_edge0 | F1 | 167 | 58.08% | 0.5451 | **+1.06%** | 0.466 |
| R3_nmhigh_glm_edge0 | OOS_hist | 169 | 57.40% | 0.5436 | −0.15% | 0.513 |
| R1_high_inverse | F3_all | 1,140 | 54.56% | 0.5309 | −1.03% | 0.597 |
| R1_any_inverse | F3_all | 2,386 | 57.88% | 0.5691 | −1.97% | 0.783 |
| R2_glm_edge03 | F1 | 333 | 54.96% | 0.5385 | −2.16% | 0.667 |
| R1_any_inverse | F3_main | 1,322 | 57.19% | 0.5589 | −2.30% | 0.808 |
| R2_glm_edge03 | OOS_hist | 336 | 54.76% | 0.5386 | −2.51% | 0.675 |
| R1_low_inverse | F3_all | 1,246 | 60.91% | 0.6040 | −2.84% | 0.819 |
| R2_glm_edge0 | F1 | 1,375 | 55.13% | 0.5514 | −4.03% | 0.936 |
| R2_hgb_edge0 | F1 | 1,094 | 50.82% | 0.5061 | −4.91% | 0.953 |
| R2_hgb_edge0 | OOS_hist | 1,400 | 50.07% | 0.5000 | −5.37% | 0.983 |

- All other cells are more negative; F3 model rules are strongly negative (R2 GLM edge0 F3_main −12.34%, n=1,056; R2 HGB edge03 F3_main −12.15%, n=3,597; R2 HGB edge0 F3_all −14.36%, n=10,328; R2 GLM edge03 F3_all −30.54%, n=895; R3 HGB edge0 F3_all −25.41%, n=1,000). Every strategy family BH q = **1.0**; no positive ROI survives multiplicity. Best OOS_hist cell is −0.15% on n=169.
- **Canonical OOS slice (R1_any inverse at real ask, price band 0.10–0.90, spread≤0.05; F1+F2+F3_main):** n=**19,578** rows / 972 games / 337 dates; splits F1 9,582, F2 8,674, F3_main 1,322; rules low 10,770 / high 8,808; sources hist 18,256 / f3 1,322. Mean side ask **0.54212**, mean fair **0.50907** (ask premium 3.31 pp), hit rate **0.51563** (Wilson 95% [0.50863, 0.52263]) → hit−fair +0.66 pp, hit−ask −2.65 pp.
- **Frozen evaluator (`research/freebuff_runs/fbq667_work/frozen_evaluator.py`, taker, flat $1, standard fee, B=2000, cluster by `gid`):**

| Variant | n | Hit | Brier | Market Brier (ask) | Brier skill vs ask | ECE | Post-fee ROI | Cluster 95% CI | p(ROI≤0) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| HGB p_model (`p_model`) | 19,578 | 0.51563 | 0.241087 | 0.240720 | **−0.153%** | 0.00872 | **−8.463%** | [−9.669%, −7.173%] | 1.0 |
| GLM p_model (`p_model_glm`) | 19,578 | 0.51563 | 0.239814 | 0.240720 | +0.376% | 0.00750 | **−8.463%** | [−9.669%, −7.173%] | 1.0 |
| Raw fair rule (`p_fair_side`) | 19,578 | 0.51563 | 0.239976 | 0.240720 | +0.309% | 0.00673 | −8.463% | — | — |

- HGB: log loss 0.67503 vs market 0.67385; cal intercept 0.0212 / slope 1.108; fees $726.06; PnL pre −$992.21, post −$1,718.27 on $19,578 capital; one-contract post ROI −8.255%. GLM: log loss 0.67201; Brier skill vs no-vig fair only **+0.068%** (fair Brier 0.239976); raw fair rule beats the ask by 0.309% purely because the ask carries vig. There is no fee-adjusted economic edge in any variant. Both variants logged as **discard** in `research/freebuff_runs/experiment_log.jsonl`.
- **Blind recompute (`blind_recompute.py`, primary canonical HGB p_model, claims=`evals/blind_claims.json`):** 10/10 claims MATCH (exact, diff 0.0); `reproduction_ok = true`; split status **CLEAN** (dates parseable 2024-10-22..2026-12-25; split labels f1/f2/f3_main are not train/test labels, so chronological train/test label check was not applicable; all rows are OOS); `promotion_edge = FAIL` because `brier_skill_vs_market = −0.001527 <= 0`; **result = REPRO_OK_NO_EDGE**, exit 0. Blind was not run on the GLM column because the declared canonical p_model is HGB and the study is not promoted; the GLM frozen evaluation is logged discard.

## 6. Multiple-testing ledger

- **141 ledger rows** = **115 hypothesis tests** + **26 descriptive near-miss diagnostic rows** (excluded from multiplicity, listed for transparency).
- Families: `feature_candidates` 48 tests; `model_oos` 16 tests (4 folds × 2 targets × 2 models); `prior_gap_tests` 6 tests (2 rules × 3 splits); `strategy_rules` 45 tests (9 rules × 5 splits; n<30 cells set p=1.0).
- **Global BH q≤0.05: 17 rows.** Breakdown: 5 prior-gap raw hit-rate differential tests (4 Holm-significant: OOS_hist low-under, F3_main low-under/high-over, F3_all low-under/high-over; F3_main low-under q_BH 0.0118) + 12 Brier residual/model rows: 6 small improvements (HGB near_miss F1/F3/F3_all, GLM near_miss F3_all, candidates r10_std F1 and prior_nm_low F3) and 6 worsening (GLM near_miss F1/F2, HGB side_hit F3/F3_all, GLM side_hit F3_all, candidate rest_days F1). **No strategy or ROI test is BH-significant.**
- **Global Holm q≤0.05: 4 rows** — the 4 prior-gap raw hit-rate differentials (not ROI). **Family BH q≤0.05: 14 rows** (same families as above excluding global-only crossing). All variants tried are counted; the full ledger is `work/multiple_testing_ledger.csv` and `work/results.json`.

## 7. Leakage checks and guardrails

- **Strict prior features:** box rolling features use only dates strictly before the leg ET date; `prior_box_violations = 0`.
- **ET slate-date joins:** F3 `slate_date` converted from UTC to America/New_York ET; leg ET date must equal box game ET date; mismatch vs `game_start_ts` = 0. F3 coverage gate true (18 ET dates, 565,078 matched pregame leg rows, 1,066,998 pregame NBA prop rows, 15,101 tickers); no raw UTC `[:10]` slicing on box JSONs; no single-date combos-only slice.
- **Outcome consistency:** hist `y` consistency 1.0000; 5 F3 outcome mismatches excluded (0.04%); 0 unmatched, 0 DNP, 0 date mismatch.
- **No future data:** F3 refit zero; training max date 2026-04-12; holdout max 2026-12-25; all fitting data ≤ 2026-12-26.
- **No synthetic-ask ROI claims:** hist uses real-vig `consensus_main` with `fair = yes_ask/(yes_ask+no_ask)` (`fair_eq_ask_rate = 0.0`, no `translated_main_fair` zero-vig rows); F3 uses real Kalshi asks/mids; all ROI is taker at real ask with exact Kalshi taker fee `ceil(7·C·P·(1−P)·100)/100` per order.
- **Maker simulator:** not applicable — no maker-priced ROI/EDGE claim was made; all claims are taker at real ask and no EDGE winner exists. If a maker-execution branch is ever pursued, run `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` as required.
- **Compute-plane offload:** full run on Agent37 Tier 2 batch job `a2o2bc7jmu` (4 vCPU / 8 GB, 34.96 s job, ~$0.00244; dry-run worst-case $0.0293). Local Python only: lightweight coverage audit, frozen evaluator, blind recompute, formatting.
- **Disk hygiene:** raw canonical prediction parquet was deleted after `frozen_evaluator.py` and `blind_recompute.py` (both work-root and agent37_out copies); compact eval JSONs, blind claims/result, `results.json`, ledger CSV, calibration CSV, scripts, logs remain; input snapshot copies kept in `work/inputs`; shared input parquets and other studies untouched.
- **No-overwrite guard:** target report and results paths checked with `git ls-files --error-unmatch` (both untracked/absent before write); no git commit or push. No databases opened (derived parquet only); no bets/orders/trading APIs; no live model code edits or running-process interference.

## 8. Limitations and possible next branch

- Half-point NBA player-prop lines only; no whole-number/push lines. F3 holdout is 17 ET dates (Dec 3–25, 2026; 109 games; 5,239 main lines / 13,681 all rungs), not a full season.
- Near-miss rates shifted lower in Dec-2026 F3 (main 26.74%, all 20.44% vs historical 36.92%); the historical market×line near-miss baseline is miscalibrated there, so model near-miss gains partly reflect distribution shift/extreme-rung mix rather than pure per-leg skill.
- Features are prior box score, rest, and line/market only; no injury, lineup, news, pace/matchup, or odds-movement data; no closing-line value or live execution.
- Inverse-conditional ROI from near-miss rows is mechanically 100% hit post-game and cannot be traded; it is reported only to answer the descriptive question.
- No robust positive fee-adjusted strategy survived multiple testing. A future branch would need additional pregame information (injury/lineup/odds movement) or maker execution with fill simulation; on this data the near-miss inversion hypothesis is **NO EDGE**.

## 9. Artifacts and reproducibility

All new files are inside `research/freebuff_runs/`:

- Report: `research/freebuff_runs/FBQ-FS-20261228-0809-0009_near_miss_line_inversion.md`
- Compact results: `research/freebuff_runs/FBQ-FS-20261228-0809-0009_near_miss_line_inversion.json`
- Work dir: `research/freebuff_runs/fbq_fs_20261228_0809_0009_work/`
  - `run_all.py` (main Agent37 analysis; read `AGENT37_INPUT_DIR`, write `AGENT37_OUTPUT_DIR`; smoke-tested then full run), `coverage_audit.py`, `build_compact_results.py`
  - `results.json` (full structured results), `multiple_testing_ledger.csv`, `calibration_summary.csv`, `run_all.log`
  - `evals/eval_hgb.json`, `evals/eval_glm.json`, `evals/blind_claims.json`, `evals/blind_result.json`
  - `coverage_audit.json`, `coverage_audit.log`, `agent37_run.log`, `agent37_out/summary.json`
  - `inputs/` snapshot copies of the 4 derived input parquets (sources: `research/freebuff_runs/fbq795_work/hist_panel.parquet`, `box_compact.parquet`, `f3_panel.parquet`; `research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet`)
- Commands:
  - Full compute: `python3 research/agent37_fleet/agent37_runner.py run-batch --script .../run_all.py --input .../inputs --pip numpy --pip pandas --pip scikit-learn --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir .../agent37_out`
  - Frozen eval: `python3 research/freebuff_runs/fbq667_work/frozen_evaluator.py eval --preds .../oos_canonical_prior_nm_inverse_rows.parquet --study-id FBQ-FS-20261228-0809-0009 --variant-id oos_canonical_r1_prior_nm_hgb --family nba_near_miss_line_inversion --status discard --liquidity taker --stake dollar --bootstrap 2000 --log research/freebuff_runs/experiment_log.jsonl --out .../evals/eval_hgb.json` (and `--col p_model=p_model_glm` for GLM).
  - Blind: `python3 research/freebuff_runs/fbq667_work/blind_recompute.py --preds .../oos_canonical_prior_nm_inverse_rows.parquet --claimed .../evals/blind_claims.json --json`
  - The canonical prediction parquet was deleted after those runs; its SHA-256 is recorded in the two discard rows of `experiment_log.jsonl` (`108317ee5e4372bb18452621951f87918cb90fd4bcb02f5c7724f6707afee17d`).
