# FBQ-908: NHL same-team point-pair lift recomputed on market-implied marginals

**Verdict: NO EDGE (not deployable, not a deployable fix). Confidence: moderate.**
**Parent:** FBQ-884 (NO EDGE; model marginals overconfident 0.406 vs 0.345).
**Run date:** 2026-12-28. Research only: no bets, no RFQs/trading APIs, no DB writes, no live edits, no git push.

## 0. Bottom line (strongest counterargument first)

1. **Strongest counterargument:** the pair-lift hypothesis has real support in places: FBQ-884 found OOS pair lift 1.07-1.19 with its own model marginals; the 2024-25 real-vig season ratio of sums here is 1.17 (game-clustered 95% CI [1.03, 1.31]); the all-dated Dec-2026 Kalshi-mid ratio is 1.36 ([0.85, 1.97]) and the Dec all-dated top2-top6 cell ratio is 2.34 ([1.05, 3.51], p=0.057 before multiplicity). If those were robust and the combos had real joint asks, a pricing edge could exist.
2. **Why the hypothesis fails on market marginals (the main result):** with real-vig consensus marginals over 382 NHL games / 24,204 eligible same-team pairs (2023-24..2026-27 + Oct 2026), the mean per-pair lift is **1.024** and the ratio of sums is **1.041** (game-clustered 95% CI on ratio of sums [0.977, 1.106], p=0.238; ET-date-clustered [0.983, 1.105], p=0.144). Every TOI-rank cell has a CI that includes 1, and no cell survives BH or Holm (min BH q=0.595). The 2024-25 elevation does not persist: the per-season ratio of sums is 0.963 in 2025-26 and 1.011 in 2026-27. FBQ-884's 1.07-1.19 was largely a marginal-bias artifact: its model overpredicted hit rate (0.406 vs 0.345), which inflates observed joint / model-product lift.
3. **Dec-2026 Kalshi real-mid fixed-T-60 test split:** train Dec 3-10, test Dec 11-27 = **166 pairs / 36 games / 8 ET dates**. Test ratio of sums = 0.8564, game-clustered 95% CI [0.4882, 1.1992]; no cell survives BH/Holm (min BH q=0.427). The full-panel point estimate (1.36) is driven by the train half (1.94) and reverses to 0.86 on the frozen test split; the window has only **8 ET dates (<15)**. Pair pricing is **INCONCLUSIVE**: no real joint combo ask exists for arbitrary same-team 2-leg pairs in `kalshi_combo_legs.parquet` or `data/real_kalshi_combos.jsonl`.
4. **Feature discovery:** 12 new candidate pair variables from local PBP/box tables (PP-share/PP-TOI rotation co-exposure, shift count, TOI sum, three-in-four fatigue, travel km, team PDO luck, same-position, home, PP-unit share, points60 form, SOG rate) were walk-forward OOS tested on the historical real-vig pairs (train seasons < test season; 2024-25, 2025-26, 2026-27 OOS; 19,654 OOS pairs, 284 games). None improves OOS Brier vs the market-marginal recalibration base; all BH q >= 0.528 and Holm p >= 0.528 (the only nominal p=0.044, `pair_pos_same`, has a negative dBrier, i.e. worse). The recalibration base itself does not beat the raw independent market product (dBrier -0.00052, CI [-0.00111, +0.00010], p=0.104).
5. **Two next branches:** (i) obtain real RFQ / 2-leg combo joint quotes for same-team NHL point pairs (where joint asks are actually logged) and run a fee-adjusted ROI test on >=15 ET dates; (ii) forward-log a >=15-ET-date Kalshi fixed-T-60 panel with matched box results to test whether the Dec top2-top6 ratio replicates before any pricing use.

## 1. Data verification and guardrails

