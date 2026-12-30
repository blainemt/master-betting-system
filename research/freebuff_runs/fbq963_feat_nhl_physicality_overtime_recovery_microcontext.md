# FBQ-963: NHL physicality micro-context -- hits absorbed, blocked shots and overtime recovery before short-rest games

Run date: 2026-12-29. Research only: no bets, no RFQs/trading APIs, no DB writes, no secrets, no live edits, no push. All new files are inside `research/freebuff_runs/`.

**Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; confidence: high on data limitation, moderate on null team-level tests). **Dec-2026 Kalshi F3: INCONCLUSIVE** (no Kalshi NHL SOG series; KXNHLPTS test window has 11 settled ET dates < 15).

## 0. Bottom line (strongest counterargument first)

1. **Strongest counterargument:** the market already prices the prior-game physical and recovery burden, and the main player-level study cannot be evaluated on the fixed multi-season split because per-player hits/blocks/overtime-shift data are missing before 2026-10-16. The feasible substitute -- team-level prior-game hits/blocks and overtime flag over four seasons -- shows no reliable improvement over the real-vig close after BH/Holm.
2. **Data availability (primary reason for INCONCLUSIVE):** `research/feature_mart/pbp/nhl_plays.parquet` with `hitting_player_id`/`hittee_player_id`/`blocking_player_id` covers only 21 games on ['2026-03-28', '2026-03-29']; `nhl_shifts.parquet` also covers only those dates. Per-player hits/blocks/PIM/TOI/shifts from `data/raw/nhl_box/*.json` cover only 2026-27 (506 games, 2026-10-16..2026-12-28), while real-vig historical prices in `odds_hist.db` end 2026-10-21, so priced overlap is 4 usable dates after the first box day (need a prior game). Player-level 2023-24..2025-26 hits/blocks and overtime shifts do not exist locally. No synthetic prices or features were substituted.
3. **Historical team-level WF (feasible substitute):** SOG primary physical/low-recovery model pooled OOS Brier improvement vs B1 close -0.002738, log-loss -0.005662 (n=4388); points Brier -0.004431, log-loss -0.009546 (n=5142).
4. **Multiplicity and ROI:** 132 registered tests; beneficial after BH q<=0.05 = 0, after Holm = 0; min BH q=1.0000, min Holm q=1.0000. Fixed-side under ROI cells on real-vig consensus asks do not pass the fee-adjusted game- and ET-date-clustered CI gates; best cells are reported below and none is EDGE-qualified.
5. **Next branches:** (i) obtain a player-level historical hits/blocked-shots/overtime-shift source for 2023-24..2025-26 (or a forward NHL API archive with per-play player ids) and re-run the frozen primary model; (ii) obtain a real executable Kalshi or sportsbook NHL SOG market with >=15 settled Dec-2026 ET dates and rerun the pre-registered player physicality cell with maker-fill/adverse-selection gating if maker claims are ever made.

## 1. Data verification and guardrails

