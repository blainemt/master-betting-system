# FBQ-838: Residual-over-Kalshi-mid MLB Strikeout Model with Manager Leash / Pitch-Count Hook Microstructure and Batters-Faced Exposure

Research only. Zero live wiring. Read-only derived parquets / JSON and read-only SQLite audit (`?mode=ro`); no bets/orders/API calls; no secrets; no git commit/push; local lightweight Python + NumPy/SciPy/DuckDB compute (small MLB frame <512 MB).

Generated: 2026-12-27T13:35:15Z

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

- **Gates:** Kalshi 2026 KXMLBKS real panel ET dates=184 (>=15 gate=True), rows=28604, games=2379; B1_market_close available=False (status=INCONCLUSIVE); Dec-2026 MLB rows present=False (secondary forward check=INCONCLUSIVE); 2027 season not started=True.
- **Gate results:** beats Kalshi mid (Brier or log-loss, both clusters CI low>0, BH+Holm<=0.05) by model={'LOGIT_RESID': False, 'GBDT_MONO_RESID': False, 'POSTCAL_ISO': False, 'POSTCAL_BETA': False} any=False; fee-adjusted ROI passing cells=[]; dual baseline satisfied=False.
- **Multiplicity:** formal tests=110, BH<=0.05=33, Holm<=0.05=0; feature-discovery sweep tests=56, BH<=0.05=0, Holm<=0.05=0.

## 0. Strongest counterargument first

- The market almost certainly already prices manager leash, rest, prior pitch counts and umpire zone: Kalshi mid embeds current starter identity, season stats and opponent context. A residual model on top of logit(mid) must find only the small part the market underweights, and the 2026-only market panel gives only four scored monthly blocks (Jun-Sep after Apr-May burn-in). Multiplicity across 10 primary features, 4 models, ROI cells and 4 new candidate variables is large; any positive in-sample flicker is likely noise. High strikeout alt rungs also carry wide relative spreads, thin liquidity and the exact taker fee ceil(7*p*(1-p))/100. No local real-vig MLB book baseline exists, so B1_market_close is INCONCLUSIVE by construction, the dual-baseline gate cannot be met, and 2027 Opening Day is in the future: the best possible label is DEPLOYABLE FIX pending 2027 forward shadow, never a deployable edge.

## 1. Data audit and guardrails (exact)

- `fbq529_work/` verified: games rows={"games_2023.parquet": 2430, "games_2024.parquet": 2430, "games_2025.parquet": 2430, "games_2026.parquet": 2430}; box_starters rows={"box_starters_2023.parquet": 4782, "box_starters_2024.parquet": 4790, "box_starters_2025.parquet": 4800, "box_starters_2026.parquet": 4802}; kalshi_k_quotes rows=31815; kalshi_k_meta_mapped rows=32351.
- `fbq529_work/sc_agg/` rows={"pg_2023.parquet": 20629, "pg_2024.parquet": 20693, "pg_2025.parquet": 20868, "pg_2026.parquet": 20800, "bg_2023.parquet": 69456, "bg_2024.parquet": 70154, "bg_2025.parquet": 70565, "bg_2026.parquet": 72967, "ug_2023.parquet": 2430, "ug_2024.parquet": 2429, "ug_2025.parquet": 2430, "ug_2026.parquet": 2429}.
- 2026 Kalshi KXMLBKS panel after real-ask filters: raw mapped rows=31815, unmatched/DNP=429, valid result rows=31386, result_vs_box_inconsistent=0, after spread<=0.05/ask/DNP filters=28604 (FBQ-833 benchmark 28,604 rows / 2,379 games / 184 ET dates; verified), games=2379, ET dates=184, dates=2026-03-25..2026-09-27.
- `fs_parlay_legs.parquet`: {"rows": 949971, "sports": {"NBA": 779307, "NFL": 82076, "NCAAB": 68286, "NHL": 20302}, "translated_main_fair_by_sport": {"NBA": 631421}, "mlb_rows": 0, "translated_main_fair_used": 0}. translated_main_fair rows used=0 (zero-vig synthetic rows banned).
- `data/odds_hist.db` read-only URI audit: {"events_by_sport": {"basketball_nba": 3632, "icehockey_nhl": 2633, "americanfootball_nfl": 1010}, "prop_lines_by_sport": {"basketball_nba": 480392, "americanfootball_nfl": 144692, "icehockey_nhl": 64828}, "events_mlb_rows": 0, "prop_lines_mlb_rows": 0, "sqlite_mode": "ro URI"}.
- `odds_api_historical/event_odds`: {"sport_dirs": ["sport=nba", "sport=ncaab", "sport=ncaaf", "sport=nfl", "sport=nhl"], "has_mlb": false}.
- `shadow_sim.parquet`: {"rows": 9989, "sports": {"NBA": 5536, "NCAAB": 3889, "NHL": 564}, "mlb_rows": 0, "maker_fill_simulator_present": true}; no maker-ROI claim (0 MLB rows).
- Dec-2026 global coverage audit: quote_time_log={"files": 544, "rows": 3125146, "unique_legs": 69693, "et_dates": 26, "min_et": "2026-12-03", "max_et": "2026-12-28", "mlb_rows": 0}; results.jsonl={"rows": 31540, "unique_tickers": 31540, "mlb_rows": 0}; global F3 coverage gate=True; MLB Dec-2026 present=False (MLB offseason -> secondary forward check INCONCLUSIVE by construction).
- All game_utc and quote timestamps converted to America/New_York ET `slate_date` before joins; Nov 28-29 excluded; spread<=0.05; exact taker fee ceil(7*p*(1-p))/100; DNP excluded; no paid-feed lookahead (Cleaned Glass/Basketball Index/KenPom/Evolving-Hockey/PFF unused); no soccer/tennis/UFC; no NBA MR-80 relevance; research only.

