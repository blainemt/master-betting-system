# FBQ-241: Player Physicality Matchups (NHL & NFL) — Heavy Checking/Forecheck & Trench OL/DL/WR-CB Mismatches

Generated: 2026-12-22T22:06:10.806106. Study: FBQ-241. Verdict: **NO EDGE**

## 1. Hypothesis and pre-registered design
Physicality mismatches should drive mispriced tail outcomes. In the NHL, heavy-checking/high-hits forecheck teams facing high-skill or tired B2B rosters should suppress opponent SOG/points and lift physical-team skater SOG/points. In the NFL, OL-vs-DL trench mismatch (prior rush YPC offense vs prior rush YPC allowed) should shift RB rushing, and WR/TE physicality/skill mismatch (prior YPR and aDOT vs opponent YPR/aDOT allowed) should shift receiving outcomes beyond vig-free closing lines.

### 1.1 Verifiable physicality field audit (on-disk coverage)
- **NHL (`fs_nhl_contracts_features.parquet` / `fs_nhl_dataset.parquet`)**: strictly-prior team EWMA factors `hits` (team hits/game), `opp_hits`, `block_rate`, `opp_block_rate`, `pens_drawn`, `opp_pens_drawn`, `fo_pct`, `opp_fo_pct`, plus fatigue/rest `b2b`, `three_in_four`, `rest`, `travel_km` and team shot environment `team_sog_f10`, `team_sog_a10`, `opp_team_sog_f10`, `opp_team_sog_a10`; player prior usage/rates `toi_prior`, `pp_share_prior`, `*_rate60_prior`; `close_tot`, `close_p_ml`; `modal` marks main vs alt lines. **Missing locally**: player-level hits/blocked shots/PIM outcomes, roster height/weight, and hits/blocks prop prices (absent from the allowed sources; FEATURES.md documents no historical hits/blocks props). Team physicality is therefore used as a verifiable proxy; no player physicality field is invented.
- **NFL (`fs_nfl_contracts_features.parquet`, `fs_nfl_dataset.parquet`, `fbq006_nfl_props_dataset.parquet`)**: prior player usage/yards/air-yards rolling columns (`*_ewm5`, `*_ewm10`, `*_last`, `*_ma3`) support RB rush-YPC and WR/TE YPR/aDOT proxies; team offense and opponent-defense prior rolling metrics (prior rush YPC, receiving YPR, aDOT, yards/target, pass rate) are computed strictly causally from `fs_nfl_dataset.parquet` (2020-2026, shift(1)+EWM span 8 before each game). **Missing locally**: sacks, pressures, hurries, yards-before-contact, missed tackles, true charting yards-after-contact, height/weight, contested-catch rate, and CB-level coverage metrics. Prior rush YPC / receiving YPR / aDOT are documented verifiable proxies, not true trench or size measurements. `fbq006_nfl_props_dataset.parquet` confirms positions and market lines but adds no physicality columns.
- **Leakage controls**: target-game outcomes (`y`, `actual`, current `receiving_air_yards`, current `snap_pct`, current `target_share`, `route_proxy*`) are excluded from all features; FBQ-006 flagged `route_proxy`/`route_proxy_prior` as current-game leakage and all route_proxy columns are excluded here. Only prior rolling columns and pregame context enter models.

### 1.2 Pre-registered folds, variants, and gates
- Walk-forward: NHL F1 2023-24 -> 2024-25, F2 2023-24..2024-25 -> 2025-26, F3 2023-24..2025-26 -> 2026-27 YTD; NFL F1 2023 -> 2024, F2 2023..2024 -> 2025. F3 NFL is unavailable (contract panel ends 2025; 2026-27 has no NFL prop outcomes/prices in the allowed files). Nov 28-29 excluded; zero gid overlap.
- Models: per-market offset logistic anchored on `logit(market_p)` with L2 (lam=0.002) on train-season rows only. Baseline includes only standard usage/context; physicality variants add a pre-registered block. NHL blocks: `nhl_heavy` (hits/pens main + heavy-vs-tired interactions), `nhl_mismatch` (hits/block/pens/FO main + mismatch x opponent skill/block/fatigue), `nhl_all`. NFL blocks: `nfl_trench` (RB rush-YPC mismatch main+interactions), `nfl_wr_cb` (WR/TE YPR/aDOT vs opponent YPR/aDOT allowed main+interactions), `nfl_all`.
- Selection: model edge `|p_model - p_market| >= 0.02`, side = model sign; standard rung = modal/main line, extreme rung = non-modal/alt line. Exact Kalshi fees: taker `ceil(0.07*p*(1-p)*100)/100`, maker stress `ceil(0.0175*p*(1-p)*100)/100`; ROI = sum(hit-ask-fee)/sum(ask+fee). Historical asks `1/over_decimal`, `1/under_decimal` are book proxies.
- Multiplicity: BH and Holm over every registered model-difference and ROI test; CIs are 95% game-clustered and date-clustered bootstrap (B=1,000).

