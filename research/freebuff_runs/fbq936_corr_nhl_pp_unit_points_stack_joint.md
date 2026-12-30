# FBQ-936: NHL same-PP-unit skater points pairs vs same-line pairs - joint lift and pricing

**Verdict: INCONCLUSIVE (not deployable, not a deployable fix). Confidence: moderate.**
**Parent:** FBQ-908 (NO EDGE; same-team pair lift on market marginals 1.041, CI includes 1).
**Run date:** 2026-12-28. Research only: no bets, no RFQs/trading APIs, no DB writes, no live edits, no git push.

## 0. Bottom line (strongest counterargument first)

1. **Strongest counterargument:** same-PP-unit pairs share power-play goal opportunity, so joint lift could exceed same-line pairs and potentially clear the RFQ tax. In data the PP1 co-members lift ratio 1.148 (game CI [1.047, 1.250]) vs same-line EV ratio 1.086. But no real joint combo ask exists for arbitrary same-team 2-leg NHL point pairs, so any lift cannot be converted into a fee-adjusted ROI proof, and the Dec-2026 test window has only 8 ET dates (<15).
2. **Main result (market-implied marginals, real-vig consensus):** over 382 games / 24204 eligible same-team pairs (298 ET dates, seasons 2023-24, 2024-25, 2025-26, 2026-27), the pooled ratio of sums is **1.0410** (game-clustered 95% CI [0.9721, 1.1052], p=0.206; ET-date CI [0.9767, 1.0998], p=0.216), mean per-pair lift 1.0239. Across the four pair-type cells, the PP1 co-members cell is the only one that survives BH/Holm (BH q=0.010, Holm p=0.010); same-line EV BH q=0.070.
3. **PP-unit vs same-line:** PP1 co-members ratio 1.1483 (game CI [1.0467, 1.2502]); same-line EV ratio 1.0860; direct PP1-minus-same-line difference +0.0622 (game CI [-0.0402, 0.1655], p=0.252; ET-date CI [-0.0653, 0.1816], p=0.346). Per-season PP1 ratio is 1.220 / 1.190 / 0.859 / 1.305 for 2023-24..2026-27 (2025-26 reverses); the PP-unit elevation is measured against the strictly-prior PP-TOI rank proxy and does not establish a pricing edge without a real joint ask.
4. **Dec-2026 Kalshi real-mid fixed-T-60 test split:** train Dec 3-10, test Dec 11-27 = 166 pairs / 36 games / 8 ET dates. Test ratio of sums = 0.8564, game-clustered 95% CI [0.5008, 1.2145]. The window has only 8 ET dates (<15). Pair pricing is **INCONCLUSIVE**: no real joint combo ask exists for arbitrary same-team 2-leg pairs in `kalshi_combo_legs.parquet` or `data/real_kalshi_combos.jsonl`.
5. **Feature discovery:** 8 new candidate pair variables from local PBP/box panel (PP-unit co-membership, min prior PP TOI, min prior PP rank, same EV forward-line tier, min EV TOI, team PP-goal luck, penalties drawn, opponent PP goals against) were walk-forward OOS tested on the historical real-vig pairs (train seasons < test season; 2024-25, 2025-26, 2026-27 OOS; 19654 OOS pairs, 284 games). None improves OOS Brier vs the market-marginal recalibration base after BH/Holm (see section 3).
6. **Two next branches:** (i) obtain real RFQ / 2-leg combo joint quotes with logged joint asks for same-PP-unit NHL point pairs and run a fee-adjusted ROI test on >=15 ET dates; (ii) forward-log a >=15-ET-date Kalshi fixed-T-60 panel with matched box results, and if full-season shift-level PP-unit overlays become available, re-test true PP-unit co-membership rather than the prior-PP-TOI rank proxy.

## 1. Data verification and guardrails

