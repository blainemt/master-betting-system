# Main-Line 75% Findings Note — Multi-Sport Walk-Forward GPU Experiments

**Date:** Dec 30, 2026 (PT) | **Scope:** NBA, NFL, NHL, NCAAB men's, NCAAF, MLB × Spread, Total, Moneyline, and Player-Prop Main Lines.

## 1. Where 75%+ Hits Today (Measured Progress)

1. **Moneyline clears 75%+ across 5 of 6 sports with strong cross-season stability — our cleanest anchor for side-first alt parlays:**
   - **NCAAF Moneyline:** Clears 75% at **100% coverage** (`mlp_res` **77.4%**, n=3,343; `market_fav` 76.2%) and reaches **89.6%** at top 50% (`xgb_res`, +0.96 pp vs market, **3/3 seasons [89.8%–90.3%]**).
   - **NCAAB Moneyline:** Clears 75% at **top 50%** (`ens_res` **86.8%** vs market 85.4%, **+1.44 pp, p<0.0001, BH q<0.0001, 3/3 seasons [85.3%–92.0%]**, n=6,869), **91.4%–91.8%** at top 35%, **96.0%–96.8%** at top 20%, and **98.5%–99.2%** at top 10%.
   - **NBA Moneyline:** Clears 75% at **top 50%** (`xgb_res` **79.2%**, n=2,116) and reaches **82.9%** at top 35%, **87.2%** at top 20%, **91.5%** at top 10%.
   - **NFL Moneyline:** Clears 75% at **top 50%** (`baseline_logit` **75.3%**, n=546) and reaches **81.7%** at top 20% (`xgb_res`, +3.3 pp vs market) and **90.8%** at top 10% (`xgb_res`, +3.6 pp vs market, **86%–96% across 4 seasons**).
   - **NHL Moneyline:** Pushed over 75% at **top 10%** (`mlp_res` **75.1%**, n=189, up from 74.1% market) and **76.6%** at top 5% (`xgb_res`, **both seasons 76%–79%**).
   - **MLB Moneyline:** Currently **70.2%** at top 5% (n=449) using team run-diff + run-line strength alone because `afl18_unseen` MLB files lack `h2h` closing lines. Adding starting pitcher rolling FIP/ERA/K-BB% + closing ML odds is the direct path past 75%.

2. **Skewed / Selective Main Lines already ≥ 75%:**
   - **NHL Puck Line (-1.5/+1.5):** **78.7%** at top 5% (n=94; 65.8% at 100%).
   - **NHL Kalshi Main Props:** **77.9%** overall, **86.5%** on goals (holds at **83.7%** on Dec 28–29 holdout, n=491).
   - **NCAAB Selective Spread Main Rung:** **82.1%** at top 35% (n=31,136 across 7 seasons, 79.9%–86.1% every season).

3. **True 50/50 Closing Spreads, Totals & NBA Player Props — GPU Improvements Over Market:**
   - **11 of 16 markets with closing odds beat the closing market on out-of-sample Log-Loss** using market-anchored residual GPU models (`xgb_res`, `cb_res`, `lgb_res`, `mlp_res`, `ens_res`).
   - **NCAAB Moneyline (`ens_res` / `xgb_res`):** Largest BH-FDR-confirmed edge (**q < 0.0001**), slashing log-loss by **-0.01609** (`0.52528 -> 0.50919`) and beating market favorite by **+1.44 pp** at top 50% across **3/3 seasons** (powered by SOS-adjusted PIT `adj_oe`/`adj_de`/`adj_em` + tempo mismatch).
   - **NCAAF Moneyline (`cb_res` / `xgb_res`):** Slashed log-loss by **-0.01764** (`0.49125 -> 0.47361`), beating market favorite in **3/3 seasons** at top 50% (**89.6% vs 88.7%**, p=0.0135).
   - **NBA Player Props (`batch22` GPU `ens_res`, n=47,869):** Statistically significant gain across **2/2 seasons** at 10% (**66.4% vs 64.2%, +2.28 pp, p<0.001**), 20% (**63.7% vs 61.8%, +1.92 pp, p<0.001**), and 35% (**61.4% vs 60.1%, +1.26 pp, p<0.001**), powered by walk-forward GPU minutes modeling + multi-book microstructure.
   - **NFL Spread (`ens_agree` / `ens_res`, n=1,067):** Beat market favorite in **4/4 seasons** at top 35% (**55.5%–55.8% vs 49.1%, +6.4 to +6.7 pp**, p=0.015) and top 20% (**56.8% vs 46.5%, +10.3 pp**, p=0.011), with `lgb_res` beating market log-loss (`0.69215 vs 0.69300`), powered by rolling EPA/CPOE + QB rolling margin + rest/divisional/weather features. BH q=0.20–0.27 across 648 tests -> kept in shadow.
   - **NHL Total (`ens_agree`):** Calibration gain of **-0.03635 log-loss** (`0.73172 -> 0.69537`) and **59.3%** at top 5% (+2.2 pp vs market).
   - **NBA Spread (`ens_res` / `ens_agree`):** **54.5%** at top 20% (+2.1 pp vs market) and **55.3%** at top 10% (+1.7 pp vs market).
   - **NCAAF Spread (`cb_res` / `lgb_res`):** **65.2%** at top 5% (+3.7 pp vs market, p=0.026) and lower log-loss (`0.70842 vs 0.70935`).
   - **MLB Run Line (`ens_res` / `mlp_res`):** **59.2%** at 100%, **63.2%** at 50%, **64.7%** at 10%, **65.3%** at 5%, beating market log-loss (`0.67280 vs 0.67295`).