## 2. Data, folds, and model fits
- NHL rows used: 14298 (excluded Nov 28-29: 0); seasons {'2023-24': 4023, '2024-25': 3035, '2025-26': 3093, '2026-27': 4147}; markets {'points': 7572, 'sog': 6726}; dates 2023-10-10..2026-10-20.
- NFL rows used: 41038 (excluded Nov 28-29: 0); seasons {'2023': 12629, '2024': 13825, '2025': 14584}; markets {'player_reception_yds': 21145, 'player_rush_yds': 10105, 'player_receptions': 9788}; dates 2023-09-07 00:00:00..2026-01-04 00:00:00.

| Sport | Fold | Train seasons | Test season | n train | n test | games train/test | dates test | train max | test range | gid overlap |
|---|---|---|---|---:|---:|---|---:|---|---|---:|
| NHL | F1 | 2023-24 | 2024-25 | 4023 | 3035 | 105/96 | 96 | 2024-04-18 | 2024-10-04..2025-04-17 | 0 |
| NHL | F2 | 2023-24, 2024-25 | 2025-26 | 7058 | 3093 | 201/92 | 92 | 2025-04-17 | 2025-10-07..2026-04-16 | 0 |
| NHL | F3 | 2023-24, 2024-25, 2025-26 | 2026-27 | 10151 | 4147 | 293/96 | 14 | 2026-04-16 | 2026-10-07..2026-10-20 | 0 |
| NFL | F1 | 2023 | 2024 | 12629 | 13825 | 173/193 | 51 | 2024-01-07 00:00:00 | 2024-09-05 00:00:00..2025-01-05 00:00:00 | 0 |
| NFL | F2 | 2023, 2024 | 2025 | 26454 | 14584 | 366/195 | 48 | 2025-01-05 00:00:00 | 2025-09-04 00:00:00..2026-01-04 00:00:00 | 0 |

