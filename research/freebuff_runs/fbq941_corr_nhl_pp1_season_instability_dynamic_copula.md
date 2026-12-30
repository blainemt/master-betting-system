# FBQ-941: Why did NHL same-PP1 dependence reverse in 2025-26? Dynamic hierarchical copula with season-specific shrinkage

**Verdict: NO EDGE (pricing INCONCLUSIVE: no logged real 2-leg same-team joint combo ask). Confidence: moderate.**
**Parent:** FBQ-936 (NHL same-PP-unit pairs INCONCLUSIVE; PP1 co-members ratio 1.1483 overall, 0.859 in 2025-26).
**Run date:** 2026-12-29. Research only: no bets, no RFQs/trading APIs, no DB writes, no live edits, no git push.

## 0. Bottom line (strongest counterargument first)

1. **Strongest counterargument:** same-PP1 pairs share power-play ice time, so the 2025-26 raw reversal (0.859) could be a genuine dependence regime shift that a dynamic, hierarchical copula learns online; also the market may already price it and fees/spread may exceed any remaining advantage. The data do not support that: after season-level marginal recalibration the 2025-26 ratio returns to 1.09-1.19 (other seasons 1.19-1.31), and the preregistered dynamic-vs-static-pairtype Brier contrast is +0.00179 with game CI [-0.0019, 0.0053] and ET-date CI [-0.0021, 0.0056] (fails both CI gates; per-season signs are inconsistent: -0.00475 / +0.01030 / +0.00046 for 2024-25 / 2025-26 / 2026-27).
2. **Decomposition:** the 2025-26 reversal is primarily a **marginal-calibration artifact**, not a dependence reversal. PP1 legs' real-vig market marginals over-predicted the actual hit rate by -0.0756 in 2025-26 (P=0.5643 vs hit=0.4888) versus -0.0039 (2023-24), -0.0042 (2024-25) and +0.0222 (2026-27). All eligible legs also over-predicted by -0.0427 in 2025-26. Season-level marginal recalibration moves the 2025-26 PP1 ratio from raw 0.8595 to 1.0905 (calibrated on all legs), 1.1433 (calibrated on PP1 legs) or 1.1896 (simple hit/fair scaling), recovering ~61-87% of the gap to the other-season mean 1.2384. Actual dependence attenuated modestly (within-pair Pearson r 0.176 in 2025-26 vs 0.24-0.28 other seasons; residual r 0.187 vs 0.24-0.29) but did not reverse.
3. **Membership-proxy changes, sample concentration and league PP opportunity do not explain it:** alternative PP1 proxies (top-3 by pp_share_prior, 96.0% overlap; pp_share>=0.30 threshold) show the same 2025-26 dip (0.901 and 0.953). The 2025-26 PP1 sample is 437 pairs / 92 games / 156 players / 30 teams; top game carries 1.6% of independent-mass and leave-one-game/player-out ratios stay 0.84-0.89, so it is not one game or star. League PP opportunity is stable (avg prior PP TOI 1.486 in 2025-26 vs 1.440/1.554/1.476; avg pens drawn 3.39 vs 3.35/4.03/3.48; avg ppg_for 0.672 vs 0.660/0.724/0.679).
4. **Dynamic hierarchical copula test:** over 1,383 OOS pp1_co pairs / 284 games / 202 ET dates (folds 2024-25, 2025-26, 2026-27), Brier: IND_PROD 0.22632, FROZEN_STATIC_GAUSS 0.22556, STATIC_POOLED_EXPANDING 0.22628, PAIR_TYPE_STATIC 0.22674, DYNAMIC_HIER 0.22495, DYNAMIC_NO_SHRINK 0.22775. Dynamic hierarchical is nominally lowest but not significantly different from pair-type static (primary contrast fails game and ET-date clustered 95% CIs; BH q=0.865, Holm p=1.000 in the 4-contrast family) and log-loss improvement +0.00398 has game CI [-0.0045, 0.0118].
5. **Feature discovery:** 7 new candidate pair variables from the verified local PBP/box panel (PP TOI sum, PP TOI gap, PP share gap, min total TOI, EV TOI gap, min prior PP share, team PP concentration) were walk-forward OOS tested on 19,654 historical pairs / 284 games. None improves OOS Brier vs the logistic recalibration base after BH/Holm (min BH q=0.462, min Holm p=1.000); 0 of 7 promoted.
6. **Dec-2026 F3 canonical Design B (secondary):** global F3 coverage audit PASS (33,724 joined tickers / 22 ET dates 2026-12-03..2026-12-27 from quote_time_log x finalized results). KXNHLPTS 1+ point fixed-T60 finalized panel = 446 tickers / 16 ET dates, 436 pid-matched, 322 eligible legs, 280 pairs / 66 games / 15 dates; pp1_co = 14 pairs / 12 games. Design B rolling-origin test folds contain only 10 pp1_co pairs across 7 dates (<50 bets, <15 dates): cell flagged insufficient, no ROI proof possible.
7. **Two next branches:** (i) Obtain logged real 2-leg same-team NHL points joint combo/RFQ asks for >=15 ET dates and run a fee-adjusted ROI test on PP1 pairs; without a real joint ask, EDGE cannot be proven. (ii) Build a full-season shift-level PP-unit overlays dataset (local PBP shifts cover only 2 dates) and re-test true on-ice PP1 co-membership rather than the strictly-prior PP-TOI rank proxy; also test continuous-rho / regime-switching copulas with more seasons.

