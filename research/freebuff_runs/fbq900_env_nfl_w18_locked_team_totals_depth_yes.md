# FBQ-900 — Seed-locked / eliminated NFL W17-18 team totals and depth-player YES rungs

**Verdict: NO EDGE** (EDGE=false, deployable=false; confidence: medium-high for NO EDGE on the specified W17-18 cells; 1H proxy and Dec-2026 F3 gaps remain).
Date: 2026-12-28. Research only: no bets, no APIs, no SQLite, no git push. Holdout max: 2026-12-27.

**Strongest counterargument first:** The parent mechanism is real (-35.9pp snap share for seed_locked starters) and books de-list starters, so team totals might be the only tradable expression. In corrected historical data, seed_locked team totals do NOT go under more than chance (46.2% under, n=26, mean team points 0.20 below derived line), and the usable real-vig depth YES legs go the opposite way (W17-18 role-other over hit 37.8% on nothing-to-play teams vs 52% ask).

## 1. Data, coverage, and fixed split
- Schedules: `data/raw/nfl_games.csv` REG 2012-2026; W17-18 scored games 2012-2025 = 303. Verified empirically that positive `spread_line` = home favored; team totals derived as `total_line/2 +/- spread_line/2`.
- Lock states: re-used AC1228-5 scenario-enumeration builder; historical 2012-2025 lock classes match parent JSON: **True**. Seed-locked team-weeks 2012-2025 = 26; nothing-to-play = 287.
- Team-total panel W17-18 2012-2025: 594 team-weeks after excluding 12 pushes (raw 606; seed_locked n=26). `data/odds_hist.db` has NFL player props only (no team totals/spreads), so historical closes use real-vig closing `total_line`/`spread_line`/`over_odds`/`under_odds` from `nfl_games.csv`; no SQLite opened.
- 1H totals: PBP quarter scores (`nfl_pbp_quarters.parquet`, qtr==2 cumulative) give 1H team rows=192 and games=96 for 2023-2025. **No real 1H total lines or Kalshi 1H markets exist on disk**; 1H tests use a 0.5x full-game-total PROXY line and vig-ask sensitivity only (no real 1H ask claim).
- Historical props: real-vig consensus main lines (median >=4 books, vig 1%-15%, no `translated_main_fair` rows) from `research/feature_mart/prop_lines/sport=americanfootball_nfl/part-0.parquet`; matched 2023-2025 legs=11772, W17-18 locked-state legs=857, in 0.35-0.70 ask band=856.
- Dec-2026 Kalshi: quote_time_log KXNFL series rows=157458 ({'KXNFLSPREAD': 86562, 'KXNFLTOTAL': 64144, 'KXNFLGAME': 6752}) across **19 ET snapshot dates**; KXNFLTOTAL valid pregame rows=64076, mapped games=49. `results.jsonl` has **0 settled KXNFL rows**, so F3 is **INCONCLUSIVE** per Guardrail 2. Extended diagnostic split: train 2026-12-03..12-10 (15 games), test 2026-12-11..2026-12-27 (32 scored games), zero game overlap = True.
- Walk-forward: strict chronological expanding seasons (train seasons < test season); historical models test 2016-2025 for schedule/box features and 2021-2025 for PBP features. No Nov 28-29 2026 fitting.

## 2. Mechanism / descriptive rates (strongest counterargument)
W17-18 2012-2025 team-total under rates (derived real closing team total; break-even ~50% before vig):

| Lock class | n | Under rate | Mean team pts | Mean derived line | Mean pts - line | Mean team spread |
|---|---:|---:|---:|---:|---:|---:|
| seed_locked | 26 | 0.462 | 19.38 | 19.59 | -0.20 | -2.63 |
| clinched_not_locked | 145 | 0.469 | 25.81 | 24.71 | +1.10 | +4.81 |
| eliminated | 257 | 0.502 | 19.77 | 19.65 | +0.13 | -4.10 |
| alive | 166 | 0.542 | 23.08 | 22.95 | +0.14 | +2.36 |

- Game total under: all W17-18 0.502 (n=301); games with a seed_locked team 0.542 (n=24); both teams nothing-to-play 0.485 (n=68).
- 1H PROXY team under (2023-2025): seed_locked 0.444 (n=9); eliminated 0.473 (n=74); alive 0.500 (n=60). 1H game proxy with seed_locked team: 0.500 (n=8).
- Deep-depth (role=other) main-line YES/over hit rates in W17-18 2023-2025: seed_locked 1 legs hit 1.000 vs ask 0.533; clinched_not_locked 12 legs hit 0.417 vs ask 0.523; eliminated 33 legs hit 0.364 vs ask 0.519; alive 27 legs hit 0.444 vs ask 0.518.