### 2.1 OOS Brier / log-loss vs baseline model and vig-free closing market
Negative differences are improvements. Paired differences per row; CIs are 95% game/date-clustered bootstrap.
| Sport | Slice | Variant | n | Brier model | Brier base | Brier market | dBrier vs base [game; date] | dBrier vs market [game; date] | dLL vs base [game; date] | dLL vs market [game; date] |
|---|---|---|---:|---:|---:|---:|---|---|---|---|
| NHL | F1 | nhl_heavy | 3035 | 0.258118 | 0.257227 | 0.244195 | 0.000891 [-0.001664, 0.003613]; [-0.001749, 0.003771] | 0.013923 [0.007185, 0.021391]; [0.006523, 0.021547] | 0.002877 [-0.003378, 0.009651]; [-0.003523, 0.009844] | 0.033071 [0.017051, 0.051464]; [0.016455, 0.051118] |
| NHL | F1 | nhl_mismatch | 3035 | 0.259874 | 0.257227 | 0.244195 | 0.002647 [0.000130, 0.005410]; [-0.000071, 0.005377] | 0.015679 [0.009005, 0.022645]; [0.008438, 0.022666] | 0.006900 [0.000890, 0.013105]; [0.000936, 0.013229] | 0.037093 [0.021451, 0.052873]; [0.020539, 0.053509] |
| NHL | F1 | nhl_all | 3035 | 0.260291 | 0.257227 | 0.244195 | 0.003064 [-0.000342, 0.006702]; [-0.000365, 0.006750] | 0.016095 [0.008877, 0.023896]; [0.008298, 0.024105] | 0.008540 [0.000516, 0.017470]; [0.000391, 0.017532] | 0.038734 [0.021389, 0.058033]; [0.020569, 0.058167] |
| NHL | F2 | nhl_heavy | 3093 | 0.246067 | 0.245178 | 0.240934 | 0.000889 [-0.000871, 0.002896]; [-0.000937, 0.002889] | 0.005133 [0.001383, 0.009111]; [0.001382, 0.009180] | 0.001682 [-0.002079, 0.005957]; [-0.002262, 0.005837] | 0.010732 [0.002771, 0.019253]; [0.002553, 0.019357] |
| NHL | F2 | nhl_mismatch | 3093 | 0.244902 | 0.245178 | 0.240934 | -0.000276 [-0.002200, 0.001523]; [-0.002234, 0.001622] | 0.003968 [-0.000021, 0.008074]; [0.000223, 0.008180] | -0.000576 [-0.004907, 0.003308]; [-0.004735, 0.003438] | 0.008474 [-0.000226, 0.017325]; [0.000368, 0.017567] |
| NHL | F2 | nhl_all | 3093 | 0.246925 | 0.245178 | 0.240934 | 0.001747 [-0.000524, 0.004401]; [-0.000645, 0.004375] | 0.005992 [0.001485, 0.010435]; [0.001991, 0.010426] | 0.003684 [-0.001281, 0.009431]; [-0.001636, 0.009307] | 0.012734 [0.002901, 0.022446]; [0.004058, 0.022278] |
| NHL | F3 | nhl_heavy | 4147 | 0.238135 | 0.237383 | 0.232835 | 0.000752 [-0.000191, 0.001785]; [-0.000586, 0.002143] | 0.005300 [0.002839, 0.007648]; [0.002705, 0.008142] | 0.001618 [-0.000475, 0.003834]; [-0.001364, 0.004646] | 0.011301 [0.005979, 0.016335]; [0.005686, 0.017375] |
| NHL | F3 | nhl_mismatch | 4147 | 0.238963 | 0.237383 | 0.232835 | 0.001580 [0.000431, 0.002869]; [0.000026, 0.002897] | 0.006128 [0.003192, 0.008872]; [0.003405, 0.009000] | 0.003425 [0.000809, 0.006374]; [-0.000059, 0.006345] | 0.013108 [0.006800, 0.018969]; [0.007005, 0.019515] |
| NHL | F3 | nhl_all | 4147 | 0.239100 | 0.237383 | 0.232835 | 0.001717 [0.000417, 0.003139]; [0.000019, 0.003282] | 0.006265 [0.003484, 0.009015]; [0.003652, 0.009178] | 0.003694 [0.000847, 0.006956]; [-0.000098, 0.007148] | 0.013377 [0.007348, 0.019196]; [0.007445, 0.019909] |
| NHL | pooled | nhl_heavy | 10275 | 0.246425 | 0.245591 | 0.238629 | 0.000834 [-0.000238, 0.001986]; [-0.000341, 0.002032] | 0.007797 [0.005358, 0.010659]; [0.005097, 0.010697] | 0.002009 [-0.000479, 0.004705]; [-0.000713, 0.004763] | 0.017560 [0.012065, 0.023807]; [0.011573, 0.024557] |
| NHL | pooled | nhl_mismatch | 10275 | 0.246927 | 0.245591 | 0.238629 | 0.001336 [0.000197, 0.002526]; [0.000154, 0.002411] | 0.008299 [0.005948, 0.011269]; [0.005790, 0.011162] | 0.003247 [0.000725, 0.005815]; [0.000649, 0.005735] | 0.018798 [0.013436, 0.025435]; [0.013178, 0.025301] |
| NHL | pooled | nhl_all | 10275 | 0.247715 | 0.245591 | 0.238629 | 0.002124 [0.000762, 0.003642]; [0.000649, 0.003709] | 0.009086 [0.006419, 0.012038]; [0.006318, 0.012323] | 0.005122 [0.001944, 0.008639]; [0.001688, 0.008752] | 0.020673 [0.014632, 0.027487]; [0.014376, 0.028188] |
| NFL | F1 | nfl_trench | 13825 | 0.243644 | 0.243927 | 0.241325 | -0.000283 [-0.001183, 0.000627]; [-0.001231, 0.000701] | 0.002318 [-0.000048, 0.004776]; [0.000274, 0.004164] | -0.000601 [-0.002429, 0.001347]; [-0.002583, 0.001509] | 0.004995 [0.000010, 0.010222]; [0.000752, 0.008849] |
| NFL | F1 | nfl_wr_cb | 13825 | 0.245468 | 0.243927 | 0.241325 | 0.001541 [0.000112, 0.002929]; [0.000191, 0.002795] | 0.004142 [0.001719, 0.006604]; [0.001856, 0.006361] | 0.003488 [0.000445, 0.006465]; [0.000599, 0.006142] | 0.009084 [0.003896, 0.014404]; [0.004266, 0.013809] |
| NFL | F1 | nfl_all | 13825 | 0.245115 | 0.243927 | 0.241325 | 0.001188 [-0.000463, 0.002750]; [-0.000634, 0.002703] | 0.003790 [0.001161, 0.006423]; [0.001430, 0.005951] | 0.002733 [-0.000806, 0.006024]; [-0.001096, 0.005946] | 0.008329 [0.002841, 0.014016]; [0.003335, 0.013036] |
| NFL | F2 | nfl_trench | 14584 | 0.249315 | 0.248277 | 0.247680 | 0.001038 [0.000175, 0.001792]; [0.000253, 0.001834] | 0.001635 [-0.000374, 0.003574]; [-0.000086, 0.003617] | 0.002117 [0.000331, 0.003679]; [0.000527, 0.003712] | 0.003503 [-0.000708, 0.007461]; [0.000003, 0.007598] |
| NFL | F2 | nfl_wr_cb | 14584 | 0.248978 | 0.248277 | 0.247680 | 0.000701 [-0.000082, 0.001431]; [-0.000034, 0.001515] | 0.001297 [-0.000837, 0.003389]; [-0.000644, 0.003733] | 0.001459 [-0.000178, 0.002989]; [-0.000069, 0.003124] | 0.002845 [-0.001536, 0.007172]; [-0.001169, 0.007861] |
| NFL | F2 | nfl_all | 14584 | 0.250164 | 0.248277 | 0.247680 | 0.001887 [0.000665, 0.002974]; [0.000745, 0.003077] | 0.002484 [0.000285, 0.004531]; [0.000801, 0.004544] | 0.003931 [0.001404, 0.006209]; [0.001581, 0.006365] | 0.005317 [0.000801, 0.009567]; [0.001885, 0.009510] |
| NFL | pooled | nfl_trench | 28409 | 0.246555 | 0.246160 | 0.244588 | 0.000395 [-0.000181, 0.000995]; [-0.000236, 0.001028] | 0.001967 [0.000436, 0.003414]; [0.000550, 0.003365] | 0.000794 [-0.000448, 0.002066]; [-0.000518, 0.002122] | 0.004229 [0.001009, 0.007215]; [0.001295, 0.007178] |
| NFL | pooled | nfl_wr_cb | 28409 | 0.247270 | 0.246160 | 0.244588 | 0.001110 [0.000332, 0.001832]; [0.000335, 0.001836] | 0.002682 [0.001045, 0.004233]; [0.000909, 0.004307] | 0.002447 [0.000830, 0.003995]; [0.000779, 0.003992] | 0.005881 [0.002494, 0.009171]; [0.002141, 0.009381] |
| NFL | pooled | nfl_all | 28409 | 0.247707 | 0.246160 | 0.244588 | 0.001547 [0.000612, 0.002512]; [0.000491, 0.002545] | 0.003119 [0.001428, 0.004773]; [0.001521, 0.004695] | 0.003348 [0.001384, 0.005360]; [0.001101, 0.005400] | 0.006783 [0.003259, 0.010280]; [0.003324, 0.010032] |