## 1. Data verification, preregistration and guardrails

**Preregistration:** written to `fbq941_work/preregistration.json` before any copula fitting/scoring. Primary test = DYNAMIC_HIER vs PAIR_TYPE_STATIC on pp1_co pairs pooled over historical WF folds 2024-25..2026-27 (dBrier > 0 with both game- and ET-date-clustered 95% CI lower bounds > 0 and log-loss improvement same direction).

| Input | Verified content / use |
|---|---|
| `research/freebuff_runs/fs_nhl_work/contracts_lines.parquet` | real-vig consensus 1+ point lines (median of book no-vig probabilities), 2023-10-10..2026-10-20; seasons 2023-24..2026-27; 382 games in eligible pairs; no `translated_main_fair` / synthetic asks. |
| `research/freebuff_runs/fs_nhl_work/panel.parquet` | 163,241 full-roster skater-game rows with strictly-prior PBP/box features (PP TOI/share, TOI, shifts, penalties drawn, team PP goals, etc.); used for PP1 rank proxy and new feature candidates. |
| `research/feature_mart/pbp/nhl_*.parquet` | Audited: `nhl_player_opportunity.parquet` covers only 2026-03-28..29 (21 games, 768 rows); `nhl_shifts.parquet` covers 2 dates. Too small for historical WF; limitation reported, not substituted with synthetic data. |
| `research/model_continuous/quote_time_log/log/snap_*.parquet` + `research/forward_tracker/results.jsonl` | 602 snapshot files; global F3 join = 33,724 finalized yes/no tickers / 22 ET dates (2026-12-03..2026-12-27), gate PASS. Dec KXNHLPTS fixed-T60 1+ point finalized = 446 tickers / 16 ET dates. |
| `research/agent37_fleet/jobs/afl5_inputs/nhl_box_history.parquet` + `research/runpod_gpu/batch19_build/data/nhl_box_player_games.parquet` | Box TOI/roster for Dec-2026 player matching and strictly-prior TOI rank. |
| `research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet` | 17,881 leg rows, 555 combos; 33 combos with >=2 1+ point KXNHLPTS legs; **0** two-leg 1+ point combos; no joint combo ask price column. |
| `data/real_kalshi_combos.jsonl` | Read-only audit: 2492 rows; 348 mention >=2 KXNHLPTS legs; no logged 2-leg same-team joint ask for arbitrary same-PP1 pairs. Never modified. |

**PP1 proxy:** raw box JSON has no explicit PP-unit field and local PBP shifts cover only 2 dates; PP1 = top-3 skaters per team-game by strictly-prior `pp_toi_prior`, PP2 = ranks 4-6; same-line = both forwards in same 3-forward prior EV-TOI tier. All features use only information available before the prediction. Alternative proxies (top-3 by prior PP share; pp_share>=0.30) are tested for proxy sensitivity.

