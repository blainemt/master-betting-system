# FBQ-973: Season-phase drift of book prop errors (first 15 vs mid vs final 15 team games)

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: high.

**Strongest counterargument first:** The market may already price season-phase effects, and at real Kalshi taker fees (ceil(0.07*p*(1-p)*100)/100) plus spreads up to 5c any remaining calibration gap is likely smaller than execution cost; the multi-season historical prices are real-vig book consensus proxies, not executable Kalshi asks, and F3 Dec-2026 covers only a mid-season window with no early/late phase variation.

Research only. Read-only derived parquet/JSONL inputs; no SQLite opened, no bets/Trading API/RFQ, no live model/recorder/watchdog/port 8787/forever2.sh or running process touched, no credentials read, no git push. All new files under `research/freebuff_runs/`.

## 1. Data, fixed splits, and guardrails

- Historical primary panel: `hist_legs.parquet` real-vig consensus/book-contract prop rows only for NBA, NHL, NFL (2023-24..2025-26); `fair_eq_ask_rate=0`, no translated_main_fair; two sides per line with ask in [0.05, 0.97); NBA known DNP excluded via nba_box.
- Historical team-game mapping: NBA event->numeric gid via events + nba_games bundle + nba_box; NHL via nhl_hist_legs player->pid + nhl_box; NFL via nfl_clean; fallback game-average team game number where player-team is unmapped (reported below).
- Phase definition: NBA/NHL early `game_no <= 15`, late `game_no > total_games - 15`, else mid. NFL is 17 games, so first-15 and last-15 overlap; NFL uses proportional 3-game thresholds (15/82 of 17) as supporting replication only.
- Fixed expanding walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; zero game overlap and chronological split checked below. 2026-27 is covered by the Dec-2026 F3 real-Kalshi execution check (Design B).
- F3: `quotes_compact.parquet` + `results.jsonl`, ET slate_date, cutoff 2026-12-26 (Dec 27 holdout excluded), T-60 entry (last snapshot minutes_to_tip>=60), real Kalshi prop asks only, spread<=0.05, ask in [0.05,0.97), exact taker fee `ceil(0.07*p*(1-p)*100)/100`; DNP/void excluded. Canonical FBQ-911 Design B folds; fits use only each fold's earlier training dates; Nov 28-29 excluded.
- Historical `yes_ask/no_ask` are real-vig consensus/contract asks (not executable Kalshi); no maker claims. Historical fee-adjusted rule is tested only if the phase effect is replicated.

### Coverage
- Historical sides rows: **224,623**; dates: 564; games: 2053; phase-null lines dropped: 2228.
- Team mapping rates: NBA 1.000, NHL 0.971, NFL 1.000; fallback game-average used on 0.003 of sides.
- OOS phase counts by sport: {'NBA|early': 15754, 'NBA|late': 13158, 'NBA|mid': 51980, 'NFL|early': 10336, 'NFL|late': 8510, 'NFL|mid': 37456, 'NHL|early': 2420, 'NHL|late': 2096, 'NHL|mid': 7624}
- F3 full settled entry universe (all sports): **29,269** unique tickers / **21** ET dates (2026-12-03 00:00:00..2026-12-26 00:00:00); 15+ dates & 23k+ legs gate: **True**.
- F3 prop analysis panel (NBA/NHL prop series, both sides at T-60, filters): **16,785** legs / 19 ET dates; sports {'NBA': 14414, 'NHL': 2371}; phases {'mid': 16767, nan: 18}; team mapping 0.999.
- Split audit: `{"fold_1": {"train_seasons": ["2023-24"], "test_seasons": ["2024-25"], "n_train": 75289, "n_test": 74092, "train_max_date": "2024-04-18", "test_min_date": "2024-09-05", "game_overlap": 0, "chronological": true, "train_dates": 187, "test_dates": 190}, "fold_2": {"train_seasons": ["2023-24", "2024-25"], "test_seasons": ["2025-26"], "n_train": 149381, "n_test": 75242, "train_max_date": "2025-04-17", "test_min_date": "2025-09-04", "game_overlap": 0, "chronological": true, "train_dates": 377, "test_dates": 187}}`