## 3. Post-fee ROI on physicality-mismatch selected legs
Selection `|p_model - p_market| >= 0.02`, side = model sign; standard = main/modal rung, extreme = alt rung; historical asks are vig-inclusive book proxies. Taker and maker-stress fees use the exact Kalshi formula.
| Sport | Slice | Variant | Rung | n | games/dates | hit | mean ask | ROI taker post-fee [game; date] | ROI maker post-fee [game; date] |
|---|---|---|---|---:|---|---:|---:|---|---|
| NHL | F1 | nhl_heavy | standard | 2502 | 96/96 | 0.5200 | 0.5379 | -6.79% [-10.80%, -2.50%]; [-11.03%, -2.16%] | -5.09% [-9.16%, -0.74%]; [-9.42%, -0.39%] |
| NHL | F1 | nhl_heavy | extreme | 123 | 68/68 | 0.5285 | 0.5240 | -2.87% [-18.85%, 14.14%]; [-19.48%, 14.37%] | -1.05% [-17.36%, 16.26%]; [-18.00%, 16.49%] |
| NHL | F1 | nhl_mismatch | standard | 2514 | 96/96 | 0.5028 | 0.5407 | -10.33% [-14.48%, -6.10%]; [-14.79%, -5.72%] | -8.70% [-12.93%, -4.40%]; [-13.25%, -4.02%] |
| NHL | F1 | nhl_mismatch | extreme | 112 | 65/65 | 0.4911 | 0.5192 | -8.93% [-24.86%, 7.45%]; [-24.47%, 7.64%] | -7.21% [-23.47%, 9.48%]; [-23.02%, 9.68%] |
| NHL | F1 | nhl_all | standard | 2533 | 96/96 | 0.5065 | 0.5400 | -9.54% [-13.70%, -5.33%]; [-13.88%, -4.66%] | -7.90% [-12.13%, -3.62%]; [-12.31%, -2.92%] |
| NHL | F1 | nhl_all | extreme | 120 | 66/66 | 0.5333 | 0.5219 | -1.59% [-18.31%, 15.31%]; [-17.41%, 13.75%] | 0.26% [-16.78%, 17.50%]; [-15.80%, 15.95%] |
| NHL | F2 | nhl_heavy | standard | 2352 | 92/92 | 0.5060 | 0.5280 | -7.68% [-12.62%, -2.97%]; [-12.17%, -3.24%] | -5.96% [-11.00%, -1.17%]; [-10.54%, -1.43%] |
| NHL | F2 | nhl_heavy | extreme | 145 | 67/67 | 0.5517 | 0.5665 | -5.93% [-17.55%, 4.12%]; [-17.44%, 5.14%] | -4.30% [-16.08%, 5.90%]; [-16.00%, 6.92%] |
| NHL | F2 | nhl_mismatch | standard | 2411 | 92/92 | 0.5247 | 0.5288 | -4.39% [-8.82%, 0.38%]; [-8.89%, -0.01%] | -2.61% [-7.13%, 2.23%]; [-7.19%, 1.86%] |
| NHL | F2 | nhl_mismatch | extreme | 146 | 66/66 | 0.5616 | 0.5669 | -4.31% [-14.49%, 6.00%]; [-15.62%, 6.46%] | -2.65% [-12.96%, 7.81%]; [-14.15%, 8.23%] |
| NHL | F2 | nhl_all | standard | 2431 | 92/92 | 0.5232 | 0.5295 | -4.78% [-9.80%, -0.08%]; [-9.67%, -0.08%] | -3.02% [-8.12%, 1.78%]; [-7.99%, 1.76%] |
| NHL | F2 | nhl_all | extreme | 149 | 70/70 | 0.5436 | 0.5637 | -6.87% [-17.56%, 3.10%]; [-18.41%, 3.88%] | -5.24% [-16.11%, 4.92%]; [-16.97%, 5.65%] |
| NHL | F3 | nhl_heavy | standard | 2998 | 96/14 | 0.4990 | 0.5420 | -11.20% [-14.94%, -7.28%]; [-15.29%, -7.03%] | -9.61% [-13.39%, -5.64%]; [-13.77%, -5.34%] |
| NHL | F3 | nhl_heavy | extreme | 245 | 89/14 | 0.4531 | 0.5003 | -12.93% [-24.25%, -1.86%]; [-25.94%, -2.98%] | -11.22% [-22.77%, 0.08%]; [-24.48%, -1.08%] |
| NHL | F3 | nhl_mismatch | standard | 3037 | 96/14 | 0.5114 | 0.5525 | -10.66% [-14.08%, -7.02%]; [-13.75%, -7.74%] | -9.09% [-12.53%, -5.38%]; [-12.24%, -6.09%] |
| NHL | F3 | nhl_mismatch | extreme | 253 | 89/14 | 0.4427 | 0.5006 | -14.97% [-25.71%, -3.84%]; [-28.07%, -5.35%] | -13.30% [-24.26%, -1.93%]; [-26.66%, -3.48%] |
| NHL | F3 | nhl_all | standard | 3063 | 96/14 | 0.5057 | 0.5516 | -11.51% [-14.76%, -7.87%]; [-14.24%, -8.75%] | -9.96% [-13.25%, -6.25%]; [-12.73%, -7.13%] |
| NHL | F3 | nhl_all | extreme | 254 | 89/14 | 0.4409 | 0.5067 | -16.28% [-27.98%, -3.84%]; [-30.26%, -6.15%] | -14.66% [-26.56%, -1.95%]; [-28.90%, -4.33%] |
| NHL | pooled | nhl_heavy | standard | 7852 | 284/202 | 0.5078 | 0.5365 | -8.75% [-11.14%, -6.42%]; [-11.33%, -6.07%] | -7.09% [-9.51%, -4.72%]; [-9.72%, -4.35%] |
| NHL | pooled | nhl_heavy | extreme | 513 | 224/149 | 0.4990 | 0.5247 | -8.39% [-15.37%, -1.48%]; [-15.56%, -1.45%] | -6.67% [-13.78%, 0.37%]; [-14.00%, 0.41%] |
| NHL | pooled | nhl_mismatch | standard | 7962 | 284/202 | 0.5127 | 0.5416 | -8.70% [-11.09%, -6.50%]; [-11.00%, -6.37%] | -7.05% [-9.48%, -4.81%]; [-9.39%, -4.67%] |
| NHL | pooled | nhl_mismatch | extreme | 511 | 220/145 | 0.4873 | 0.5236 | -10.37% [-17.07%, -3.12%]; [-17.49%, -3.01%] | -8.69% [-15.50%, -1.33%]; [-15.98%, -1.23%] |
| NHL | pooled | nhl_all | standard | 8027 | 284/202 | 0.5113 | 0.5413 | -8.90% [-11.46%, -6.62%]; [-11.10%, -6.51%] | -7.25% [-9.87%, -4.93%]; [-9.51%, -4.81%] |
| NHL | pooled | nhl_all | extreme | 523 | 225/150 | 0.4914 | 0.5264 | -10.07% [-16.84%, -2.88%]; [-16.44%, -2.44%] | -8.40% [-15.30%, -1.06%]; [-14.86%, -0.64%] |
| NFL | F1 | nfl_trench | standard | 4414 | 193/51 | 0.5206 | 0.5332 | -5.88% [-8.76%, -2.85%]; [-8.83%, -2.45%] | -4.16% [-7.09%, -1.07%]; [-7.16%, -0.65%] |
| NFL | F1 | nfl_trench | extreme | 6430 | 193/51 | 0.5253 | 0.5287 | -4.24% [-7.85%, -0.81%]; [-7.13%, -0.86%] | -2.48% [-6.15%, 1.02%]; [-5.42%, 0.96%] |
| NFL | F1 | nfl_wr_cb | standard | 4528 | 193/51 | 0.5227 | 0.5326 | -5.39% [-8.16%, -2.39%]; [-8.23%, -2.24%] | -3.66% [-6.48%, -0.59%]; [-6.55%, -0.45%] |
| NFL | F1 | nfl_wr_cb | extreme | 6570 | 193/51 | 0.5216 | 0.5324 | -5.56% [-8.65%, -2.15%]; [-8.80%, -2.20%] | -3.84% [-6.98%, -0.37%]; [-7.14%, -0.42%] |
| NFL | F1 | nfl_all | standard | 4580 | 193/51 | 0.5151 | 0.5323 | -6.73% [-9.23%, -3.93%]; [-9.56%, -3.59%] | -5.02% [-7.57%, -2.17%]; [-7.90%, -1.82%] |
| NFL | F1 | nfl_all | extreme | 6696 | 193/51 | 0.5202 | 0.5311 | -5.59% [-8.74%, -2.33%]; [-9.08%, -1.94%] | -3.87% [-7.07%, -0.55%]; [-7.42%, -0.13%] |
| NFL | F2 | nfl_trench | standard | 4324 | 195/48 | 0.5224 | 0.5321 | -5.37% [-8.18%, -2.54%]; [-8.34%, -2.61%] | -3.63% [-6.48%, -0.74%]; [-6.65%, -0.82%] |
| NFL | F2 | nfl_trench | extreme | 6386 | 194/48 | 0.5130 | 0.5331 | -7.25% [-10.66%, -3.64%]; [-10.89%, -3.83%] | -5.55% [-9.02%, -1.86%]; [-9.24%, -2.06%] |
| NFL | F2 | nfl_wr_cb | standard | 4383 | 195/48 | 0.5305 | 0.5327 | -4.02% [-7.21%, -1.00%]; [-7.63%, -0.66%] | -2.26% [-5.50%, 0.82%]; [-5.93%, 1.16%] |
| NFL | F2 | nfl_wr_cb | extreme | 6402 | 194/48 | 0.5226 | 0.5331 | -5.51% [-9.23%, -1.63%]; [-10.21%, -1.62%] | -3.77% [-7.56%, 0.18%]; [-8.55%, 0.20%] |
| NFL | F2 | nfl_all | standard | 4437 | 195/48 | 0.5263 | 0.5329 | -4.81% [-8.01%, -1.89%]; [-7.95%, -1.97%] | -3.06% [-6.31%, -0.08%]; [-6.25%, -0.17%] |
| NFL | F2 | nfl_all | extreme | 6490 | 194/48 | 0.5171 | 0.5334 | -6.56% [-10.15%, -2.99%]; [-10.30%, -3.32%] | -4.84% [-8.50%, -1.20%]; [-8.65%, -1.54%] |
| NFL | pooled | nfl_trench | standard | 8738 | 388/99 | 0.5215 | 0.5327 | -5.63% [-7.59%, -3.46%]; [-7.86%, -3.45%] | -3.90% [-5.90%, -1.68%]; [-6.17%, -1.67%] |
| NFL | pooled | nfl_trench | extreme | 12816 | 387/99 | 0.5192 | 0.5309 | -5.75% [-8.37%, -3.16%]; [-8.07%, -3.19%] | -4.01% [-6.68%, -1.38%]; [-6.38%, -1.41%] |
| NFL | pooled | nfl_wr_cb | standard | 8911 | 388/99 | 0.5265 | 0.5327 | -4.72% [-6.75%, -2.54%]; [-6.94%, -2.30%] | -2.97% [-5.04%, -0.75%]; [-5.23%, -0.50%] |
| NFL | pooled | nfl_wr_cb | extreme | 12972 | 387/99 | 0.5221 | 0.5328 | -5.53% [-8.13%, -3.13%]; [-8.08%, -2.84%] | -3.80% [-6.45%, -1.36%]; [-6.39%, -1.06%] |
| NFL | pooled | nfl_all | standard | 9017 | 388/99 | 0.5206 | 0.5326 | -5.79% [-7.74%, -3.69%]; [-7.95%, -3.43%] | -4.05% [-6.05%, -1.92%]; [-6.26%, -1.66%] |
| NFL | pooled | nfl_all | extreme | 13186 | 387/99 | 0.5187 | 0.5322 | -6.07% [-8.68%, -3.69%]; [-8.70%, -3.51%] | -4.35% [-7.00%, -1.93%]; [-7.03%, -1.74%] |

