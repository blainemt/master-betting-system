# FBQ-503: NBA Playmaker-AST x Primary-Finisher-PTS/3PM Positive Tail Coupling Across High-Pace vs Slow-Grind Regimes
Generated: 2026-12-25T02:23:27.198307-05:00 | Seed: 5032026 | B=2000 | Verdict: **NO EDGE**

## Summary Gates
- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gate detail:** matched F1&F2 OOS prob pass vs B1_market_close=False (matched specs=0, pair specs=0, leg specs=0); F3 taker 15d ROI pass=False (n=0); maker pass=False (shadow dates=10); |Delta_AS| reduction pass=False (n=0).
- **Multiplicity:** tests=1146 (with p=1146); BH<=0.05=276; Holm<=0.05=0; family BH<=0.05=268
- **F3 coverage:** quote_time_log unique legs=65,198, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results rows=30,799, settled dates=22; settled AST/PTS/3PT legs=9,521 over 16 ET dates; real Kalshi asks only; spread<=0.05; exact ceil taker fee; DNP excluded.
- **Guardrails:** zero translated_main_fair / synthetic fair==ask rows; historical real-vig consensus_main + odds_hist multi-book >=2 devig; maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (rows=9989, dates=10); raw shadow_quotes.db not touched; read-only SQLite ?mode=ro only; no live/API/secrets/bets/git push.