## 2. Primary test: phase calibration error under raw real-vig fair

- Statistic: `D_edge = 0.5*((Brier_early - Brier_mid) + (Brier_late - Brier_mid))` on pooled OOS test rows (F1 test 2024-25 + F2 test 2025-26), raw `fair` vs binary `y`; positive = edge phases worse calibrated.
- **D_edge = 0.000761**; ET-date-clustered 95% CI [-0.0003, 0.0018], p=0.1389 (clusters=377); game-clustered 95% CI [-0.0001, 0.0017], p=0.0940 (clusters=1397).
- Early-mid = 0.000342 (CI [-0.0011, 0.0017], p=0.6367); late-mid = 0.001179 (CI [-0.0002, 0.0026], p=0.1069).
- Season-level replication (D_edge per test season, p): {'test_2024-25': (0.000984, 0.2099), 'test_2025-26': (0.000566, 0.3668)}; positive point estimate in both test seasons: **True** (sign replication only; neither fold CI excludes zero).
- Per-sport D_edge (ET-date): NBA: 0.000573 (CI [-0.0005, 0.0017], p=0.3198), NHL: 0.002381 (CI [-0.0020, 0.0068], p=0.3068), NFL: 0.000647 (CI [-0.0016, 0.0027], p=0.5827)

Representative phase calibration table (Brier vs fair, ECE, hit-fair shift) is in the JSON (`phase_tables`). Selected NBA/NHL/NFL pooled rows:

| Sport | Season | Phase | n | Brier raw | ECE10 | hit-fair (pp) |
|---|---|---|---:|---:|---:|---:|
| NBA | 2024-25 | early | 7434 | 0.245371 | 0.01482 | +0.00 |
| NBA | 2024-25 | late | 6864 | 0.246306 | 0.01136 | +0.00 |
| NBA | 2024-25 | mid | 26644 | 0.245450 | 0.00636 | +0.00 |
| NBA | 2025-26 | early | 8320 | 0.246210 | 0.00518 | +0.00 |
| NBA | 2025-26 | late | 6294 | 0.246888 | 0.00472 | +0.00 |
| NBA | 2025-26 | mid | 25336 | 0.245811 | 0.00922 | +0.00 |
| NFL | 2024-25 | early | 5154 | 0.241777 | 0.00931 | -0.00 |
| NFL | 2024-25 | late | 4252 | 0.242552 | 0.00521 | -0.00 |
| NFL | 2024-25 | mid | 17728 | 0.240842 | 0.01021 | -0.00 |
| NFL | 2025-26 | early | 5182 | 0.248042 | 0.01853 | -0.00 |
| NFL | 2025-26 | late | 4258 | 0.247726 | 0.00595 | -0.00 |
| NFL | 2025-26 | mid | 19728 | 0.247563 | 0.00977 | -0.00 |
| NHL | 2024-25 | early | 1242 | 0.247932 | 0.03683 | -0.00 |
| NHL | 2024-25 | late | 1070 | 0.244333 | 0.02483 | -0.00 |
| NHL | 2024-25 | mid | 3704 | 0.242943 | 0.00569 | -0.00 |
| NHL | 2025-26 | early | 1178 | 0.236274 | 0.02041 | -0.00 |
| NHL | 2025-26 | late | 1026 | 0.247922 | 0.03795 | -0.00 |
| NHL | 2025-26 | mid | 3920 | 0.240705 | 0.02820 | -0.00 |

## 3. Walk-forward calibrators (raw fair vs global vs phase-specific)