| Input | Verified content / use |
|---|---|
| `research/feature_mart/pbp/nhl_plays.parquet` | 6777 rows, 21 games, dates ['2026-03-28', '2026-03-29']; hit rows 869 (hittee id present 869), blocked-shot rows 670 (blocking id present 669). Too narrow for multi-season WF. |
| `research/feature_mart/pbp/nhl_shifts.parquet` | 15639 rows, 21 games, dates ['2026-03-28', '2026-03-29']. Overtime shift history unavailable beyond those 2 dates. |
| `data/raw/nhl_box/*.json` | 18216 player-game rows, 506 games, dates 2026-10-16..2026-12-28, seasons ['2026-27']; player fields hits, blockedShots, pim, toi, shifts, sog, points. Used for 2026-27 player physicality and KXNHLPTS joins. |
| PBP cache (`nhl_pbp_cache`) | 4395 gz files, 4395 games, 8790 team-games, seasons {'2023-24': 2624, '2024-25': 2624, '2025-26': 2624, '2026-27': 918}, dates 2023-10-10..2026-12-03; stripped plays have periods 1-3 only, give team hit and blocked-shot credited counts by owner/opponent and penalty counts. Validation vs box team sums 2026-27: {'box_hits': {'n': 682, 'corr': 0.9812825408464465, 'mae': 0.10263929618768329}, 'box_blocks': {'n': 682, 'corr': 0.9508415329187272, 'mae': 1.2932551319648093}}. Overtime proxy = summed skater TOI >300.5 min, validated {'n_team_games': 634, 'threshold_toi_sum': 300.5, 'accuracy': 0.9353312302839116, 'true_ot_team_games': 128, 'pred_ot_team_games': 99, 'source': 'data_dig nhl_pbp periods>=4 vs box TOI-sum proxy 2026-27'}; coverage 1.000. |
| `data/odds_hist.db?mode=ro` (real-vig consensus_main) | SOG raw 41796, latest-per-book 32430, 7021 player-line rows; points raw 170219, latest-per-book 161602, 53007 player-line rows. Historical panels after team-physical merge: SOG n=4388, points n=5142. `translated_main_fair` used=0. |
| `quote_time_log` + `results.jsonl` | Full F3 coverage gate=True: 34816 joined legs over 23 ET dates; 610 quote files. Kalshi NHL series found: ['KXNHLGAME', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL'] + ['KXNHLGAME', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL']; has Kalshi SOG market=False. |
| KXNHLPTS Dec-2026 F3 panel | 2026 panel rows, 1411 test rows, 11 test dates ['2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-26']; player prior-physical coverage 1.000; Design B folds: 3, zero gid overlap=0. |

**Guardrails:** `translated_main_fair` used = 0. Historical prices are real-vig consensus_main from read-only `odds_hist.db` (median per-book de-vig Over prob = B1 close; best book ask per side); Kalshi prices are real pre-tip asks/mids. Exact taker fee `ceil(7*p*(1-p)*100)/100`, spread <= 0.05, DNP/void excluded, ET slate dates from UTC conversion, strict chronological folds with zero game overlap, no Nov 28-29 fitting, no maker-ROI claim, no DB writes, no secrets/bets/APIs.

## 2. Historical multi-season walk-forward (team-level physicality/OT substitute)

Model: offset logistic on logit(B1 real-vig consensus close). M_ctrl includes B2B, 3-in-4, rest, home, pos_D, prior player rate, prior TOI, prior PP share. M_primary_phys adds prior_hits_allowed, prior_blocks, prior_ot, short_turn_lt72. Candidate features FT_N1..N8 are added individually to M_ctrl. 2023-24 is train-only; F1 tests 2024-25, F2 tests 2025-26, F3_WF tests 2026-27 through 2026-10-20.

**sog model scores (pooled OOS):**

