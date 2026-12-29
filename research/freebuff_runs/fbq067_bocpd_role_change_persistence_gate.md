# FBQ-067 — BOCPD role-change persistence gate (NBA minutes, NHL TOI)

Generated: 2026-12-17 05:44:29 PT. Runtime: 213.2s.

## 1. Hypothesis
Adams-MacKay BOCPD on player minutes/usage flags role changes before the market fully adjusts; resetting rolling means to the post-change segment is tested for lower test-season Brier/log-loss and lower residual autocorrelation in the first 5 games after a flagged change.

## 2. Data and leakage controls
- NBA main-line props (`fs_nba_base.parquet`): 73943 rows used, seasons {"2024-25": 25256, "2023-24": 24712, "2025-26": 23975}; excluded Nov 28-29 2026 rows: 0.
- NHL main-line contract panel (`fs_nhl_contracts_features.parquet`): 14298 rows used, seasons {"2026-27": 4147, "2023-24": 4023, "2025-26": 3093, "2024-25": 3035}; dates 2023-10-10..2026-10-20; excluded Nov 28-29 2026 rows: 0.
- NHL player-game history for BOCPD (`fs_nhl_dataset.parquet`): 161297 rows loaded, 125948 player-games used for BOCPD over 649 players; excluded Nov 28-29 2026 rows: 540.
- Dec 2026 forward panel (`fs_parlay_forward_legs.parquet`): 59814 rows loaded, price_source `kalshi_ask`; NBA main-market YES legs used: n=2397.
- BOCPD is strictly online: game-t features use only prior games (no smoothing, no future observations). Same-game actuals (`actual`, `min`, `cur_toi`, `over`, `hit`, `y_*`) are targets/online history only, never same-game features. `f_p_model`/`f_p_market` were not used.

## 3. Folds (strict walk-forward, zero gid overlap)
- NBA F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26; pooled OOS stacks F1+F2 predictions.
- NHL F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26; F3: train 2023-24..2025-26 -> test 2026-27 YTD; pooled OOS stacks F1+F2+F3.
- Excluded dates: 2026-11-28, 2026-11-29 (no fitting).

### Hazard tuning (train-season mean one-step-ahead Student-t log score)
- NBA F1: {"train_seasons": ["2023-24"], "test_season": "2024-25", "mean_train_logscore": {"0.002": -3.375147, "0.005": -3.372315, "0.01": -3.370092, "0.02": -3.368505, "0.04": -3.369553}, "chosen_hazard": 0.02, "chosen_mean_run_length": 50.0, "tuning_player_sample": 85}
- NBA F2: {"train_seasons": ["2023-24", "2024-25"], "test_season": "2025-26", "mean_train_logscore": {"0.002": -3.345243, "0.005": -3.341771, "0.01": -3.339505, "0.02": -3.33876, "0.04": -3.3419}, "chosen_hazard": 0.02, "chosen_mean_run_length": 50.0, "tuning_player_sample": 85}
- NHL F1: {"train_seasons": ["2023-24"], "test_season": "2024-25", "mean_train_logscore_toi": {"0.002": -1.632679, "0.005": -1.633748, "0.01": -1.636982, "0.02": -1.644932, "0.04": -1.66277}, "chosen_hazard_toi": 0.002, "mean_train_logscore_pp": {"0.002": -1.688153, "0.005": -1.691107, "0.01": -1.696051, "0.02": -1.706015, "0.04": -1.72625}, "chosen_hazard_pp": 0.002, "tuning_player_sample": 97}
- NHL F2: {"train_seasons": ["2023-24", "2024-25"], "test_season": "2025-26", "mean_train_logscore_toi": {"0.002": -1.503923, "0.005": -1.503785, "0.01": -1.506261, "0.02": -1.513617, "0.04": -1.53105}, "chosen_hazard_toi": 0.005, "mean_train_logscore_pp": {"0.002": -1.395948, "0.005": -1.398932, "0.01": -1.403925, "0.02": -1.413988, "0.04": -1.434424}, "chosen_hazard_pp": 0.002, "tuning_player_sample": 97}
- NHL F3: {"train_seasons": ["2023-24", "2024-25", "2025-26"], "test_season": "2026-27", "mean_train_logscore_toi": {"0.002": -1.468922, "0.005": -1.467858, "0.01": -1.46965, "0.02": -1.476344, "0.04": -1.493173}, "chosen_hazard_toi": 0.005, "mean_train_logscore_pp": {"0.002": -1.263155, "0.005": -1.266088, "0.01": -1.27105, "0.02": -1.281092, "0.04": -1.301532}, "chosen_hazard_pp": 0.002, "tuning_player_sample": 97}