**Guardrails:** real-vig consensus / real Kalshi mids and asks only; `translated_main_fair` rows used = 0; no synthetic asks; ET slate dates converted with `America/New_York` before joins; exact taker fee `ceil(0.07*p*(1-p)*100)/100` for break-even diagnostics only; spread<=0.05 tracked; void/DNP excluded via finalized results; no Nov 28-29 2026 rows fit (real-vig panel ends 2026-10-20, Dec panel starts 12-03); no SQLite opened/written; no bets/RFQs/order APIs; no maker-ROI claim made (maker_fill_simulator.py exists = True, shadow_sim.parquet exists = True, shadow_quotes.db bytes = 0); no intermediate dumps retained; no tracked report overwritten.

## 2. Decomposition of the 2025-26 PP1 reversal

**PP1 pair ratio of sums by season (market real-vig marginals):**

| Season | Pairs | Games | Dates | Obs joint | Indep product | Ratio | 95% CI game | p game | 95% CI ET date | p date |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|---:|
| 2023-24 | 451 | 97 | 95 | 0.3925 | 0.3217 | 1.2201 | [1.0255, 1.4252] | 0.028 | [1.0199, 1.4348] | 0.028 |
| 2024-25 | 472 | 96 | 96 | 0.3686 | 0.3098 | 1.1901 | [1.0107, 1.3826] | 0.032 | [1.0063, 1.3742] | 0.040 |
| 2025-26 | 437 | 92 | 92 | 0.2723 | 0.3168 | 0.8595 | [0.6913, 1.0443] | 0.134 | [0.6949, 1.0332] | 0.132 |
| 2026-27 | 474 | 96 | 14 | 0.4114 | 0.3152 | 1.3051 | [1.1317, 1.5127] | 0.001 | [1.0709, 1.5586] | 0.006 |

**Leg marginal calibration by season:**

| Season | All legs n | Mean fair | Hit rate | Hit-fair | PP1 legs n | PP1 mean fair | PP1 hit rate | PP1 hit-fair |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2023-24 | 1399 | 0.5041 | 0.4889 | -0.0152 | 507 | 0.5720 | 0.5680 | -0.0039 |
| 2024-25 | 1434 | 0.4813 | 0.4854 | +0.0041 | 518 | 0.5583 | 0.5541 | -0.0042 |
| 2025-26 | 1468 | 0.4786 | 0.4360 | -0.0427 | 489 | 0.5643 | 0.4888 | -0.0756 |
| 2026-27 | 1963 | 0.4364 | 0.4193 | -0.0171 | 519 | 0.5597 | 0.5819 | 0.0222 |

**Marginal-corrected PP1 ratios and dependence measures (descriptive same-season calibration):**

| Season | Raw ratio | Cal all legs | Cal PP1 legs | Scaled ratio | Pearson outcome r | Residual r | Descriptive copula rho (market marginals) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2023-24 | 1.2201 | 1.3500 | 1.2236 | 1.1766 | 0.2462 | 0.2537 | 0.4187 |
| 2024-25 | 1.1901 | 1.2292 | 1.2078 | 1.1912 | 0.2434 | 0.2429 | 0.4187 |
| 2025-26 | 0.8595 | 1.0905 | 1.1433 | 1.1896 | 0.1755 | 0.1869 | -0.2714 |
| 2026-27 | 1.3051 | 1.2701 | 1.2063 | 1.1957 | 0.2846 | 0.2857 | 0.6191 |

**2025-26 sample concentration:** 437 pairs / 92 games / 156 players / 30 teams; top game independent-mass share 0.0163, top-5 share 0.0787, Herfindahl 0.01203; games with >=1 joint hit 64/92, max pairs per game 6; leave-one-game-out ratios 0.852, 0.866, 0.866; leave-one-player-out ratios 0.886, 0.886, 0.835, 0.865, 0.857.

**Alternative PP1 proxies (ratio by season):**