## 2. Fixed split, causal features and models

- **Season walk-forward (outcome/distribution validation):** F1 train 2023 -> test 2024; F2 train 2023-24 -> test 2025; F3 train 2023-25 frozen -> test 2026; zero game_pk overlap (season-separated), ET slate_date causal features.
- **Market 2026 expanding monthly walk-forward:** train Apr..month m, score month m+1; Apr-May burn-in; scored months 2026-06, 2026-07, 2026-08, 2026-09; March (7 ET dates) excluded pre-burn-in; zero game_pk overlap audited per fold; every feature lagged prior-date.
- **Primary residual features (all lagged causal from box_starters/games/sc_agg):** team_leash_pitches_std, team_leash_bf_std, p_prev_pitches, p_prev_outs, p_rest_days, p_short_prev, opp_lineup_k_prior, opp_lineup_k_vs_hand_prior, ump_called_strike_rate_prior, wx_temp_f. Manager leash = team-season rolling mean starter numberOfPitches and battersFaced (prior team games, shrunk to league prior); prior-start pitch count/outs, days of rest, short previous outing flag; opponent lineup rolling K rate from parsed away_lineup/home_lineup and Statcast batter-game history (all and vs pitcher hand); hp_ump_id rolling called-strike rate from ug_<season>; wx_temp_f.
- **New feature-discovery candidates (walk-forward tested with BH/Holm):** new_team_leash_pitches_l10, new_opp_lineup_whiff_prior, new_team_offday_yesterday, new_p_prev_pitch_eff. Sources: team last-10 starter pitches (box schedule), opponent lineup prior whiff rate vs handedness (Statcast bg + parsed lineups), team off-day yesterday (games schedule/fatigue), prior-start pitches per batter faced (hook efficiency).
- **Models (reported separately):** (1) LOGIT_RESID logistic residual on logit(Kalshi mid) with L2=2.0; (2) GBDT_MONO_RESID monotone-constrained LightGBM binary residual with init_score=logit(mid), max_depth=2/leaves=4/min_data=200/L2=5; (3) POSTCAL_ISO isotonic post-calibration of LOGIT_RESID fit on 5-fold game-grouped OOF train predictions; (4) POSTCAL_BETA beta post-calibration in logit space of LOGIT_RESID on the same OOF preds. Compactness/regularization fixed a priori; no hyperparameter sweep on test.

## 3. Season walk-forward validation of leash/exposure features (BF and K)

| fold | test season | n_test | BF RMSE base | BF RMSE full | BF MAE base | BF MAE full | BF>=24 brier base | full | BF>=27 brier base | full | game overlap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 2024 | 4787 | 4.6552 | 4.6360 | 3.7894 | 3.7789 | 0.2730 | 0.2726 | 0.1033 | 0.1032 | 0 |
| F2 | 2025 | 4799 | 4.6142 | 4.5927 | 3.7119 | 3.6992 | 0.2637 | 0.2632 | 0.0921 | 0.0920 | 0 |
| F3 | 2026 | 4801 | 4.8674 | 4.8161 | 3.9144 | 3.8811 | 0.2582 | 0.2578 | 0.0908 | 0.0908 | 0 |

| fold | test season | n_test | K mean | rung 7 hit | Brier r7 BASE | Brier r7 FULL | Brier r7 prior | Brier r8 BASE | Brier r8 FULL | Brier r10 BASE | Brier r10 FULL | game overlap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 2024 | 4787 | 4.8381 | 0.2434 | 0.1722 | 0.1652 | 0.1841 | 0.1187 | 0.1144 | 0.0375 | 0.0367 | 0 |
| F2 | 2025 | 4799 | 4.7900 | 0.2311 | 0.1617 | 0.1581 | 0.1779 | 0.1133 | 0.1110 | 0.0372 | 0.0364 | 0 |
| F3 | 2026 | 4801 | 4.6903 | 0.2272 | 0.1567 | 0.1538 | 0.1758 | 0.1040 | 0.1027 | 0.0351 | 0.0348 | 0 |

- Exposure block summary: BF_FULL lowers BF RMSE vs BF_BASE in every fold (F1 4.6552->4.6360, F2 4.6142->4.5927, F3 4.8674->4.8161); K_FULL lowers rung-7 Brier vs K_BASE in every fold (F1 0.1722->0.1652, F2 0.1617->0.1581, F3 0.1567->0.1538) and vs B0_prior. Formal season_bf/season_k tests pass BH q<=0.05 on 33 tests, but global Holm across all 110 formal tests has 0 passes (smallest q_Holm=0.0550), so the strict Holm gate is not met; every fold has zero game_pk overlap. See Section 8.

- Full exposure feature block vs base and vs prior: see formal tests (group `season_bf` and `season_k`) in Section 8; every fold zero game_pk overlap.

## 4. 2026 Kalshi panel and expanding monthly walk-forward folds

- Panel rows=28604, games=2379, ET dates=184, pitchers=273, month rows={"2026-03": 445, "2026-04": 3915, "2026-05": 4829, "2026-06": 5010, "2026-07": 4753, "2026-08": 5472, "2026-09": 4180}, month ET dates={"2026-03": 7, "2026-04": 30, "2026-05": 31, "2026-06": 30, "2026-07": 28, "2026-08": 31, "2026-09": 27}, rung families={"high_alt": 10422, "alt_below": 9565, "normal_line": 4429, "alt_plus1": 4188}.