| Input | Verified content / use |
|---|---|
| `research/freebuff_runs/fs_nhl_work/contracts_lines.parquet` | 6578 real-vig consensus 1+ point lines (median of book no-vig probabilities, line 0.5), 2023-10-10..2026-10-20; seasons 2023-24, 2024-25, 2025-26, 2026-27; 389 games; no synthetic asks / no `translated_main_fair`. |
| `research/freebuff_runs/fs_nhl_work/panel.parquet` | 163,241 skater-game rows (2023-10-10..2026-12-22) with strictly-prior PBP/box features (PP-TOI/share, shifts, TOI, fatigue, travel, PDO, position, home). |
| `research/model_continuous/quote_time_log/log/snap_*.parquet` | 590 snapshot files; 76513 distinct pregame tickers across 24 ET-date proxies (all sports). |
| `research/forward_tracker/results.jsonl` | 33913 finalized yes/no tickers (void/DNP excluded); full F3 join = 33724 tickers over 22 ET dates (2026-12-03..2026-12-27); F3 coverage gate (15+ dates, 23k+ legs) = **True**. |
| Dec-2026 Kalshi `KXNHLPTS` 1+ point panel | 446 finalized tickers at fixed T-60 (`minutes_to_tip >= 60`; 432 reached, remainder earliest snapshot), 16 ET dates; matched pid = 436/446; eligible top-12 prior-TOI legs with prior games >= 5 = 322 over 16 dates / 109 games. |
| Box inputs | `nhl_box_history.parquet` (161,297 rows) + `nhl_box_player_games.parquet` after 2026-12-15 (1,452 rows) -> 163,637 skater-game rows for prior-TOI rank; roster for ticker-name matching. |
| `kalshi_combo_legs.parquet` | 17881 leg rows, 555 combos; 135 with >=2 KXNHLPTS legs, 33 with >=2 1+ point legs, 0 with exactly 2 legs both 1+ point NHLPTS; no joint combo ask column. |
| `data/real_kalshi_combos.jsonl` | 2301 rows; 348 mention >=2 KXNHLPTS legs; 371 match `kalshi_combo_legs` combo tickers; no arbitrary 2-leg same-team joint ask. |

**Guardrails:** real-vig consensus / real Kalshi mids only; no `translated_main_fair` (fair==ask zero-vig) rows used; no synthetic asks; ET slate dates converted with `America/New_York` before joins; exact taker fee `ceil(0.07*p*(1-p)*100)/100` for reference only; spread<=0.05 diagnostics; void/DNP excluded; no Nov 28-29 2026 rows fit (real-vig panel ends 2026-10-20); no maker-ROI claim; no pair-ROI claim without a real combo ask; no DB opened/written; no bets/RFQs/APIs; no secrets.

## 2. Historical real-vig pair lift by TOI-rank cell

Eligible legs: top-12 prior-TOI skaters per team-game with prior games >= 5 and a real-vig 1+ point line. Pairs: same-team same-game, 24,204 pairs over 382 games / 298 ET dates / 4 seasons.

**Overall pooled:** observed joint 0.2250 vs independent product 0.2162; ratio of sums **1.0410** (95% CI game [0.9773, 1.1060], p=0.238; ET-date CI [0.9830, 1.1052]); mean per-pair lift 1.0239.

| TOI-rank cell | Pairs | Games | Obs joint | Indep product | Ratio of sums | 95% CI ratio (game) | Mean lift | 95% CI lift (game) | p | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---|---:|---|---:|---:|---:|
| 1-2 | 346 | 272 | 0.2110 | 0.2165 | 0.9745 | [0.7913, 1.1734] | 0.9446 | [0.7479, 1.1611] | 0.523 | 0.683 | 1.000 |
| 1-3 | 354 | 272 | 0.2768 | 0.2486 | 1.1135 | [0.9383, 1.2937] | 1.0823 | [0.8973, 1.2562] | 0.420 | 0.683 | 1.000 |
| 2-3 | 393 | 293 | 0.2875 | 0.2505 | 1.1477 | [0.9706, 1.3301] | 1.1326 | [0.9582, 1.3266] | 0.170 | 0.595 | 1.000 |
| deep-deep | 7220 | 356 | 0.1892 | 0.1912 | 0.9898 | [0.8912, 1.0943] | 0.9748 | [0.8713, 1.0870] | 0.660 | 0.683 | 1.000 |
| top2-top6 | 2616 | 381 | 0.2370 | 0.2265 | 1.0466 | [0.9421, 1.1492] | 1.0526 | [0.9436, 1.1692] | 0.373 | 0.683 | 1.000 |
| top6-deep | 6010 | 361 | 0.2058 | 0.1963 | 1.0483 | [0.9454, 1.1479] | 1.0216 | [0.9203, 1.1255] | 0.683 | 0.683 | 1.000 |
| top6-top6 | 7265 | 382 | 0.2670 | 0.2503 | 1.0667 | [0.9958, 1.1509] | 1.0593 | [0.9780, 1.1380] | 0.147 | 0.595 | 1.000 |

**Per-season overall (same-team pairs):**