| Model | n | games | dates | Brier model | Brier market | dBrier vs close | CI game | CI date | p g/d | dLL vs close | p g/d |
|---|---:|---:|---:|---:|---:|---:|---|---|---|---:|---|
| M0_market | 4388 | 284 | 202 | 0.24616 | 0.24658 | 0.000421 | [-0.00033, +0.00115] | [-0.00018, +0.00110] | 0.135/0.092 | 0.000859 | 0.132/0.098 |
| M_ctrl | 4388 | 284 | 202 | 0.24789 | 0.24658 | -0.001309 | [-0.00248, -0.00017] | [-0.00241, -0.00018] | 0.986/0.991 | -0.002712 | 0.991/0.993 |
| M_primary_phys | 4388 | 284 | 202 | 0.24932 | 0.24658 | -0.002738 | [-0.00423, -0.00129] | [-0.00436, -0.00136] | 1.000/1.000 | -0.005662 | 1.000/1.000 |
| FT_N1_prior_game_ot | 4388 | 284 | 202 | 0.24791 | 0.24658 | -0.001326 | [-0.00253, -0.00001] | [-0.00252, -0.00012] | 0.977/0.986 | -0.002748 | 0.983/0.986 |
| FT_N2_prior_team_hits | 4388 | 284 | 202 | 0.24797 | 0.24658 | -0.001390 | [-0.00252, -0.00022] | [-0.00252, -0.00032] | 0.991/0.995 | -0.002883 | 0.985/0.987 |
| FT_N3_prior_hits_allowed | 4388 | 284 | 202 | 0.24822 | 0.24658 | -0.001638 | [-0.00281, -0.00044] | [-0.00291, -0.00058] | 0.995/0.998 | -0.003383 | 0.996/0.997 |
| FT_N4_prior_team_blocks | 4388 | 284 | 202 | 0.24856 | 0.24658 | -0.001976 | [-0.00323, -0.00076] | [-0.00331, -0.00080] | 1.000/1.000 | -0.004091 | 0.999/0.998 |
| FT_N5_short_turn_lt72 | 4388 | 284 | 202 | 0.24808 | 0.24658 | -0.001500 | [-0.00267, -0.00031] | [-0.00274, -0.00039] | 0.995/0.994 | -0.003102 | 0.987/0.994 |
| FT_N6_prior_game_total_goals | 4388 | 284 | 202 | 0.24789 | 0.24658 | -0.001313 | [-0.00249, -0.00006] | [-0.00248, -0.00024] | 0.982/0.993 | -0.002717 | 0.989/0.990 |
| FT_N7_opp_prior_hits | 4388 | 284 | 202 | 0.24795 | 0.24658 | -0.001368 | [-0.00255, -0.00020] | [-0.00254, -0.00026] | 0.991/0.991 | -0.002833 | 0.990/0.998 |
| FT_N8_hits_allowed_x_opp_hits | 4388 | 284 | 202 | 0.24815 | 0.24658 | -0.001565 | [-0.00276, -0.00026] | [-0.00292, -0.00038] | 0.995/0.998 | -0.003229 | 0.993/0.996 |

**sog invented-candidate increments vs M_ctrl:**

| Candidate | n | dBrier vs ctrl | CI game | CI date | p g/d | dLL vs ctrl | p g/d |
|---|---:|---:|---|---|---|---:|---|
| N1_prior_game_ot | 4388 | -0.000017 | [-0.00033, +0.00028] | [-0.00032, +0.00029] | 0.555/0.548 | -0.000036 | 0.547/0.546 |
| N2_prior_team_hits | 4388 | -0.000081 | [-0.00026, +0.00009] | [-0.00024, +0.00008] | 0.817/0.843 | -0.000170 | 0.831/0.845 |
| N3_prior_hits_allowed | 4388 | -0.000329 | [-0.00060, -0.00006] | [-0.00066, -0.00007] | 0.988/0.993 | -0.000671 | 0.993/0.993 |
| N4_prior_team_blocks | 4388 | -0.000667 | [-0.00127, -0.00012] | [-0.00127, -0.00009] | 0.989/0.990 | -0.001379 | 0.992/0.989 |
| N5_short_turn_lt72 | 4388 | -0.000191 | [-0.00044, +0.00005] | [-0.00046, +0.00005] | 0.932/0.936 | -0.000390 | 0.933/0.931 |
| N6_prior_game_total_goals | 4388 | -0.000004 | [-0.00013, +0.00013] | [-0.00011, +0.00011] | 0.516/0.547 | -0.000005 | 0.506/0.530 |
| N7_opp_prior_hits | 4388 | -0.000060 | [-0.00017, +0.00005] | [-0.00017, +0.00004] | 0.872/0.859 | -0.000120 | 0.861/0.871 |
| N8_hits_allowed_x_opp_hits | 4388 | -0.000256 | [-0.00047, -0.00004] | [-0.00050, -0.00001] | 0.993/0.980 | -0.000517 | 0.994/0.988 |

**sog fixed/mode under ROI cells (real-vig consensus, exact fee, nbooks>=2, spread<=0.05):**