## 4. Results table per season + pooled
All deltas are model minus baseline/fair market (negative = better). CIs are 95% game-clustered and date-clustered multiplier bootstraps (1000 draws). Historical prices are book-price proxies; proxy ROI cannot earn EDGE.

| Slice | Variant | n | Brier | dLL vs market [game CI] | dBrier vs baseline [game CI / date CI] | dLL vs baseline [game CI] | ROI proxy post-fee [game CI] |
|---|---|---|---|---|---|---|---|
| nba_F1 | market_only | 25167 | 0.24485 | 0.00000 [0.00000, 0.00000] | NA | NA | -0.0990 [-0.11045, -0.08654] |
| nba_F1 | baseline_rolling | 25167 | 0.24508 | 0.00047 [-0.00040, 0.00138] | NA | NA | -0.0990 [-0.11045, -0.08654] |
| nba_F1 | seg_full | 25167 | 0.24508 | 0.00047 [-0.00043, 0.00139] | 0.00000 / [-0.00015, 0.00015] / [-0.00015, 0.00015] | 0.00000 [-0.00030, 0.00031] | -0.0990 [-0.11045, -0.08654] |
| nba_F1 | seg_reset | 25167 | 0.24505 | 0.00040 [-0.00051, 0.00131] | -0.00003 / [-0.00017, 0.00011] / [-0.00019, 0.00012] | -0.00007 [-0.00036, 0.00023] | -0.0990 [-0.11045, -0.08654] |
| nba_F1 | seg_post_gate | 25167 | 0.24509 | 0.00049 [-0.00042, 0.00143] | 0.00001 / [-0.00014, 0.00016] / [-0.00014, 0.00017] | 0.00003 [-0.00027, 0.00033] | -0.0990 [-0.11045, -0.08654] |
| nba_F2 | market_only | 23874 | 0.24541 | -0.00000 [-0.00000, 0.00000] | NA | NA | -0.1020 [-0.11571, -0.08908] |
| nba_F2 | baseline_rolling | 23874 | 0.24495 | -0.00096 [-0.00157, -0.00032] | NA | NA | -0.1020 [-0.11571, -0.08908] |
| nba_F2 | seg_full | 23874 | 0.24502 | -0.00081 [-0.00140, -0.00021] | 0.00007 / [-0.00006, 0.00020] / [-0.00006, 0.00019] | 0.00015 [-0.00011, 0.00041] | -0.1020 [-0.11571, -0.08908] |
| nba_F2 | seg_reset | 23874 | 0.24503 | -0.00079 [-0.00141, -0.00017] | 0.00008 / [-0.00005, 0.00021] / [-0.00004, 0.00019] | 0.00016 [-0.00009, 0.00043] | -0.1020 [-0.11571, -0.08908] |
| nba_F2 | seg_post_gate | 23874 | 0.24502 | -0.00081 [-0.00140, -0.00021] | 0.00007 / [-0.00006, 0.00020] / [-0.00006, 0.00019] | 0.00014 [-0.00012, 0.00041] | -0.1020 [-0.11571, -0.08908] |
| nba_pooled | market_only | 49041 | 0.24512 | 0.00000 [-0.00000, 0.00000] | NA | NA | -0.1005 [-0.10930, -0.09199] |
| nba_pooled | baseline_rolling | 49041 | 0.24502 | -0.00023 [-0.00079, 0.00033] | NA | NA | -0.1005 [-0.10930, -0.09199] |
| nba_pooled | seg_full | 49041 | 0.24505 | -0.00015 [-0.00074, 0.00038] | 0.00003 / [-0.00007, 0.00013] / [-0.00006, 0.00013] | 0.00007 [-0.00013, 0.00027] | -0.1005 [-0.10930, -0.09199] |
| nba_pooled | seg_reset | 49041 | 0.24504 | -0.00018 [-0.00074, 0.00035] | 0.00002 / [-0.00008, 0.00011] / [-0.00008, 0.00011] | 0.00004 [-0.00015, 0.00024] | -0.1005 [-0.10930, -0.09199] |
| nba_pooled | seg_post_gate | 49041 | 0.24505 | -0.00014 [-0.00072, 0.00039] | 0.00004 / [-0.00006, 0.00013] / [-0.00006, 0.00013] | 0.00008 [-0.00013, 0.00027] | -0.1005 [-0.10930, -0.09199] |
| nhl_F1 | market_only | 3035 | 0.24420 | 0.00000 [-0.00000, 0.00000] | NA | NA | -0.1224 [-0.16727, -0.07762] |
| nhl_F1 | baseline_rolling | 3035 | 0.25047 | 0.01324 [0.00632, 0.01989] | NA | NA | -0.1224 [-0.16727, -0.07762] |
| nhl_F1 | seg_full | 3035 | 0.24780 | 0.00790 [0.00300, 0.01335] | -0.00267 / [-0.00657, 0.00122] / [-0.00693, 0.00104] | -0.00534 [-0.01356, 0.00275] | -0.1224 [-0.16727, -0.07762] |
| nhl_F1 | seg_reset | 3035 | 0.24780 | 0.00790 [0.00300, 0.01335] | -0.00267 / [-0.00657, 0.00122] / [-0.00693, 0.00104] | -0.00534 [-0.01356, 0.00275] | -0.1224 [-0.16727, -0.07762] |
| nhl_F2 | market_only | 3093 | 0.24093 | 0.00000 [-0.00000, 0.00000] | NA | NA | -0.1613 [-0.19985, -0.12324] |
| nhl_F2 | baseline_rolling | 3093 | 0.24199 | 0.00215 [-0.00243, 0.00684] | NA | NA | -0.1613 [-0.19985, -0.12324] |
| nhl_F2 | seg_full | 3093 | 0.24169 | 0.00169 [-0.00383, 0.00705] | -0.00030 / [-0.00154, 0.00084] / [-0.00148, 0.00097] | -0.00046 [-0.00311, 0.00191] | -0.1613 [-0.19985, -0.12324] |
| nhl_F2 | seg_reset | 3093 | 0.24169 | 0.00169 [-0.00383, 0.00705] | -0.00030 / [-0.00154, 0.00084] / [-0.00148, 0.00097] | -0.00046 [-0.00311, 0.00191] | -0.1613 [-0.19985, -0.12324] |
| nhl_F3 | market_only | 4147 | 0.23284 | -0.00000 [-0.00000, -0.00000] | NA | NA | -0.1314 [-0.16340, -0.09709] |
| nhl_F3 | baseline_rolling | 4147 | 0.23424 | 0.00290 [0.00016, 0.00600] | NA | NA | -0.1314 [-0.16340, -0.09709] |
| nhl_F3 | seg_full | 4147 | 0.23432 | 0.00299 [-0.00054, 0.00694] | 0.00008 / [-0.00058, 0.00078] / [-0.00035, 0.00062] | 0.00009 [-0.00128, 0.00156] | -0.1314 [-0.16340, -0.09709] |
| nhl_F3 | seg_reset | 4147 | 0.23432 | 0.00299 [-0.00054, 0.00694] | 0.00008 / [-0.00058, 0.00078] / [-0.00035, 0.00062] | 0.00009 [-0.00129, 0.00156] | -0.1314 [-0.16340, -0.09709] |
| nhl_pooled | market_only | 10275 | 0.23863 | -0.00000 [-0.00000, 0.00000] | NA | NA | -0.1379 [-0.15958, -0.11752] |
| nhl_pooled | baseline_rolling | 10275 | 0.24136 | 0.00573 [0.00300, 0.00856] | NA | NA | -0.1379 [-0.15958, -0.11752] |
| nhl_pooled | seg_full | 10275 | 0.24052 | 0.00405 [0.00138, 0.00668] | -0.00084 / [-0.00213, 0.00042] / [-0.00217, 0.00030] | -0.00168 [-0.00439, 0.00099] | -0.1379 [-0.15958, -0.11752] |
| nhl_pooled | seg_reset | 10275 | 0.24052 | 0.00405 [0.00138, 0.00668] | -0.00084 / [-0.00213, 0.00042] / [-0.00217, 0.00030] | -0.00168 [-0.00439, 0.00099] | -0.1379 [-0.15958, -0.11752] |
| nba_forward_dec2026 | market_only | 2397 | 0.14231 | NA [NA, NA] | NA | NA | -0.0168 [-0.03466, 0.00256] |
| nba_forward_dec2026 | baseline_rolling | 2397 | 0.14263 | NA [NA, NA] | NA | NA | -0.0168 [-0.03466, 0.00256] |
| nba_forward_dec2026 | seg_full | 2397 | 0.14257 | NA [NA, NA] | -0.00006 / [-0.00095, 0.00086] / [-0.00079, 0.00061] | NA | -0.0168 [-0.03466, 0.00256] |
| nba_forward_dec2026 | seg_reset | 2397 | 0.14272 | NA [NA, NA] | 0.00009 / [-0.00098, 0.00121] / [-0.00073, 0.00087] | NA | -0.0168 [-0.03466, 0.00256] |
| nba_forward_dec2026 | seg_post_gate | 2397 | 0.14254 | NA [NA, NA] | -0.00008 / [-0.00100, 0.00084] / [-0.00082, 0.00060] | NA | -0.0168 [-0.03466, 0.00256] |