| Comparison (pooled OOS) | Brier delta | ET-date CI / p | game CI / p |
|---|---:|---|---|
| phase_vs_raw_brier | -0.000120 | [-0.0003, 0.0001] / 0.1839 | [-0.0003, 0.0000] / 0.1469 |
| phase_vs_global_brier | +0.000059 | [-0.0001, 0.0002] / 0.3028 | [-0.0000, 0.0002] / 0.2259 |
| global_vs_raw_brier | -0.000179 | [-0.0003, -0.0000] / 0.0230 | [-0.0003, -0.0000] / 0.0210 |
| phase_vs_raw_logloss | -0.000241 | [-0.0006, 0.0001] / 0.1909 | [-0.0006, 0.0001] / 0.1539 |
| phase_vs_global_logloss | +0.000131 | [-0.0001, 0.0004] / 0.2709 | [-0.0001, 0.0003] / 0.1939 |
| global_vs_raw_logloss | -0.000372 | [-0.0007, -0.0001] / 0.0210 | [-0.0007, -0.0001] / 0.0180 |

Negative is better. Phase-specific logistic calibration is fitted only on prior seasons and evaluated on yes-side rows (one row per line, ~74.7k OOS rows); pooling both sides with symmetric fair would make any line-constant feature exactly orthogonal to `y - fair`.

## 4. Fee-adjusted rule at real-vig prices (historical)

- Rule screen: 74,667 candidate sides -> **693 trades**; max chosen fee-adjusted edge=0.033711; fraction positive=0.009281208566033188; sport mix={'NHL': 693}; unique game clusters=38, unique ET-date clusters=38.
- all_et_date: n=693, dates=38, ROI=-10.16%, 95% CI [-0.18821036919509482, -0.00856622813516217], p=0.03798100949525238
- all_game: n=693, dates=38, ROI=-10.16%, 95% CI [-0.18821036919509482, -0.00856622813516217], p=0.03798100949525238
- Fold ROIs: [{'fold': 1, 'n': 621, 'roi': -0.0857618118847999}, {'fold': 2, 'n': 72, 'roi': -0.2850212024134545}]
- Price-matched placebo: {'mean_roi': -0.12861609181127917, 'ci95': [-0.19062976942129373, -0.06304643500409611], 'p_placebo_ge_treated': 0.18363273453093812}

## 5. Mandatory autonomous feature discovery (strict WF OOS, all in BH/Holm)

| Candidate | Source (verified columns) | OOS rows | Coverage | Mean ΔBrier (improve>0) | ET-date CI | p | BH q | Holm q |
|---|---|---:|---:|---:|---|---:|---:|---:|
| role_starter_rate_prior5 | nba_box.parquet: starter flag, prior-5 player games strictly before date (NBA rotation microstructure) | 40430 | 54.1% | -4.838e-05 | [-0.0001, -0.0000] | 0.0320 | 0.1327 | 1.0000 |
| toi_cv_prior5 | nhl_box.parquet: cur_toi prior-5 CV per player strictly before date (NHL rotation microstructure) | 5897 | 7.9% | -0.000166 | [-0.0004, 0.0000] | 0.0730 | 0.2209 | 1.0000 |
| shot_diet_3pt_share_prior5 | nba_box.parquet: 3*tpm/pts prior-5 player games (NBA shot-diet geometry) | 40428 | 54.1% | 7.621e-06 | [-0.0000, 0.0000] | 0.4098 | 0.5737 | 1.0000 |
| nfl_route_participation_prior | game_sim/stage/nfl_clean.parquet: route_participation_ewm5 (nflverse snaps/PBP derived; feature_mart/pbp/nfl_snaps columns offense_snaps/offense_pct) | 28151 | 37.7% | -1.739e-05 | [-0.0002, 0.0002] | 0.8586 | 0.8586 | 1.0000 |
| nfl_air_yards_share_prior | game_sim/stage/nfl_clean.parquet: air_yards_share_ewm5 (nflverse PBP derived; feature_mart/pbp/nfl_plays air_yards) | 28151 | 37.7% | -0.000136 | [-0.0003, 0.0001] | 0.2159 | 0.3838 | 1.0000 |
| hidden_luck_prior_resid5 | hist_legs.parquet: prior-5 mean(y_yes - fair_yes) over strictly earlier dates by sport/market/player | 73018 | 97.8% | 4.859e-05 | [-0.0000, 0.0001] | 0.1729 | 0.3398 | 1.0000 |
| rest_days_team | nba_hist_team_games/nhl_box/nfl_games schedule: days since team previous game (all sports) | 74502 | 99.8% | -7.246e-06 | [-0.0000, 0.0000] | 0.6707 | 0.7193 | 1.0000 |
| road_trip_len | nba_hist_team_games/nhl_box/nfl_games home flag: consecutive away games (all sports) | 74502 | 99.8% | -1.393e-05 | [-0.0001, 0.0000] | 0.5747 | 0.7059 | 1.0000 |
| team_pace_prior5 | game_sim/stage/nba_hist_team_games.parquet: team_pace prior-5 team games (NBA) | 39854 | 53.4% | -2.204e-05 | [-0.0001, 0.0000] | 0.4058 | 0.5737 | 1.0000 |
| book_depth | fbq943_work/cand_prop_{nba,nhl,nfl}.parquet: cand_book_depth at same pregame snapshot | 34701 | 46.5% | 1.638e-05 | [-0.0000, 0.0001] | 0.3718 | 0.5339 | 1.0000 |
| fair_dispersion | fbq943_work/cand_prop_{nba,nhl,nfl}.parquet: cand_fair_dispersion at same pregame snapshot | 28123 | 37.7% | 1.393e-06 | [-0.0000, 0.0000] | 0.6177 | 0.7059 | 1.0000 |