| Proxy | Overlap with primary | 2023-24 | 2024-25 | 2025-26 | 2026-27 |
|---|---:|---:|---:|---:|---:|
| pp_share_prior | 0.9603 | 1.1547 | 1.1734 | 0.9008 | 1.1319 |
| pp_unit_share_prior | 0.9603 | 1.1547 | 1.1734 | 0.9008 | 1.1319 |
| threshold_pp_share_ge_0.30 | n/a | 1.0597 | 1.1636 | 0.9526 | 1.1017 |

**League PP opportunity / PP1 composition by season:**

| Season | Avg prior PP TOI | Avg prior PP share | Avg pens drawn | Avg ppg_for | Avg opp ppg_against | Pair avg pp TOI | Pair avg pens drawn | Pair avg ppg_for |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2023-24 | 1.556 | 0.2822 | 4.034 | 0.724 | 0.765 | 2.941 | 4.032 | 0.687 |
| 2024-25 | 1.440 | 0.2764 | 3.350 | 0.660 | 0.660 | 2.754 | 3.390 | 0.646 |
| 2025-26 | 1.486 | 0.2751 | 3.390 | 0.672 | 0.672 | 2.938 | 3.328 | 0.660 |
| 2026-27 | 1.476 | 0.2752 | 3.479 | 0.679 | 0.672 | 3.054 | 3.492 | 0.676 |

**Attribution summary:** The 2025-26 sign reversal is mainly a marginal-calibration artifact: PP1 leg market marginals over-predicted the actual hit rate by -0.0756 in 2025-26 (vs -0.004/-0.004/+0.022 in other seasons). Recalibrating season-level marginals moves the 2025-26 PP1 ratio from 0.8595 to 1.09-1.19. Actual dependence attenuated modestly (Pearson r 0.176 vs 0.24-0.28) but did not reverse. Proxy choice, sample concentration, and league PP opportunity changes do not explain the reversal.

## 3. Dynamic hierarchical copula vs baselines (historical WF)

Preregistered primary test: DYNAMIC_HIER vs PAIR_TYPE_STATIC on pp1_co pooled OOS (n=1383 pairs, 284 games, 202 ET dates). **PASS = False.**

**OOS pp1_co metrics by model:**

| Model | Brier | Log-loss | Mean pred |
|---|---:|---:|---:|
| IND_PROD | 0.226322 | 0.645365 | 0.3139 |
| FROZEN_STATIC_GAUSS | 0.225556 | 0.643487 | 0.3257 |
| STATIC_POOLED_EXPANDING | 0.226279 | 0.645054 | 0.3313 |
| PAIR_TYPE_STATIC | 0.226737 | 0.645841 | 0.3670 |
| DYNAMIC_HIER | 0.224948 | 0.641862 | 0.3382 |
| DYNAMIC_NO_SHRINK | 0.227748 | 0.648233 | 0.3341 |

**Declared contrasts (dBrier = baseline Brier - alternative Brier; positive = alternative better):**

| Contrast | Mean dBrier | 95% CI game | p game | 95% CI ET date | p date | p_cons | BH q | Holm p |
|---|---:|---|---:|---|---:|---:|---:|---:|
| dynamic_minus_pairtype_static | +0.001789 | [-0.0019, 0.0053] | 0.350 | [-0.0021, 0.0056] | 0.360 | 0.360 | 0.865 | 1.000 |
| dynamic_minus_frozen_static | +0.000608 | [-0.0024, 0.0036] | 0.660 | [-0.0029, 0.0042] | 0.762 | 0.762 | 0.865 | 1.000 |
| dynamic_minus_ind | +0.001374 | [-0.0019, 0.0048] | 0.410 | [-0.0026, 0.0055] | 0.505 | 0.505 | 0.865 | 1.000 |
| pairtype_static_minus_ind | -0.000415 | [-0.0039, 0.0035] | 0.857 | [-0.0043, 0.0034] | 0.865 | 0.865 | 0.865 | 1.000 |

**Per-season pp1_co Brier by model:**