| scored month | train months | n_train | n_test | test games | test ET dates | game overlap | brier mid | brier logit | brier gbdt | brier iso | brier beta |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-06 | 2026-04..2026-05 | 8744 | 5010 | 390 | 30 | 0 | 0.1553 | 0.1554 | 0.1564 | 0.1557 | 0.1556 |
| 2026-07 | 2026-04..2026-06 | 13754 | 4753 | 358 | 28 | 0 | 0.1583 | 0.1583 | 0.1588 | 0.1582 | 0.1583 |
| 2026-08 | 2026-04..2026-07 | 18507 | 5472 | 409 | 31 | 0 | 0.1562 | 0.1569 | 0.1565 | 0.1573 | 0.1568 |
| 2026-09 | 2026-04..2026-08 | 23979 | 4180 | 350 | 27 | 0 | 0.1736 | 0.1737 | 0.1740 | 0.1738 | 0.1737 |

## 5. Residual-over-mid OOS metrics vs Kalshi mid (pooled Jun-Sep 2026)

| model | n | ET dates | brier mid | brier model | logloss mid | logloss model | rel slope model | rel slope mid | high_alt n | high_alt brier mid | high_alt brier model | high_alt slope model | high_alt slope mid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| LOGIT_RESID | 19415 | 116 | 0.1602 | 0.1605 | 0.4897 | 0.4903 | 0.9855 | 0.9890 | 6939 | 0.1064 | 0.1064 | 0.9334 | 0.9689 |
| GBDT_MONO_RESID | 19415 | 116 | 0.1602 | 0.1608 | 0.4897 | 0.4912 | 0.9833 | 0.9890 | 6939 | 0.1064 | 0.1064 | 0.9198 | 0.9689 |
| POSTCAL_ISO | 19415 | 116 | 0.1602 | 0.1607 | 0.4897 | 0.4910 | 0.9895 | 0.9890 | 6939 | 0.1064 | 0.1066 | 0.9318 | 0.9689 |
| POSTCAL_BETA | 19415 | 116 | 0.1602 | 0.1605 | 0.4897 | 0.4904 | 0.9959 | 0.9890 | 6939 | 0.1064 | 0.1064 | 0.9754 | 0.9689 |

- Buy/sell convention: p_model is P(YES) for `strikeouts >= k_line`; Kalshi mid and real ask; top-rung = `high_alt` family (delta rung >= +2 from the mid-0.5 normal rung, matching FBQ-833).
- Formal gain tests vs Kalshi mid (both clusters, B=2000) are listed in Section 8.

## 6. Fee-adjusted taker ROI cells and price-matched placebo

- Not run per gate: no residual model beats Kalshi mid on Brier or log-loss with clustered 95% CI lower bound > 0; ROI cells not run per gate.

## 7. Feature discovery sweep (new candidate variables, strict WF + BH/Holm)

| candidate | OOS n | brier mid | brier model | logloss mid | logloss model | brier model - primary | tests | BH<=0.05 | Holm<=0.05 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| new_team_leash_pitches_l10 | 19437 | 0.1602 | 0.1606 | 0.4896 | 0.4906 | 0.0001 | 14 | 0 | 0 |
| new_opp_lineup_whiff_prior | 19437 | 0.1602 | 0.1606 | 0.4896 | 0.4905 | 0.0001 | 14 | 0 | 0 |
| new_team_offday_yesterday | 19437 | 0.1602 | 0.1606 | 0.4896 | 0.4906 | 0.0001 | 14 | 0 | 0 |
| new_p_prev_pitch_eff | 19437 | 0.1602 | 0.1605 | 0.4896 | 0.4904 | 0.0001 | 14 | 0 | 0 |

- Sweep tests include 2026-monthly residual candidate vs Kalshi mid and vs PRIMARY LOGIT_RESID (Brier/log-loss, gid+date clusters) plus season F1-F3 right-tail K count model candidate addition (Brier, gid+date clusters); own BH/Holm family.

## 8. Multiple testing and clustered gain tests

- Formal battery: 110 tests; BH q<=0.05 count=33; Holm<=0.05 count=0; B=2000 cluster bootstrap (game_pk and ET date).
- Feature-discovery sweep family: 56 tests; BH q<=0.05=0; Holm q<=0.05=0.

