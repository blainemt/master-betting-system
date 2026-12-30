# DISC-013: Calibration-first vs accuracy-first model selection, multi-season walk-forward scored on real Kalshi asks

**Verdict: NO EDGE** — Calibration-first selection does not beat accuracy-first selection on post-fee ROI at real Kalshi asks. On the pooled 2026-27 real-ask season the paired difference (calibration-first minus accuracy-first) is **+0.71 pp**, game-clustered 95% CI **[−0.92 pp, +2.37 pp]**, p = 0.426, BH q = 1.00; after a 1c RFQ haircut the difference is **+0.66 pp**, CI **[−0.95 pp, +2.30 pp]**. The CI includes 0 (kill criterion met), both strategies lose money after Kalshi taker fees and after the 1c haircut, and calibration-first takes **zero** NCAAB real-ask bets (its selected raw market anchor has no positive post-fee edge). Log-loss-first selection is identical to accuracy-first in both sports (difference exactly 0). No live models, recorders, or production files were touched; no bets were placed.

Source: `research/discovery/2026-12-29_discovery.md`; paper https://arxiv.org/abs/2303.06021; harness reference https://github.com/georgedouzas/sports-betting. Study date: 2026-12-29.

## Scope and hard-rule compliance

- Research only. No bets, trading API, recorder, live model, refresh loop, watchdog, port 8787, or running process was touched. No credential file was read. No git commit/push. All new files are in `research/freebuff_runs/`.
- Databases: `data/odds_hist.db` was opened only read-only (`file:data/odds_hist.db?mode=ro`) for a schema/coverage check; all modeling inputs are read-only derived parquet files. No DB was written, updated, vacuumed, or checkpointed.
- Inputs (read-only): `research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_legs.parquet` (historical NBA/NCAAB), `fs_parlay_forward_legs.parquet` (2026-27 real `kalshi_ask`), and `research/model_continuous/quote_time_log/log/snap_*.parquet` + `research/forward_tracker/results.jsonl` for the F3 coverage audit. `frozen_evaluator.py` was imported unedited.
- Compute offload: all candidate fitting (LightGBM GBDT, Platt/base-shrink fits), walk-forward selection, frozen_evaluator scoring, and clustered bootstraps ran on Agent37 Tier 2 (`agent37_runner.py run-batch`, 8 GB, 4 vCPU, 57 s, succeeded). Local Python was limited to compact input preparation and the streaming F3 coverage audit.
- Guardrail 1 (no synthetic-ask ROI claims): zero-vig `translated_main_fair` rows were **not used anywhere**. Historical ROI uses real-vig asks only: NBA `consensus_main` (`ask > fair` on 100% of rows) and NCAAB `book_game_contract` (`ask > fair` on 100% of rows). Both are labelled real-vig book/consensus proxies, not recorded Kalshi asks; ROI/EDGE claims are gated on the 2026-27 recorded `kalshi_ask` season. No maker ROI/EDGE claim is made.
- Guardrail 2 (ET slate dates / full F3 coverage): the F3 audit derived `slate_date` from UTC `game_start_utc` via `America/New_York` (no raw UTC date slicing) and covered **23 ET dates, 66,432 selected legs, 33,338 tickers** (2026-12-03 to 2026-12-28; NBA 33,858 / NCAAB 27,042 / NHL 5,532) — clears the 15-date / 23k-leg gate. The scoring panel's forward dates are ET slate dates and exclude 2026-11-28 and 2026-11-29.
- Guardrail 3 (maker adverse selection): not triggered — no maker-priced claim, so `maker_fill_simulator.py` was not run.
- No Nov 28-29 fitting or scoring: 184 forward rows on those dates were excluded; historical fitting seasons are 2023-24, 2024-25, 2025-26 only.

## 1. Data and coverage

### 1.1 Recorded real Kalshi asks — Dec-2026 F3 audit

Source: 608 `quote_time_log/log/snap_*.parquet` files, one selected pregame quote per (ticker, side) nearest 60 min before tip, `ask_valid`, `bid > 0`, `0 < ask < 1`, spread ≤ 0.05, joined to finalized `results.jsonl` yes/no outcomes, ET slate dates.

| Metric | Value |
|---|---:|
| Quote files scanned / raw rows | 608 / 3,513,148 |
| Selected real-ask leg rows | 66,432 |
| Unique Kalshi tickers | 33,338 |
| ET slate dates | 23 (2026-12-03 → 2026-12-28) |
| Rows: NBA / NCAAB / NHL | 33,858 / 27,042 / 5,532 |
| Dates: NBA / NCAAB / NHL | 20 / 20 / 17 |
| Mean ask / mean hit | 0.5081 / 0.4988 |

### 1.2 Modeling panels