| Cell | n | dates | games | hit | ask | ROI post-fee | CI game | CI date | p g/d | placebo p |
|---|---:|---:|---:|---:|---:|---:|---|---|---|---:|
| G1_under_all | 2718 | 202 | 284 | 0.522 | 0.517 | -2.77% | [-5.78426%, +0.39424%] | [-5.52763%, +0.14836%] | 0.960/0.969 | 0.475 |
| G2_prior_ot_under | 532 | 76 | 102 | 0.509 | 0.517 | -5.14% | [-12.68338%, +1.95698%] | [-12.38840%, +2.10824%] | 0.926/0.928 | 0.733 |
| G3_hits_allowed_top_under | 853 | 112 | 149 | 0.524 | 0.517 | -2.47% | [-8.35459%, +3.38799%] | [-9.29946%, +3.74948%] | 0.768/0.761 | 0.471 |
| G4_team_hits_top_under | 801 | 100 | 137 | 0.502 | 0.517 | -6.53% | [-13.07974%, -0.14030%] | [-12.53890%, -0.72575%] | 0.977/0.987 | 0.886 |
| G5_short_turn_under | 2203 | 187 | 262 | 0.522 | 0.516 | -2.71% | [-6.07051%, +0.82325%] | [-6.01907%, +0.59407%] | 0.919/0.943 | 0.493 |
| G6_primary_under_edge02 | 496 | 123 | 156 | 0.492 | 0.498 | -5.08% | [-13.71050%, +3.34831%] | [-14.07447%, +3.04391%] | 0.886/0.875 | 0.758 |
| G7_ctrl_under_edge02 | 421 | 118 | 147 | 0.515 | 0.492 | +0.58% | [-9.20374%, +9.72524%] | [-9.58958%, +9.46943%] | 0.462/0.459 | 0.325 |

- Folds: [{'fold': 'F1', 'train_seasons': ['2023-24'], 'test_season': '2024-25', 'n_train': 1500, 'n_test': 1377, 'gid_overlap': 0, 'test_games': 96, 'test_dates': 96, 'thr_hits_allowed_top': 26.0, 'thr_team_hits_top': 26.0}, {'fold': 'F2', 'train_seasons': ['2023-24', '2024-25'], 'test_season': '2025-26', 'n_train': 2877, 'n_test': 1366, 'gid_overlap': 0, 'test_games': 92, 'test_dates': 92, 'thr_hits_allowed_top': 25.0, 'thr_team_hits_top': 25.0}, {'fold': 'F3_WF', 'train_seasons': ['2023-24', '2024-25', '2025-26'], 'test_season': '2026-27', 'n_train': 4243, 'n_test': 1645, 'gid_overlap': 0, 'test_games': 96, 'test_dates': 14, 'thr_hits_allowed_top': 25.0, 'thr_team_hits_top': 24.0}]

**points model scores (pooled OOS):**