| group | fold | variant | metric | baseline | family | cluster | n | model | base | gain | 95% CI | p | q_BH | q_Holm |
|---|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|
| season_bf | F1 | BF_FULL | brier | BF_BASE | bf_ge24 | gid | 4787 | 0.2726 | 0.2730 | 0.0004 | [-0.0002, 0.0010] | 0.0980 | 0.2292 | 1.0000 |
| season_bf | F1 | BF_FULL | brier | BF_BASE | bf_ge24 | date | 4787 | 0.2726 | 0.2730 | 0.0004 | [-0.0002, 0.0010] | 0.0900 | 0.2292 | 1.0000 |
| season_bf | F1 | BF_FULL | brier | B0_prior | bf_ge24 | gid | 4787 | 0.2726 | 0.2404 | -0.0323 | [-0.0382, -0.0265] | 1.0000 | 1.0000 | 1.0000 |
| season_bf | F1 | BF_FULL | brier | B0_prior | bf_ge24 | date | 4787 | 0.2726 | 0.2404 | -0.0323 | [-0.0392, -0.0249] | 1.0000 | 1.0000 | 1.0000 |
| season_bf | F1 | BF_FULL | logloss | BF_BASE | bf_ge24 | gid | 4787 | 0.7564 | 0.7567 | 0.0003 | [-0.0028, 0.0034] | 0.4288 | 0.7426 | 1.0000 |
| season_bf | F1 | BF_FULL | logloss | BF_BASE | bf_ge24 | date | 4787 | 0.7564 | 0.7567 | 0.0003 | [-0.0029, 0.0033] | 0.4238 | 0.7426 | 1.0000 |
| season_bf | F1 | BF_FULL | logloss | B0_prior | bf_ge24 | gid | 4787 | 0.7564 | 0.6737 | -0.0826 | [-0.0979, -0.0678] | 1.0000 | 1.0000 | 1.0000 |
| season_bf | F1 | BF_FULL | logloss | B0_prior | bf_ge24 | date | 4787 | 0.7564 | 0.6737 | -0.0826 | [-0.0998, -0.0648] | 1.0000 | 1.0000 | 1.0000 |
| season_bf | F1 | BF_FULL | brier | BF_BASE | bf_ge27 | gid | 4787 | 0.1032 | 0.1033 | 0.0000 | [-0.0001, 0.0002] | 0.2249 | 0.4662 | 1.0000 |
| season_bf | F1 | BF_FULL | brier | BF_BASE | bf_ge27 | date | 4787 | 0.1032 | 0.1033 | 0.0000 | [-0.0001, 0.0002] | 0.2289 | 0.4662 | 1.0000 |
| season_bf | F1 | BF_FULL | brier | B0_prior | bf_ge27 | gid | 4787 | 0.1032 | 0.1026 | -0.0007 | [-0.0015, 0.0001] | 0.9445 | 1.0000 | 1.0000 |
| season_bf | F1 | BF_FULL | brier | B0_prior | bf_ge27 | date | 4787 | 0.1032 | 0.1026 | -0.0007 | [-0.0016, 0.0002] | 0.9295 | 1.0000 | 1.0000 |
| season_bf | F1 | BF_FULL | logloss | BF_BASE | bf_ge27 | gid | 4787 | 0.3611 | 0.3615 | 0.0004 | [-0.0010, 0.0016] | 0.2904 | 0.5583 | 1.0000 |
| season_bf | F1 | BF_FULL | logloss | BF_BASE | bf_ge27 | date | 4787 | 0.3611 | 0.3615 | 0.0004 | [-0.0010, 0.0016] | 0.2739 | 0.5438 | 1.0000 |
| season_bf | F1 | BF_FULL | logloss | B0_prior | bf_ge27 | gid | 4787 | 0.3611 | 0.3591 | -0.0021 | [-0.0071, 0.0027] | 0.7951 | 1.0000 | 1.0000 |
| season_bf | F1 | BF_FULL | logloss | B0_prior | bf_ge27 | date | 4787 | 0.3611 | 0.3591 | -0.0021 | [-0.0073, 0.0031] | 0.7671 | 1.0000 | 1.0000 |
| season_bf | F1 | BF_FULL | sq_error_bf | BF_BASE | bf_all | gid | 4787 | 21.4921 | 21.6707 | 0.1786 | [0.0355, 0.3217] | 0.0075 | 0.0258 | 0.5997 |
| season_bf | F1 | BF_FULL | sq_error_bf | BF_BASE | bf_all | date | 4787 | 21.4921 | 21.6707 | 0.1786 | [0.0403, 0.3268] | 0.0055 | 0.0216 | 0.4563 |
| season_k | F1 | K_FULL | brier | K_BASE | right_tail_r>=7 | gid | 19148 | 0.0963 | 0.0999 | 0.0036 | [0.0024, 0.0048] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F1 | K_FULL | brier | K_BASE | right_tail_r>=7 | date | 19148 | 0.0963 | 0.0999 | 0.0036 | [0.0023, 0.0050] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F1 | K_FULL | brier | B0_prior | right_tail_r>=7 | gid | 19148 | 0.0963 | 0.1045 | 0.0082 | [0.0058, 0.0105] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F1 | K_FULL | brier | B0_prior | right_tail_r>=7 | date | 19148 | 0.0963 | 0.1045 | 0.0082 | [0.0059, 0.0105] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F1 | K_FULL | logloss | K_BASE | right_tail_r>=7 | gid | 19148 | 0.3190 | 0.3321 | 0.0131 | [0.0091, 0.0169] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F1 | K_FULL | logloss | K_BASE | right_tail_r>=7 | date | 19148 | 0.3190 | 0.3321 | 0.0131 | [0.0089, 0.0176] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F1 | K_FULL | logloss | B0_prior | right_tail_r>=7 | gid | 19148 | 0.3190 | 0.3522 | 0.0332 | [0.0260, 0.0405] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F1 | K_FULL | logloss | B0_prior | right_tail_r>=7 | date | 19148 | 0.3190 | 0.3522 | 0.0332 | [0.0261, 0.0405] | 0.0005 | 0.0023 | 0.0550 |
| season_bf | F2 | BF_FULL | brier | BF_BASE | bf_ge24 | gid | 4799 | 0.2632 | 0.2637 | 0.0004 | [0.0000, 0.0009] | 0.0230 | 0.0744 | 1.0000 |
| season_bf | F2 | BF_FULL | brier | BF_BASE | bf_ge24 | date | 4799 | 0.2632 | 0.2637 | 0.0004 | [0.0001, 0.0009] | 0.0135 | 0.0450 | 1.0000 |
| season_bf | F2 | BF_FULL | brier | B0_prior | bf_ge24 | gid | 4799 | 0.2632 | 0.2372 | -0.0260 | [-0.0316, -0.0201] | 1.0000 | 1.0000 | 1.0000 |
| season_bf | F2 | BF_FULL | brier | B0_prior | bf_ge24 | date | 4799 | 0.2632 | 0.2372 | -0.0260 | [-0.0324, -0.0195] | 1.0000 | 1.0000 | 1.0000 |
| season_bf | F2 | BF_FULL | logloss | BF_BASE | bf_ge24 | gid | 4799 | 0.7326 | 0.7342 | 0.0016 | [-0.0004, 0.0035] | 0.0585 | 0.1663 | 1.0000 |
| season_bf | F2 | BF_FULL | logloss | BF_BASE | bf_ge24 | date | 4799 | 0.7326 | 0.7342 | 0.0016 | [-0.0002, 0.0033] | 0.0380 | 0.1161 | 1.0000 |
| season_bf | F2 | BF_FULL | logloss | B0_prior | bf_ge24 | gid | 4799 | 0.7326 | 0.6674 | -0.0652 | [-0.0791, -0.0508] | 1.0000 | 1.0000 | 1.0000 |
| season_bf | F2 | BF_FULL | logloss | B0_prior | bf_ge24 | date | 4799 | 0.7326 | 0.6674 | -0.0652 | [-0.0805, -0.0491] | 1.0000 | 1.0000 | 1.0000 |
| season_bf | F2 | BF_FULL | brier | BF_BASE | bf_ge27 | gid | 4799 | 0.0920 | 0.0921 | 0.0001 | [-0.0000, 0.0002] | 0.0730 | 0.1958 | 1.0000 |
| season_bf | F2 | BF_FULL | brier | BF_BASE | bf_ge27 | date | 4799 | 0.0920 | 0.0921 | 0.0001 | [-0.0000, 0.0002] | 0.0755 | 0.1976 | 1.0000 |
| season_bf | F2 | BF_FULL | brier | B0_prior | bf_ge27 | gid | 4799 | 0.0920 | 0.0922 | 0.0002 | [-0.0006, 0.0009] | 0.3333 | 0.6111 | 1.0000 |
| season_bf | F2 | BF_FULL | brier | B0_prior | bf_ge27 | date | 4799 | 0.0920 | 0.0922 | 0.0002 | [-0.0006, 0.0009] | 0.3268 | 0.6094 | 1.0000 |
| season_bf | F2 | BF_FULL | logloss | BF_BASE | bf_ge27 | gid | 4799 | 0.3304 | 0.3313 | 0.0008 | [-0.0005, 0.0022] | 0.0965 | 0.2292 | 1.0000 |
| season_bf | F2 | BF_FULL | logloss | BF_BASE | bf_ge27 | date | 4799 | 0.3304 | 0.3313 | 0.0008 | [-0.0004, 0.0021] | 0.0970 | 0.2292 | 1.0000 |
| season_bf | F2 | BF_FULL | logloss | B0_prior | bf_ge27 | gid | 4799 | 0.3304 | 0.3317 | 0.0012 | [-0.0032, 0.0057] | 0.2944 | 0.5583 | 1.0000 |
| season_bf | F2 | BF_FULL | logloss | B0_prior | bf_ge27 | date | 4799 | 0.3304 | 0.3317 | 0.0012 | [-0.0034, 0.0062] | 0.2769 | 0.5438 | 1.0000 |
| season_bf | F2 | BF_FULL | sq_error_bf | BF_BASE | bf_all | gid | 4799 | 21.0933 | 21.2908 | 0.1974 | [0.0810, 0.3074] | 0.0005 | 0.0023 | 0.0550 |
| season_bf | F2 | BF_FULL | sq_error_bf | BF_BASE | bf_all | date | 4799 | 21.0933 | 21.2908 | 0.1974 | [0.0887, 0.3028] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F2 | K_FULL | brier | K_BASE | right_tail_r>=7 | gid | 19196 | 0.0930 | 0.0950 | 0.0019 | [0.0008, 0.0030] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F2 | K_FULL | brier | K_BASE | right_tail_r>=7 | date | 19196 | 0.0930 | 0.0950 | 0.0019 | [0.0009, 0.0029] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F2 | K_FULL | brier | B0_prior | right_tail_r>=7 | gid | 19196 | 0.0930 | 0.1025 | 0.0094 | [0.0076, 0.0114] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F2 | K_FULL | brier | B0_prior | right_tail_r>=7 | date | 19196 | 0.0930 | 0.1025 | 0.0094 | [0.0076, 0.0112] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F2 | K_FULL | logloss | K_BASE | right_tail_r>=7 | gid | 19196 | 0.3118 | 0.3193 | 0.0075 | [0.0034, 0.0113] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F2 | K_FULL | logloss | K_BASE | right_tail_r>=7 | date | 19196 | 0.3118 | 0.3193 | 0.0075 | [0.0035, 0.0110] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F2 | K_FULL | logloss | B0_prior | right_tail_r>=7 | gid | 19196 | 0.3118 | 0.3477 | 0.0359 | [0.0292, 0.0428] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F2 | K_FULL | logloss | B0_prior | right_tail_r>=7 | date | 19196 | 0.3118 | 0.3477 | 0.0359 | [0.0293, 0.0420] | 0.0005 | 0.0023 | 0.0550 |
| season_bf | F3 | BF_FULL | brier | BF_BASE | bf_ge24 | gid | 4801 | 0.2578 | 0.2582 | 0.0004 | [-0.0000, 0.0008] | 0.0400 | 0.1189 | 1.0000 |
| season_bf | F3 | BF_FULL | brier | BF_BASE | bf_ge24 | date | 4801 | 0.2578 | 0.2582 | 0.0004 | [-0.0000, 0.0008] | 0.0350 | 0.1099 | 1.0000 |
| season_bf | F3 | BF_FULL | brier | B0_prior | bf_ge24 | gid | 4801 | 0.2578 | 0.2352 | -0.0226 | [-0.0279, -0.0175] | 1.0000 | 1.0000 | 1.0000 |
| season_bf | F3 | BF_FULL | brier | B0_prior | bf_ge24 | date | 4801 | 0.2578 | 0.2352 | -0.0226 | [-0.0282, -0.0166] | 1.0000 | 1.0000 | 1.0000 |
| season_bf | F3 | BF_FULL | logloss | BF_BASE | bf_ge24 | gid | 4801 | 0.7189 | 0.7203 | 0.0013 | [-0.0008, 0.0035] | 0.1114 | 0.2502 | 1.0000 |
| season_bf | F3 | BF_FULL | logloss | BF_BASE | bf_ge24 | date | 4801 | 0.7189 | 0.7203 | 0.0013 | [-0.0008, 0.0035] | 0.1149 | 0.2529 | 1.0000 |
| season_bf | F3 | BF_FULL | logloss | B0_prior | bf_ge24 | gid | 4801 | 0.7189 | 0.6633 | -0.0556 | [-0.0687, -0.0425] | 1.0000 | 1.0000 | 1.0000 |
| season_bf | F3 | BF_FULL | logloss | B0_prior | bf_ge24 | date | 4801 | 0.7189 | 0.6633 | -0.0556 | [-0.0696, -0.0407] | 1.0000 | 1.0000 | 1.0000 |
| season_bf | F3 | BF_FULL | brier | BF_BASE | bf_ge27 | gid | 4801 | 0.0908 | 0.0908 | 0.0001 | [-0.0000, 0.0001] | 0.0645 | 0.1773 | 1.0000 |
| season_bf | F3 | BF_FULL | brier | BF_BASE | bf_ge27 | date | 4801 | 0.0908 | 0.0908 | 0.0001 | [-0.0000, 0.0001] | 0.0590 | 0.1663 | 1.0000 |
| season_bf | F3 | BF_FULL | brier | B0_prior | bf_ge27 | gid | 4801 | 0.0908 | 0.0911 | 0.0004 | [-0.0002, 0.0009] | 0.0935 | 0.2292 | 1.0000 |
| season_bf | F3 | BF_FULL | brier | B0_prior | bf_ge27 | date | 4801 | 0.0908 | 0.0911 | 0.0004 | [-0.0002, 0.0010] | 0.1004 | 0.2302 | 1.0000 |
| season_bf | F3 | BF_FULL | logloss | BF_BASE | bf_ge27 | gid | 4801 | 0.3238 | 0.3244 | 0.0005 | [-0.0006, 0.0015] | 0.1499 | 0.3234 | 1.0000 |
| season_bf | F3 | BF_FULL | logloss | BF_BASE | bf_ge27 | date | 4801 | 0.3238 | 0.3244 | 0.0005 | [-0.0006, 0.0015] | 0.1584 | 0.3351 | 1.0000 |
| season_bf | F3 | BF_FULL | logloss | B0_prior | bf_ge27 | gid | 4801 | 0.3238 | 0.3286 | 0.0048 | [0.0011, 0.0084] | 0.0065 | 0.0238 | 0.5327 |
| season_bf | F3 | BF_FULL | logloss | B0_prior | bf_ge27 | date | 4801 | 0.3238 | 0.3286 | 0.0048 | [0.0010, 0.0085] | 0.0075 | 0.0258 | 0.5997 |
| season_bf | F3 | BF_FULL | sq_error_bf | BF_BASE | bf_all | gid | 4801 | 23.1945 | 23.6920 | 0.4975 | [0.3608, 0.6250] | 0.0005 | 0.0023 | 0.0550 |
| season_bf | F3 | BF_FULL | sq_error_bf | BF_BASE | bf_all | date | 4801 | 23.1945 | 23.6920 | 0.4975 | [0.3575, 0.6411] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F3 | K_FULL | brier | K_BASE | right_tail_r>=7 | gid | 19204 | 0.0897 | 0.0909 | 0.0013 | [0.0004, 0.0022] | 0.0065 | 0.0238 | 0.5327 |
| season_k | F3 | K_FULL | brier | K_BASE | right_tail_r>=7 | date | 19204 | 0.0897 | 0.0909 | 0.0013 | [0.0004, 0.0022] | 0.0040 | 0.0169 | 0.3438 |
| season_k | F3 | K_FULL | brier | B0_prior | right_tail_r>=7 | gid | 19204 | 0.0897 | 0.1000 | 0.0103 | [0.0085, 0.0121] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F3 | K_FULL | brier | B0_prior | right_tail_r>=7 | date | 19204 | 0.0897 | 0.1000 | 0.0103 | [0.0088, 0.0120] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F3 | K_FULL | logloss | K_BASE | right_tail_r>=7 | gid | 19204 | 0.3010 | 0.3058 | 0.0048 | [0.0015, 0.0083] | 0.0045 | 0.0183 | 0.3778 |
| season_k | F3 | K_FULL | logloss | K_BASE | right_tail_r>=7 | date | 19204 | 0.3010 | 0.3058 | 0.0048 | [0.0015, 0.0082] | 0.0040 | 0.0169 | 0.3438 |
| season_k | F3 | K_FULL | logloss | B0_prior | right_tail_r>=7 | gid | 19204 | 0.3010 | 0.3414 | 0.0405 | [0.0340, 0.0466] | 0.0005 | 0.0023 | 0.0550 |
| season_k | F3 | K_FULL | logloss | B0_prior | right_tail_r>=7 | date | 19204 | 0.3010 | 0.3414 | 0.0405 | [0.0345, 0.0466] | 0.0005 | 0.0023 | 0.0550 |
| market_residual | OOS_2026_JunSep | LOGIT_RESID | brier | Kalshi_mid | all_rows | gid | 19415 | 0.1605 | 0.1602 | -0.0002 | [-0.0006, 0.0001] | 0.8896 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | LOGIT_RESID | brier | Kalshi_mid | all_rows | date | 19415 | 0.1605 | 0.1602 | -0.0002 | [-0.0006, 0.0002] | 0.8851 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | LOGIT_RESID | brier | Kalshi_mid | high_alt | gid | 6939 | 0.1064 | 0.1064 | 0.0000 | [-0.0002, 0.0003] | 0.4388 | 0.7426 | 1.0000 |
| market_residual | OOS_2026_JunSep | LOGIT_RESID | brier | Kalshi_mid | high_alt | date | 6939 | 0.1064 | 0.1064 | 0.0000 | [-0.0003, 0.0003] | 0.4173 | 0.7426 | 1.0000 |
| market_residual | OOS_2026_JunSep | LOGIT_RESID | logloss | Kalshi_mid | all_rows | gid | 19415 | 0.4903 | 0.4897 | -0.0006 | [-0.0017, 0.0004] | 0.8801 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | LOGIT_RESID | logloss | Kalshi_mid | all_rows | date | 19415 | 0.4903 | 0.4897 | -0.0006 | [-0.0017, 0.0005] | 0.8696 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | LOGIT_RESID | logloss | Kalshi_mid | high_alt | gid | 6939 | 0.3623 | 0.3623 | 0.0000 | [-0.0011, 0.0011] | 0.4898 | 0.7808 | 1.0000 |
| market_residual | OOS_2026_JunSep | LOGIT_RESID | logloss | Kalshi_mid | high_alt | date | 6939 | 0.3623 | 0.3623 | 0.0000 | [-0.0011, 0.0012] | 0.4628 | 0.7598 | 1.0000 |
| market_residual | OOS_2026_JunSep | GBDT_MONO_RESID | brier | Kalshi_mid | all_rows | gid | 19415 | 0.1608 | 0.1602 | -0.0006 | [-0.0012, 0.0000] | 0.9735 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | GBDT_MONO_RESID | brier | Kalshi_mid | all_rows | date | 19415 | 0.1608 | 0.1602 | -0.0006 | [-0.0012, 0.0000] | 0.9700 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | GBDT_MONO_RESID | brier | Kalshi_mid | high_alt | gid | 6939 | 0.1064 | 0.1064 | 0.0000 | [-0.0004, 0.0004] | 0.4573 | 0.7598 | 1.0000 |
| market_residual | OOS_2026_JunSep | GBDT_MONO_RESID | brier | Kalshi_mid | high_alt | date | 6939 | 0.1064 | 0.1064 | 0.0000 | [-0.0004, 0.0004] | 0.4348 | 0.7426 | 1.0000 |
| market_residual | OOS_2026_JunSep | GBDT_MONO_RESID | logloss | Kalshi_mid | all_rows | gid | 19415 | 0.4912 | 0.4897 | -0.0015 | [-0.0032, 0.0001] | 0.9595 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | GBDT_MONO_RESID | logloss | Kalshi_mid | all_rows | date | 19415 | 0.4912 | 0.4897 | -0.0015 | [-0.0032, 0.0002] | 0.9580 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | GBDT_MONO_RESID | logloss | Kalshi_mid | high_alt | gid | 6939 | 0.3624 | 0.3623 | -0.0001 | [-0.0018, 0.0015] | 0.5517 | 0.8201 | 1.0000 |
| market_residual | OOS_2026_JunSep | GBDT_MONO_RESID | logloss | Kalshi_mid | high_alt | date | 6939 | 0.3624 | 0.3623 | -0.0001 | [-0.0018, 0.0016] | 0.5267 | 0.7952 | 1.0000 |
| market_residual | OOS_2026_JunSep | POSTCAL_ISO | brier | Kalshi_mid | all_rows | gid | 19415 | 0.1607 | 0.1602 | -0.0005 | [-0.0009, -0.0000] | 0.9810 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | POSTCAL_ISO | brier | Kalshi_mid | all_rows | date | 19415 | 0.1607 | 0.1602 | -0.0005 | [-0.0009, 0.0000] | 0.9745 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | POSTCAL_ISO | brier | Kalshi_mid | high_alt | gid | 6939 | 0.1066 | 0.1064 | -0.0002 | [-0.0005, 0.0001] | 0.8606 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | POSTCAL_ISO | brier | Kalshi_mid | high_alt | date | 6939 | 0.1066 | 0.1064 | -0.0002 | [-0.0005, 0.0002] | 0.8211 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | POSTCAL_ISO | logloss | Kalshi_mid | all_rows | gid | 19415 | 0.4910 | 0.4897 | -0.0013 | [-0.0025, -0.0001] | 0.9840 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | POSTCAL_ISO | logloss | Kalshi_mid | all_rows | date | 19415 | 0.4910 | 0.4897 | -0.0013 | [-0.0026, 0.0000] | 0.9730 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | POSTCAL_ISO | logloss | Kalshi_mid | high_alt | gid | 6939 | 0.3630 | 0.3623 | -0.0007 | [-0.0022, 0.0006] | 0.8601 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | POSTCAL_ISO | logloss | Kalshi_mid | high_alt | date | 6939 | 0.3630 | 0.3623 | -0.0007 | [-0.0022, 0.0009] | 0.8231 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | POSTCAL_BETA | brier | Kalshi_mid | all_rows | gid | 19415 | 0.1605 | 0.1602 | -0.0003 | [-0.0007, 0.0001] | 0.9120 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | POSTCAL_BETA | brier | Kalshi_mid | all_rows | date | 19415 | 0.1605 | 0.1602 | -0.0003 | [-0.0007, 0.0001] | 0.9105 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | POSTCAL_BETA | brier | Kalshi_mid | high_alt | gid | 6939 | 0.1064 | 0.1064 | -0.0000 | [-0.0003, 0.0003] | 0.5217 | 0.7952 | 1.0000 |
| market_residual | OOS_2026_JunSep | POSTCAL_BETA | brier | Kalshi_mid | high_alt | date | 6939 | 0.1064 | 0.1064 | -0.0000 | [-0.0003, 0.0004] | 0.4793 | 0.7753 | 1.0000 |
| market_residual | OOS_2026_JunSep | POSTCAL_BETA | logloss | Kalshi_mid | all_rows | gid | 19415 | 0.4904 | 0.4897 | -0.0007 | [-0.0018, 0.0004] | 0.9040 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | POSTCAL_BETA | logloss | Kalshi_mid | all_rows | date | 19415 | 0.4904 | 0.4897 | -0.0007 | [-0.0019, 0.0004] | 0.8916 | 1.0000 | 1.0000 |
| market_residual | OOS_2026_JunSep | POSTCAL_BETA | logloss | Kalshi_mid | high_alt | gid | 6939 | 0.3623 | 0.3623 | -0.0000 | [-0.0015, 0.0014] | 0.5277 | 0.7952 | 1.0000 |
| market_residual | OOS_2026_JunSep | POSTCAL_BETA | logloss | Kalshi_mid | high_alt | date | 6939 | 0.3623 | 0.3623 | -0.0000 | [-0.0016, 0.0017] | 0.4998 | 0.7853 | 1.0000 |