| Panel / season | Source | Rows | Games | Dates | Mean ask | Hit | Notes |
|---|---|---:|---:|---:|---:|---:|---|
| NBA 2023-24 | `consensus_main` | 49,424 | 423 | 153 | 0.5345 | 0.500 | real-vig proxy |
| NBA 2024-25 | `consensus_main` | 50,512 | 439 | 162 | 0.5342 | 0.500 | real-vig proxy |
| NBA 2025-26 | `consensus_main` | 47,950 | 435 | 161 | 0.5341 | 0.500 | real-vig proxy |
| **NBA 2026-27** | **`kalshi_ask`** | **7,230** | **78** | **13** | **0.8337** | **0.8210** | **real asks, Dec 1–16** |
| NCAAB 2024-25 | `book_game_contract` | 34,342 | 5,763 | 151 | 0.5258 | 0.500 | real-vig proxy |
| NCAAB 2025-26 | `book_game_contract` | 33,944 | 5,748 | 147 | 0.5254 | 0.500 | real-vig proxy |
| **NCAAB 2026-27** | **`kalshi_ask`** | **50,135** | **1,695** | **43** | **0.7587** | **0.7447** | **real asks, Nov 1–Dec 16** |

Notes: the 2026-27 scoring panel is the recorded `kalshi_ask` panel (pooled 57,365 rows, 1,773 games, **43 ET dates**; NBA alone has 13 dates after ask/outcome validity filters, NCAAB 43 dates; the study-level `n_days >= 14` gate is met by the pooled real-ask panel and by the 23-date F3 audit). Historical `consensus_main`/`book_game_contract` rows are real-vig asks used only as multi-season proxies, never as Kalshi asks. NBA historical `f_p_model` is absent, so production model comparison is reported where present (NCAAB historical and both sports forward).

## 2. Method

- **Candidate models** (fitted per sport on prior seasons only; fixed pre-declared hyperparameters, no test tuning):
  1. `market_anchor` — p = de-vig market fair.
  2. `market_platt` — logistic recalibration `logit(p) = a + b·logit(fair)` fit by log-loss.
  3. `market_base_shrink` — `(1−w)·fair + w·base_rate(market, side)`, w chosen on training log-loss.
  4. `residual_gbdt` — LightGBM binary with `init_score = logit(fair)` and features available in both panels: logit(fair), side, line, alt distance, |logit(fair)|, market code (150 trees, lr 0.05, 15 leaves, min child 100, subsample/colsample 0.8, L2 1.0). Target encodings were tested and excluded because they overfit/leak on NCAAB unique keys.
  5. `residual_gbdt_platt` — Platt calibration of candidate 4, fit on inner GroupKFold-by-game OOF predictions of the training seasons only.
  - `prod_model` — recorded production probability `f_p_model`, included as a selectable candidate only where present in trailing seasons (NCAAB) and always reported as the production baseline where present.
- **Strict walk-forward**: for each sport and test season S with ≥1 prior season, all candidate fits use seasons < S only. Trailing selection metrics use only seasons < S (walk-forward OOS; the earliest season uses within-season GroupKFold-by-gid CV because no earlier season exists). Test seasons: NBA 2024-25 (train 2023-24), NBA 2025-26 (2023-26), NBA 2026-27 (2023-26), NCAAB 2025-26 (2024-25), NCAAB 2026-27 (2024-25, 2025-26).
- **Selection rules**: accuracy-first = argmin trailing Brier; calibration-first = argmin trailing ECE (10 equal-width bins); log-loss-first = argmin trailing log-loss (secondary calibration criterion).
- **Take rule (primary, pre-registered)**: take the side when `p_model > ask + one-contract taker fee` (positive expected post-fee edge per contract; fee = `ceil(0.07·ask·(1−ask)·100)/100`). Sensitivities: `p_model > ask` (pre-fee edge) and `p_model > ask + fee + 0.02`.
- **Scoring**: taken legs scored with `frozen_evaluator.evaluate` (harness `frozen_evaluator/1.0.1`): exact Kalshi taker fee, flat $1 stake, game-clustered bootstrap, B = 1,000; 1c RFQ haircut adds 0.01 to ask cost on the same taken set.
- **Paired difference**: calibration-first minus accuracy-first ROI where each strategy bets its own taken legs; game-clustered bootstrap over the shared game universe (B = 1,000, seed 20261229), percentile 95% CI and two-sided bootstrap p. BH and Holm applied across (a) primary real-ask sport tests (NBA, NCAAB, pooled) and (b) the expanded season×sport×rule family.
- **Production baseline**: recorded production probability `f_p_model` on the same rows/take rule; context from prior studies is the `cap95`/`parlay_calib_v1` production calibration map.

## 3. Selection results (trailing-window, prior seasons only)