| Season | n | IND_PROD | FROZEN_STATIC_GAUSS | STATIC_POOLED_EXPANDING | PAIR_TYPE_STATIC | DYNAMIC_HIER | DYNAMIC_NO_SHRINK |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2024-25 | 472 | 0.23046 | 0.22924 | 0.22924 | 0.22722 | 0.23197 | 0.23551 |
| 2025-26 | 437 | 0.19996 | 0.20113 | 0.20342 | 0.20989 | 0.19959 | 0.20063 |
| 2026-27 | 474 | 0.24651 | 0.24441 | 0.24441 | 0.24179 | 0.24133 | 0.24503 |

**Per-season dynamic minus static pair-type dBrier:** 2024-25: -0.00475 (CI [-0.0089, -0.0003], p=0.032), 2025-26: +0.01030 (CI [0.0015, 0.0189], p=0.026), 2026-27: +0.00046 (CI [-0.0030, 0.0041], p=0.870).

**Dynamic rho trace (EWMA half-life 45d, shrink k=30):** 2024-25: rho_frozen=0.078, rho_pairtype_prior(pp1)=0.419, block rho_hier mean=0.345 range [-0.059, 0.720]; 2025-26: rho_frozen=0.078, rho_pairtype_prior(pp1)=0.419, block rho_hier mean=-0.082 range [-0.340, 0.442]; 2026-27: rho_frozen=0.078, rho_pairtype_prior(pp1)=0.195, block rho_hier mean=0.190 range [-0.003, 0.384].

## 4. Feature discovery (WF OOS, historical real-vig pairs)

Base model: logistic recalibration on market marginal logits (`logit p_a`, `logit p_b`). Expanding season WF: train seasons < test season; 2023-24 burn-in; OOS 2024-25..2026-27 (19654 pairs / 284 games). Brier: independent market product 0.162674; recalibration base 0.163195; base dBrier vs independent -0.000521 (CI [-0.0012, 0.0001], p=0.123).

| New candidate | OOS dBrier vs base | 95% CI game | p game | 95% CI date | p date | BH q | Holm p |
|---|---:|---|---:|---|---:|---:|---:|
| `pair_pp_toi_sum` | -0.000084 | [-0.0002, 0.0000] | 0.220 | [-0.0002, 0.0000] | 0.130 | 0.518 | 1.000 |
| `pair_pp_toi_gap` | +0.000231 | [-0.0001, 0.0006] | 0.143 | [-0.0000, 0.0005] | 0.087 | 0.518 | 1.000 |
| `pair_pp_share_gap` | +0.000176 | [-0.0002, 0.0005] | 0.323 | [-0.0002, 0.0005] | 0.317 | 0.518 | 1.000 |
| `pair_toi_min` | -0.000046 | [-0.0001, 0.0000] | 0.370 | [-0.0002, 0.0000] | 0.357 | 0.518 | 1.000 |
| `pair_ev_toi_gap` | -0.000060 | [-0.0002, 0.0001] | 0.327 | [-0.0002, 0.0001] | 0.257 | 0.518 | 1.000 |
| `pair_pp_share_min` | +0.000152 | [-0.0002, 0.0005] | 0.413 | [-0.0002, 0.0006] | 0.470 | 0.548 | 1.000 |
| `pair_team_pp_concentration` | +0.000048 | [-0.0002, 0.0003] | 0.673 | [-0.0002, 0.0003] | 0.673 | 0.673 | 1.000 |

**Result:** 0 of 7 new candidates pass BH q <= 0.05 and Holm p <= 0.05; no feature promoted. Local PBP parquet only covers 2 dates (2 dates / 768 rows), so candidates come from the verified PBP/box-derived panel.

## 5. Dec-2026 F3 canonical Design B check and pricing

Global F3 coverage audit: 33724 joined tickers / 22 ET dates (2026-12-03..2026-12-27); gate pass = True. NHL KXNHLPTS 1+ fixed-T60 panel: 446 tickers / 16 dates; 322 eligible legs; 280 pairs / 66 games / 15 dates; pp1_co = 14 pairs. Design B rolling-origin test folds contain 10 pp1_co pairs over 7 ET dates (cell insufficient).