## 3. Registered looks — Family A (team totals & 1H proxy, 10 cells)
n<30 flagged insufficient and BH p set to 1. Price-matched placebo permutes lock label within week x line-bin strata (1,000 perms).

| Cell | n | Dates | Hit | Mean ask | Fair B1 | Hit-fair (pp) | ROI post-fee | Game 95% CI | p(ROI<=0) | BH q | Holm p | Placebo diff (pp) | Placebo p |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| seed_locked_team_total_under | 26 | 13 | 0.462 | 0.515 | 0.500 | -3.8 | -14.0% | [-47.8%, 19.7%] | n/a (n<30) | 1.000 | 1.000 | -4.6 | 0.672 |
| eliminated_team_total_under | 257 | 27 | 0.502 | 0.519 | 0.500 | 0.2 | -7.1% | [-18.5%, 4.9%] | 0.895 | 1.000 | 1.000 | 0.5 | 0.909 |
| clinched_not_locked_team_total_under | 145 | 30 | 0.469 | 0.516 | 0.500 | -3.1 | -12.7% | [-27.5%, 1.5%] | 0.955 | 1.000 | 1.000 | -4.0 | 0.485 |
| alive_team_total_under | 166 | 32 | 0.542 | 0.518 | 0.500 | 4.2 | 0.8% | [-13.9%, 15.5%] | 0.456 | 1.000 | 1.000 | 6.1 | 0.194 |
| seed_locked_game_total_under | 24 | 13 | 0.542 | 0.515 | 0.499 | 4.3 | 0.9% | [-37.7%, 39.5%] | n/a (n<30) | 1.000 | 1.000 | 5.7 | 0.576 |
| both_teams_nothing_to_play_game_total_under | 68 | 19 | 0.485 | 0.519 | 0.503 | -1.8 | -10.2% | [-31.9%, 11.5%] | 0.821 | 1.000 | 1.000 | -1.3 | 0.844 |
| seed_locked_team_1h_under_proxy | 9 | 4 | 0.444 | 0.526 | 0.500 | -5.6 | -19.3% | [-77.8%, 34.2%] | n/a (n<30) | 1.000 | 1.000 | -11.5 | 0.734 |
| eliminated_team_1h_under_proxy | 74 | 12 | 0.473 | 0.526 | 0.500 | -2.7 | -13.8% | [-34.9%, 4.6%] | 0.923 | 1.000 | 1.000 | -4.0 | 0.650 |
| alive_team_1h_under_proxy | 60 | 15 | 0.500 | 0.525 | 0.500 | 0.0 | -8.6% | [-32.3%, 14.2%] | 0.766 | 1.000 | 1.000 | 1.3 | 0.880 |
| seed_locked_game_1h_under_proxy | 8 | 4 | 0.500 | 0.527 | 0.500 | 0.0 | -9.5% | [-76.9%, 57.1%] | n/a (n<30) | 1.000 | 1.000 | -2.6 | 0.934 |

## 4. Registered looks — Family B (deep-depth & backup YES rungs, 8 cells)
Real-vig consensus over ask (no synthetic fair-as-ask rows), ask 0.35-0.70; price-matched placebo permutes lock label within market x ask-bin strata.

| Cell | Role | n | Dates | Hit | Mean ask | Fair B1 | Hit-fair (pp) | ROI post-fee | Game 95% CI | p(ROI<=0) | BH q | Holm p | Placebo p |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| seed_locked_depth_YES | other | 1 | 1 | 1.000 | 0.533 | 0.497 | 50.3 | 80.5% | [80.5%, 80.5%] | n/a (n<30) | 1.000 | 1.000 | 0.133 |
| nothing_to_play_depth_YES | other | 34 | 8 | 0.382 | 0.519 | 0.487 | -10.5 | -30.9% | [-65.7%, 6.3%] | 0.945 | 1.000 | 1.000 | 0.727 |
| eliminated_depth_YES | other | 33 | 7 | 0.364 | 0.519 | 0.487 | -12.3 | -34.3% | [-68.9%, 4.8%] | 0.957 | 1.000 | 1.000 | 0.582 |
| clinched_not_locked_depth_YES | other | 12 | 6 | 0.417 | 0.523 | 0.490 | -7.4 | -20.7% | [-100.0%, 21.9%] | n/a (n<30) | 1.000 | 1.000 | 0.852 |
| alive_depth_YES | other | 27 | 11 | 0.444 | 0.518 | 0.486 | -4.1 | -18.9% | [-57.9%, 23.8%] | n/a (n<30) | 1.000 | 1.000 | 0.495 |
| seed_locked_backup_YES | backup | 1 | 1 | 1.000 | 0.535 | 0.500 | 50.0 | 79.8% | [79.8%, 79.8%] | n/a (n<30) | 1.000 | 1.000 | 0.316 |
| nothing_to_play_backup_YES | backup | 100 | 11 | 0.420 | 0.526 | 0.493 | -7.3 | -23.3% | [-45.2%, -1.3%] | 0.981 | 1.000 | 1.000 | 0.038 |
| alive_backup_YES | backup | 106 | 14 | 0.519 | 0.526 | 0.493 | 2.6 | -4.9% | [-20.7%, 9.3%] | 0.746 | 1.000 | 1.000 | 0.461 |