| Sport | Test season | Trailing n | Accuracy-first (Brier) | Calibration-first (ECE) | Log-loss-first |
|---|---|---:|---|---|---|
| NBA | 2024-25 | 49,424 | `market_platt` (0.244836) | `residual_gbdt_platt` (ECE 0.002106) | `market_platt` |
| NBA | 2025-26 | 99,936 | `market_platt` (0.244763) | `residual_gbdt_platt` (ECE 0.000976) | `market_platt` |
| NBA | 2026-27 | 147,886 | `market_platt` (0.244951) | `residual_gbdt_platt` (ECE 0.001127) | `market_platt` |
| NCAAB | 2025-26 | 34,342 | `market_platt` (0.225796) | `market_platt` (ECE 0.003113) | `market_platt` |
| NCAAB | 2026-27 | 68,286 | `market_platt` (0.226281) | `market_anchor` (ECE 0.003782) | `market_platt` |

Calibration-first and accuracy-first disagree in 3 of 5 season blocks. In NBA, calibration-first picks the calibrated residual GBDT (lower ECE but slightly worse Brier and log-loss); in NCAAB 2026-27 it picks the raw market anchor (lower trailing ECE but worse log-loss and essentially tied Brier).

## 4. Held-out test results — real Kalshi asks (2026-27)

Primary take rule: `p_model > ask + taker fee`; flat $1, exact Kalshi taker fee, game-clustered 95% CI.

| Sport / rule | Selected model | Taken legs | Hit | Post-fee ROI | Game-clustered 95% CI | After fee + 1c |
|---|---|---:|---:|---:|---|---:|
| NBA accuracy-first | `market_platt` | 6,819 | 0.8268 | −3.13% | [−4.12%, −2.08%] | −4.21% |
| NBA calibration-first | `residual_gbdt_platt` | 2,393 | 0.7768 | −2.53% | [−4.01%, −0.85%] | −3.66% |
| NBA log-loss-first | `market_platt` | 6,819 | 0.8268 | −3.13% | [−4.12%, −2.08%] | −4.21% |
| NBA production baseline | `prod_model` | 200 | 0.7700 | +2.19% | [−6.94%, +11.21%] | +0.86% |
| NCAAB accuracy-first | `market_platt` | 28,867 | 0.8382 | −3.27% | [−4.06%, −2.36%] | −4.35% |
| NCAAB calibration-first | `market_anchor` | 0 | — | — (no post-fee edge) | — | — |
| NCAAB log-loss-first | `market_platt` | 28,867 | 0.8382 | −3.27% | [−4.06%, −2.36%] | −4.35% |
| NCAAB production baseline | `prod_model` | 18,851 | 0.6190 | −4.85% | [−7.45%, −2.16%] | −6.43% |
| **Pooled accuracy-first** | per-sport | **35,686** | 0.8360 | **−3.24%** | **[−3.87%, −2.53%]** | **−4.32%** |
| **Pooled calibration-first** | per-sport | **2,393** | 0.7768 | **−2.53%** | **[−4.01%, −0.85%]** | **−3.66%** |
| Pooled log-loss-first | per-sport | 35,686 | 0.8360 | −3.24% | [−3.87%, −2.53%] | −4.32% |
| Pooled production baseline | `prod_model` | 19,051 | 0.6205 | −4.78% | [−7.39%, −2.14%] | −6.35% |

Pooled real-ask coverage: 57,365 legs, 1,773 games, 43 ET dates (NBA 13 dates, NCAAB 43 dates). The production baseline's NBA +2.19% rests on only 200 legs / 78 games and its CI includes 0; pooled and NCAAB production baseline CIs exclude 0 on the negative side.

### Paired ROI difference (calibration-first minus accuracy-first, real asks)

| Contrast | Cal ROI | Acc ROI | Difference | Game-clustered 95% CI | p (two-sided) |
|---|---:|---:|---:|---|---:|
| NBA post-fee (primary) | −2.53% | −3.13% | **+0.60 pp** | [−0.79, +1.94] pp | 0.370 |
| NBA post-fee + 1c haircut | −3.66% | −4.21% | +0.55 pp | [−0.82, +1.89] pp | 0.400 |
| NBA pre-fee-edge sensitivity | −2.85% | −3.04% | +0.20 pp | [−0.42, +1.23] pp (pre-fee) | 0.192 (pre-fee) |
| NCAAB post-fee (primary) | no bets | −3.27% | undefined (cal takes 0 legs) | — | — |
| **Pooled post-fee (primary)** | **−2.53%** | **−3.24%** | **+0.71 pp** | **[−0.92, +2.37] pp** | **0.426** |
| Pooled post-fee + 1c haircut | −3.66% | −4.32% | +0.66 pp | [−0.95, +2.30] pp | 0.448 |
| Pooled pre-fee-edge sensitivity | −2.85% | −3.67% | +0.81 pp | [−0.48, +2.05] pp | 0.228 |
| Pooled log-loss-first vs accuracy-first | −3.24% | −3.24% | 0.00 pp | [0, 0] | 1.000 |