- Every candidate is tested on yes-side rows with non-null feature in both train and test, with base and base+feature fitted on identical training rows within each season fold; coverage is share of pooled OOS yes-side rows; all candidate tests are included in the global ledger.
- Feature effect sizes are small (max |delta Brier|=1.66e-04); min BH q among candidates=0.1327; no candidate clears BH/Holm at 0.05. `book_depth` and `fair_dispersion` have no 2023-24 coverage so fold 1 is skipped and their WF test uses fold 2 only (train 2024-25 -> test 2025-26).
- Direct `research/feature_mart/pbp/` windows were verified (NBA Dec 20-26 2026, NHL Mar 28-29 2026, NFL Sep-Dec 2026) and documented in JSON, but they start after canonical fold train dates or lack multi-season history; the historical PBP-derived candidates use the verified `nfl_clean` route/air-yards columns (nflverse snaps/PBP) and box/schedule tables.

## 6. Dec-2026 F3 Design-B execution check (real Kalshi asks)

- F3 full settled entry coverage gate: 29,269 unique tickers / 21 ET dates; gate pass = **True**.
- F3 prop analysis panel: 16,785 legs / 19 ET dates; phase counts {'mid': 16767, nan: 18} (Dec-2026 is mid-season for NBA/NHL, so early/late phase cells are absent).

### F3 design B folds

| Fold | Train | Test (<=12-26) | n_train | n_test | test dates | n_bets | bet dates | ROI ET-date CI / p | ROI game CI / p |
|---|---|---|---:|---:|---:|---:|---:|---|---|
| 1 | 2026-12-03..2026-12-06 | 2026-12-07..2026-12-13 | 2545 | 5299 | 7 | 1579 | 7 | -2.25% [-0.05436282614302632, 0.0034366213184129275] / 0.10394802598700649 | -2.25% [-0.047510462082029255, 0.0025611527206078673] / 0.07296351824087956 |
| 2 | 2026-12-03..2026-12-13 | 2026-12-14..2026-12-19 | 7844 | 3722 | 3 | 5 | 1 | 3.99% [0.03991596638655467, 0.03991596638655467] / 0.0009995002498750624 | 3.99% [0.03125000000000004, 0.04367469879518077] / 0.0009995002498750624 |
| 3 | 2026-12-03..2026-12-19 | 2026-12-21..2026-12-26 | 11566 | 5219 | 5 | 9 | 4 | 5.32% [0.042105263157894784, 0.05882352941176473] / 0.0009995002498750624 | 5.32% [0.0445486518171161, 0.06738544474393532] / 0.0009995002498750624 |