| Season | Pairs | Games | Obs joint | Indep product | Ratio of sums | 95% CI ratio (game) | p |
|---|---:|---:|---:|---:|---:|---|---:|
| 2023-24 | 4550 | 98 | 0.2620 | 0.2510 | 1.0438 | [0.9228, 1.1741] | 0.423 |
| 2024-25 | 4853 | 96 | 0.2675 | 0.2284 | 1.1710 | [1.0274, 1.3125] | 0.013 |
| 2025-26 | 5403 | 92 | 0.2173 | 0.2257 | 0.9628 | [0.8232, 1.0951] | 0.580 |
| 2026-27 | 9398 | 96 | 0.1897 | 0.1876 | 1.0114 | [0.8868, 1.1343] | 0.853 |

OOS sensitivity excluding the 2023-24 burn-in (2024-25..2026-27): ratio of sums 1.041; cell ratios: 1-2 1.066 [0.8302, 1.2973]; 1-3 1.196 [0.9909, 1.4035]; 2-3 1.064 [0.8684, 1.2605]; deep-deep 0.983 [0.8751, 1.1013]; top2-top6 1.019 [0.9078, 1.1428]; top6-deep 1.032 [0.9242, 1.1385]; top6-top6 1.093 [1.0066, 1.1825]. Note top6-top6 OOS CI barely excludes 1 pre-multiplicity and is not adjusted across cells.

**Price-matched placebo (same-team cell vs cross-team pairs matched on independent product +/-0.02, 300 draws):**

| Cell | n selected | Selected ratio | Placebo ratio mean | Placebo 95% CI | p_perm |
|---|---:|---:|---:|---|---:|
| 1-2 | 346 | 0.9745 | 0.8835 | [0.7198, 1.0736] | 0.340 |
| 1-3 | 354 | 1.1135 | 0.8998 | [0.6949, 1.0775] | 0.013 |
| 2-3 | 393 | 1.1477 | 0.8899 | [0.7314, 1.0496] | 0.003 |
| deep-deep | 7220 | 0.9898 | 0.8848 | [0.8376, 0.9261] | 0.003 |
| top2-top6 | 2616 | 1.0466 | 0.8947 | [0.8314, 0.9531] | 0.003 |
| top6-deep | 6010 | 1.0483 | 0.8902 | [0.8418, 0.9463] | 0.003 |
| top6-top6 | 7265 | 1.0667 | 0.9007 | [0.8613, 0.9422] | 0.003 |

## 3. Feature discovery (WF OOS, historical real-vig pairs)

Base model: logistic recalibration on market marginal logits (`logit p_a`, `logit p_b`). Expanding season WF: train seasons < test season; 2023-24 burn-in; OOS test = 2024-25, 2025-26, 2026-27 (19654 pairs / 284 games). Brier: independent market product 0.162674; recalibration base 0.163195; base dBrier vs independent -0.000521 (CI [-0.0011, 0.0001], p=0.104).

| New candidate (pair-level) | OOS dBrier vs base (positive=better) | 95% CI (game) | p | BH q | Holm p |
|---|---:|---|---:|---:|---:|
| `pair_pos_same` | -0.000099 | [-0.0002, -0.0000] | 0.044 | 0.528 | 0.528 |
| `pair_toi_sum` | -0.000158 | [-0.0004, 0.0001] | 0.156 | 0.677 | 1.000 |
| `pair_pp_toi_sum` | -0.000084 | [-0.0002, 0.0000] | 0.224 | 0.677 | 1.000 |
| `pair_home` | -0.000050 | [-0.0002, 0.0001] | 0.348 | 0.677 | 1.000 |
| `pair_pp_unit_share_sum` | -0.000088 | [-0.0003, 0.0001] | 0.380 | 0.677 | 1.000 |
| `pair_points60_sum` | -0.000101 | [-0.0003, 0.0001] | 0.392 | 0.677 | 1.000 |
| `pair_shifts_sum` | -0.000136 | [-0.0005, 0.0003] | 0.460 | 0.677 | 1.000 |
| `pair_pp_share_sum` | -0.000088 | [-0.0003, 0.0001] | 0.504 | 0.677 | 1.000 |
| `pair_pdo10` | -0.000103 | [-0.0004, 0.0002] | 0.508 | 0.677 | 1.000 |
| `pair_three_in_four` | -0.000134 | [-0.0006, 0.0003] | 0.596 | 0.715 | 1.000 |
| `pair_travel_km` | +0.000098 | [-0.0007, 0.0009] | 0.828 | 0.880 | 1.000 |
| `pair_sog_rate_sum` | -0.000004 | [-0.0000, 0.0000] | 0.880 | 0.880 | 1.000 |