## 4. Dec 2026 real-ask forward sanity check (secondary, zero refit)
- NHL real `kalshi_ask` Dec 1-22 rows: n=490 (2026-12-01..2026-12-15), markets {'points': 308, 'goals': 86, 'assists': 69, 'total': 15, 'spread': 7, 'moneyline': 5}; NFL real-ask Dec rows: n=0 (NFL Nov 29 CSV rows excluded: 65).
- Gid overlap with historical contract panels: NHL 0, NFL 0; forward file has pregame physicality features: False. `data/real_kalshi_combos.jsonl` records: 0 total, 0 in Dec 2026.
- Evaluable zero-refit: False. Dec 2026 real-ask rows in fs_parlay_forward_legs.parquet have no pregame feature columns, no NFL rows, zero gid overlap with the historical contract panels, and the 65 NFL rows in fs_nfl_forward_legs.csv are dated 2026-11-29 (excluded). data/real_kalshi_combos.jsonl has 2026-12 records but no joinable physicality feature payload. Dec 2026 zero-refit forward execution evaluation is therefore not evaluable for the rebuilt physicality models.

## 5. Multiplicity and canonical evaluation
- Registered tests: m=168 (with numeric p: 168); BH q<=0.05: 0; Holm p<=0.05: 0; min BH q=1.000000; min Holm p=1.000000.
- Frozen evaluator variants: 3; all exit codes zero: True. Headline frozen eval: {'variant_id': 'nhl_all_standard_model_side', 'status': 'keep', 'exit_code': 0, 'eval_json': 'fbq241_work/eval/nhl_all_standard_model_side.json', 'n': 9660, 'brier': 0.24870795716623628, 'brier_model': 0.24870795716623628, 'brier_market': 0.24076230254426217, 'brier_skill_vs_market': -0.03300207108009934, 'log_loss': 0.6924190460151765, 'log_loss_market': 0.673991351651526, 'ece_10bin': 0.07681191668419399, 'roi_pre_fee': -0.060809701462107034, 'roi_post_fee': -0.0943867652467074, 'hit_rate': 0.508695652173913}
- Blind recompute headline: PROMOTE_OK (exit 0); compact JSON in `fbq241_work/`.