| Input | Verified content / use |
|---|---|
| `research/freebuff_runs/fs_nhl_work/contracts_lines.parquet` | 6578 real-vig consensus 1+ point lines (median of book no-vig probabilities, line 0.5), 2023-10-10..2026-10-20; seasons 2023-24, 2024-25, 2025-26, 2026-27; 389 games; no synthetic asks / no `translated_main_fair`. |
| `research/freebuff_runs/fs_nhl_work/panel.parquet` | 163,241 full-roster skater-game rows (2023-10-10..2026-12-22) with strictly-prior PBP/box features (PP-TOI/share, shifts, TOI, fatigue, travel, PDO, position, home, team PP goals, penalties drawn). Verified 18 skaters per team-game; `pp_toi_prior` non-null 163,238/163,241. |
| `research/model_continuous/quote_time_log/log/snap_*.parquet` | 600 snapshot files; 77338 distinct pregame tickers across 25 ET-date proxies (all sports). |
| `research/forward_tracker/results.jsonl` | 33913 finalized yes/no tickers (void/DNP excluded); full F3 join = 33724 tickers over 22 ET dates (2026-12-03..2026-12-27); F3 coverage gate (15+ dates, 23k+ legs) = **True**. |
| Dec-2026 Kalshi `KXNHLPTS` 1+ point panel | 446 finalized tickers at fixed T-60 (`minutes_to_tip >= 60`; 432 reached, remainder earliest snapshot), 16 ET dates; matched pid = 436/446; PP rank matched = 435; eligible top-12 prior-TOI legs with prior games >= 5 = 322 over 16 dates / 109 games. |
| Box inputs | `nhl_box_history.parquet` (161,297 rows) + `nhl_box_player_games.parquet` after 2026-12-15 -> prior-TOI rank and Dec-2026 player matching. Raw box JSON `data/raw/nhl_box/*.json` verified: has powerPlayGoals/toi/shifts, no explicit PP-unit field; `/research/feature_mart/pbp/nhl_shifts.parquet` covers only 2026-03-28..29 (21 games). |
| `kalshi_combo_legs.parquet` | 17881 leg rows, 555 combos; 135 with >=2 KXNHLPTS legs, 33 with >=2 1+ point legs, 0 with exactly 2 legs both 1+ point NHLPTS; no joint combo ask column. |
| `data/real_kalshi_combos.jsonl` | 2472 rows; 348 mention >=2 KXNHLPTS legs; 371 match `kalshi_combo_legs` combo tickers; no arbitrary 2-leg same-team joint ask. |

**PP-unit co-membership identification (verified):** raw box JSON has no explicit PP-unit field, and PBP shifts cover only 2 dates. PP-unit co-membership therefore uses the strictly-prior PP-TOI rank proxy (same as FBQ-288/385/582): per team-game, rank all skaters by `pp_toi_prior`; PP1 = top-3, PP2 = ranks 4-6. Same-line pairs are both forwards in the same 3-forward prior EV-TOI tier (`ev_toi = toi_prior - pp_toi_prior`). Pair types are disjoint by priority: `pp1_co` -> `pp2_co` -> `same_line_ev` -> `other_teammate`.

**Guardrails:** real-vig consensus / real Kalshi mids only; no `translated_main_fair` (fair==ask zero-vig) rows used; no synthetic asks; ET slate dates converted with `America/New_York` before joins; exact taker fee `ceil(0.07*p*(1-p)*100)/100` for reference only; spread<=0.05 diagnostics; void/DNP excluded; no Nov 28-29 2026 rows fit (real-vig panel ends 2026-10-20); no maker-ROI claim; no pair-ROI claim without a real combo ask; no DB opened/written; no bets/RFQs/APIs; no secrets.

## 2. Historical real-vig pair lift by pair type

Eligible legs: top-12 prior-TOI skaters per team-game with prior games >= 5 and a real-vig 1+ point line. Pairs: same-team same-game, 24204 pairs over 382 games / 298 ET dates / 4 seasons.

**Overall pooled:** observed joint 0.2250 vs independent product 0.2162; ratio of sums **1.0410** (95% CI game [0.9721, 1.1052], p=0.206; ET-date CI [0.9767, 1.0998]); mean per-pair lift 1.0239.

| Pair type | Pairs | Games | Dates | Obs joint | Indep product | Ratio of sums | 95% CI ratio (game) | p | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| other_teammate | 18311 | 382 | 298 | 0.2075 | 0.2026 | 1.0244 | [0.9527, 1.0963] | 0.468 | 0.565 | 0.935 |
| pp1_co | 1834 | 381 | 297 | 0.3626 | 0.3158 | 1.1483 | [1.0467, 1.2502] | 0.003 | 0.010 | 0.010 |
| pp2_co | 1683 | 381 | 297 | 0.2258 | 0.2315 | 0.9752 | [0.8764, 1.0759] | 0.565 | 0.565 | 0.935 |
| same_line_ev | 2376 | 380 | 296 | 0.2534 | 0.2333 | 1.0860 | [1.0022, 1.1802] | 0.035 | 0.070 | 0.105 |