Multiple testing: primary real-ask family (NBA, pooled) BH q = 0.426, Holm p = 0.740; expanded family of 8 season×sport×rule tests BH q = 1.00 and Holm p = 1.00 for every contrast.

## 5. Held-out test results — historical real-vig proxy seasons

| Sport / season / rule | Selected model | Taken legs | Dates | Post-fee ROI | Game-clustered 95% CI | After fee + 1c |
|---|---|---:|---:|---:|---|---:|
| NBA 2024-25 accuracy-first | `market_platt` | 0 | — | — | — | — |
| NBA 2024-25 calibration-first | `residual_gbdt_platt` | 1,014 | 156 | −5.03% | [−10.83%, +1.30%] | −6.85% |
| NBA 2025-26 accuracy-first | `market_platt` | 0 | — | — | — | — |
| NBA 2025-26 calibration-first | `residual_gbdt_platt` | 226 | 118 | −0.76% | [−12.48%, +10.43%] | −2.46% |
| NCAAB 2025-26 accuracy-first | `market_platt` | 3 | — | insufficient (<50) | — | — |
| NCAAB 2025-26 calibration-first | `market_platt` | 3 | — | insufficient (<50) | — | — |
| NCAAB 2025-26 production baseline | `prod_model` | 11,821 | 146 | −10.63% | [−12.58%, −8.79%] | −12.34% |

In the historical proxy seasons, accuracy-first (`market_platt`) finds no positive post-fee edge against the vigged asks (0 taken legs) for NBA, whereas calibration-first (`residual_gbdt_platt`) takes speculative legs that lose after fee in both NBA proxy seasons. Paired differences are undefined (one side has zero taken legs), which is itself a failure of the calibration-first rule to deliver better post-fee ROI.

## 6. Kill criterion and verdict

- Primary test (pooled 2026-27 real Kalshi asks, post-fee): paired difference **+0.71 pp**, game-clustered 95% CI **[−0.92, +2.37] pp** includes 0; BH q = 1.00. **Kill criterion met.**
- Calibration-first does not deliver a positive post-fee ROI in either sport (NBA −2.53%, CI excludes 0 on the negative side; NCAAB takes 0 legs). Pooled post-fee ROI is negative (−2.53%) and remains negative after the 1c RFQ haircut (−3.66%).
- Accuracy-first is also negative after fees in both sports (−3.13% NBA, −3.27% NCAAB); log-loss-first is identical to accuracy-first.
- Production baseline is negative pooled (−4.78%, CI [−7.39%, −2.14%]) and in NCAAB (−4.85%); its NBA +2.19% is based on 200 legs and its CI includes 0.
- No candidate, selection rule, or baseline survives fee/RFQ haircut with a positive clustered lower bound. **Verdict: NO EDGE.** No deployable fix is supported, and no production model should be changed on this evidence.

## 7. Limitations

- Only the 2026-27 season has recorded real Kalshi asks at the leg level for NBA and NCAAB; historical seasons use real-vig book/consensus asks as proxies (no zero-vig `translated_main_fair` rows used). NCAAB historical main-line contracts sit near a 0.50 fair, so historical NCAAB ROI evidence is weak and the active signal is in the real-ask 2026-27 season.
- NBA real-ask forward coverage has 13 dates (Dec 1–16) after validity filters, below the 14-date per-sport target; the pooled real-ask panel has 43 dates and the independent F3 audit has 23 dates / 66,432 legs, meeting the study-level gate.
- The residual GBDT uses only features available in both the historical and forward panels (market anchor, side, line, alt distance, market). The richer fbq001/fbq004 pregame feature sets are not present in the forward real-ask panel, so this tests calibration-first vs accuracy-first selection on a common, auditable candidate set rather than a full-feature production GBDT.
- No maker-priced claim is made; maker adverse-selection simulation (FBQ-400) was not triggered.

## 8. Artifacts

- Report: `research/freebuff_runs/disc013_calibration_first_model_selection_real_a.md`
- Compact results: `research/freebuff_runs/disc013_work/disc013_results.json`
- F3 coverage audit: `research/freebuff_runs/disc013_work/f3_coverage.json`
- Scripts: `research/freebuff_runs/disc013_work/disc013_analysis.py`, `research/freebuff_runs/disc013_work/f3_coverage_audit.py`
- No intermediate raw prediction CSV/parquet dumps were retained; compact input panels and Agent37 sandbox outputs were removed after the run.