- F3 folds 2 and 3 have very small bet counts (5 and 9), so the pooled F3 rule ROI is dominated by fold 1 (n=1579, ROI -2.25%).
- Pooled OOS proper scores (yes-side rows): Brier mid=0.13667, close=0.13615, model=0.13678; log-loss mid=0.43691, close=0.43557, model=0.43740.
- Model beats Kalshi mid on Brier+logloss: **False**; beats B1_market_close (closing Kalshi mid) on Brier+logloss: **False**.
- Pooled fee-adjusted rule ROI: ET-date n=1593, dates=12, ROI=-2.18%, 95% CI [-0.05215190468128964, 0.005837388330750929], p=0.15092453773113443; game-clustered 95% CI [-0.04657140123945655, 0.0023195786702491185], p=0.08995502248875563.
- Price-matched placebo: {'mean_roi': -0.02712958905883739, 'ci95': [-0.05252830197383149, -0.003436456757170817], 'p_placebo_ge_treated': 0.3393213572854291}.

## 7. Multiplicity

- Total tests in global ledger: **112**; min BH q=0.013993003498250875; min Holm q=0.111944027986007; BH q<=0.05: 21; Holm q<=0.05: 0.
- All primary, replication, sport, calibrator, feature-discovery, F3 baseline and ROI tests are in the ledger in the JSON.

## 8. Gate evaluation

- roi_positive: False
- ci_date_lower_gt0: False
- ci_game_lower_gt0: False
- n_ge_50: True
- dates_ge_15: False
- bh_q_le_05: False
- holm_le_05: False
- beats_B1_market_close: False
- beats_Kalshi_mid: False
- consistent_folds: True
- roi_cell_used: f3_real_kalshi_rule_pooled
- primary_phase_bh_q_le_05: False
- primary_phase_holm_q_le_05: False
- calibrator_replicated_improvement: False
- hist_roi_tested: True
- hist_roi_trigger_replicated: True
- hist_roi_n: 693
- EDGE: False
- DEPLOYABLE_FIX: False
- Cell `historical_real_vig_rule`: n=693, ET dates=38, ROI=-10.16%, ET-date CI=[-0.18821036919509482, -0.00856622813516217], game CI=[-0.18821036919509482, -0.00856622813516217], p_et=0.0380, p_game=0.0380, q_bh=0.1467, q_holm=1.0000, passes_all=False
- Cell `f3_real_kalshi_rule_pooled`: n=1593, ET dates=12, ROI=-2.18%, ET-date CI=[-0.05215190468128964, 0.005837388330750929], game CI=[-0.04657140123945655, 0.0023195786702491185], p_et=0.1509, p_game=0.0900, q_bh=0.2519, q_holm=1.0000, passes_all=False

**Verdict: NO EDGE.**

## 9. Why no edge / interpretation and next branches

- The fee-rule / EDGE gate fails: primary D_edge is positive in both test seasons but its ET-date CI [-0.0003, 0.0018] and game CI [-0.0001, 0.0017] include zero (p=0.1389/0.0940; BH q=0.3073), and the phase-specific calibrator does not significantly improve OOS Brier/log-loss.
- Historical real-vig rule produced 693 bets (max edge 0.03371090968691294); F3 model failed to beat Kalshi mid/close and pooled F3 rule ROI is -2.18% over n=1593 bets / 12 ET dates (<15-date gate).
- Next branch 1: obtain a full-season 2026-27+ executable Kalshi prop ask/outcome panel covering early and late team-game phases.
- Next branch 2: if phase effects persist in real asks, test shrunk market-specific phase calibration with a pre-registered value-bet rule and price-matched placebo.

## 10. Artifacts

- Script: `research/freebuff_runs/fbq973_env_season_phase_book_error_drift.py`
- Metrics: `research/freebuff_runs/fbq973_env_season_phase_book_error_drift.json`
- Report: `research/freebuff_runs/fbq973_env_season_phase_book_error_drift.md`
- Preregistration: `research/freebuff_runs/fbq973_env_season_phase_book_error_drift_prereg.json`
- OOS predictions: not kept (verdict is not EDGE or DEPLOYABLE FIX).
