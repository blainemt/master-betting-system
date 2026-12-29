# FBQ-374: Early Opening-Line Forward-CLV (>6h / >12h Pre-Tip) on CoS-061 Tactical & Hazard Signals

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE FIX=False`) | Generated: 2026-12-23T13:18:47-08:00

## 1. Design, data audit and zero-lookahead enforcement
- Read-only sources: `data/odds_hist.db` via `file:...?mode=ro` (684,707 valid American-odds quote rows), `fs_nba_base.parquet`/`sharp_legs.parquet`, `fs_nhl_dataset.parquet`/`fs_nhl_contracts_features.parquet`, `fs_nfl_dataset.parquet`/`fs_nfl_contracts_features.parquet`, `data/real_kalshi_combos.jsonl` (read-only), and zero-leakage CoS-061 tactical parquets (`research/matchup_features/cos061_tactical/`, causality mutation proof `max_diff=0.0`). No other DB, live process, API, or secret touched.
- Snapshot windows (all `snapshot_ts <= tip_ts` strictly; paired with latest `<1h` close on same book+line, consensus over >=2 books): `gt6` earliest capture with lead >=6h, `gt12` earliest with lead >=12h, `6_12` earliest with 6h <= lead <= 12h. Opening baseline `B0` = devigged no-vig `p_over` at early capture; closing `p_close` = devigged no-vig at `<1h`. Forward-CLV = `p_close - p_open` signed by prior-season-fit signal.
- Fixed expanding walk-forward folds, zero `gid` overlap, Nov 28-29 excluded: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> 2026-27 YTD; plus zero-refit Dec-2026 real Kalshi asks.
- Two strictly prior-season calibrated probability models (zero raw uncalibrated `model_p`): **M1** unconditional L2-logistic tactical prior on the full prior-season tactical panel; **M2** market-anchored offset logistic `logit(p)=logit(B0)+a+b*z` fit only on prior-season early-snapshot rows (F1 unavailable: no 2023-24 early snapshots). All feature scaling, z-composites and coefficients fit on prior seasons only.

## 2. Exact timestamped coverage (early + closing matched, tactical joined)
| Sport | Season | Window | n | Games | Dates | mean(B0) | mean(p_close) | mean CLV_over | realized over-hit |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| americanfootball_nfl | 2024 | 6_12 | 7 | 1 | 1 | 0.5058 | 0.5184 | 0.01261 | 0.4286 |
| americanfootball_nfl | 2024 | gt12 | 19 | 5 | 2 | 0.5000 | 0.5140 | 0.01403 | 0.4211 |
| americanfootball_nfl | 2024 | gt6 | 22 | 5 | 2 | 0.5037 | 0.5177 | 0.01400 | 0.4091 |
| americanfootball_nfl | 2025 | 6_12 | 842 | 48 | 32 | 0.4956 | 0.4965 | 0.00083 | 0.5083 |
| americanfootball_nfl | 2025 | gt12 | 1309 | 89 | 38 | 0.4946 | 0.4957 | 0.00115 | 0.5004 |
| americanfootball_nfl | 2025 | gt6 | 1584 | 92 | 38 | 0.4946 | 0.4954 | 0.00075 | 0.4956 |
| basketball_nba | 2024-25 | 6_12 | 658 | 36 | 36 | 0.4920 | 0.4929 | 0.00097 | 0.4757 |
| basketball_nba | 2024-25 | gt12 | 299 | 31 | 31 | 0.4930 | 0.4942 | 0.00119 | 0.4548 |
| basketball_nba | 2024-25 | gt6 | 677 | 36 | 36 | 0.4918 | 0.4929 | 0.00112 | 0.4756 |
| basketball_nba | 2025-26 | 6_12 | 912 | 52 | 52 | 0.4920 | 0.4908 | -0.00116 | 0.4748 |
| basketball_nba | 2025-26 | gt12 | 461 | 45 | 45 | 0.4932 | 0.4921 | -0.00112 | 0.4664 |
| basketball_nba | 2025-26 | gt6 | 1014 | 59 | 59 | 0.4929 | 0.4918 | -0.00112 | 0.4724 |
| icehockey_nhl | 2024-25 | 6_12 | 292 | 22 | 22 | 0.5058 | 0.5056 | -0.00025 | 0.4863 |
| icehockey_nhl | 2024-25 | gt12 | 147 | 13 | 13 | 0.5027 | 0.5033 | 0.00064 | 0.4286 |
| icehockey_nhl | 2024-25 | gt6 | 292 | 22 | 22 | 0.5059 | 0.5056 | -0.00028 | 0.4863 |
| icehockey_nhl | 2025-26 | 6_12 | 505 | 37 | 37 | 0.5101 | 0.5120 | 0.00195 | 0.4733 |
| icehockey_nhl | 2025-26 | gt12 | 387 | 33 | 33 | 0.5115 | 0.5140 | 0.00248 | 0.4755 |
| icehockey_nhl | 2025-26 | gt6 | 511 | 37 | 37 | 0.5091 | 0.5111 | 0.00193 | 0.4716 |
| icehockey_nhl | 2026-27 | 6_12 | 605 | 40 | 14 | 0.4952 | 0.4928 | -0.00246 | 0.4826 |
| icehockey_nhl | 2026-27 | gt12 | 65 | 5 | 4 | 0.4998 | 0.4901 | -0.00979 | 0.4462 |
| icehockey_nhl | 2026-27 | gt6 | 607 | 40 | 14 | 0.4952 | 0.4928 | -0.00243 | 0.4811 |

## 3. Signal definitions (CoS-061 causal tactical & hazard)
- NBA left-tail hazard: `nba_hazard_z` = mean z(`ta_nba_foul5_x_opp_early`, `ta_nba_foul_cascade_3way`, `ta_nba_spread_x_blowout_sens`, `ta_nba_blowout_min_diff15`) + 4 individual hazard terms.
- NHL 5v5 line-vs-pair xGF/60 + home last-change: `nhl_line_xg_z` = mean z(`tb_nhl_p_xg60_prior`, `tb_nhl_ix_xg_x_opp_gsax`, `tb_nhl_ix_top_x_home_last_change`) + individual terms incl. `ta_nhl_home_last_change_top`.
- NFL blitz x aDOT: `nfl_blitz_adot_z` = mean z(`tb_nfl_ix_adot_x_blitz`, `tb_nfl_ix_low_adot_x_blitz`, `tb_nfl_p_adot_prior`, `tb_nfl_opp_blitz_rate`) + individual terms.

## 4. Primary OOS results vs opening-line `B0` (composite signals, `gt6` and `gt12`)
| Model | Fold | Sport | Signal | Window | n | mean(B0) | mean(p_cal) | hit | dBrier (gid CI) | dLogLoss (date CI) | CLV_signed (gid CI) |
|---|---|---|---|---|---:|---:|---:|---:|---|---|---|
| M1 | F1 | basketball_nba | nba_hazard_z | gt6 | 677 | 0.4918 | 0.4766 | 0.4756 | 0.00357 [0.00021, 0.00677] | 0.00716 [-0.00033, 0.01343] | 0.00270 [0.00107, 0.00416] |
| M1 | F1 | basketball_nba | nba_hazard_z | gt12 | 299 | 0.4930 | 0.4766 | 0.4548 | 0.00442 [-0.00154, 0.01001] | 0.00901 [-0.00244, 0.02042] | 0.00450 [0.00190, 0.00709] |
| M1 | F1 | basketball_nba | nba_hazard_z | 6_12 | 658 | 0.4920 | 0.4766 | 0.4757 | 0.00362 [-0.00005, 0.00707] | 0.00727 [-0.00012, 0.01379] | 0.00302 [0.00145, 0.00454] |
| M1 | F1 | icehockey_nhl | nhl_line_xg_z | gt6 | 292 | 0.5059 | 0.4256 | 0.4863 | 0.00981 [-0.00094, 0.02105] | 0.01983 [-0.00221, 0.04196] | 0.00017 [-0.00062, 0.00096] |
| M1 | F1 | icehockey_nhl | nhl_line_xg_z | gt12 | 147 | 0.5027 | 0.4259 | 0.4286 | 0.00173 [-0.01601, 0.01946] | 0.00344 [-0.03104, 0.04193] | 0.00188 [-0.00130, 0.00476] |
| M1 | F1 | icehockey_nhl | nhl_line_xg_z | 6_12 | 292 | 0.5058 | 0.4256 | 0.4863 | 0.00977 [-0.00101, 0.02102] | 0.01975 [-0.00229, 0.04193] | 0.00021 [-0.00058, 0.00098] |
| M1 | F2 | basketball_nba | nba_hazard_z | gt6 | 1014 | 0.4929 | 0.4767 | 0.4724 | 0.00248 [-0.00121, 0.00621] | 0.00504 [-0.00292, 0.01298] | 0.00418 [0.00271, 0.00567] |
| M1 | F2 | basketball_nba | nba_hazard_z | gt12 | 461 | 0.4932 | 0.4769 | 0.4664 | 0.00184 [-0.00535, 0.00833] | 0.00383 [-0.01016, 0.01744] | 0.00592 [0.00344, 0.00875] |
| M1 | F2 | basketball_nba | nba_hazard_z | 6_12 | 912 | 0.4920 | 0.4767 | 0.4748 | 0.00198 [-0.00170, 0.00579] | 0.00403 [-0.00384, 0.01195] | 0.00428 [0.00269, 0.00601] |
| M1 | F2 | icehockey_nhl | nhl_line_xg_z | gt6 | 511 | 0.5091 | 0.4473 | 0.4716 | 0.00403 [-0.00363, 0.01164] | 0.00813 [-0.00781, 0.02309] | -0.00090 [-0.00215, 0.00013] |
| M1 | F2 | icehockey_nhl | nhl_line_xg_z | gt12 | 387 | 0.5115 | 0.4473 | 0.4755 | -0.00177 [-0.01122, 0.00792] | -0.00364 [-0.02186, 0.01466] | 0.00048 [-0.00142, 0.00253] |
| M1 | F2 | icehockey_nhl | nhl_line_xg_z | 6_12 | 505 | 0.5101 | 0.4473 | 0.4733 | 0.00361 [-0.00385, 0.01138] | 0.00728 [-0.00838, 0.02230] | -0.00087 [-0.00211, 0.00016] |
| M1 | F2 | americanfootball_nfl | nfl_blitz_adot_z | gt6 | 1584 | 0.4946 | 0.4833 | 0.4956 | 0.00363 [0.00131, 0.00609] | 0.00732 [0.00285, 0.01166] | 0.00021 [-0.00048, 0.00083] |
| M1 | F2 | americanfootball_nfl | nfl_blitz_adot_z | gt12 | 1309 | 0.4946 | 0.4832 | 0.5004 | 0.00359 [0.00116, 0.00599] | 0.00723 [0.00199, 0.01218] | 0.00077 [-0.00017, 0.00168] |
| M1 | F2 | americanfootball_nfl | nfl_blitz_adot_z | 6_12 | 842 | 0.4956 | 0.4833 | 0.5083 | 0.00573 [0.00231, 0.00926] | 0.01157 [0.00499, 0.01842] | 0.00076 [-0.00001, 0.00160] |
| M1 | F3 | icehockey_nhl | nhl_line_xg_z | gt6 | 607 | 0.4952 | 0.4510 | 0.4811 | 0.00352 [-0.00195, 0.00901] | 0.00706 [-0.00395, 0.02045] | 0.00236 [0.00113, 0.00360] |
| M1 | F3 | icehockey_nhl | nhl_line_xg_z | gt12 | 65 | 0.4998 | 0.4525 | 0.4462 | -0.00059 [-0.01265, 0.01243] | -0.00119 [-0.02352, 0.02907] | 0.01016 [0.00415, 0.01578] |
| M1 | F3 | icehockey_nhl | nhl_line_xg_z | 6_12 | 605 | 0.4952 | 0.4510 | 0.4826 | 0.00372 [-0.00161, 0.00914] | 0.00747 [-0.00329, 0.02037] | 0.00242 [0.00118, 0.00369] |
| M2 | F2 | basketball_nba | nba_hazard_z | gt6 | 1014 | 0.4929 | 0.4750 | 0.4724 | -0.00078 [-0.00227, 0.00084] | -0.00159 [-0.00500, 0.00135] | -0.00112 [-0.00325, 0.00112] |
| M2 | F2 | basketball_nba | nba_hazard_z | gt12 | 461 | 0.4932 | 0.4747 | 0.4664 | -0.00016 [-0.00262, 0.00238] | -0.00037 [-0.00568, 0.00492] | -0.00112 [-0.00492, 0.00273] |
| M2 | F2 | basketball_nba | nba_hazard_z | 6_12 | 912 | 0.4920 | 0.4741 | 0.4748 | -0.00075 [-0.00234, 0.00077] | -0.00151 [-0.00468, 0.00156] | -0.00116 [-0.00357, 0.00110] |
| M2 | F2 | icehockey_nhl | nhl_line_xg_z | gt6 | 511 | 0.5091 | 0.4783 | 0.4716 | -0.00119 [-0.00370, 0.00137] | -0.00251 [-0.00781, 0.00249] | -0.00193 [-0.00315, -0.00077] |
| M2 | F2 | icehockey_nhl | nhl_line_xg_z | gt12 | 387 | 0.5115 | 0.4808 | 0.4755 | -0.00114 [-0.00404, 0.00160] | -0.00235 [-0.00836, 0.00287] | -0.00248 [-0.00500, 0.00018] |
| M2 | F2 | icehockey_nhl | nhl_line_xg_z | 6_12 | 505 | 0.5101 | 0.4792 | 0.4733 | -0.00118 [-0.00364, 0.00153] | -0.00250 [-0.00773, 0.00254] | -0.00195 [-0.00321, -0.00080] |
| M2 | F3 | icehockey_nhl | nhl_line_xg_z | gt6 | 607 | 0.4952 | 0.4606 | 0.4811 | 0.00024 [-0.00255, 0.00319] | 0.00047 [-0.00436, 0.00567] | -0.00243 [-0.00377, -0.00100] |
| M2 | F3 | icehockey_nhl | nhl_line_xg_z | gt12 | 65 | 0.4998 | 0.4654 | 0.4462 | -0.00236 [-0.01213, 0.00555] | -0.00514 [-0.01383, 0.00684] | -0.00979 [-0.01203, -0.00723] |
| M2 | F3 | icehockey_nhl | nhl_line_xg_z | 6_12 | 605 | 0.4952 | 0.4606 | 0.4826 | 0.00035 [-0.00247, 0.00331] | 0.00069 [-0.00406, 0.00592] | -0.00246 [-0.00383, -0.00103] |

## 5. Signal-conditional forward-CLV slope (CLV_over ~ training-standardized z)
| Fold | Sport | Signal | Window | n | slope | game CI | date CI |
|---|---|---|---|---:|---:|---|---|
| F2 | basketball_nba | nba_hazard_z | gt6 | 1014 | 0.001632 | [-0.000671, 0.004187] | [-0.000449, 0.004265] |
| F2 | basketball_nba | nba_hazard_z | gt12 | 461 | 0.001006 | [-0.003582, 0.006147] | [-0.003678, 0.006115] |
| F2 | basketball_nba | nba_hazard_z | 6_12 | 912 | 0.001710 | [-0.000672, 0.004330] | [-0.000518, 0.004585] |
| F2 | icehockey_nhl | nhl_line_xg_z | gt6 | 511 | -0.000123 | [-0.003809, 0.003055] | [-0.003835, 0.003630] |
| F2 | icehockey_nhl | nhl_line_xg_z | gt12 | 387 | -0.005596 | [-0.014428, 0.001916] | [-0.014481, 0.002932] |
| F2 | icehockey_nhl | nhl_line_xg_z | 6_12 | 505 | -0.000209 | [-0.003865, 0.003001] | [-0.003925, 0.003590] |
| F3 | icehockey_nhl | nhl_line_xg_z | gt6 | 607 | 0.001671 | [-0.001024, 0.004076] | [-0.000755, 0.004211] |
| F3 | icehockey_nhl | nhl_line_xg_z | gt12 | 65 | -0.013186 | [-0.038451, 0.015751] | [-0.032967, 0.014148] |
| F3 | icehockey_nhl | nhl_line_xg_z | 6_12 | 605 | 0.001713 | [-0.001014, 0.004131] | [-0.000728, 0.004273] |

## 6. Zero-refit Dec-2026 real Kalshi ceil-fee ask check (>6h / >12h)
- Zero-refit F2-frozen reduced NBA hazard composite (4 Track-A prior-season features) fitted on 2023-24+2024-25; Dec-2026 causal priors built strictly from prior-date box scores (`data/raw/nba_box/`). Frozen coefficients: [-0.0926023398639926, -0.0029541753303940588].
- `>6h` strict panel (non-live, spread<=0.05, DNP/scalar-settlement excluded, box-settled, YES asks): n=47, games=2, dates=1, lead_h=[6.92,7.51], mean(ask)=0.8872, mean(p_cal)=0.4825, realized_hit_rate=0.8511, realized-ask=-0.0362, Brier p_cal=0.26254 vs ask=0.13441.
- Exact Kalshi ceil fee `ceil(0.07*p*(1-p)*100)/100` (mean ask fee=0.0106, mean bid fee=0.0130): all-liquid taker ROI=-0.04746 (game CI [-12.32%, 3.16%], date CI NA), all-liquid maker ROI=-0.00413; model-selected n=0 (no leg clears p_cal > ask+fee), so selected ROI is undefined; top-10 rank diagnostic taker ROI=0.07006.
- `>12h` strict panel: n=0 (Dec-2026 real Kalshi pre-tip placements begin at ~6.9h pre-tip; no >12h placements exist in `real_kalshi_combos.jsonl`).

## 7. Multiplicity and pass/fail gate
- Full family n=982 tests (M1/M2 dBrier+dLogLoss+CLV, CLV slopes, Dec Kalshi ROI), B=1000 game- and date-clustered bootstrap CIs; BH q<=0.05: 254, Holm q<=0.05: 74, min BH q=0.00000, min Holm q=0.00000; favorable direction-significant cells: 138.
- M1 beats B0 on OOS Brier/log-loss with both cluster CIs<0: F1=False, F2=False (0/90 M1 cells favorable on dBrier/dLL; 15/90 significantly *worse* after BH). M2 dBrier/dLL: 0/45 favorable on both cluster CIs (min BH q=0.0093).
- Same-cell joint pass (beat B0 on dBrier+dLogLoss AND positive CLV, both cluster CIs + BH q<=0.05): M1 F1=False / F2=False; M2 F1=False (unavailable) / F2=False; Dec-2026 real Kalshi selected ROI CI>0 with q<=0.05: False.
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 8. Limitations
- Early timestamped snapshot coverage is inherently sparse: ~100 early events per sport (2024-25 + 2025-26 + 40 Oct-2026 NHL games); F1 M2 cannot be fitted (zero 2023-24 early snapshots).
- Dec-2026 real Kalshi >6h slice has only 47 legs on 2 games / 1 date; date-clustered CI is degenerate; >12h slice is empty. Historical CLV uses no-vig sportsbook consensus as executable-price proxy, not Kalshi asks.
- CoS-061 tactical xGF/60, blitz and foul-cascade features are strictly causal proxies from on-disk box/PBP/charting tables (see CoS-061 handoff); Dec-2026 box priors substitute team PF for FTA drawn.