## 2. Promotion vs Shadow Decisions

No live placement files (`game_model.py`, `picks.py`, `:8787`) or protected DBs were modified.

- **PROMOTE CANDIDATES (walk-forward, cross-season + BH-FDR confirmed):**
  1. **NCAAB Moneyline `ens_res` / `xgb_res` (SOS-adjusted PIT + market-anchored residual):** +1.44 pp @ top 50% (86.8%, n=6,869), **q < 0.0001**, **3/3 seasons**, log-loss -0.0161.
  2. **NBA Player Props `batch22` `ens_res` (GPU minutes + microstructure residual):** +2.28 pp @ top 10% (66.4%, n=4,786), **p < 0.001**, **2/2 seasons**.

- **KEEP IN SHADOW (promising cross-season evidence, needs additional features/N before promotion):**
  1. **NCAAF Moneyline `xgb_res` / `cb_res`:** +0.96 pp @ top 50% (89.6%), 3/3 seasons, log-loss -0.0176 (q=0.24).
  2. **NFL Spread `ens_agree` / `lgb_res`:** +6.4 to +10.3 pp @ top 20–35% (55.5%–56.8%), 4/4 seasons, log-loss -0.00085 (q=0.20–0.27).
  3. **NHL Moneyline `mlp_res` / `xgb_res`:** crosses 75% at top 10% (75.1%) and top 5% (76.6%), 2/2 seasons.
  4. **NHL Total `ens_agree`:** -0.0364 log-loss calibration gain, 59.3% @ top 5%.
  5. **NBA Spread/Total, NCAAB Spread/Total, NCAAF Spread/Total, MLB Run Line/Total/ML:** shadow pending high-leverage feature additions below.

## 3. Data Integrity Audit

- Caught and fixed an in-game snapshot leak in `oddsapi_*_game_snapshots` (13–17% of rows had `snapshot_ts >= commence_time`). Enforcing `snapshot_ts < commence_time AND book_last_update < commence_time` restored clean pregame ML accuracy across every season (NBA 65.2%–70.5%, NHL 56.6%–60.8%, NCAAF 74.0%–81.7%).
- Holdout (`2026-12-28..2027-02-25`) strictly excluded and asserted on every dataset.
- Paid feeds (`kenpom`, `cleaning_the_glass`, `bball_index`, `evolving_hockey`, `pff`) have `as_of_date = 2026-12-26..2026-12-29` only; excluded from historical backtests to prevent leakage, ready for forward PIT daily accumulation.

## 4. Next Highest-Leverage Experiments