**OOS sensitivity excluding 2023-24 burn-in (2024-25..2026-27):**

| Pair type | Pairs | Games | Ratio of sums | 95% CI ratio (game) | p |
|---|---:|---:|---:|---|---:|
| other_teammate | 15131 | 284 | 1.0237 | [0.9459, 1.1088] | 0.515 |
| pp1_co | 1383 | 284 | 1.1242 | [1.0084, 1.2362] | 0.040 |
| pp2_co | 1273 | 284 | 0.9942 | [0.8879, 1.1139] | 0.892 |
| same_line_ev | 1867 | 283 | 1.0999 | [0.9846, 1.2117] | 0.075 |

**Per-season overall (same-team pairs):**

| Season | Pairs | Games | Obs joint | Indep product | Ratio of sums | 95% CI ratio (game) | p |
|---|---:|---:|---:|---:|---:|---|---:|
| 2023-24 | 4550 | 98 | 0.2620 | 0.2510 | 1.0438 | [0.9309, 1.1684] | 0.497 |
| 2024-25 | 4853 | 96 | 0.2675 | 0.2284 | 1.1710 | [1.0335, 1.3098] | 0.017 |
| 2025-26 | 5403 | 92 | 0.2173 | 0.2257 | 0.9628 | [0.8449, 1.1024] | 0.673 |
| 2026-27 | 9398 | 96 | 0.1897 | 0.1876 | 1.0114 | [0.8930, 1.1450] | 0.790 |

**Per-season by pair type (WF descriptive; cells with n>=10, games>=5):**

| Season | Pair type | Pairs | Games | Ratio of sums | 95% CI ratio (game) | p |
|---|---|---:|---:|---:|---|---:|
| 2023-24 | other_teammate | 3180 | 98 | 1.0269 | [0.9144, 1.1667] | 0.604 |
| 2023-24 | pp1_co | 451 | 97 | 1.2201 | [1.0071, 1.4156] | 0.044 |
| 2023-24 | pp2_co | 410 | 97 | 0.9200 | [0.7233, 1.1193] | 0.412 |
| 2023-24 | same_line_ev | 509 | 97 | 1.0418 | [0.8785, 1.2217] | 0.620 |
| 2024-25 | other_teammate | 3440 | 96 | 1.1506 | [1.0137, 1.3072] | 0.040 |
| 2024-25 | pp1_co | 472 | 96 | 1.1901 | [1.0181, 1.3644] | 0.036 |
| 2024-25 | pp2_co | 404 | 96 | 1.1080 | [0.8900, 1.3107] | 0.296 |
| 2024-25 | same_line_ev | 537 | 95 | 1.3120 | [1.0882, 1.5280] | 0.012 |
| 2025-26 | other_teammate | 3964 | 92 | 0.9757 | [0.8551, 1.1206] | 0.760 |
| 2025-26 | pp1_co | 437 | 92 | 0.8595 | [0.7044, 1.0160] | 0.096 |
| 2025-26 | pp2_co | 439 | 92 | 0.9338 | [0.7613, 1.1129] | 0.432 |
| 2025-26 | same_line_ev | 563 | 92 | 1.0101 | [0.8315, 1.2026] | 0.996 |
| 2026-27 | other_teammate | 7727 | 96 | 0.9845 | [0.8654, 1.1101] | 0.748 |
| 2026-27 | pp1_co | 474 | 96 | 1.3051 | [1.1109, 1.5313] | 0.004 |
| 2026-27 | pp2_co | 430 | 96 | 0.9487 | [0.7318, 1.1529] | 0.620 |
| 2026-27 | same_line_ev | 767 | 96 | 1.0039 | [0.8438, 1.1643] | 0.944 |

**Price-matched placebo (pair type vs cross-team pairs matched on independent product +/-0.02, 300 draws):**

| Pair type | n selected | Selected ratio | Placebo ratio mean | Placebo 95% CI | p_perm |
|---|---:|---:|---:|---|---:|
| other_teammate | 18311 | 1.0244 | 0.8913 | [0.8667, 0.9184] | 0.003 |
| pp1_co | 1834 | 1.1483 | 0.9026 | [0.8294, 0.9660] | 0.003 |
| pp2_co | 1683 | 0.9752 | 0.9057 | [0.8259, 0.9899] | 0.093 |
| same_line_ev | 2376 | 1.0860 | 0.8998 | [0.8350, 0.9698] | 0.003 |