**Result:** none of the 12 new candidates passes BH q <= 0.05 or Holm p <= 0.05; the only nominally significant one (`pair_pos_same`, p=0.044) has a negative dBrier (worse). The recalibration base does not beat the raw independent market product. No feature is promoted.

## 4. Dec-2026 Kalshi real-mid pair lift (fixed split)

Fixed marginals: Kalshi `mid` at the last pregame snapshot with `minutes_to_tip >= 60` (fallback earliest snapshot for 14 tickers). Finalized 1+ point panel: 446 legs / 16 ET dates; pid matched 436/446; eligible top-12 prior-TOI legs = 322 legs; pairs = 280 over 66 games / 15 dates. Train 2026-12-03..2026-12-10; test 2026-12-11..2026-12-27 (8 ET dates); zero game overlap.

| Split | Pairs | Games | Dates | Obs joint | Indep (mid product) | Ratio of sums | 95% CI ratio (game) | p | 95% CI ratio (ET date) | p_date |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|---:|
| all | 280 | 66 | 15 | 0.2036 | 0.1493 | 1.3634 | [0.8460, 1.9715] | 0.180 | [0.7964, 1.9071] | 0.230 |
| train | 114 | 30 | 7 | 0.3333 | 0.1721 | 1.9366 | [0.9802, 2.8562] | 0.060 | n/a | n/a |
| test | 166 | 36 | 8 | 0.1145 | 0.1336 | 0.8564 | [0.4882, 1.1992] | 0.384 | [0.3423, 1.1612] | 0.404 |

**By TOI-rank cell — all finalized dates:**

| Cell | Pairs | Games | Obs joint | Indep | Ratio of sums | 95% CI ratio (game) | p | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| 1-2 | 4 | 4 | 0.0000 | 0.0995 | 0.0000 | n/a | n/a | n/a | n/a |
| 1-3 | 3 | 3 | 0.0000 | 0.1974 | 0.0000 | n/a | n/a | n/a | n/a |
| 2-3 | 4 | 4 | 0.5000 | 0.2187 | 2.2859 | n/a | n/a | n/a | n/a |
| deep-deep | 100 | 36 | 0.0900 | 0.1046 | 0.8605 | [0.3516, 1.3684] | 0.470 | 0.627 | 0.940 |
| top2-top6 | 30 | 21 | 0.4000 | 0.1710 | 2.3394 | [1.0473, 3.5072] | 0.057 | 0.227 | 0.227 |
| top6-deep | 78 | 37 | 0.1923 | 0.1223 | 1.5723 | [0.5942, 2.6621] | 0.157 | 0.313 | 0.470 |
| top6-top6 | 61 | 30 | 0.3115 | 0.2428 | 1.2827 | [0.7587, 1.8857] | 0.670 | 0.670 | 0.940 |

**By TOI-rank cell — frozen test split (Dec 11-27, 8 ET dates):**

| Cell | Pairs | Games | Obs joint | Indep | Ratio of sums | 95% CI ratio (game) | p | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| 1-2 | 3 | 3 | 0.0000 | 0.1084 | 0.0000 | n/a | n/a | n/a | n/a |
| 1-3 | 2 | 2 | 0.0000 | 0.1895 | 0.0000 | n/a | n/a | n/a | n/a |
| 2-3 | 1 | 1 | 0.0000 | 0.2168 | 0.0000 | n/a | n/a | n/a | n/a |
| deep-deep | 66 | 22 | 0.0606 | 0.0986 | 0.6149 | [0.1672, 1.1554] | 0.320 | 0.427 | 0.827 |
| top2-top6 | 18 | 13 | 0.3889 | 0.1886 | 2.0622 | [0.3590, 3.5199] | 0.260 | 0.427 | 0.827 |
| top6-deep | 42 | 19 | 0.0714 | 0.1071 | 0.6670 | [0.0000, 1.5237] | 0.737 | 0.737 | 0.827 |
| top6-top6 | 34 | 16 | 0.1471 | 0.2020 | 0.7281 | [0.0000, 1.0571] | 0.207 | 0.427 | 0.827 |

Small cells (<10 pairs or <5 games) are marked insufficient and excluded from p/BH/Holm. No cell survives BH/Holm in either the full panel or the test split.

**Dec price-matched placebo (cross-team pairs matched on independent mid product +/-0.02, 300 draws; cells with n>=10):**