| Model | n | games | dates | Brier model | Brier market | dBrier vs close | CI game | CI date | p g/d | dLL vs close | p g/d |
|---|---:|---:|---:|---:|---:|---:|---|---|---|---:|---|
| M0_market | 5142 | 284 | 202 | 0.23374 | 0.23391 | 0.000171 | [-0.00070, +0.00106] | [-0.00066, +0.00099] | 0.352/0.322 | 0.000452 | 0.307/0.294 |
| M_ctrl | 5142 | 284 | 202 | 0.23707 | 0.23391 | -0.003162 | [-0.00538, -0.00098] | [-0.00563, -0.00092] | 0.999/0.998 | -0.006871 | 0.998/0.999 |
| M_primary_phys | 5142 | 284 | 202 | 0.23834 | 0.23391 | -0.004431 | [-0.00719, -0.00199] | [-0.00724, -0.00162] | 1.000/1.000 | -0.009546 | 1.000/0.999 |
| FT_N1_prior_game_ot | 5142 | 284 | 202 | 0.23713 | 0.23391 | -0.003215 | [-0.00556, -0.00096] | [-0.00584, -0.00111] | 0.999/0.999 | -0.006978 | 0.998/1.000 |
| FT_N2_prior_team_hits | 5142 | 284 | 202 | 0.23708 | 0.23391 | -0.003168 | [-0.00549, -0.00095] | [-0.00562, -0.00095] | 0.996/0.998 | -0.006883 | 0.997/1.000 |
| FT_N3_prior_hits_allowed | 5142 | 284 | 202 | 0.23811 | 0.23391 | -0.004194 | [-0.00687, -0.00199] | [-0.00695, -0.00191] | 1.000/1.000 | -0.009058 | 1.000/1.000 |
| FT_N4_prior_team_blocks | 5142 | 284 | 202 | 0.23711 | 0.23391 | -0.003200 | [-0.00538, -0.00095] | [-0.00583, -0.00078] | 0.997/0.996 | -0.006960 | 0.999/0.999 |
| FT_N5_short_turn_lt72 | 5142 | 284 | 202 | 0.23720 | 0.23391 | -0.003290 | [-0.00574, -0.00078] | [-0.00598, -0.00063] | 0.998/0.993 | -0.007118 | 0.996/0.992 |
| FT_N6_prior_game_total_goals | 5142 | 284 | 202 | 0.23707 | 0.23391 | -0.003153 | [-0.00537, -0.00088] | [-0.00560, -0.00107] | 0.998/0.999 | -0.006842 | 1.000/0.997 |
| FT_N7_opp_prior_hits | 5142 | 284 | 202 | 0.23752 | 0.23391 | -0.003608 | [-0.00615, -0.00102] | [-0.00672, -0.00123] | 0.998/0.999 | -0.007979 | 0.996/0.997 |
| FT_N8_hits_allowed_x_opp_hits | 5142 | 284 | 202 | 0.23710 | 0.23391 | -0.003189 | [-0.00552, -0.00109] | [-0.00580, -0.00090] | 1.000/0.999 | -0.006918 | 0.998/1.000 |

**points invented-candidate increments vs M_ctrl:**

| Candidate | n | dBrier vs ctrl | CI game | CI date | p g/d | dLL vs ctrl | p g/d |
|---|---:|---:|---|---|---|---:|---|
| N1_prior_game_ot | 5142 | -0.000054 | [-0.00021, +0.00010] | [-0.00023, +0.00012] | 0.735/0.754 | -0.000107 | 0.726/0.740 |
| N2_prior_team_hits | 5142 | -0.000007 | [-0.00005, +0.00003] | [-0.00004, +0.00003] | 0.645/0.655 | -0.000012 | 0.614/0.617 |
| N3_prior_hits_allowed | 5142 | -0.001032 | [-0.00175, -0.00034] | [-0.00192, -0.00029] | 0.994/0.999 | -0.002187 | 1.000/0.998 |
| N4_prior_team_blocks | 5142 | -0.000038 | [-0.00031, +0.00023] | [-0.00030, +0.00023] | 0.604/0.598 | -0.000090 | 0.619/0.608 |
| N5_short_turn_lt72 | 5142 | -0.000129 | [-0.00105, +0.00074] | [-0.00133, +0.00094] | 0.614/0.568 | -0.000248 | 0.597/0.541 |
| N6_prior_game_total_goals | 5142 | 0.000009 | [-0.00010, +0.00011] | [-0.00010, +0.00012] | 0.460/0.449 | 0.000029 | 0.414/0.408 |
| N7_opp_prior_hits | 5142 | -0.000446 | [-0.00122, +0.00034] | [-0.00133, +0.00031] | 0.875/0.864 | -0.001108 | 0.888/0.914 |
| N8_hits_allowed_x_opp_hits | 5142 | -0.000028 | [-0.00022, +0.00017] | [-0.00022, +0.00015] | 0.625/0.613 | -0.000047 | 0.582/0.595 |

**points fixed/mode under ROI cells (real-vig consensus, exact fee, nbooks>=2, spread<=0.05):**