## 3. Feature discovery (WF OOS, historical real-vig pairs)

Base model: logistic recalibration on market marginal logits (`logit p_a`, `logit p_b`). Expanding season WF: train seasons < test season; 2023-24 burn-in; OOS test = 2024-25, 2025-26, 2026-27 (19654 pairs / 284 games). Brier: independent market product 0.162674; recalibration base 0.163195; base dBrier vs independent -0.000521 (CI [-0.0012, 0.0002], p=0.112).

| New candidate (pair-level) | OOS dBrier vs base (positive=better) | 95% CI (game) | p | BH q | Holm p |
|---|---:|---|---:|---:|---:|
| `pair_ev_toi_min` | -0.000108 | [-0.0003, 0.0000] | 0.148 | 0.852 | 1.000 |
| `pair_opp_ppg_against` | -0.000032 | [-0.0001, 0.0001] | 0.416 | 0.852 | 1.000 |
| `pair_pens_drawn` | -0.000113 | [-0.0005, 0.0002] | 0.532 | 0.852 | 1.000 |
| `pair_same_pp_unit` | -0.000015 | [-0.0001, 0.0000] | 0.596 | 0.852 | 1.000 |
| `pair_same_line_ev` | +0.000013 | [-0.0000, 0.0001] | 0.596 | 0.852 | 1.000 |
| `pair_pp_rank_min` | -0.000010 | [-0.0001, 0.0000] | 0.748 | 0.852 | 1.000 |
| `pair_pp_goal_luck` | -0.000014 | [-0.0001, 0.0001] | 0.796 | 0.852 | 1.000 |
| `pair_pp_toi_min` | +0.000010 | [-0.0002, 0.0002] | 0.852 | 0.852 | 1.000 |

**Result:** 0 of 8 new candidates pass BH q <= 0.05 (Holm p <= 0.05 similarly); see table. No feature is promoted.

## 4. Dec-2026 Kalshi real-mid pair lift (fixed split)

Fixed marginals: Kalshi `mid` at the last pregame snapshot with `minutes_to_tip >= 60` (fallback earliest snapshot for 14 tickers). Finalized 1+ point panel: 446 legs / 16 ET dates; pid matched 436/446; eligible top-12 prior-TOI legs = 322 legs; pairs = 280 over 66 games / 15 dates. Train 2026-12-03..2026-12-10; test 2026-12-11..2026-12-27 (8 ET dates); zero game overlap.

| Split | Pairs | Games | Dates | Obs joint | Indep (mid product) | Ratio of sums | 95% CI ratio (game) | p | 95% CI ratio (ET date) | p_date |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|---:|
| all | 280 | 66 | 15 | 0.2036 | 0.1493 | 1.3634 | [0.8824, 1.9223] | 0.138 | [0.8329, 1.9226] | 0.200 |
| train | 114 | 30 | 7 | 0.3333 | 0.1721 | 1.9366 | [1.0062, 2.9309] | 0.050 | n/a | n/a |
| test | 166 | 36 | 8 | 0.1145 | 0.1336 | 0.8564 | [0.5008, 1.2145] | 0.430 | [0.3460, 1.1690] | 0.432 |

**By pair type — all finalized dates:**

| Pair type | Pairs | Games | Obs joint | Indep | Ratio of sums | 95% CI ratio (game) | p | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| other_teammate | 259 | 65 | 0.1737 | 0.1263 | 1.3756 | [0.7120, 2.0617] | 0.280 | 0.280 | 0.280 |
| pp1_co | 14 | 12 | 0.7857 | 0.5596 | 1.4042 | [1.0061, 1.7496] | 0.045 | 0.090 | 0.090 |
| same_line_ev | 7 | 7 | 0.1429 | 0.1800 | 0.7938 | n/a | n/a | n/a | n/a |

**By pair type — frozen test split (Dec 11-27, 8 ET dates):**

