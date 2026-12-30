# FBQ-918: Child of FBQ-916 -- season-by-season replication of fixed-side NHL B2B unders on SOG, points and goalie saves

Run date: 2026-12-28. Research only: no bets, no RFQs/trading APIs, no DB writes, no secrets, no live edits, no git push. All new files are inside `research/freebuff_runs/`.

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; confidence: moderate). **Dec-2026 Kalshi F3: INCONCLUSIVE** (no Kalshi NHL SOG or saves series; KXNHLPTS player-points test has <15 ET dates).

## 0. Bottom line (strongest counterargument first)

1. **Strongest counterargument:** the 916 B2B SOG-under residual replicates in sign in all three OOS seasons but not in ROI, and it does not transfer to points. Pooled OOS SOG B2B under residual is 0.0538 (n=415 bets, 60 ET dates) with post-fee ROI +3.67% (game CI [-4.64%, +12.90%], date CI [-4.10%, +11.63%]), BH q=0.464; season ROI is 2024-25 +8.25% (n=115,24 dates), 2025-26 -1.40% (n=154,28 dates), 2026-27 +5.41% (n=146,8 dates). 2023-24 reference was -12.50%.
2. **Points transfer fails:** applying the frozen rule to skater points gives pooled OOS residual -0.0029 (CI [-0.0814, +0.0742], p=0.560) and post-fee ROI -7.58% (n=257, 53 dates; CI [-20.96%, +5.44%]); no positive B2B residual is present on points.
3. **Goalie saves NOT EVALUABLE:** no real-vig consensus_main goalie-saves market exists in `odds_hist.db` (markets: {'player_points': 170219, 'player_rebounds': 124261, 'player_threes': 117853, 'player_assists': 91091, 'player_reception_yds': 63984, 'player_receptions': 57351, 'player_shots_on_goal': 41796, 'player_rush_yds': 23357}), `sharp_event_odds.parquet`, Kalshi files (NHL series: ['KXNHLGAME', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL']), or `quote_time_log`; only a 5-date single-book Dabble board (Nov 10-14 2026, n=60, B2B rows n=2) exists, so it is an auxiliary diagnostic only.
4. **No model beats the market and Dec-2026 data gaps cap certification:** no historical model beats B1 close after CI/BH/Holm (best pooled B2B model dBrier=0.000208, p=0.339); Kalshi NHL series are ['KXNHLGAME', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL'] (no SOG/saves); Dec-2026 KXNHLPTS real asks/mids cover only 7 test ET dates after box-matched DNP exclusion (<15), so Kalshi F3 is INCONCLUSIVE. Full quote_time_log + results.jsonl F3 coverage gate is True (27 ET dates / 77063 legs; 25 settled dates / 34399 rows).
5. **Why it missed and next branches:** the ~+5pp B2B under residual is smaller than the combined spread + taker fee wedge in most cells, per-season n is small (115-154 SOG bets; 45-111 points bets) and 2026-27 has only 8 B2B ET dates, and points shows no B2B under residual. Next branches: (i) a real Kalshi or other executable NHL SOG/saves market with >=15 ET-date forward panel and live goalie confirmation; (ii) pre-registered B2B x rest-advantage/goalie-workload test on a longer real-vig panel with maker-fill adverse-selection simulation (no maker claim here).

## 1. Data verification and guardrails

| Input | Verified content / use |
|---|---|
| `fs_nhl_contracts_features.parquet` | 14298 total rows; SOG modal 5996 (excluded Nov 28-29 rows=0), points modal 6870 (excluded Nov 28-29 rows=0); seasons SOG {'2023-24': 1549, '2024-25': 1392, '2025-26': 1387, '2026-27': 1668}, points {'2023-24': 1657, '2024-25': 1498, '2025-26': 1537, '2026-27': 2178}. |
| `data/odds_hist.db?mode=ro` (real-vig consensus_main) | Markets present: {'player_points': 170219, 'player_rebounds': 124261, 'player_threes': 117853, 'player_assists': 91091, 'player_reception_yds': 63984, 'player_receptions': 57351, 'player_shots_on_goal': 41796, 'player_rush_yds': 23357}; SOG: 41796 raw / 32430 latest-per-book rows, 7021 player-line rows, matched 5915/5996 (98.65%), nbooks>=2 5648, spread<=0.05 3578; points: 170219 raw / 161602 latest-per-book, 53007 player-line rows, matched 6757/6870 (98.36%), nbooks>=2 6311, spread<=0.05 2153. No `player_goalie_saves` market exists. |
| `nhl_box_history.parquet` + `nhl_box_player_games.parquet` | 161297 + 17712 rows; overlap 15372 player-games, SOG agreement 99.993%, points agreement 100.000%; combined 163637 rows; team-games 9094 (missing box team totals 2). |
| `nhl_games.parquet` | Opponent mapping and ET game dates 2023-10-10..2026-12-26. |
| `quote_time_log` + `results.jsonl` | Full coverage: 598 snapshot files, 3421186 rows, 77063 unique legs, 27 ET dates (2026-12-03..2026-12-29); results 34399 rows, 25 settled ET dates (2026-12-02..2026-12-27); full F3 coverage gate=True. |
| Kalshi Dec-2026 (real asks/mids) | `kalshi_pregame_snapshots` NHL series ['KXNHLGAME', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL']; `quote_time_log` KXNHLPTS tickers 6623, results tickers 2579, quote+results matched 2579, box-matched (DNP excluded) 4904; result vs box outcome agreement 0.999578947368421; no SOG (`KXNHLSOG`) or saves series. |

**Guardrails:** `translated_main_fair` used = 0. Historical prices are real-vig consensus_main from `odds_hist.db` (median per-book de-vig Over prob = B1 close; best executable book ask per side = min implied); Kalshi prices are real pre-tip asks/mids. Exact taker fee `ceil(7*p*(1-p))/100` per $1 contract, spread <= 0.05, nbooks>=2 for historical ROI cells, DNP/void excluded. All UTC timestamps converted to America/New_York ET game dates (`game_date_pt` vs ET mismatch count 0 on KXNHLPTS). Strict chronological season walk-forward with zero game overlap within each fold; no Nov 28-29 fitting; no maker-ROI claim; no DB writes; no secrets/bets/APIs.

## 2. Fixed-side B2B UNDER rule -- season-by-season replication and transfer

Rule (frozen from FBQ-916): for each main-line prop leg, bet UNDER at the real-vig best book ask (`ask_under`, exact taker fee, nbooks>=2, cross-spread<=0.05) when the player's team is on a back-to-back (B2B, second game in two ET calendar dates). Under residual = mean(market_p - y), positive = unders underpriced vs the close. `2023-24` is reference only (no prior training season); `2024-25..2026-27` are OOS walk-forward folds F1-F3 (train seasons strictly earlier).

| Market | Slice | n | dates | games | hit (under) | mean ask | under residual | CI game | p game/date | ROI post-fee | CI game | CI date | p game/date | placebo ROI | p_perm | BH q / Holm |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|---|---|---|---:|---:|---|
| sog | 2023-24 | 118 | 19 | 19 | 0.466 | 0.513 | -0.0307 | [-0.1549, +0.0899] | 0.690 / 0.671 | -12.50% | [-34.30%, +11.45%] | [-33.86%, +8.28%] | 0.850 / 0.870 | +0.89% | 0.958 | 1.000 / 1.000 |
| sog | 2024-25 | 115 | 24 | 24 | 0.565 | 0.502 | +0.0794 | [-0.0220, +0.1741] | 0.056 / 0.049 | +8.25% | [-10.05%, +27.42%] | [-8.64%, +26.68%] | 0.215 / 0.185 | -4.04% | 0.052 | 0.920 / 1.000 |
| sog | 2025-26 | 154 | 28 | 28 | 0.519 | 0.507 | +0.0266 | [-0.0527, +0.1062] | 0.259 / 0.248 | -1.40% | [-16.79%, +13.88%] | [-15.92%, +13.53%] | 0.575 / 0.579 | +0.68% | 0.573 | 1.000 / 1.000 |
| sog | 2026-27 | 146 | 8 | 23 | 0.568 | 0.519 | +0.0623 | [-0.0162, +0.1352] | 0.053 / 0.001 | +5.41% | [-9.78%, +19.41%] | [-0.77%, +12.67%] | 0.234 / 0.048 | -2.27% | 0.154 | 0.920 / 1.000 |
| sog | pooled_oos_24_27 | 415 | 60 | 75 | 0.549 | 0.510 | +0.0538 | [+0.0059, +0.1011] | 0.013 / 0.009 | +3.67% | [-4.64%, +12.90%] | [-4.10%, +11.63%] | 0.203 / 0.170 | -2.89% | 0.078 | 0.464 / 1.000 |
| sog | pooled_all_23_27 | 533 | 79 | 94 | 0.531 | 0.511 | +0.0351 | [-0.0124, +0.0796] | 0.068 / 0.052 | +0.08% | [-9.18%, +8.80%] | [-8.11%, +7.90%] | 0.488 / 0.502 | -1.97% | 0.321 | 0.955 / 1.000 |
| points | 2023-24 | 71 | 19 | 19 | 0.535 | 0.521 | +0.0326 | [-0.1134, +0.1632] | 0.319 / 0.360 | -1.02% | [-27.74%, +25.90%] | [-26.28%, +24.15%] | 0.532 / 0.536 | -0.89% | 0.483 | 1.000 / 1.000 |
| points | 2024-25 | 101 | 22 | 22 | 0.455 | 0.548 | -0.0679 | [-0.1994, +0.0864] | 0.837 / 0.833 | -19.85% | [-44.90%, +3.53%] | [-45.39%, +4.60%] | 0.951 / 0.944 | -5.86% | 0.960 | 1.000 / 1.000 |
| points | 2025-26 | 45 | 23 | 23 | 0.578 | 0.560 | +0.0391 | [-0.0921, +0.1572] | 0.278 / 0.275 | -0.44% | [-21.70%, +20.93%] | [-23.43%, +20.24%] | 0.489 / 0.505 | -0.30% | 0.481 | 1.000 / 1.000 |
| points | 2026-27 | 111 | 8 | 22 | 0.577 | 0.553 | +0.0392 | [-0.0685, +0.1445] | 0.240 / 0.207 | +0.56% | [-18.02%, +19.33%] | [-14.48%, +15.52%] | 0.488 / 0.501 | -3.59% | 0.301 | 1.000 / 1.000 |
| points | pooled_oos_24_27 | 257 | 53 | 67 | 0.529 | 0.553 | -0.0029 | [-0.0814, +0.0742] | 0.560 / 0.554 | -7.58% | [-20.96%, +5.44%] | [-20.70%, +4.50%] | 0.869 / 0.886 | -3.51% | 0.804 | 1.000 / 1.000 |
| points | pooled_all_23_27 | 328 | 72 | 86 | 0.530 | 0.546 | +0.0048 | [-0.0647, +0.0746] | 0.433 / 0.423 | -6.22% | [-17.83%, +5.72%] | [-17.51%, +5.09%] | 0.848 / 0.838 | -2.95% | 0.754 | 1.000 / 1.000 |

**FBQ-916 reproduction check:** pooled OOS SOG B2B under cell reproduces parent FBQ-916 G3_under_b2b exactly: n=415 (parent 415), 60 ET dates (parent 60), residual 0.0538 (parent +0.0538), post-fee ROI +3.67% (parent +3.67%); pooled OOS dates/games match. Season pattern: residual sign positive in all 3 OOS seasons but 2023-24 reference is negative; ROI is positive in 2024-25 and 2026-27 but negative in 2025-26.

**Price-matched placebo:** for each selected B2B cell, control pool = non-B2B legs in the same market/season/ROI pool; each selected leg samples controls with the same main line and ask within +/-0.02 (widen +/-0.05, then same line, then any), 500 permutations. No cell has placebo p_perm<=0.05 for ROI or residual.

## 3. Feature discovery (5 new box-derived candidates, strict WF OOS)

Candidates added one at a time to control model `M_CTRL` (offset logit(market close) + opp rolling market-stat allowed, player prior-10 market-stat/60, player prior-10 TOI, pos_D, team prior-10 pace, own B2B, opp B2B). Models fit on training seasons only; OOS improvement = `M_CTRL` loss - `M_CTRL + candidate` loss; positive = candidate better; game/date clustered 95% bootstrap CI, 1,000 draws. Candidates: C1 rest advantage (clip(rest-opp_rest,-3,3)); C2 B2B vs rested opponent; C3 team prior-10 market-stat volatility (std); C4 player prior-5 minus prior-15 market-stat per-60; C5 finishing luck (prior-10 minus prior-40 goals/SOG with shrinkage).

| Market | Slice | Feature | n | dBrier vs M_CTRL | CI game | p game/date | dLL vs M_CTRL | p game/date | BH q / Holm |
|---|---|---|---:|---:|---|---|---:|---|---|
| sog | pooled | C1_rest_advantage | 4388 | -0.000163 | [-0.000466, +0.000156] | 0.847 / 0.873 | -0.000339 | 0.858 / 0.874 | 1.000 / 1.000 |
| sog | pooled | C2_b2b_vs_rested_opp | 4388 | -0.000090 | [-0.000706, +0.000481] | 0.630 / 0.612 | -0.000207 | 0.634 / 0.632 | 0.464 / 1.000 |
| sog | pooled | C3_team_vol10 | 4388 | -0.000217 | [-0.000488, +0.000051] | 0.947 / 0.948 | -0.000453 | 0.941 / 0.944 | 1.000 / 1.000 |
| sog | pooled | C4_player_form_5v15 | 4388 | +0.000027 | [-0.000121, +0.000173] | 0.349 / 0.365 | +0.000052 | 0.378 / 0.390 | 1.000 / 1.000 |
| sog | pooled | C5_finish_luck_10v40 | 4388 | -0.000053 | [-0.000190, +0.000090] | 0.765 / 0.765 | -0.000110 | 0.782 / 0.771 | 1.000 / 1.000 |
| points | pooled | C1_rest_advantage | 5142 | -0.000186 | [-0.000709, +0.000343] | 0.749 / 0.733 | -0.000415 | 0.793 / 0.761 | 1.000 / 1.000 |
| points | pooled | C2_b2b_vs_rested_opp | 5142 | -0.000087 | [-0.000249, +0.000056] | 0.897 / 0.870 | -0.000179 | 0.876 / 0.887 | 1.000 / 1.000 |
| points | pooled | C3_team_vol10 | 5142 | -0.000033 | [-0.000288, +0.000205] | 0.597 / 0.576 | -0.000085 | 0.628 / 0.627 | 1.000 / 1.000 |
| points | pooled | C4_player_form_5v15 | 5142 | -0.000263 | [-0.000544, +0.000033] | 0.960 / 0.980 | -0.000527 | 0.959 / 0.979 | 1.000 / 1.000 |
| points | pooled | C5_finish_luck_10v40 | 5142 | -0.000001 | [-0.000033, +0.000033] | 0.526 / 0.524 | -0.000002 | 0.513 / 0.551 | 1.000 / 1.000 |

Per-season/F1-F3 feature rows are in the JSON. All pooled OOS candidate improvements are <=0 or non-significant after BH/Holm.

**Model vs B1 close (historical real-vig consensus_main close), OOS pooled by market:**

| Market | Model | n | Brier model | Brier B1 | dBrier improv | CI game | p game/date | dLL improv | p game/date | BH q / Holm |
|---|---|---:|---:|---:|---:|---|---|---:|---|---|
| sog | M0 | 4388 | 0.24616 | 0.24658 | +0.000426 | [-0.000278, +0.001224] | 0.136 / 0.085 | +0.000868 | 0.122 / 0.105 | 0.955 / 1.000 |
| sog | M_B2B | 4388 | 0.24637 | 0.24658 | +0.000208 | [-0.000666, +0.001152] | 0.339 / 0.308 | +0.000441 | 0.343 / 0.316 | 1.000 / 1.000 |
| sog | M_CTRL | 4388 | 0.24682 | 0.24658 | -0.000237 | [-0.001211, +0.000755] | 0.688 / 0.678 | -0.000473 | 0.659 / 0.710 | 1.000 / 1.000 |
| points | M0 | 5142 | 0.23371 | 0.23391 | +0.000199 | [-0.000681, +0.001026] | 0.304 / 0.329 | +0.000507 | 0.286 / 0.267 | 1.000 / 1.000 |
| points | M_B2B | 5142 | 0.23439 | 0.23391 | -0.000479 | [-0.001896, +0.001095] | 0.742 / 0.745 | -0.000964 | 0.723 / 0.751 | 1.000 / 1.000 |
| points | M_CTRL | 5142 | 0.23599 | 0.23391 | -0.002079 | [-0.003823, -0.000330] | 0.991 / 0.994 | -0.004454 | 0.991 / 0.989 | 1.000 / 1.000 |

## 4. Goalie saves audit and auxiliary diagnostic

- **Real-vig consensus_main for goalie saves: NOT PRESENT.** `odds_hist.db` markets = ['player_assists', 'player_points', 'player_rebounds', 'player_threes', 'player_shots_on_goal', 'player_reception_yds', 'player_receptions', 'player_rush_yds']; `sharp_event_odds` NHL markets contain no saves/goalie market; Kalshi NHL series = ['KXNHLGAME', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL']; `quote_time_log` series = ['KXNBA3PT', 'KXNBAAST', 'KXNBAGAME', 'KXNBAPTS', 'KXNBAREB', 'KXNBASPREAD', 'KXNBATOTAL', 'KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL', 'KXNFLGAME', 'KXNFLSPREAD', 'KXNFLTOTAL', 'KXNHLGAME', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL']; results KXNH+SAVE tickers = 0. Therefore the frozen rule cannot be evaluated on real-vig consensus_main saves lines in the historical seasons or Dec-2026 Kalshi split.
- **Auxiliary single-book Dabble board only:** `saves_dabble.parquet` has 60 rows / 5 ET dates (2026-11-10..2026-11-14), real decimal prices from one book (not consensus_main). Frozen team-B2B under cell has n=2 rows over 2 dates (under residual 0.4895; book ROI +97.00%); control non-B2B n=58. Underpowered (<15 dates, single book, 2 B2B rows) and not eligible for EDGE.

## 5. Dec-2026 Kalshi fixed split (train 2026-12-03..2026-12-10, test 2026-12-11..latest settled ET)

- **Coverage audit:** full multi-date `quote_time_log` + `results.jsonl` F3 coverage gate = **True** (27 ET dates / 77063 legs; results 25 settled dates / 34399 rows), satisfying the CoS-064 15+ date, 23k+ legs requirement.
- **Kalshi NHL product audit:** pregame snapshots NHL series = ['KXNHLGAME', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL']; combo legs NHL series = ['KXNHLAST', 'KXNHLGAME', 'KXNHLGOAL', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL']; quote_time_log has KXNHLPTS (player points) only; **no KXNHLSOG/player-SOG series and no saves series exist**, so SOG and saves Kalshi F3 are **INCONCLUSIVE**.
- **KXNHLPTS (player points) real-ask/mid panel:** 2375 box-matched finalized tickers (DNP/void excluded), latest pregame snapshot median 20.6 min before tip; train rows=1306 (8 ET dates), test rows=1069 (7 ET dates, 2026-12-11..2026-12-26); game overlap=0. Test has **<15 ET dates**, so Kalshi F3 points is also labeled **INCONCLUSIVE** for EDGE.

| Kalshi fixed rule / model (test) | n | dates | games | hit | mean ask | residual / dBrier | CI game | p game/date | ROI post-fee | CI game | CI date | p game/date | placebo p_perm |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|---|---|---:|
| KXNHLPTS fixed B2B under | 79 | 5 | 8 | 0.861 | 0.839 | resid +0.0317 | [-0.0225, +0.0808] | 0.116 / 0.178 | +1.00% | [-4.93%, +7.10%] | [-6.39%, +7.80%] | 0.346 / 0.366 | 0.521 |
| KXNHLPTS M0 vs Kalshi mid | 1069 | 7 | 47 | - | - | dBrier -0.000769 | [-0.001591, +0.000063] | 0.966 / 0.972 | dLL -0.002724 | [-0.005108, -0.000229] | - | 0.981 / 0.983 | - |
| KXNHLPTS M_B2B vs Kalshi mid | 1069 | 7 | 47 | - | - | dBrier -0.000863 | [-0.001648, -0.000017] | 0.977 / 0.983 | dLL -0.002563 | [-0.004979, -0.000180] | - | 0.981 / 0.973 | - |
| KXNHLPTS M_CTRL vs Kalshi mid | 1069 | 7 | 47 | - | - | dBrier -0.005601 | [-0.008731, -0.002580] | 1.000 / 1.000 | dLL -0.016270 | [-0.025219, -0.007590] | - | 1.000 / 1.000 | - |

- **Auxiliary Dec-2026 book B1 close (sharp_event_odds player_points close, 76 events / 9 ET dates, 2026-12-15..2026-12-26):** matched to KXNHLPTS panel 145 rows. Models vs book B1 close on intersection (test): M0 dBrier -0.000143 (p=0.542/date 0.577), dLL +0.000181; M_B2B dBrier +0.000039 (p=0.493/date 0.477), dLL +0.000618; M_CTRL dBrier -0.012595 (p=0.993/date 1.000), dLL -0.029054.

## 6. Multiplicity, placebo and gate

- Global multiplicity ledger: **203 tests** across season x market fixed cells (residual, ROI, placebo), historical models vs B1 close, feature discovery, Kalshi F3, B1 close and saves auxiliary; conservative per-test p = max(game-clustered p, date-clustered p) (or permutation p for placebo). **BH q<=0.05: 0; Holm<=0.05: 0**; min BH q=0.1014, min Holm p=0.2028.
- **Season x market cells:** 12 cells; 0 pass n>=50 + >=15 dates + ROI>0 + both cluster CI lower>0; 0 also pass BH/Holm. Points transfer residual pooled -0.0029 does not support B2B under on points.
- **EDGE gate: FAIL.** Kalshi SOG series present=False; Kalshi F3 status=INCONCLUSIVE (no SOG/saves series; KXNHLPTS test <15 ET dates); no historical cell beats B1 close and Kalshi mid on Brier/log-loss (Kalshi mid absent for historical SOG/points); no ROI cell passes both cluster CIs and BH/Holm with n>=50 over >=15 ET dates.
- **DEPLOYABLE FIX: not claimed.** No model calibration/process win beats B1 close robustly; pooled B2B model improvement dBrier=0.000208 (p=0.339).
- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; confidence moderate). The SOG B2B under residual replicates in sign in all 3 OOS seasons but is not a tradable edge after spread+fee, is not stable in ROI, does not transfer to points, and goalie saves have no real-vig consensus_main market.

## 7. Why it missed / limitations / next branches

- **Why it missed:** the ~+5pp directional under residual is close to the ~2-5c fee+spread wedge; per-season cells are small (n=115-154 SOG bets, 45-111 points bets; 2026-27 has only 8 B2B ET dates); 2023-24 reference is opposite (-3.1pp); points pooled residual is ~0 (-0.3pp) and ROI -7.6%; no model beats B1 close; Kalshi has no SOG/saves series and only 7 test ET dates for KXNHLPTS; saves have no real-vig consensus_main.
- **Limitations:** historical panel is 1 sampled game per date (~92-105 games/season), modal main-line only; `odds_hist` consensus best asks across books may not be simultaneously executable; Kalshi F3 KXNHLPTS test covers 7 box-matched ET dates (Dec 11-26; results.jsonl has no KXNHLPTS finals for Dec 13/22, Dec 27 lacks box/DNP verification, 32 void/scalar excluded); bootstrap CIs reflect cluster resampling, not model-selection uncertainty; no maker-ROI claim.
- **Two next branches:** (i) acquire a real executable NHL SOG/saves market (Kalshi or book) and a >=15 ET-date forward quote panel with goalie confirmation; (ii) pre-register a single B2B x rest-advantage/goalie-workload cell on a longer real-vig panel and test maker fills only via FBQ-400 maker_fill_simulator on fbq404_work/shadow_sim.parquet.

## 8. Five-line summary
1. OOS replication: pooled OOS SOG B2B under residual 0.0538 (n=415, 60 ET dates) reproduces FBQ-916; per-season residual 2024-25 +0.0794, 2025-26 +0.0266, 2026-27 +0.0623, 2023-24 reference -0.0307; ROI +8.25%, -1.40%, +5.41%, reference -12.50%; pooled ROI +3.67% (game CI [-4.64%, +12.90%], date CI [-4.10%, +11.63%]), BH q=0.464, placebo p=0.078.
2. Transfer: frozen rule on skater points pooled OOS n=257 (53 dates), residual -0.0029 (p=0.560), ROI -7.58%; goalie saves have no real-vig consensus_main market (only 5-date single-book Dabble board, n=2 B2B rows) -> NOT EVALUABLE.
3. Features/models: 5 new box candidates WF-tested, 0 beneficial after BH/Holm (min BH q all tests=0.101); historical models do not beat B1 close (best pooled dBrier +0.000208, p=0.339); 203 global tests, BH/Holm significant=0/0.
4. Dec-2026 Kalshi F3: full quote_time_log+results coverage gate=True (27 dates/77063 legs); no Kalshi SOG/saves series -> INCONCLUSIVE; KXNHLPTS test 1069 rows over 7 ET dates (<15) -> INCONCLUSIVE; fixed KXNHLPTS B2B under cell n=79, ROI +1.00%.
5. Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=False; confidence moderate); artifacts `research/freebuff_runs/fbq918_env_nhl_b2b_sog_under_season_replication.py`, `.json`, `.md`; preds_csv_kept=False (verdict not EDGE/DEPLOYABLE FIX); no intermediate dumps; no tracked report overwritten (MASTER_FINDINGS append only); read-only inputs; no bets/APIs/secrets/live edits/git push.