### Dec 2026 forward sanity check (NBA real Kalshi asks, YES side, zero refit)
- n=2397; source=kalshi_ask (real executable ask, YES side only); player name -> last 2025-26 state (no 2026-27 NBA minute history in shared inputs)
- Market fair Brier 0.14231; market real-ask ROI post-fee -0.0168 [-0.03466, 0.00256].
- market_only: Brier 0.14231, dBrier vs fair 0.00000 [0.00000, 0.00000], ROI post-fee -0.0168 [-0.0347, 0.0026]
- baseline_rolling: Brier 0.14263, dBrier vs fair 0.00032 [-0.00014, 0.00080], ROI post-fee -0.0168 [-0.0347, 0.0026]
- seg_full: Brier 0.14257, dBrier vs fair 0.00026 [-0.00042, 0.00092], ROI post-fee -0.0168 [-0.0347, 0.0026]
- seg_reset: Brier 0.14272, dBrier vs fair 0.00041 [-0.00044, 0.00127], ROI post-fee -0.0168 [-0.0347, 0.0026]
- seg_post_gate: Brier 0.14254, dBrier vs fair 0.00023 [-0.00045, 0.00093], ROI post-fee -0.0168 [-0.0347, 0.0026]

## 5. Event study: residuals in games 1-10 after flagged change (NBA OOS)
- Flagged change OOS rows (player-stat; posterior P(new segment) > 0.5): 261; OOS rows in k=1..10: 2162. Total NBA player-games flagged across all seasons: 84.
| k | n | mean market residual [date CI] | mean abs err base-seg [date CI] |
|---|---|---|---|
| 1 | 247 | -0.0147 [-0.0833, 0.0557] | -0.0013 [-0.0053, 0.0027] |
| 2 | 238 | -0.0204 [-0.0892, 0.0571] | 0.0002 [-0.0015, 0.0018] |
| 3 | 227 | -0.0945 [-0.1660, -0.0114] | -0.0010 [-0.0022, 0.0002] |
| 4 | 231 | 0.0419 [-0.0269, 0.1154] | 0.0006 [-0.0007, 0.0020] |
| 5 | 227 | -0.0328 [-0.1169, 0.0533] | -0.0008 [-0.0026, 0.0011] |
| 6 | 225 | 0.0009 [-0.0715, 0.0753] | 0.0005 [-0.0016, 0.0026] |
| 7 | 204 | 0.0514 [-0.0225, 0.1286] | -0.0021 [-0.0043, -0.0001] |
| 8 | 193 | 0.0301 [-0.0503, 0.1108] | -0.0009 [-0.0035, 0.0016] |
| 9 | 187 | 0.0048 [-0.0735, 0.0911] | 0.0002 [-0.0027, 0.0031] |
| 10 | 183 | -0.0156 [-0.1116, 0.0698] | 0.0025 [-0.0015, 0.0066] |
- First-5 autocorrelation: baseline {"n_pairs": 1111, "autocorr": 0.05039924643039214, "ci95_game": [-0.02017073171461408, 0.12416992539726222]}, seg_full {"n_pairs": 1111, "autocorr": 0.05073884274378511, "ci95_game": [-0.019126293677598515, 0.12555845840369884]}, diff 0.00033959631339296886.