| Split | Cell | n | Selected ratio | Placebo ratio mean | Placebo 95% CI | p_perm |
|---|---|---:|---:|---:|---|---:|
| all | deep-deep | 100 | 0.8605 | 1.3884 | [0.7756, 2.0401] | 0.080 |
| all | top2-top6 | 30 | 2.3394 | 1.0838 | [0.2482, 1.9431] | 0.020 |
| all | top6-deep | 78 | 1.5723 | 1.2976 | [0.6463, 1.8810] | 0.433 |
| all | top6-top6 | 61 | 1.2827 | 1.0642 | [0.5927, 1.5157] | 0.380 |
| test | deep-deep | 66 | 0.6149 | 1.3585 | [0.6219, 2.1958] | 0.033 |
| test | top2-top6 | 18 | 2.0622 | 0.8777 | [0.0000, 2.0125] | 0.053 |
| test | top6-deep | 42 | 0.6670 | 1.3785 | [0.6538, 2.4756] | 0.120 |
| test | top6-top6 | 34 | 0.7281 | 1.3303 | [0.5666, 2.1058] | 0.087 |

**Leg-level calibration (matched finalized legs, mid at fixed T-60):** n=436, mean mid 0.3652 vs hit rate 0.3830; Brier mid 0.2089; log-loss mid 0.6073; spread<=0.05 fraction 0.993.

**Pair joint calibration on Dec test:** Brier(p_indep) 0.0889; Brier with historical lift 0.0891; dBrier (indep - hist adjusted) -0.00020 (CI [-0.0011, 0.0007], p=0.600). The independent market product is already calibrated on the Dec test pairs; a constant historical lift does not improve it.

## 5. Implied fair 2-leg combo vs real combo asks

- `kalshi_combo_legs.parquet` has 555 combos; 135 contain >=2 KXNHLPTS legs; 33 contain >=2 1+ point legs; 45 (combo, game) groups have >=2 same-game 1+ point legs; **0** combos have exactly 2 legs both 1+ point NHLPTS. The file has **no joint combo ask price column** (only per-leg `side_ask`, and `--` for many legs; columns: ticker, leg_idx, market_ticker, sport, side, series, outcome, side_ask, model_p, cal_p, placement_p_alt, builder_model_floor, graded_at).
- `data/real_kalshi_combos.jsonl`: 2301 rows; 348 mention >=2 KXNHLPTS legs (mostly multi-leg soft alt-stack RFQs); 371 match `kalshi_combo_legs` combo tickers; no real 2-leg same-team joint ask.
- Dec test pairs with both leg spreads <=0.05: 165/166; median independent mid product 0.0945; median historical-lift-adjusted 0.0984; median leg-ask product 0.0992. These are **diagnostic only**: no real joint combo ask exists, so pair pricing is **INCONCLUSIVE** and no pair ROI is claimed.

## 6. Guardrail / pass-fail checklist

- EDGE gate: **FAIL** — historical market-marginal lift CI includes 1 ([0.9773, 1.1060]); Dec test window has 8 ET dates (<15); no real combo joint ask so no fee-adjusted ROI proof; no cell survives BH/Holm; the market-marginal independent product is not beaten on OOS Brier by recalibration or any candidate.
- DEPLOYABLE FIX: not claimed (no calibration/process win; recalibration dBrier vs independent is negative and CI includes 0).
- Price-matched placebo: historical same-team cell ratios exceed cross-team placebo ratios (~0.88-0.90) but absolute same-team lift CIs include 1 and BH/Holm fail (the placebo reflects negative cross-team dependence, not a deployable edge); on Dec test cells placebo CIs are wide and no cell shows a consistent placebo-beating lift (all-dated top2-top6 p=0.020 but test-split p=0.053, n=18; test deep-deep selected ratio 0.61 is below placebo 1.36, p=0.033).
- RFQ/combo audit: 33 combos with >=2 1+ NHLPTS legs, 45 same-game groups, 0 real 2-leg 1+ NHLPTS combos, no joint ask -> pair pricing **INCONCLUSIVE**.
- Maker claim: none; `maker_fill_simulator.py` exists = True, `fbq404_work/shadow_sim.parquet` exists = True; **no maker-ROI claim is made** (so no maker sim was required).
- Synthetic asks / `translated_main_fair`: not used. No DB opened or written. Nov 28-29 2026 not used in fitting.
- Files: `fbq908_corr_nhl_pair_lift_with_market_implied_marginals.{py,json,md}`; no `_preds.csv` kept (verdict not EDGE/DEPLOYABLE FIX); no intermediate dumps retained; no existing tracked report overwritten; shared inputs untouched.