| Pair type | Pairs | Games | Obs joint | Indep | Ratio of sums | 95% CI ratio (game) | p | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| other_teammate | 154 | 35 | 0.0844 | 0.1138 | 0.7419 | [0.3235, 1.1742] | 0.105 | 0.105 | 0.105 |
| pp1_co | 8 | 6 | 0.7500 | 0.5317 | 1.4106 | n/a | n/a | n/a | n/a |
| same_line_ev | 4 | 4 | 0.0000 | 0.1019 | 0.0000 | n/a | n/a | n/a | n/a |

Small cells (<10 pairs or <5 games) are marked insufficient and excluded from p/BH/Holm.

**Dec price-matched placebo (cross-team pairs matched on independent mid product +/-0.02, 300 draws; cells with n>=10):**

| Split | Pair type | n | Selected ratio | Placebo ratio mean | Placebo 95% CI | p_perm |
|---|---|---:|---:|---:|---|---:|
| all | other_teammate | 259 | 1.3756 | 1.3477 | [0.9939, 1.6962] | 0.900 |
| all | pp1_co | 14 | 1.4042 | 0.3982 | [0.0000, 1.0293] | 0.003 |
| test | other_teammate | 154 | 0.7419 | 1.3768 | [0.9141, 1.8565] | 0.007 |

**Leg-level calibration (matched finalized legs, mid at fixed T-60):** n=322, mean mid 0.3808 vs hit rate 0.4099; Brier mid 0.2092; log-loss mid 0.6081; spread<=0.05 fraction 0.991.

**Pair joint calibration on Dec test:** Brier(p_indep) 0.0889; Brier with historical lift 0.0880; dBrier (indep - hist adjusted) +0.00094 (CI [-0.0021, 0.0042], p=0.600).

## 5. Implied fair 2-leg combo vs real combo asks

- `kalshi_combo_legs.parquet` has 555 combos; 135 contain >=2 KXNHLPTS legs; 33 contain >=2 1+ point legs; 45 (combo, game) groups have >=2 same-game 1+ point legs; **0** combos have exactly 2 legs both 1+ point NHLPTS. The file has **no joint combo ask price column** (columns: ticker, leg_idx, market_ticker, sport, side, series, outcome, side_ask, model_p, cal_p, placement_p_alt, builder_model_floor, graded_at).
- `data/real_kalshi_combos.jsonl`: 2472 rows; 348 mention >=2 KXNHLPTS legs; 371 match `kalshi_combo_legs` combo tickers; no real 2-leg same-team joint ask.
- Dec test pairs with both leg spreads <=0.05: 165/166; PP1 co-members test pairs = 8; median independent mid product 0.0945; median historical-lift-adjusted 0.0984; median leg-ask product 0.0992. These are **diagnostic only**: no real joint combo ask exists, so pair pricing is **INCONCLUSIVE** and no pair ROI is claimed.

## 6. Guardrail / pass-fail checklist

- EDGE gate: **FAIL/INCONCLUSIVE** — no real combo joint ask so no fee-adjusted ROI proof; Dec test window has 8 ET dates (<15). The pooled historical CI includes 1 ([0.9721, 1.1052]) and the PP1-vs-same-line difference CI includes 0 (p=0.252); PP1 co-members alone is elevated (ratio 1.1483, CI [1.0467, 1.2502], BH q=0.010, Holm p=0.010) but reverses in 2025-26 (0.859) and cannot be priced; no candidate beats market on OOS Brier.
- DEPLOYABLE FIX: not claimed (no calibration/process win; recalibration dBrier vs independent is negative and CI includes 0).
- Price-matched placebo: see tables in sections 2 and 4; same-PP-unit cells do not consistently beat the price-matched cross-team placebo after BH/Holm.
- RFQ/combo audit: 33 combos with >=2 1+ NHLPTS legs, 0 two-leg 1+ NHLPTS combos, no joint ask -> pair pricing **INCONCLUSIVE**.
- Maker claim: none; `maker_fill_simulator.py` exists = True, `fbq404_work/shadow_sim.parquet` exists = True; **no maker-ROI claim is made** (so no maker sim was required).
- Synthetic asks / `translated_main_fair`: not used. No DB opened or written. Nov 28-29 2026 not used in fitting.
- Files: `fbq936_corr_nhl_pp_unit_points_stack_joint.{py,json,md}`; no `_preds.csv` kept (verdict not EDGE/DEPLOYABLE FIX); no intermediate dumps retained; no existing tracked report overwritten; shared inputs untouched.