- Global BH/Holm across A+B (18 cells): min global BH q=1.000, min global Holm p=1.000, any significant=False.

## 5. Walk-forward model and feature discovery
- Baseline W17-18 team-total-under model (lockclass + week18 + is_home + line + spread; L2 logistic, game-group OOF Platt calibration), OOS 2016-2025 n=469: Brier model 0.2558 vs B1 fair 0.2500 vs B1 ask 0.2505; skill vs fair -2.30%, vs ask -2.08%; logloss model 0.7048 vs fair 0.6931; AUC 0.445; ECE 0.089.

New candidate variables WF-tested one at a time (expanding seasons; delta logloss = base - feature, positive = feature better; game-cluster bootstrap):

| Feature | Dimension | Test seasons | n | Delta logloss (pp) | 95% CI (pp) | p two | BH q | Holm p | Coef mean | Share positive | Skill vs B1 fair |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| opp_nothing_to_play | motivation | 2013-2025 | 562 | 0.10 | [-0.08, 0.27] | 0.274 | 0.411 | 1.000 | 0.030 | 0.54 | -1.7% |
| top_seed_locked | motivation/rest intensity | 2013-2025 | 562 | 0.22 | [-0.18, 0.59] | 0.272 | 0.411 | 1.000 | 0.277 | 1.00 | -1.5% |
| rest_diff | schedule/fatigue | 2013-2025 | 562 | -0.21 | [-0.90, 0.44] | 0.569 | 0.640 | 1.000 | 0.004 | 0.31 | -2.1% |
| dome | environment/physicality | 2013-2025 | 562 | -0.35 | [-0.96, 0.21] | 0.247 | 0.411 | 1.000 | -0.144 | 0.08 | -2.6% |
| team_prior5_pts_minus_line | form/hidden luck (box scores) | 2013-2025 | 562 | -0.28 | [-0.87, 0.28] | 0.329 | 0.423 | 0.270 | 0.186 | 1.00 | -2.4% |
| opp_def_prior5_pts_allowed | opportunity quality/opponent defense | 2013-2025 | 562 | -0.06 | [-0.49, 0.35] | 0.829 | 0.829 | 0.440 | -0.147 | 0.31 | -2.0% |
| pace_prior5_plays | scheme/pace (PBP) | 2021-2025 | 314 | 1.49 | [0.12, 3.19] | 0.030 | 0.247 | 1.000 | 0.188 | 1.00 | -2.9% |
| pass_rate_prior5 | scheme/shot diet (PBP) | 2021-2025 | 314 | 0.19 | [-0.08, 0.48] | 0.179 | 0.411 | 1.000 | -0.025 | 0.40 | -4.0% |
| opp_def_epa_prior5 | opponent defense quality (PBP) | 2021-2025 | 314 | 2.11 | [-0.02, 4.63] | 0.055 | 0.247 | 1.000 | 0.251 | 0.80 | -2.0% |

## 6. Dec-2026 Kalshi F3 (extended diagnostic; gate INCONCLUSIVE)
- F3 status: **INCONCLUSIVE** — results.jsonl has 0 settled KXNFL rows (cannot join full quote_time_log to outcomes per CoS-064 Guardrail 2)
- Coverage: quote_time_log KXNFL rows=157458, ET snapshot dates=19, KXNFLTOTAL valid rows=64076, mapped games=49; results.jsonl rows=34399, settled KXNFL rows=0.
- Split: train 15 games (Dec 3-10), test 32 scored games (Dec 11-27), zero overlap. Main closing-line rung per game.
- Test metrics (n=32, dates=9): Brier model 0.2729 vs B1 close 0.2489 vs Kalshi mid 0.2481; logloss model 0.7409 vs B1 0.6910 vs mid 0.6893; hit 0.531; ECE model 0.146 / B1 0.083.
- Model beats B1 close on Brier: False; beats Kalshi mid on Brier: False.