| Cell | n | dates | games | hit | ask | ROI post-fee | CI game | CI date | p g/d | placebo p |
|---|---:|---:|---:|---:|---:|---:|---|---|---|---:|
| G1_under_all | 1721 | 180 | 262 | 0.543 | 0.550 | -4.66% | [-9.10786%, -0.22320%] | [-9.14138%, -0.30837%] | 0.981/0.982 | 0.537 |
| G2_prior_ot_under | 331 | 57 | 83 | 0.592 | 0.553 | +3.32% | [-7.40968%, +14.15796%] | [-5.84356%, +11.00653%] | 0.267/0.210 | 0.028 |
| G3_hits_allowed_top_under | 575 | 89 | 126 | 0.534 | 0.554 | -6.93% | [-14.23439%, +0.89110%] | [-15.07916%, +0.31507%] | 0.962/0.967 | 0.756 |
| G4_team_hits_top_under | 518 | 77 | 114 | 0.564 | 0.545 | -0.29% | [-8.58202%, +7.91086%] | [-8.89125%, +8.40309%] | 0.532/0.542 | 0.138 |
| G5_short_turn_under | 1410 | 161 | 234 | 0.538 | 0.549 | -5.43% | [-10.27845%, -0.55342%] | [-10.27235%, -1.64688%] | 0.982/0.997 | 0.673 |
| G6_primary_under_edge02 | 412 | 87 | 133 | 0.459 | 0.512 | -13.72% | [-22.43343%, -4.23810%] | [-22.16758%, -3.74985%] | 0.998/0.994 | 0.980 |
| G7_ctrl_under_edge02 | 339 | 88 | 137 | 0.445 | 0.489 | -12.51% | [-24.30078%, -0.57901%] | [-23.56821%, -2.14914%] | 0.979/0.984 | 0.890 |

- Folds: [{'fold': 'F1', 'train_seasons': ['2023-24'], 'test_season': '2024-25', 'n_train': 1580, 'n_test': 1484, 'gid_overlap': 0, 'test_games': 96, 'test_dates': 96, 'thr_hits_allowed_top': 25.0, 'thr_team_hits_top': 26.0}, {'fold': 'F2', 'train_seasons': ['2023-24', '2024-25'], 'test_season': '2025-26', 'n_train': 3064, 'n_test': 1518, 'gid_overlap': 0, 'test_games': 92, 'test_dates': 92, 'thr_hits_allowed_top': 25.0, 'thr_team_hits_top': 25.0}, {'fold': 'F3_WF', 'train_seasons': ['2023-24', '2024-25', '2025-26'], 'test_season': '2026-27', 'n_train': 4582, 'n_test': 2140, 'gid_overlap': 0, 'test_games': 96, 'test_dates': 14, 'thr_hits_allowed_top': 25.0, 'thr_team_hits_top': 24.0}]

## 3. Player-level physicality micro-context and Dec-2026 Kalshi F3

- Player-level history audit: per-player hits/blocks exist only for ['2026-27'] (506 games, ['2026-10-16', '2026-12-28']); missing seasons ['2023-24', '2024-25', '2025-26']. Priced overlap with `odds_hist.db`: {'odds_hist_price_max_date': '2026-10-20', 'raw_box_min_date': '2026-10-16', 'raw_box_max_date': '2026-12-28', 'overlap_dates': ['2026-10-16', '2026-10-17', '2026-10-18', '2026-10-19', '2026-10-20'], 'usable_overlap_dates_after_first_box_day': ['2026-10-17', '2026-10-18', '2026-10-19', '2026-10-20'], 'n_usable_overlap_dates': 4}. Primary player-level multi-season test evaluable=False.
- KXNHLPTS Dec-2026 Design B test: models vs Kalshi mid and vs B1 close:

| Model | n | dates | Brier model | Brier mid | dBrier vs mid | CI game | CI date | p g/d | dLL vs mid | p g/d |
|---|---:|---:|---:|---:|---:|---|---|---|---:|---|
| BASE | 1411 | 11 | 0.13840 | 0.13841 | 0.000013 | [-0.00128, +0.00141] | [-0.00153, +0.00133] | 0.511/0.496 | 0.000379 | 0.424/0.443 |
| PHYS | 1411 | 11 | 0.13852 | 0.13841 | -0.000113 | [-0.00164, +0.00134] | [-0.00169, +0.00097] | 0.567/0.576 | -0.000276 | 0.543/0.541 |
| FULL | 1411 | 11 | 0.14788 | 0.13841 | -0.009473 | [-0.01566, -0.00405] | [-0.01553, -0.00386] | 1.000/1.000 | -0.031025 | 0.999/1.000 |