## 9. Frozen evaluator + blind recompute

- Frozen evaluator variants (taker, standard fee series, no-log):
  - LOGIT_RESID: {"n": 19415, "brier": 0.160465991363128, "brier_market": 0.1602213829513263, "brier_skill_vs_market": -0.0015266901789008358, "log_loss": 0.4902997353431004, "roi_post_fee": -0.01724225298309973, "pnl_post_fee_usd": -349.5054682207966}
  - GBDT_MONO_RESID: {"n": 19415, "brier": 0.16082997887659123, "brier_market": 0.1602213829513263, "brier_skill_vs_market": -0.0037984688064378602, "log_loss": 0.4911746663463041, "roi_post_fee": -0.01724225298309973, "pnl_post_fee_usd": -349.5054682207966}
  - POSTCAL_ISO: {"n": 19415, "brier": 0.16067190570565498, "brier_market": 0.1602213829513263, "brier_skill_vs_market": -0.0028118765799540757, "log_loss": 0.49097702599201115, "roi_post_fee": -0.01724225298309973, "pnl_post_fee_usd": -349.5054682207966}
  - POSTCAL_BETA: {"n": 19415, "brier": 0.16049433856480838, "brier_market": 0.1602213829513263, "brier_skill_vs_market": -0.001703615387997237, "log_loss": 0.4904010734820755, "roi_post_fee": -0.01724225298309973, "pnl_post_fee_usd": -349.5054682207966}