| Fold | Train range | Test range | Train pairs | Test pairs | Test pp1 | Test games | Test dates | rho_pool | rho_hier | Brier all dynamic |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2026-12-03..2026-12-06 | 2026-12-07..2026-12-13 | 77 | 58 | 4 | 21 | 5 | 0.707 | 0.707 | 0.18142 |
| 2 | 2026-12-03..2026-12-13 | 2026-12-14..2026-12-19 | 135 | 22 | 2 | 8 | 3 | 0.619 | 0.619 | 0.08784 |
| 3 | 2026-12-03..2026-12-19 | 2026-12-21..2026-12-27 | 157 | 123 | 4 | 17 | 3 | 0.522 | 0.522 | 0.09421 |

**Dec Design B OOS all-pair metrics (secondary):** IND_PROD: Brier 0.11651 / logloss 0.39245; PAIR_TYPE_STATIC: Brier 0.11844 / logloss 0.40023; STATIC_POOLED_EXPANDING: Brier 0.11844 / logloss 0.40023; DYNAMIC_HIER: Brier 0.11844 / logloss 0.40023. pp1 cell metrics: IND_PROD: Brier 0.22053 / logloss 0.63296; PAIR_TYPE_STATIC: Brier 0.19391 / logloss 0.57726; STATIC_POOLED_EXPANDING: Brier 0.19391 / logloss 0.57726; DYNAMIC_HIER: Brier 0.19391 / logloss 0.57726.

**Pricing diagnostic on pp1 Design B test pairs:** n=10 / 7 dates; both leg spreads <=0.05 on 10/10; median model joint p 0.6208, median mid product 0.5347, median leg-ask product 0.5438, median break-even joint ask Q* 0.6005, median break-even joint markup vs leg-ask product 1.0806x. **No real joint combo ask exists**; these are diagnostic only and no ROI is claimed.

**Combo/RFQ audit:** `kalshi_combo_legs.parquet`: 555 combos, 33 with >=2 1+ point KXNHLPTS legs, 0 two-leg 1+ point combos; has joint ask column = False. `real_kalshi_combos.jsonl`: 2492 rows, 348 mention >=2 KXNHLPTS legs, 371 match combo tickers; no arbitrary same-team 2-leg joint ask -> pair pricing **INCONCLUSIVE**.

## 6. Guardrail / pass-fail checklist

- EDGE gate: **FAIL** — no real joint combo ask -> no fee-adjusted ROI proof possible; F3 Design B pp1 pair cell has 10 pairs over 7 ET dates (<50 bets, <15 dates); primary dynamic-vs-static-pairtype Brier contrast CI includes 0 (game CI [-0.0019, 0.0053], ET-date CI [-0.0021, 0.0056], BH q=0.865, Holm p=1.000); per-season signs inconsistent; no feature passes BH/Holm; no calibration fix replicated (exploratory online leg calibration OOS dBrier vs market -0.0080, CI [-0.0130, -0.0033]).
- DEPLOYABLE FIX: **not claimed** — decomposition shows a 2025-26 marginal-calibration artifact, not a replicated calibration/process improvement; online recalibration did not improve OOS Brier.
- Price-matched placebo / market pricing: strongest counterargument is that the market already prices PP1 shared-ice-time dependence and fees/spread exceed any residual advantage; our OOS result does not demonstrate a forecast improvement over market marginals/static copula.
- Maker claim: none; no maker-ROI claim made; maker_file_exists=True, shadow_sim_exists=True; no maker sim required because no maker-priced ROI/EDGE claim is made.
- Synthetic asks / `translated_main_fair`: used=0. No SQLite opened or written. Nov 28-29 2026 not used. No bets/RFQs/order APIs. No tracked report overwritten.
- Files: `fbq941_corr_nhl_pp1_season_instability_dynamic_copula.{py,json,md}`; no `_preds.csv` kept (verdict not EDGE/DEPLOYABLE FIX); no intermediate dumps retained; shared inputs untouched.

## 7. Confidence and what would change the verdict

- Confidence: moderate. The decomposition is consistent across calibration methods and robust to concentration/proxy checks; the copula non-improvement is limited by a coarse rho grid, one hierarchical specification and small 2025-26 PP1 cell (437 pairs / 92 games). A real joint quote panel and a full-season PBP shift-level PP-unit overlay would materially sharpen both pricing and true PP1 membership.