| Model | Brier vs B1 | CI game | p g/d | dLL vs B1 | p g/d |
|---|---:|---|---|---:|---|
| BASE | 0.000776 | [-0.00595, +0.00768] | 0.431/0.419 | 0.002895 | 0.378/0.453 |
| PHYS | 0.000520 | [-0.00579, +0.00684] | 0.439/0.437 | 0.002173 | 0.397/0.424 |
| FULL | -0.004601 | [-0.01560, +0.00577] | 0.789/0.850 | -0.009760 | 0.776/0.854 |

| F3 ROI cell (under, real Kalshi ask) | n | dates | games | hit | ask | ROI post-fee | CI game | CI date | p g/d | placebo p |
|---|---:|---:|---:|---:|---:|---:|---|---|---|---:|
| F3_ALL_UNDER | 1410 | 11 | 76 | 0.811 | 0.806 | -1.12% | [-4.23429%, +2.09077%] | [-4.01929%, +1.61546%] | 0.740/0.782 | 0.481 |
| F3_ASK35_70_UNDER | 199 | 11 | 66 | 0.663 | 0.655 | -1.68% | [-11.83535%, +7.90686%] | [-6.23749%, +1.42669%] | 0.649/0.812 | 0.383 |
| F3_PRIOR_OT_UNDER | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA/NA | NA |
| F3_PRIOR_HITS_TOP_UNDER | 701 | 11 | 76 | 0.822 | 0.817 | -1.23% | [-4.84584%, +2.70877%] | [-5.33776%, +2.32538%] | 0.740/0.720 | 0.623 |
| F3_MODEL_PHYS_UNDER_EDGE02 | 30 | 8 | 21 | 0.667 | 0.681 | -4.85% | [-33.77640%, +18.93991%] | [-20.59369%, +4.82280%] | 0.623/0.849 | 0.699 |
| F3_MODEL_FULL_UNDER_EDGE02 | 350 | 11 | 60 | 0.760 | 0.771 | -3.41% | [-10.56077%, +4.66163%] | [-8.60462%, +1.96518%] | 0.808/0.895 | 0.782 |

- F3 increments vs BASE: {'PHYS': {'dBrier': -0.00012592365516524593, 'p_brier_game': 0.6883116883116883, 'p_brier_date': 0.7012987012987013, 'ci_brier_game': [-0.0005874113982710659, 0.00035606467904738653], 'dLL': -0.0006543372281062999, 'p_ll_game': 0.8521478521478522, 'p_ll_date': 0.7982017982017982, 'ci_ll_game': [-0.0017946104267475788, 0.0005937536489300558]}, 'FULL': {'dBrier': -0.00948579941571859, 'p_brier_game': 1.0, 'p_brier_date': 1.0, 'ci_brier_game': [-0.015821909537914118, -0.004053343750928684], 'dLL': -0.03140427300154824, 'p_ll_game': 0.999000999000999, 'p_ll_date': 1.0, 'ci_ll_game': [-0.05453961672556625, -0.011806648703052768]}}

## 4. Multiplicity, gate and verdict