## 6. Multiplicity
- Total tests registered (all variants/slices/event tests, including discarded): m=161.
- BH q <= 0.05: 4 tests; Holm p <= 0.05: 4 tests; min BH q = 0.0063.
- frozen_evaluator eval was run for every slice x variant (36 evals, logged to experiment_log.jsonl).

## 7. Verdict: **NO EDGE**
- No executable-price forward slice has post-fee ROI > 0 with both game- and date-clustered CI lower bounds > 0 and BH q <= 0.05.
- Historical ROI uses book-price proxies only and cannot earn EDGE.
- Segment features do not clear the pre-registered calibration bar against the market-offset rolling baseline with BH q <= 0.05.
- Why it missed: market-anchored logistic plus rolling means already absorb most public minutes/usage information; online change-point flags are sparse and noisy for injuries; proxy book prices cannot show executable edge.
- Next hypothesis: use team-reported injury/lineup feeds and pregame projected minutes (not prior-game BOCPD alone) as a role-change gate on Kalshi real asks.

## 8. Limitations
- NBA fs_nba_base covers 2023-24..2025-26 only (no 2026-27 main-line history); NHL contracts cover 2023-24..2026-27 YTD to 2026-10-20.
- Dec 2026 forward sanity check uses NBA YES legs only; NHL forward entity keys are encoded and not joinable to player ids in the listed inputs.
- Forward NBA features use each player's last known 2025-26 BOCPD state (no 2026-27 NBA minute history in the listed inputs).
- Historical NBA and NHL prices are book-price proxies, not executable Kalshi asks; proxy ROI alone cannot earn EDGE.
- Injuries can masquerade as role changes; BOCPD flags changes in minutes, not their cause.
- NHL BOCPD on smooth rolling toi_prior/pp_toi_prior produced 0 flagged changes at posterior threshold 0.5, so the NHL event study is not identifiable.

## 9. Five-line summary
1. OOS metric: NBA pooled (n=49041) seg_full Brier 0.24505 vs baseline_rolling 0.24502 (dBrier vs baseline 0.00003 [-0.00007, 0.00013]); delta vs market -0.00007.
2. 95% CI: NBA pooled dBrier vs baseline game [-0.00007, 0.00013] date [-0.00006, 0.00013]; forward Dec 2026 real-ask ROI seg_full -0.0168 [-0.0347, 0.0026] n=2397.
3. Mechanism: online BOCPD flags minutes/TOI regime changes; segment-reset features are compared against rolling means inside a market-offset logistic.
4. Verdict: NO EDGE (BH/Holm over m=161 tests; frozen_evaluator eval for every variant).
5. Artifacts: research/freebuff_runs/fbq067_bocpd_role_change_persistence_gate.md; research/freebuff_runs/fbq067_bocpd_role_change_persistence_gate.json; research/freebuff_runs/fbq067_bocpd_role_change_persistence_gate.py; research/freebuff_runs/fbq067_bocpd_role_change_persistence_gate_preds.csv; fbq067_work/evals/.