- Blind recompute (primary LOGIT_RESID): {"result": "REPRO_OK_NO_EDGE", "reproduction_ok": true, "promotion_edge": "FAIL", "brier_skill_vs_market": -0.0015266901789008358, "n_recomputed": 19415, "label_sanity": "OK"}
- Temp evaluator CSV/JSON dumps deleted after verification; raw `_preds.csv` kept only if verdict is EDGE/DEPLOYABLE FIX.

## 10. Verdict rationale and limits

- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). EDGE is structurally blocked: no local real-vig MLB book baseline B1_market_close (fs_parlay_legs/odds_hist/odds_api/quote_time_log/results/shadow_sim MLB rows=0), so dual-baseline gate cannot be met. A single Kalshi 2026 season caps any positive result at DEPLOYABLE FIX pending 2027 forward shadow. The 2026 KXMLBKS residual-over-mid gate did not pass both mid-beat and fee-adjusted ROI with BH/Holm and date/game-clustered CIs; verdict NO EDGE.
- Limits: (a) single Kalshi 2026 season, no local real-vig MLB book baseline (B1_market_close INCONCLUSIVE); (b) no 2027 season (forward-shadow only); (c) MLB has 0 rows in fs_parlay_legs, odds_hist.db, odds_api_historical, Dec-2026 quote_time_log, results.jsonl, shadow_sim, so CoS-064 slate_date/Dec-2026 F3 check is INCONCLUSIVE for MLB by construction; (d) translated_main_fair rows used=0; (e) no maker-ROI claim (0 MLB shadow rows); (f) all features strictly lagged causal; (g) top-rung reliability slope is OLS slope of outcome on prediction; (h) umpire rolling rate uses causal prior ug_<season> games joined through games.hp_ump_id because ug.umpire is null; (i) lineup rates use parsed starting lineups and statcast bg history; (j) paid feeds never used.

## Artifacts

- Script: `research/freebuff_runs/fbq838_ml_mlb_k_residual_over_kalshi_mid_manager_leash.py`
- Metrics: `research/freebuff_runs/fbq838_ml_mlb_k_residual_over_kalshi_mid_manager_leash.json`
- Report: `research/freebuff_runs/fbq838_ml_mlb_k_residual_over_kalshi_mid_manager_leash.md`
- OOS predictions CSV: retained=False (`fbq838_ml_mlb_k_residual_over_kalshi_mid_manager_leash_preds.csv` kept only if verdict EDGE or DEPLOYABLE FIX)
- Verified 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.
- No existing git-tracked study report overwritten; no bets/RFQs/APIs/secrets/live wiring; no git commit/push.