| F3 strategy cell | n | n games | n dates | Hit | Mean ask | ROI post-fee | Game 95% CI | p(ROI<=0) | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| f3_any_edge5 | 19 | 19 | 8 | 0.421 | 0.500 | -19.4% | [-60.1%, 21.7%] | 0.776 | 1.000 | 1.000 |
| f3_any_edge10 | 11 | 11 | 8 | 0.364 | 0.495 | -29.7% | [-82.5%, 23.8%] | 0.831 | 1.000 | 1.000 |

## 7. Live 2026 W17/W18 context (forward check before 2027-01-10)
- 2026 W17: {'eliminated': 16, 'clinched_not_locked': 9, 'alive': 7}; seed_locked teams = []; clinched_not_locked = ['BUF', 'CAR', 'CHI', 'DEN', 'DET', 'JAX', 'MIN', 'SEA', 'SF']; slate dates = ['2026-12-31', '2027-01-02', '2027-01-03', '2027-01-04'].
- 2026 W18: {'eliminated': 17, 'clinched_not_locked': 10, 'alive': 3, 'seed_locked': 2}; seed_locked teams = ['BUF', 'SF']; clinched_not_locked = ['CAR', 'CHI', 'CIN', 'DEN', 'DET', 'JAX', 'KC', 'MIN', 'NYG', 'SEA']; slate dates = ['2027-01-10'].
- W18 provisional locked games: [{'game_id': '2026_18_SF_ARI', 'gameday': '2027-01-10', 'away_team': 'SF', 'home_team': 'ARI', 'total_line': nan, 'spread_line': nan}, {'game_id': '2026_18_NYJ_BUF', 'gameday': '2027-01-10', 'away_team': 'NYJ', 'home_team': 'BUF', 'total_line': nan, 'spread_line': nan}] (W18 lines not posted yet; refresh after W17 results, before 2027-01-10).
- Refresh vs parent: With updated 2026 week-16 scores, CIN is clinched_not_locked (was provisional seed_locked in AC1228-5); BUF and SF remain provisional seed_locked.

## 8. Verdict, missing proof, next branches
- **Verdict: NO EDGE**; confidence: medium-high for NO EDGE on the specified W17-18 cells; 1H proxy and Dec-2026 F3 gaps remain.
- Why the hypothesis missed:
  - Seed_locked W17-18 real team-total sample is tiny (n=26 team-weeks over 2012-2025, 21 games; recent 2023-2025 n=9) and under rate is 46.2%, below the 50% break-even.
  - No real 1H team-total lines or Kalshi 1H markets exist on disk; 1H proxy under rates are 44.4% (seed_locked team, n=9) and 50.0% (seed_locked games, n=8).
  - Historical real-vig prop lines exist only as main lines; W17-18 deep-depth ('other') YES legs are mostly eliminated teams (n=33) and hit 36.4%, below the 52% ask (not underpriced); seed_locked depth n=1.
  - Dec-2026 Kalshi KXNFLTOTAL has 19 ET snapshot dates and 64k valid rows, but results.jsonl has 0 settled KXNFL rows so F3 is INCONCLUSIVE per Guardrail 2; in the extended 32-game diagnostic the model does not beat both B1 close and Kalshi mid on Brier/logloss and n<50.
  - No cell passes n>=50 over >=15 ET dates, game/date-clustered ROI CI lower bound >0, global BH q<=0.05, Holm<=0.05, and positive price-matched placebo.
- Next branches:
  - After 2026 W17 finishes (Jan 4), refresh W18 lock states and capture live Jan-10 Kalshi NFL team-total/alt-rung asks plus official game-day inactive news; run a pre-registered seed_locked team-total under and deep-depth YES test with real asks.
  - Acquire real book team-total and 1H total closing lines/asks (currently only derived from game total+spread and half-game proxy) and test the conditional structure: eliminated team under / opponent-quality interaction and eliminated-vs-clinched asymmetry with price-matched placebos.

## 9. Guardrails and artifacts
- No synthetic asks (`translated_main_fair` banned); historical props use real-vig consensus over ask. Team totals use real closing total/spread + game-total vig ask sensitivity (labelled; no real team-total ask on disk). No maker-ROI claim. No SQLite opened. ET slate dates used for all joins; Kalshi snapshot dates converted UTC->America/New_York. F3 INCONCLUSIVE because results.jsonl has 0 settled KXNFL rows.
- No EDGE/DEPLOYABLE FIX, so no `_preds.csv` written (target preds file not created).
- Artifacts: `research/freebuff_runs/fbq900_env_nfl_w18_locked_team_totals_depth_yes.py`, `research/freebuff_runs/fbq900_env_nfl_w18_locked_team_totals_depth_yes.json`, `research/freebuff_runs/fbq900_env_nfl_w18_locked_team_totals_depth_yes.md`.