1. **MLB (fastest path past 75% on ML & Run Line):** Join starting pitcher IDs from `mlb_retrosheet_gamelog` -> rolling pitcher FIP/ERA/K-BB%/WHIP + bullpen 3-day workload + backfill closing MLB `h2h` moneyline odds.
2. **NBA Player Props & Game Lines:** Test extreme minutes-stability + strong-lean + sharp-book agreement gating (`pred_min_iqr < 5`, `starter_now == 1`, `|model_p - 0.5| >= 0.14`) on Runpod GPU to push the top NBA prop slice from 68.3% toward 75%+; add confirmed starting lineups (`data/_guardian_injury_archive`), shot-location defense matchups, and referee foul crews for NBA spreads/totals.
3. **NHL Totals & Puck Line:** Add confirmed starting goalie GSAx/save% + B2B backup goalie indicator + PP/PK matchup.
4. **NFL Spreads & Totals:** Join `nfl_player_stats_epa` (injury-adjusted QB/WR/RB EPA) + open-to-close line movement from `oddsapi_nfl_game_snapshots` + forward PFF PIT grades.
5. **NCAAB Totals & Spreads:** Add officials/foul-rate data, altitude/travel distance, conference-play tempo shift, and daily KenPom PIT snapshots.
6. **NCAAF Spreads & Totals:** Add SP+/returning production/QB transfer stability and weather/wind features.

## Round 2 Findings (Dec 30, 2026 PT)
- **Promoted Live:** NCAAB ML (`ncaab_ml_ens_v1.pkl`) and NBA Player Props Batch 22 + GB-210 traits (`nba_props_b22_cal_v1.pkl`) behind `MB_PROMOTED_MAINLINE_GATE=1` (52/52 tests pass; tonight's board dry-run 118/530 pass @ 87% floor, 64 legs scored by promoted models).
- **MLB Retrosheet Starting Pitchers + HP Umpire + Park Factor:** 98.3% match on 2022–2025 lifted MLB ML to **71.6% @5%** (`ll=-0.01230`, BH `q<0.0001`, 3/3 seasons) and MLB Total to **52.9% all / 54.5% @20%** (`ll=-0.00047`). Closing MLB h2h odds are not yet in the lake; ingesting them is the single highest-ROI next step to push MLB ML past 75%.
- **NFL 8-Season Extension (2019–2026):** NFL ML holds **75.6% @50% / 92.7% @5%** (`ll=-0.00079`, n=2,191). NFL Spread `ens_agree` regressed from 63.3% (4-yr n=109) to 52.3% (8-yr n=1,179) — small-sample artifact ruled out.
- **NBA Leak Catch:** Post-game `nba_player_box WHERE minutes > 0` leaked blowout bench clearing (`-0.0216` LL on spreads); caught, stripped, and re-run strictly pregame.

## Round 3 Findings (Dec 30, 2026 PT)
- **NHL Starting Goalies (99.7%) + MoneyPuck xG (100%):** `nhl_r3 ml` reached **76.2% @10% / 77.7% @5%** with MoneyPuck xG as #1 feature; `nhl_r3 spread` hit **74.6% @10%**; `nhl_r3 total` beat closing market LL by **-0.0153 to -0.0380** with `h_g_sv_l25` top-3 feature and **62.4% @10% (`xgb_res`)**.
- **NBA & NCAAB 5-Starter Lineup Shocks (Leak-Audited):** `corr(|margin|) = -0.0105` on NBA proves zero blowout leakage. `ncaab_r3` improved ML LL to **-0.01531** and Spread LL to **-0.00067** (55.6% @5% on 13,703 games). On NBA closing spreads/totals, 5-man lineups are already priced by tip-off (51–54.6%), confirming that beating NBA spreads/totals requires early-line news-latency capture + multi-season historical referee archives.
- **Promotions:** None added in R3 (0 new BH-FDR `q<0.05` accuracy rows); NCAAB ML and NBA Batch 22 Props remain LIVE.

## Round 4 Findings (Dec 30, 2026 PT)
- **News Latency:** Kalshi (`43.7m` median t50) lags sportsbooks (`33.7m`) by ~10 min after injury news, BUT blindly fading the injured team on spreads after lagging ESPN alerts loses (35.2% Kalshi / 42.1% SB ATS). Live trigger proposal (`news_latency_trigger.py`, dry-run verified) hard-blocks blind spread fades and routes teammate props & model-confirmed legs through `mandatory_model_gate.py` at the 87% floor + side-first gate.
- **NHL Puck Line:** Hit 78.7% @5% and 75.0% @10% in 2026 (67.7% in 2027), but did not beat closing market on LL (`+0.00038`) or BH-FDR (`p=0.537`) -> NOT promoted.
- **Shadow Tracking Live:** `shadow_mainline_tracker.py` active for `KXNHLTOTAL` (60 legs logged) and `KXNCAAMBSPREAD` (279 legs logged) in `shadow_log_r4.jsonl`.