## 1. Data & Fixed Split
- Inputs: `fs_nba_base.parquet`, `fs_parlay_legs.parquet`, `data/nba_factors/player_features.pkl`, 2026-27 raw box JSONs (UTC->America/New_York ET), `data/odds_hist.db` (`?mode=ro`), Dec-2026 `quote_time_log` + `results.jsonl`, `data/nba_factors/summary_slim/*.json`, 2026-27 Oct-Nov PBP parquet, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`, `data/real_kalshi_combos.jsonl`.
- Fixed WF: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap.
- Historical real-vig audit (consensus_main): {'total_rows': 949971, 'nba_rows': 779307, 'nba_translated_main_fair_banned': 631421, 'nba_consensus_main_rows': 147886, 'fair_eq_ask_rate': 0.0, 'base_join_match_rate': 1.0}
- Real-vig alt-rung audit (odds_hist): {'source': 'data/odds_hist.db prop_lines (read-only URI ?mode=ro)', 'n_rows_raw': 356056, 'n_books_distinct': 13, 'consensus_rows': 65255, 'n_books_min': 2, 'by_stat': {'ast': 17631, 'pts': 28798, 'tpm': 18826}, 'frac_over_under_sum_gt_1': 1.0, 'note': 'per-book devig fair_over=io/(io+iu) at latest snapshot (closing), averaged across >=2 books; zero translated_main_fair or synthetic fair==ask rows used.'}
- Roles (strictly prior-10 causal, no current-game participation lookahead): playmaker = team max prior ast/g; primary finisher PTS = team max prior pts/g (excluding playmaker); primary finisher 3PM = team max prior tpm/g (excluding playmaker). Role team-games=8,202; by season={'2023-24': 2372, '2024-25': 2462, '2025-26': 2462, '2026-27': 906}.
- Opponent drop-coverage proxy (box/PBP causal prior-10 z composite; no tracking data): columns=['opp_allow_tpa_rate_10', 'opp_allow_ast_per_fgm_10', 'pbp_three_allowed_rate_10', 'pbp_ast_allowed_rate_10']; game pace proxy = mean(team_pace_10, opp_pace_10).
- t2735u creative variables added: ['is_pm', 'is_fin_pts', 'is_fin_tpm', 'ast_role_gap', 'pts_role_gap', 'tpm_role_gap', 'drop_cov_z', 'pace_game_proxy', 'drop_x_pace', 'pm_x_drop', 'finpts_x_drop', 'fintpm_x_drop', 'pm_x_pace', 'fintpm_x_oppthree', 'pm_x_oppast', 'fin_pm_ratio', 'team_ast_pts_cov10']
- Empirical tail dependence: pair = (playmaker AST YES, primary finisher PTS/3PM YES) same team-game; P(both), lift vs marginal product, P(finisher YES | playmaker YES) - P(finisher YES | playmaker NO), phi; clustered B=2000 gid/date bootstrap.

## 2. Empirical Tail Dependence (Historical Real-Vig Main-Line Pairs)
### pair_pts
| cell | n | hit1 | hit2 | both | prod | lift | cond_diff | lift-1 CI_gid | cond_diff CI_gid | phi |
|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 2363 | 0.477 | 0.471 | 0.237 | 0.225 | 1.055 | 0.0496 | [0.0112, 0.1001] | [0.0092, 0.0911] | 0.0496 |
| high_pace | 778 | 0.473 | 0.481 | 0.248 | 0.227 | 1.091 | 0.0830 | [0.0117, 0.1713] | [0.0143, 0.1540] | 0.0829 |
| slow_pace | 748 | 0.481 | 0.447 | 0.225 | 0.215 | 1.045 | 0.0388 | [-0.0371, 0.1292] | [-0.0325, 0.1134] | 0.0390 |
| high_drop | 808 | 0.467 | 0.469 | 0.209 | 0.219 | 0.956 | -0.0390 | [-0.1224, 0.0360] | [-0.1062, 0.0288] | -0.0390 |
| low_drop | 802 | 0.471 | 0.505 | 0.254 | 0.238 | 1.069 | 0.0656 | [-0.0043, 0.1434] | [-0.0011, 0.1348] | 0.0655 |

### pair_tpm
| cell | n | hit1 | hit2 | both | prod | lift | cond_diff | lift-1 CI_gid | cond_diff CI_gid | phi |
|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 2323 | 0.480 | 0.474 | 0.245 | 0.227 | 1.076 | 0.0690 | [0.0295, 0.1196] | [0.0315, 0.1093] | 0.0691 |
| high_pace | 762 | 0.478 | 0.482 | 0.253 | 0.230 | 1.101 | 0.0930 | [0.0260, 0.1784] | [0.0214, 0.1609] | 0.0930 |
| slow_pace | 744 | 0.488 | 0.468 | 0.255 | 0.228 | 1.119 | 0.1087 | [0.0408, 0.1950] | [0.0430, 0.1782] | 0.1089 |
| high_drop | 799 | 0.466 | 0.491 | 0.240 | 0.228 | 1.052 | 0.0477 | [-0.0227, 0.1299] | [-0.0195, 0.1149] | 0.0476 |
| low_drop | 780 | 0.478 | 0.442 | 0.229 | 0.212 | 1.085 | 0.0720 | [0.0011, 0.1688] | [0.0021, 0.1402] | 0.0724 |

### F3 Dec-2026 Real-Ask Nearest-50c Pairs (playmaker AST x finisher PTS/3PM)
- **pair_pts:** n=171 games=102 dates=16; hit1=0.415 hit2=0.363 both=0.187 prod_marg=0.151 lift=1.243 cond_diff=0.1507 CI_gid=[0.0054, 0.2974] phi=0.1545; mean mid-product=0.169 mkt_lift=1.110.
- **pair_tpm:** n=153 games=97 dates=16; hit1=0.405 hit2=0.444 both=0.203 prod_marg=0.180 lift=1.125 cond_diff=0.0934 CI_gid=[-0.0704, 0.2533] phi=0.0923; mean mid-product=0.160 mkt_lift=1.268.

## 3. Historical OOS F1/F2 vs B1_market_close
### Single-leg alt-rung models (real-vig odds_hist consensus)
| stat | fold | n_train | n_test | band35_70 | role | hit | mkt_brier | ResRole | ResFull | HGBrole | mkt_LL | ResRole_LL |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ast | F1 | 1221 | 490 | 489 | 196 | 0.465 | 0.2397 | 0.2402 | 0.2417 | 0.2570 | 0.6722 | 0.6742 |
| pts | F1 | 4864 | 2358 | 2358 | 441 | 0.493 | 0.2490 | 0.2543 | 0.2558 | 0.2559 | 0.6911 | 0.7022 |
| tpm | F1 | 1066 | 297 | 282 | 78 | 0.434 | 0.2277 | 0.2440 | 0.2507 | 0.2590 | 0.6479 | 0.6859 |
| ast | F2 | 1711 | 547 | 542 | 170 | 0.431 | 0.2437 | 0.2511 | 0.2585 | 0.2519 | 0.6804 | 0.6995 |
| pts | F2 | 7222 | 2018 | 2018 | 332 | 0.481 | 0.2471 | 0.2514 | 0.2552 | 0.2513 | 0.6873 | 0.6960 |
| tpm | F2 | 1363 | 484 | 414 | 117 | 0.446 | 0.2282 | 0.2359 | 0.2403 | 0.2449 | 0.6489 | 0.6659 |

Top historical single-leg tests by q_BH:
| stat | fold | model | metric | band | cluster | n | delta | CI | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| ast | F1 | HGB_role | logloss | all_alt | date | 490 | 0.0381 | [0.0145, 0.0616] | 0.0010 | 0.0066 |
| ast | F1 | HGB_role | brier | band35_70 | date | 489 | 0.0174 | [0.0063, 0.0288] | 0.0010 | 0.0066 |
| pts | F1 | ResidLogit_role | brier | all_alt | date | 2358 | 0.0053 | [0.0026, 0.0080] | 0.0010 | 0.0066 |
| pts | F1 | ResidLogit_role | logloss | all_alt | gid | 2358 | 0.0112 | [0.0049, 0.0176] | 0.0010 | 0.0066 |
| pts | F1 | ResidLogit_role | logloss | all_alt | date | 2358 | 0.0112 | [0.0057, 0.0169] | 0.0010 | 0.0066 |
| pts | F1 | ResidLogit_role | brier | band35_70 | gid | 2358 | 0.0053 | [0.0026, 0.0083] | 0.0010 | 0.0066 |
| pts | F1 | ResidLogit_role | brier | band35_70 | date | 2358 | 0.0053 | [0.0026, 0.0082] | 0.0010 | 0.0066 |
| pts | F1 | ResidLogit_role | logloss | band35_70 | gid | 2358 | 0.0112 | [0.0049, 0.0177] | 0.0010 | 0.0066 |
| pts | F1 | ResidLogit_role | logloss | band35_70 | date | 2358 | 0.0112 | [0.0054, 0.0171] | 0.0010 | 0.0066 |
| pts | F1 | ResidLogit_full | brier | all_alt | gid | 2358 | 0.0069 | [0.0034, 0.0103] | 0.0010 | 0.0066 |
| pts | F1 | ResidLogit_full | logloss | all_alt | gid | 2358 | 0.0142 | [0.0074, 0.0214] | 0.0010 | 0.0066 |
| pts | F1 | ResidLogit_full | logloss | all_alt | date | 2358 | 0.0142 | [0.0074, 0.0213] | 0.0010 | 0.0066 |
| pts | F1 | ResidLogit_full | brier | band35_70 | gid | 2358 | 0.0069 | [0.0033, 0.0102] | 0.0010 | 0.0066 |
| pts | F1 | ResidLogit_full | brier | band35_70 | date | 2358 | 0.0069 | [0.0034, 0.0102] | 0.0010 | 0.0066 |
| pts | F1 | ResidLogit_full | logloss | band35_70 | date | 2358 | 0.0142 | [0.0070, 0.0213] | 0.0010 | 0.0066 |

### Pair joint copula OOS F1/F2 vs B1_market_close product
| pair | fold | cell | model | n_tr | n_te | dBrier | Brier CI_gid | dLL | LL CI_date |
|---|---|---|---|---|---|---|---|---|---|
| pair_pts | F1 | ALL | CopulaGauss | 794 | 794 | 0.0026 | [0.0012, 0.0041] | 0.0067 | [0.0022, 0.0111] |
| pair_pts | F1 | ALL | CopulaGumbel | 794 | 794 | 0.0027 | [0.0012, 0.0042] | 0.0068 | [0.0025, 0.0110] |
| pair_pts | F1 | ALL | EmpLift | 794 | 794 | 0.0002 | [0.0001, 0.0004] | 0.0006 | [0.0001, 0.0010] |
| pair_pts | F1 | high_pace | CopulaGauss | 263 | 200 | 0.0052 | [0.0000, 0.0101] | 0.0133 | [0.0002, 0.0265] |
| pair_pts | F1 | high_pace | CopulaGumbel | 263 | 200 | 0.0052 | [0.0000, 0.0099] | 0.0132 | [-0.0000, 0.0259] |
| pair_pts | F1 | high_pace | EmpLift | 263 | 200 | 0.0019 | [-0.0003, 0.0042] | 0.0049 | [-0.0019, 0.0108] |
| pair_pts | F1 | slow_pace | CopulaGauss | 263 | 238 | 0.0021 | [0.0002, 0.0040] | 0.0053 | [-0.0003, 0.0107] |
| pair_pts | F1 | slow_pace | CopulaGumbel | 263 | 238 | 0.0022 | [0.0003, 0.0041] | 0.0054 | [-0.0003, 0.0108] |
| pair_pts | F1 | slow_pace | EmpLift | 263 | 238 | -0.0020 | [-0.0042, 0.0005] | -0.0049 | [-0.0117, 0.0024] |
| pair_pts | F1 | high_drop | CopulaGauss | 262 | 345 | -0.0008 | [-0.0018, 0.0002] | -0.0022 | [-0.0048, 0.0004] |
| pair_pts | F1 | high_drop | CopulaGumbel | 262 | 345 | 0.0000 | [-0.0000, 0.0000] | 0.0000 | [-0.0000, 0.0000] |
| pair_pts | F1 | high_drop | EmpLift | 262 | 345 | -0.0007 | [-0.0014, 0.0000] | -0.0018 | [-0.0036, 0.0002] |
| pair_pts | F1 | low_drop | CopulaGauss | 262 | 219 | 0.0064 | [0.0004, 0.0122] | 0.0149 | [-0.0011, 0.0300] |
| pair_pts | F1 | low_drop | CopulaGumbel | 262 | 219 | 0.0065 | [0.0001, 0.0122] | 0.0152 | [-0.0007, 0.0309] |
| pair_pts | F1 | low_drop | EmpLift | 262 | 219 | 0.0007 | [-0.0002, 0.0017] | 0.0018 | [-0.0009, 0.0045] |
| pair_pts | F2 | ALL | CopulaGauss | 1588 | 775 | 0.0002 | [-0.0008, 0.0011] | 0.0005 | [-0.0019, 0.0029] |
| pair_pts | F2 | ALL | CopulaGumbel | 1588 | 775 | 0.0002 | [-0.0007, 0.0011] | 0.0005 | [-0.0021, 0.0029] |
| pair_pts | F2 | ALL | EmpLift | 1588 | 775 | 0.0003 | [-0.0008, 0.0014] | 0.0009 | [-0.0020, 0.0041] |
| pair_pts | F2 | high_pace | CopulaGauss | 524 | 380 | 0.0004 | [-0.0014, 0.0023] | 0.0011 | [-0.0036, 0.0057] |
| pair_pts | F2 | high_pace | CopulaGumbel | 524 | 380 | 0.0004 | [-0.0014, 0.0021] | 0.0011 | [-0.0036, 0.0056] |
| pair_pts | F2 | high_pace | EmpLift | 524 | 380 | 0.0000 | [-0.0004, 0.0004] | 0.0000 | [-0.0009, 0.0010] |
| pair_pts | F2 | slow_pace | CopulaGauss | 524 | 159 | 0.0008 | [-0.0016, 0.0029] | 0.0021 | [-0.0044, 0.0082] |
| pair_pts | F2 | slow_pace | CopulaGumbel | 524 | 159 | 0.0008 | [-0.0015, 0.0030] | 0.0021 | [-0.0044, 0.0083] |
| pair_pts | F2 | slow_pace | EmpLift | 524 | 159 | -0.0001 | [-0.0040, 0.0040] | -0.0002 | [-0.0120, 0.0121] |
| pair_pts | F2 | high_drop | CopulaGauss | 524 | 259 | -0.0006 | [-0.0012, -0.0000] | -0.0016 | [-0.0031, 0.0000] |
| pair_pts | F2 | high_drop | CopulaGumbel | 524 | 259 | 0.0000 | [0.0000, 0.0000] | 0.0000 | [0.0000, 0.0000] |
| pair_pts | F2 | high_drop | EmpLift | 524 | 259 | -0.0026 | [-0.0054, 0.0004] | -0.0069 | [-0.0152, 0.0017] |
| pair_pts | F2 | low_drop | CopulaGauss | 524 | 349 | -0.0009 | [-0.0036, 0.0018] | -0.0022 | [-0.0093, 0.0046] |
| pair_pts | F2 | low_drop | CopulaGumbel | 524 | 349 | -0.0009 | [-0.0037, 0.0016] | -0.0022 | [-0.0091, 0.0044] |
| pair_pts | F2 | low_drop | EmpLift | 524 | 349 | 0.0002 | [-0.0001, 0.0005] | 0.0006 | [-0.0004, 0.0015] |
| pair_tpm | F1 | ALL | CopulaGauss | 779 | 805 | 0.0004 | [-0.0003, 0.0010] | 0.0009 | [-0.0010, 0.0027] |
| pair_tpm | F1 | ALL | CopulaGumbel | 779 | 805 | 0.0004 | [-0.0002, 0.0011] | 0.0009 | [-0.0010, 0.0027] |
| pair_tpm | F1 | ALL | EmpLift | 779 | 805 | -0.0000 | [-0.0000, 0.0000] | -0.0000 | [-0.0001, 0.0001] |
| pair_tpm | F1 | high_pace | CopulaGauss | 258 | 203 | 0.0008 | [-0.0015, 0.0031] | 0.0017 | [-0.0049, 0.0081] |
| pair_tpm | F1 | high_pace | CopulaGumbel | 258 | 203 | 0.0008 | [-0.0017, 0.0030] | 0.0018 | [-0.0050, 0.0085] |
| pair_tpm | F1 | high_pace | EmpLift | 258 | 203 | -0.0001 | [-0.0014, 0.0011] | -0.0001 | [-0.0036, 0.0035] |
| pair_tpm | F1 | slow_pace | CopulaGauss | 257 | 234 | 0.0016 | [-0.0020, 0.0050] | 0.0030 | [-0.0073, 0.0131] |
| pair_tpm | F1 | slow_pace | CopulaGumbel | 257 | 234 | 0.0017 | [-0.0021, 0.0051] | 0.0033 | [-0.0064, 0.0134] |
| pair_tpm | F1 | slow_pace | EmpLift | 257 | 234 | 0.0023 | [-0.0012, 0.0059] | 0.0047 | [-0.0056, 0.0148] |
| pair_tpm | F1 | high_drop | CopulaGauss | 257 | 355 | -0.0002 | [-0.0014, 0.0011] | -0.0002 | [-0.0036, 0.0034] |
| pair_tpm | F1 | high_drop | CopulaGumbel | 257 | 355 | 0.0000 | [-0.0000, 0.0000] | 0.0000 | [-0.0000, 0.0000] |
| pair_tpm | F1 | high_drop | EmpLift | 257 | 355 | 0.0009 | [-0.0006, 0.0023] | 0.0021 | [-0.0014, 0.0057] |
| pair_tpm | F1 | low_drop | CopulaGauss | 257 | 217 | 0.0011 | [-0.0013, 0.0034] | 0.0024 | [-0.0046, 0.0092] |
| pair_tpm | F1 | low_drop | CopulaGumbel | 257 | 217 | 0.0012 | [-0.0014, 0.0036] | 0.0026 | [-0.0041, 0.0087] |
| pair_tpm | F1 | low_drop | EmpLift | 257 | 217 | -0.0001 | [-0.0043, 0.0040] | 0.0006 | [-0.0116, 0.0129] |
| pair_tpm | F2 | ALL | CopulaGauss | 1584 | 739 | -0.0001 | [-0.0009, 0.0007] | 0.0000 | [-0.0022, 0.0023] |
| pair_tpm | F2 | ALL | CopulaGumbel | 1584 | 739 | -0.0001 | [-0.0009, 0.0006] | -0.0001 | [-0.0023, 0.0020] |
| pair_tpm | F2 | ALL | EmpLift | 1584 | 739 | 0.0002 | [-0.0002, 0.0006] | 0.0005 | [-0.0006, 0.0016] |
| pair_tpm | F2 | high_pace | CopulaGauss | 524 | 366 | -0.0002 | [-0.0011, 0.0008] | -0.0005 | [-0.0029, 0.0021] |
| pair_tpm | F2 | high_pace | CopulaGumbel | 524 | 366 | -0.0002 | [-0.0012, 0.0008] | -0.0005 | [-0.0030, 0.0022] |
| pair_tpm | F2 | high_pace | EmpLift | 524 | 366 | 0.0008 | [-0.0008, 0.0025] | 0.0022 | [-0.0020, 0.0070] |
| pair_tpm | F2 | slow_pace | CopulaGauss | 523 | 151 | 0.0013 | [-0.0027, 0.0050] | 0.0048 | [-0.0054, 0.0143] |
| pair_tpm | F2 | slow_pace | CopulaGumbel | 523 | 151 | 0.0010 | [-0.0030, 0.0049] | 0.0040 | [-0.0067, 0.0134] |
| pair_tpm | F2 | slow_pace | EmpLift | 523 | 151 | -0.0000 | [-0.0018, 0.0016] | 0.0006 | [-0.0036, 0.0044] |
| pair_tpm | F2 | high_drop | CopulaGauss | 523 | 246 | 0.0001 | [-0.0004, 0.0006] | 0.0003 | [-0.0011, 0.0016] |
| pair_tpm | F2 | high_drop | CopulaGumbel | 523 | 246 | 0.0001 | [-0.0004, 0.0006] | 0.0003 | [-0.0011, 0.0017] |
| pair_tpm | F2 | high_drop | EmpLift | 523 | 246 | 0.0000 | [-0.0002, 0.0003] | 0.0001 | [-0.0005, 0.0007] |
| pair_tpm | F2 | low_drop | CopulaGauss | 523 | 336 | 0.0000 | [-0.0014, 0.0013] | 0.0003 | [-0.0030, 0.0037] |
| pair_tpm | F2 | low_drop | CopulaGumbel | 523 | 336 | -0.0000 | [-0.0013, 0.0012] | 0.0001 | [-0.0033, 0.0033] |
| pair_tpm | F2 | low_drop | EmpLift | 523 | 336 | 0.0014 | [-0.0012, 0.0041] | 0.0035 | [-0.0033, 0.0109] |

- Matched F1&F2 pass specs vs B1_market_close: []
- Pair matched pass specs: []

## 4. F3 Dec-2026 Real Kalshi (Real Asks, Exact Ceil Fees)
| stat | legs | games | dates | band35_70 | role | hit | ask | mid | brier_mid | ResRole | HGBrole |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ast | 2562 | 104 | 16 | 208 | 567 | 0.400 | 0.401 | 0.393 | 0.1268 | 0.1511 | 0.1826 |
| pts | 3483 | 104 | 16 | 266 | 584 | 0.391 | 0.400 | 0.393 | 0.1445 | 0.1475 | 0.1711 |
| tpm | 3476 | 104 | 16 | 180 | 638 | 0.372 | 0.374 | 0.366 | 0.1344 | 0.1530 | 0.1727 |

### Single-leg real-ask taker arms (top 25 by gid ROI)
| arm | stat | n | games | dates | avg_px | hit | ROI | 95% CI (gid) | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| pure_yes_35_70_role_fin_tpm | tpm | 31 | 29 | 11 | 0.580 | 0.710 | +18.34% | [-9.1%, +41.0%] | 0.1599 | 0.3144 |
| HGB_role_edge5_ALL | ALL | 56 | 42 | 13 | 0.439 | 0.500 | +8.91% | [-15.6%, +32.2%] | 0.4748 | 0.6870 |
| pure_yes_35_70_role_pm_ast | ast | 36 | 30 | 15 | 0.507 | 0.556 | +5.43% | [-27.1%, +34.5%] | 0.7146 | 0.8666 |
| HGB_role_edge2_ast | ast | 45 | 33 | 12 | 0.459 | 0.489 | +1.99% | [-27.5%, +33.0%] | 0.9135 | 1.0000 |
| ResidLogit_role_edge2_ALL | ALL | 188 | 87 | 15 | 0.520 | 0.548 | +1.47% | [-10.2%, +13.6%] | 0.8196 | 0.9536 |
| ResidLogit_role_edge2_ast | ast | 185 | 86 | 15 | 0.522 | 0.546 | +0.70% | [-10.9%, +12.4%] | 0.8916 | 1.0000 |
| HGB_role_edge5_ast | ast | 32 | 27 | 12 | 0.447 | 0.469 | +0.40% | [-30.9%, +28.8%] | 0.9765 | 1.0000 |
| pure_yes_35_70_tpm | tpm | 180 | 85 | 16 | 0.528 | 0.550 | +0.30% | [-11.6%, +12.3%] | 0.9525 | 1.0000 |
| pure_yes_70_90_ast | ast | 571 | 104 | 16 | 0.812 | 0.827 | -0.07% | [-4.2%, +3.7%] | 0.9615 | 1.0000 |
| ResidLogit_full_edge2_ALL | ALL | 343 | 99 | 15 | 0.516 | 0.534 | -0.41% | [-10.9%, +10.3%] | 0.9725 | 1.0000 |
| ResidLogit_full_edge2_pts | pts | 133 | 71 | 15 | 0.493 | 0.511 | -0.42% | [-18.1%, +17.2%] | 0.9755 | 1.0000 |
| pure_yes_35_90_ast | ast | 755 | 104 | 16 | 0.737 | 0.750 | -0.49% | [-4.5%, +3.4%] | 0.8306 | 0.9624 |
| pure_yes_35_90_tpm | tpm | 1055 | 104 | 16 | 0.758 | 0.770 | -0.65% | [-3.4%, +2.2%] | 0.6387 | 0.8246 |
| pure_yes_35_70_ast | ast | 208 | 94 | 15 | 0.527 | 0.543 | -0.67% | [-12.1%, +11.0%] | 0.8846 | 1.0000 |
| HGB_role_edge2_ALL | ALL | 95 | 57 | 13 | 0.457 | 0.474 | -0.75% | [-21.8%, +21.5%] | 0.9735 | 1.0000 |
| pure_yes_70_90_tpm | tpm | 900 | 104 | 16 | 0.802 | 0.812 | -0.76% | [-3.7%, +1.9%] | 0.5667 | 0.7605 |
| ResidLogit_full_edge2_ast | ast | 204 | 94 | 15 | 0.528 | 0.544 | -0.80% | [-11.8%, +10.4%] | 0.9055 | 1.0000 |
| ResidLogit_full_edge5_ast | ast | 199 | 92 | 15 | 0.529 | 0.543 | -1.11% | [-12.3%, +9.6%] | 0.8366 | 0.9674 |
| pure_yes_70_90_ALL | ALL | 2492 | 104 | 16 | 0.804 | 0.807 | -1.56% | [-3.9%, +0.7%] | 0.1849 | 0.3514 |
| ResidLogit_full_edge5_pts | pts | 74 | 46 | 13 | 0.475 | 0.486 | -1.64% | [-23.9%, +19.6%] | 0.9145 | 1.0000 |
| ResidLogit_full_edge5_ALL | ALL | 276 | 96 | 15 | 0.514 | 0.525 | -1.64% | [-12.6%, +9.0%] | 0.7676 | 0.9078 |
| pure_yes_35_90_ALL | ALL | 3062 | 104 | 16 | 0.745 | 0.749 | -1.74% | [-4.1%, +0.6%] | 0.1539 | 0.3047 |
| pure_yes_35_70_ALL | ALL | 654 | 103 | 16 | 0.515 | 0.521 | -2.63% | [-10.0%, +4.7%] | 0.4918 | 0.7044 |
| pure_yes_35_70_low_drop | ALL | 654 | 103 | 16 | 0.515 | 0.521 | -2.63% | [-10.1%, +4.9%] | 0.5117 | 0.7143 |
| ResidLogit_role_edge5_ALL | ALL | 173 | 84 | 15 | 0.521 | 0.526 | -2.68% | [-14.3%, +9.2%] | 0.6667 | 0.8442 |

### F3 pair joint copula vs B1_market_close product (real Kalshi mids)
| pair | n | model | rho/alpha | lift_model | dBrier | Brier CI_gid | dLL | LL CI_date |
|---|---|---|---|---|---|---|---|---|
| pair_pts | 171 | CopulaGauss | 0.084 | 1.050 | -0.0002 | [-0.0012, 0.0007] | -0.0016 | [-0.0059, 0.0024] |
| pair_pts | 171 | CopulaGumbel | 0.084 | 1.050 | -0.0002 | [-0.0012, 0.0007] | -0.0014 | [-0.0054, 0.0021] |
| pair_pts | 171 | EmpLift | 0.084 | 1.050 | 0.0006 | [-0.0007, 0.0019] | 0.0017 | [-0.0017, 0.0056] |
| pair_tpm | 153 | CopulaGauss | 0.118 | 1.076 | -0.0009 | [-0.0026, 0.0007] | -0.0029 | [-0.0086, 0.0019] |
| pair_tpm | 153 | CopulaGumbel | 0.118 | 1.076 | -0.0008 | [-0.0025, 0.0009] | -0.0028 | [-0.0076, 0.0014] |
| pair_tpm | 153 | EmpLift | 0.118 | 1.076 | 0.0001 | [-0.0001, 0.0002] | 0.0002 | [-0.0001, 0.0005] |

### RFQ / H29 Haircut Benchmark
- Real Kalshi combo `yes_price/prod_ask`: all median=1.752 (n=63); NBA-leg median=1.978 (p25=1.172, p75=3.555, n=47).
- H29 empirical RFQ cut (<25x): median=1.0854 CI95=[1.0276006182198216, 1.178777369890392]; H_M1 surface M=25 cut=1.000, M=50 cut=1.195.
- Modeled F3 alt-rung pair lift vs product (mean model joint / mean market product): {'pair_pts': {'lift_model': 1.050414525304137, 'lift_empirical': 1.243071331213085, 'lift_vs_mkt_prod': 1.1097614793120518}, 'pair_tpm': {'lift_model': 1.0755572335280914, 'lift_empirical': 1.125, 'lift_vs_mkt_prod': 1.2675268812807745}}; H29 sub25 cut=1.0854; lift_exceeds_h29=False.

## 5. Maker Fill-Conditional Simulation & Adverse Selection
- Shadow cache rows=9989, dates=10 (2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11, 2026-12-12...); strict min ask <= L at bid and bid+1c; maker fee 0.0175 ceil; raw shadow_quotes.db offloaded and not touched.
| arm | n_matched | dates | n_fill_bid | fill_rate | y_fill | AS_bid | ROI_fill |
|---|---|---|---|---|---|---|---|
| ResidLogit_role_edge2_ALL | 61 | 8 | 12 | 0.197 | 0.500 | -0.0410 | -0.66% |
| pure_yes_35_70_ast | 69 | 8 | 15 | 0.217 | 0.533 | -0.0029 | -1.11% |
| ResidLogit_full_edge2_ALL | 111 | 8 | 28 | 0.252 | 0.464 | -0.0492 | -9.66% |
| pure_yes_35_70_ALL | 222 | 9 | 60 | 0.270 | 0.417 | -0.0788 | -16.58% |
| pure_yes_35_70_low_drop | 222 | 9 | 60 | 0.270 | 0.417 | -0.0788 | -16.58% |
| pure_yes_35_70_pts | 91 | 7 | 30 | 0.330 | 0.400 | -0.0396 | -17.47% |
| ResidLogit_role_edge5_ALL | 55 | 8 | 10 | 0.182 | 0.400 | -0.1091 | -18.20% |
| pure_yes_35_70_tpm | 62 | 8 | 15 | 0.242 | 0.333 | -0.1989 | -31.88% |
| pure_yes_35_70_slow_pace | 169 | 9 | 48 | 0.284 | 0.333 | -0.1637 | -32.91% |
- |Delta_AS| reduction pass=False (n=0); examples=[]

## 6. Frozen Evaluator / Blind Recompute
- Primary F3 panel: model=FBQ503_PRIMARY_F3_OOS, rows=654, metrics={'n': 654, 'hit_rate': 0.5214067278287462, 'brier': 0.2498981815430147, 'log_loss': 0.7017628889647445, 'brier_model': 0.2498981815430147, 'brier_market': 0.2215646406727829, 'brier_skill_vs_market': -0.12787934385286737}; blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 654, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 654, "claimed": 654.0, "units": "count", "recomputed": 654, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.52140673, "claimed": 0.52140673, "units": "fraction", "recomputed": 0.52140673, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.24989818, "claimed": 0.24989818, "units": "

## 7. Why It Missed / Next Hypothesis
- EDGE=False because F3 full coverage gate=True, matched F1&F2 OOS Brier/logloss pass vs B1_market_close=False (matched specs=0, leg=0, pair=0; BH<=0.05 hist tests=113), F3 taker 15d positive ROI pass=False (n=0), maker pass=False (shadow dates=10). Empirical tail coupling is positive but small: pair_pts lift=1.055, pair_tpm lift=1.076; F3 modeled pair lifts {'pair_pts': {'lift_model': 1.050414525304137, 'lift_empirical': 1.243071331213085, 'lift_vs_mkt_prod': 1.1097614793120518}, 'pair_tpm': {'lift_model': 1.0755572335280914, 'lift_empirical': 1.125, 'lift_vs_mkt_prod': 1.2675268812807745}} vs H29 <25x cut=1.0854; lift_exceeds_h29=False. Best F3 taker arm (gid): pure_yes_35_70_role_fin_tpm n=31 dates=11 ROI=+18.34% q_BH=0.3144.
- Next: Collect tracking-based drop-coverage and pick-and-roll handler/finisher tags (2026-27 Dec PBP) and re-test regime-conditional copula lift after H29 RFQ tax; extend maker shadow cache to 15+ ET dates and 3PM/AST ladders before any forward maker claim.

## 8. Limitations
- F3 legs are real Kalshi asks only (spread<=0.05, ask_valid, pregame, nearest T-60 snapshot, exact ceil taker fee 0.07, DNP/unmatched excluded); Nov 28-29 excluded; ET slate_date = game_start_utc -> America/New_York; zero translated_main_fair or synthetic fair==ask rows.
- Historical alt-rung prices come from odds_hist.db multi-book (>=2 books) devigged closing consensus; historical main-line pair prices come from fs_parlay_legs consensus_main (real-vig, fair==ask rate 0). Historical real-vig prices are not executable Kalshi asks; F3 ROI uses real Kalshi asks only.
- No shot-location/tracking feed for drop coverage: opponent drop-coverage rate is a causal box/PBP proxy (allowed 3PA rate, allowed AST/FGM, PBP three/ast allowed rate). Playmaker/finisher roles use strictly prior trailing-10 box per-game rates (shift by date, DNP rows carry prior values via merge_asof).
- Joint alt-rung combo ROI is not claimed from synthetic/combo math: no real Kalshi combo quotes exist for these specific playmaker-finisher pairs on 15+ dates. Combo tradability is benchmarked against the empirical H29 <25x RFQ cut and real Kalshi combo yes/prod ratios only.
- Maker fill-conditional cache fbq404_work/shadow_sim.parquet covers 10 ET dates (Dec 8-21), so maker arms cannot satisfy a 15+ ET-date maker EDGE condition; raw shadow_quotes.db was offloaded and not touched.
- Bootstrap inference uses B=2000 game- and ET-date-clustered resamples; BH and Holm multiplicity correction is applied across all formal tests.

## 9. Artifacts & Compliance
- Script `fbq503_corr_nba_playmaker_ast_finisher_pts_tail_copula.py`, JSON `fbq503_corr_nba_playmaker_ast_finisher_pts_tail_copula.json`, MD `fbq503_corr_nba_playmaker_ast_finisher_pts_tail_copula.md`, 5-line summary appended to `MASTER_FINDINGS.md`.
- Frozen evaluator on primary F3 panel: n=654, metrics={'n': 654, 'hit_rate': 0.5214067278287462, 'brier': 0.2498981815430147, 'log_loss': 0.7017628889647445, 'brier_model': 0.2498981815430147, 'brier_market': 0.2215646406727829, 'brier_skill_vs_market': -0.12787934385286737}; blind_recompute=PROMOTE_OK.
- zero translated_main_fair rows; read-only SQLite ?mode=ro only; ET slate_date joins; Nov 28-29 excluded; DNP excluded; temp prediction files deleted; no live wiring/bets/APIs/secrets/git push.