## 6. Verdict: **NO EDGE**
- EDGE gate: False; requirements {'positive_post_fee_roi_both_F1_F2_date_ci_gt0': False, 'bh_q_le_0.05_both_folds': False, 'dec2026_real_ask_evaluable_nonnegative': False, 'proxy_prices_note': 'historical asks are book proxies; proxy ROI alone cannot earn EDGE'}.
- DEPLOYABLE FIX gate: False; requirements {'beats_baseline_and_closing_market_both_F1_F2_both_CI_upper_lt0': False, 'bh_q_le_0.05': False, 'folds_required': ['F1', 'F2']}.

## 7. Why it missed / next hypothesis
- Why it missed: The pre-registered physicality blocks did not clear the strict every-fold + multiplicity-adjusted gate. The available fields are mostly team-level prior EWMA proxies (NHL hits/block/FO; NFL prior rush YPC and receiving YPR/aDOT allowed), not player-level hits/weight/height or NFL charting pressure/YAC/size fields. Historical ROI uses vig-inclusive sportsbook proxy asks, and Dec 2026 real asks cannot be joined zero-refit to the required pregame physicality features. Also, offset logistic models anchor hard on the closing fair probability, so any residual physicality signal is small relative to vig and exact Kalshi fees.
- Next hypothesis: Next hypothesis: capture player-level and charting physicality fields prospectively (NHL player hits/blocks/weight-height and opponent line-matching; NFL NextGen/pro charting pressure, sacks, yards-before/after-contact, WR/CB size and coverage) into a forward pre-game feature store and test physicality mismatch on genuine Kalshi alt-rung asks with maker-only execution; do not re-test the same team EWMA proxies on historical book proxies.

## 8. Five-line summary
1. OOS metric: strict walk-forward NHL F1/F2/F3 (n=10275) and NFL F1/F2 (n=28409) offset-logistic models with physicality blocks vs baseline and vig-free market; best model dLogLoss vs market=0.002845.
2. 95% CI / multiplicity: B=1000 game- and date-clustered bootstrap; m=168 tests, BH q<=0.05=0, Holm p<=0.05=0, min BH q=1.000000, min Holm p=1.000000; zero gid overlap and Nov 28-29 excluded.
3. Mechanism: team-level heavy/forecheck x fatigue/skill mismatch (NHL) and trench/coverage physicality proxies (NFL) were causal and verified, but player-level hits/weight and charting pressure/YAC/size fields are absent on disk, limiting mismatch measurement.
4. Verdict: NO EDGE; EDGE=False, DEPLOYABLE_FIX=False; forward Dec 2026 real-ask evaluation evaluable=False.
5. Artifacts: `research/freebuff_runs/fbq241_nhl_nfl_physicality_matchups.md`, `.json`, `.py`, `fbq241_nhl_nfl_physicality_matchups_preds.csv`, `fbq241_work/eval/` compact eval JSONs; read-only sources only; no bets, no secrets, no SQLite opened.