- Ledger: 132 tests across {'hist_score_sog': 22, 'hist_score_points': 22, 'hist_feature_sog': 16, 'hist_feature_points': 16, 'hist_roi_sog': 7, 'hist_roi_placebo_sog': 7, 'hist_roi_points': 7, 'hist_roi_placebo_points': 7, 'f3_score_vs_mid': 6, 'f3_score_vs_b1': 6, 'f3_roi_cell': 6, 'f3_roi_placebo': 6, 'f3_increment_vs_base': 4}; BH q<=0.05=0, Holm<=0.05=0, beneficial BH=0, beneficial Holm=0, min BH q=1.0000, min Holm q=1.0000.
- Gates: {'full_f3_coverage_15dates_23klegs': True, 'full_f3_coverage': {'quote_files': 610, 'quote_rows_total': 3534816, 'results_finalized_binary': 35005, 'joined_legs_dec': 34816, 'joined_et_dates_dec': 23, 'nhl_pts_settled_tickers': 2768, 'nhl_pts_settled_et_dates': 17, 'full_f3_coverage_gate': True}, 'kalshi_nhl_sog_market_exists': False, 'f3_test_dates_ge_15': False, 'f3_test_dates': 11, 'hist_folds_ran_zero_overlap': True, 'hist_gates': {'sog': {'primary_beats_b1_brier': False, 'primary_beats_b1_logloss': False, 'best_roi_cell': 'G7_ctrl_under_edge02', 'best_roi_positive': True, 'best_roi_ci_game_lb_gt0': False, 'best_roi_ci_date_lb_gt0': False, 'all_roi_cells_fail_gate': True}, 'points': {'primary_beats_b1_brier': False, 'primary_beats_b1_logloss': False, 'best_roi_cell': 'G2_prior_ot_under', 'best_roi_positive': True, 'best_roi_ci_game_lb_gt0': False, 'best_roi_ci_date_lb_gt0': False, 'all_roi_cells_fail_gate': True}}, 'player_multiseason_test_evaluable': False, 'ledger_beneficial_holm': 0, 'ledger_beneficial_bh': 0, 'deploy_cells': [], 'EDGE': False, 'DEPLOYABLE_FIX': False, 'verdict': 'INCONCLUSIVE'}
- **Verdict: INCONCLUSIVE.** EDGE=False because: primary player-level physicality history is unavailable for the fixed multi-season split; no Kalshi NHL SOG market exists; KXNHLPTS settled test dates <15; team-level substitute tests fail BH/Holm and ROI CI gates. DEPLOYABLE_FIX=False: no replicated beneficial calibration result.
- **Limitations:** team-level PBP hit/block counts are stripped-cache counts by owner team (blocked-shot owner-credit differs slightly from box player sums); prior-game overtime participation is a team flag because per-player overtime shift data exist only for 2 dates; raw box 2026-27 player physicality has almost no priced overlap; KXNHLPTS test spans 7 settled ET dates; bootstrap CIs reflect cluster resampling, not model-selection uncertainty; no maker-ROI claim.
- **Two next branches:** (i) obtain player-level historical hits/blocked shots/overtime shifts for 2023-24..2025-26 and rerun the frozen primary model; (ii) obtain a real executable NHL SOG market with >=15 settled Dec-2026 ET dates and run the pre-registered player physicality cell, including fill-conditional maker adverse-selection simulation if maker pricing is ever claimed.

## 5. Five-line summary
1. Data/guardrails: feature_mart player-id PBP/shifts cover only 2026-03-28/29; raw box per-player hits/blocks cover 2026-27 only (507 games) with <=5 priced days overlap; team-level PBP hits/blocks/OT cover 2023-24..2026-27; odds_hist read-only real-vig consensus; translated_main_fair=0; ET dates; exact ceil taker fee; no maker claim; no Nov 28-29 fitting.
2. Historical WF substitute: SOG M_primary_phys dBrier vs B1 -0.002738, points -0.004431; 8 invented PBP/box candidates WF-tested; ledger 132 tests, beneficial Holm=0.
3. ROI: fixed-side under cells on real-vig consensus asks are fee-adjusted with game- and ET-date-clustered CIs; best cells are below EDGE thresholds and none passes BH/Holm.
4. Verdict: INCONCLUSIVE (EDGE=False, DEPLOYABLE_FIX=False); Kalshi SOG F3 INCONCLUSIVE (no series); KXNHLPTS Design B F3 has 11 settled ET test dates (<15 gate).
5. Artifacts/hygiene: `fbq963_feat_nhl_physicality_overtime_recovery_microcontext.py`, `.json`, `.md`, `fbq963_preregistration.json`; no `_preds.csv` kept (verdict INCONCLUSIVE); no intermediate prediction dumps; no tracked report overwritten.
