# FBQ-412: NFL Coverage & Run-Funnel Matchups for Near-Certain YES Floors & Extreme NO Ceilings

Generated: 2026-12-24T04:20:50.466915+00:00 | Seed: 4122026 | B=1000 | Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Hypothesis, design, and guardrails
NFL defensive identity splits into pass-funnel vs run-funnel and pressure/coverage shells. Lead RBs versus run-funnel / bottom-quartile EPA-per-rush defenses should hit lowered YES rush floors; slot/TE targets versus pressure shells should spike; deep-aDOT WRs versus pressure/shutdown coverage should hit NO ceilings. Pre-registered causal matchup buckets are tested on F1/F2 walk-forward folds against closing market `B1` (real-vig consensus fair), then audited for Dec-2026 F3 real Kalshi asks.

- **Folds:** F1 train 2023 -> test 2024; F2 train 2023-24 -> test 2025; F3 Dec-2026 real Kalshi. Zero gid overlap asserted; Nov 28-29 excluded.
- **Historical price source:** `fs_nfl_contracts_features` real-vig multi-book consensus (`over_decimal`/`under_decimal` vig-inclusive asks, `market_p` proportional de-vig fair = B1; matches `fs_parlay_legs` price_source=book_contract). `translated_main_fair` zero-vig rows: 0 used.
- **Guardrail 1 (no synthetic-ask ROI):** F1/F2 are probability/bust/Brier-only; no ROI claim on historical rows.
- **Guardrail 2 (ET slate_date & F3 coverage):** All F3 timestamps converted to America/New_York ET; F3 coverage audited against full multi-date `quote_time_log` + `results.jsonl` (global panel) and NFL subset.
- **Guardrail 3 (maker adverse-selection):** `shadow_quotes.db` audited `?mode=ro`; maker ROI claimed only if NFL quotes exist (they do not).
- **Calibration:** prior-fold per-market logistic p_cal anchored on logit(B1) + causal features; no raw model_p; game- and date-clustered 95% CIs (B=1000) and BH/Holm multiplicity.

## 2. Verifiable local data and coverage audit
- **Historical contracts:** 41,038 contract rows prefilter (41,038); Nov 28-29 excluded=257; real-vig filters keep 40,781; markets {'player_reception_yds': 21145, 'player_rush_yds': 10105, 'player_receptions': 9788}; positions {'WR': 17407, 'RB': 13662, 'TE': 6891, 'OTHER': 3078}.
- **Player history (`fs_nfl_dataset`):** 121,778 rows, seasons {'2020': 16774, '2021': 18128, '2022': 17981, '2023': 17806, '2024': 18130, '2025': 18540, '2026': 14419}, dates 2020-09-10..2026-12-14, 44,677 played rows (offense_snaps>0); lookback 20 prior games; deadline prior_n>=10 rate 0.890.
- **Team defense (`nfl_week_*`, `pbp_seasons`, `snap_counts_*`, `nfl_games`):** 3,678 team-game rows, seasons [2020, 2021, 2022, 2023, 2024, 2025, 2026], dates 2020-09-10..2026-12-21; defense merge coverage 1.000. Proxies: {'run_funnel': 'raw_funnel = pass_epa_allowed/dropback - rush_epa_allowed/rush (PBP)', 'rush_epa': 'rush_epa_allowed / (plays - pass_plays) (PBP)', 'pass_epa': 'pass_epa_allowed / qb_dropback (PBP)', 'pressure_rate': '(def_sacks + def_qb_hits) / opponent dropbacks (weekly box)', 'coverage': '(def_pass_defended + def_interceptions) / opponent dropbacks + DB/LB/DL snap shares', 'target_redistribution': 'opponent defense prior target share / aDOT allowed to WR/TE/RB (box)'}.
- **Missing local charting fields (documented):** blitz_rate_charted, pressure_rate_charted, man_vs_zone_rate, slot_vs_perimeter_alignment, CB1_shadow_coverage, time_to_throw, routes_run. Box/PBP/snap proxies are used, not charted blitz/man-zone/slot/CB1 labels.

### 2.1 Historical real-vig tail coverage (ask bands)
| Season | Contracts | YES band80 n (bust) | YES band90 n (bust) | NO band80 n (bust) | NO band90 n (bust) | Hard floor rows | Hard ceiling rows |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2023 | 12,629 | 256 (0.223) | 0 (NA) | 916 (0.250) | 3 (0.333) | 10 | 54 |
| 2024 | 13,568 | 187 (0.273) | 0 (NA) | 554 (0.287) | 13 (0.000) | 1 | 52 |
| 2025 | 14,584 | 0 (NA) | 0 (NA) | 10 (0.100) | 3 (0.333) | 12 | 32 |

- Hard zero-bust floor (`prior_min20 >= line`, `prior_n>=10`) rows: **23** / 41,038 contracts; hard ceiling rows: **138**. Soft consistency rows (prior_hit20 >= 0.70 / <= 0.30): 5232 / 8329.
- High-ask NFL legs are not near-certain: `>=0.80` ask legs bust 22-29% in F1/F2. No near-99% YES price exists in the derived historical panel (max YES ask ~0.89).

### 2.2 Dec-2026 F3 real-Kalshi audit (CoS-064 Guardrail 2)
- Snapshot files scanned: 461; all-sports pregame-valid rows=2,841,466, tickers=63,755.
- **NFL in quote_time_log:** series present = ['KXNFLGAME', 'KXNFLSPREAD', 'KXNFLTOTAL']; rows=106,694, pregame-valid rows=106,560, tickers=1587, Dec-2026 ET dates=['2026-12-03', '2026-12-06', '2026-12-07', '2026-12-10', '2026-12-13', '2026-12-14', '2026-12-17', '2026-12-19', '2026-12-21', '2026-12-24']. These are game-level lines only (KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME), not player props.
- **results.jsonl:** 28,643 tickers across 21 date tokens (global panel satisfies 15+ dates); series={'KXNBA3PT': 3155, 'KXNBAAST': 2340, 'KXNBAPTS': 3137, 'KXNBAREB': 3397, 'KXNCAAMBGAME': 436, 'KXNCAAMBSPREAD': 6515, 'KXNCAAMBTOTAL': 7514, 'KXNHLPTS': 2149}; NFL tickers = **0**.
- **Local 2026 outcomes:** nfl_week_2026 ends week 15 (224 games, max date 2026-12-21).
- **F3 NFL prop coverage gate:** False (settled dates=0, legs=0). No F3 NFL taker or maker ROI is claimed.

### 2.3 Shadow maker DB and odds_hist audit
- Brief path `research/strategy_lab/shadow_quotes.db` exists=False; verified path exists=True. meta_ticker series={'KXNCAAMBTOTAL': 3268, 'KXNCAAMBSPREAD': 2351, 'KXNBAREB': 1504, 'KXNBAPTS': 1373, 'KXNBA3PT': 1337, 'KXNBAPRA': 1038, 'KXNBAAST': 951, 'KXNCAAMBGAME': 938, 'KXNHLPTS': 860, 'KXNHLAST': 498, 'KXNBASPREAD': 426, 'KXNBATOTAL': 420, 'KXNBATEAMTOTAL': 408, 'KXNHLTOTAL': 308, 'KXNHLGOAL': 267, 'KXNHLGAME': 166, 'KXNBAGAME': 166, 'KXNHLSPREAD': 124}; NFL rows=**0**; maker sim estimable=False.
  - verified shadow_quotes.db has zero NFL rows in meta_ticker (series are NBA/NCAAM/NHL only); fill-conditional maker adverse-selection simulation is NOT estimable for NFL and no maker ROI is claimed.
- `odds_hist.db` read-only audit: NFL prop book-rows=144,692, events=561, dates 2023-09-08T00:20:00Z..2026-01-04T21:25:00Z, markets={'player_reception_yds': 63984, 'player_receptions': 57351, 'player_rush_yds': 23357}.

## 3. Causal matchup feature construction
- **Player history and floor consistency (strictly prior played games):** last-20 min/max, prior_hit20 (share of last up-to-20 games beating the leg threshold), prior_adot (prior receiving air yards / targets), cushion_z = (prior_mean20 - line)/max(prior_sd20, 0.5); prior_n>=10 required for bucket eligibility.
- **Opponent defense (strictly prior team-games, EWMA span=8 shifted 1 + EB shrink k=4 to pre-2023 mean):** `prior_raw_funnel` = pass EPA allowed/dropback minus rush EPA allowed/rush (higher = run-funnel); `prior_raw_rush_epa_per_rush`; `prior_raw_pass_epa_per_db`; `prior_raw_pressure_rate` = (sacks+qb_hits)/dropback; `prior_raw_pd_rate` = (pass_defended+INTs)/dropback; DB/LB/DL snap shares; target share and aDOT allowed to WR/TE/RB.
- **Game script:** closing `team_spread`, `team_implied_total` (pregame).

## 4. Pre-registered buckets (<=10, fixed definitions; thresholds train-only)
| Bucket | Side | Rule |
|---|---|---|
| YES_RB_RUN_FUNNEL_CARRY | YES | RB rush-yds YES; carries_ewm5>=q60; opp run-funnel (pass_epa_db - rush_epa_rush)>=q67; prior_hit20>=0.70 |
| YES_RB_TOUGH_RUN_LOWLINE | YES | RB rush-yds YES; carries_ewm5>=q60; opp rush_epa_per_rush<=q25 (bottom-quartile EPA/rush D); prior_hit20>=0.70 |
| YES_RB_LEAD_SCRIPT | YES | RB rush-yds YES; carries_ewm5>=q60; team_spread>=q50; team_implied_total>=q50; prior_hit20>=0.70 |
| YES_WR_WEAK_PASSD | YES | WR receptions YES; targets_ewm5>=q60; opp pass_epa_per_db>=q67; prior_hit20>=0.70 |
| YES_TE_BLITZ_HOT | YES | TE receptions YES; targets_ewm5>=q50; opp pressure_rate>=q67; prior_hit20>=0.70 |
| NO_WR_DEEP_PRESSURE | NO | WR rec-yds NO; prior_adot>=q67; opp pressure_rate>=q67; prior_hit20<=0.30 |
| NO_WR_DEEP_SHUTDOWN | NO | WR rec-yds NO; prior_adot>=q67; opp pd_rate>=q67 and opp pass_epa_per_db<=q33; prior_hit20<=0.30 |
| NO_RB_TRAIL_TOUGHRUN | NO | RB rush-yds NO; team_spread<=q50; opp rush_epa_per_rush<=q33; prior_hit20<=0.30 |
| NO_TE_LOWTGT_COVER | NO | TE rec-yds NO; targets_ewm5<=q50; (opp pass_epa_per_db<=q33 or opp pd_rate>=q67); prior_hit20<=0.30 |
| NO_WR_LOWVOL_BLITZ | NO | WR receptions NO; targets_ewm5<=q33; opp pressure_rate>=q50; prior_hit20<=0.30 |

## 5. F1/F2 OOS results vs closing market B1
### 5.1 Calibration models (prior season only, anchored on logit B1)
- `F1|player_reception_yds`: n_train=5688, fit=True, train_brier_pcal=0.2397, train_brier_b1=0.2437
- `F1|player_receptions`: n_train=2794, fit=True, train_brier_pcal=0.2248, train_brier_b1=0.2286
- `F1|player_rush_yds`: n_train=2533, fit=True, train_brier_pcal=0.2350, train_brier_b1=0.2408
- `F2|player_reception_yds`: n_train=11819, fit=True, train_brier_pcal=0.2428, train_brier_b1=0.2448
- `F2|player_receptions`: n_train=6109, fit=True, train_brier_pcal=0.2281, train_brier_b1=0.2296
- `F2|player_rush_yds`: n_train=5468, fit=True, train_brier_pcal=0.2369, train_brier_b1=0.2412

### 5.2 Band baselines (real-vig ask bands)
| Fold | Band | Side | n | Games | Bust | mean ask | mean p_cal | realized-ask | dBrier p_cal-B1 | dLogLoss p_cal-B1 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | band80 | YES | 187 | 119 | 0.2727 | 0.8157 | 0.7418 | -0.0884 | 0.00285 | -0.00162 |
| F1 | band80 | NO | 554 | 171 | 0.2870 | 0.8207 | 0.7446 | -0.1077 | 0.00100 | 0.00052 |
| F1 | band90 | YES | 0 | 0 | NA | NA | NA | NA | NA | NA |
| F1 | band90 | NO | 13 | 11 | 0.0000 | 0.9390 | 0.8828 | 0.0610 | -0.00040 | 0.00332 |
| F2 | band80 | YES | 0 | 0 | NA | NA | NA | NA | NA | NA |
| F2 | band80 | NO | 10 | 10 | 0.1000 | 0.8801 | 0.8387 | 0.0199 | -0.00074 | -0.01993 |
| F2 | band90 | YES | 0 | 0 | NA | NA | NA | NA | NA | NA |
| F2 | band90 | NO | 3 | 3 | 0.3333 | 0.9554 | 0.9321 | -0.2888 | -0.01485 | -0.10463 |

### 5.3 Pre-registered buckets inside >=80 / >=90 ask bands (F1/F2)
| Fold | Bucket | Band | n_sel/base | Bust (base) | mean ask | mean p_cal | realized-ask | dBrier vs B1 [game CI; date CI] | dLL vs B1 [game CI; date CI] | bust red. [game CI; date CI] |
|---|---|---|---:|---:|---:|---:|---:|---|---|---|
| F1 | YES_RB_RUN_FUNNEL_CARRY | band80 | 5/187 | 0.200 (0.273) | 0.829 | 0.774 | -0.029 | 0.03039 [0.0073, 0.0683]; [0.0066, 0.0676] | 0.08049 [0.0218, 0.1728]; [0.0215, 0.1728] | 0.07273 [-0.3917, 0.3224]; [-0.3739, 0.3233] |
| F1 | YES_RB_RUN_FUNNEL_CARRY | band90 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| F1 | YES_RB_TOUGH_RUN_LOWLINE | band80 | 0/187 | NA | NA | NA | NA | NA | NA | NA |
| F1 | YES_RB_TOUGH_RUN_LOWLINE | band90 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| F1 | YES_RB_LEAD_SCRIPT | band80 | 2/187 | 0.000 (0.273) | 0.830 | 0.803 | 0.170 | 0.01490 [0.0094, 0.0205]; [0.0094, 0.0205] | 0.04474 [0.0269, 0.0626]; [0.0269, 0.0626] | 0.27273 [0.2177, 0.3295]; [0.2124, 0.3436] |
| F1 | YES_RB_LEAD_SCRIPT | band90 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| F1 | YES_WR_WEAK_PASSD | band80 | 15/187 | 0.200 (0.273) | 0.816 | 0.731 | -0.016 | -0.00044 [-0.0141, 0.0142]; [-0.0129, 0.0120] | -0.00148 [-0.0367, 0.0375]; [-0.0366, 0.0287] | 0.07273 [-0.1060, 0.2688]; [-0.0684, 0.2667] |
| F1 | YES_WR_WEAK_PASSD | band90 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| F1 | YES_TE_BLITZ_HOT | band80 | 3/187 | 0.333 (0.273) | 0.814 | 0.732 | -0.147 | 0.00604 [-0.0304, 0.0454]; [-0.0304, 0.0454] | 0.01610 [-0.0774, 0.1171]; [-0.0774, 0.1171] | -0.06061 [-0.7314, 0.3137]; [-0.7431, 0.3210] |
| F1 | YES_TE_BLITZ_HOT | band90 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| F1 | NO_WR_DEEP_PRESSURE | band80 | 15/554 | 0.400 (0.287) | 0.816 | 0.687 | -0.216 | 0.01149 [-0.0284, 0.0532]; [-0.0287, 0.0498] | 0.02870 [-0.0534, 0.1248]; [-0.0650, 0.1191] | -0.11300 [-0.3523, 0.1285]; [-0.3570, 0.1775] |
| F1 | NO_WR_DEEP_PRESSURE | band90 | 0/13 | NA | NA | NA | NA | NA | NA | NA |
| F1 | NO_WR_DEEP_SHUTDOWN | band80 | 4/554 | 0.250 (0.287) | 0.815 | 0.712 | -0.065 | 0.00849 [-0.0221, 0.0353]; [-0.0290, 0.0353] | 0.01825 [-0.0570, 0.0844]; [-0.0753, 0.0844] | 0.03700 [-0.2250, 0.3223]; [-0.2256, 0.3130] |
| F1 | NO_WR_DEEP_SHUTDOWN | band90 | 0/13 | NA | NA | NA | NA | NA | NA | NA |
| F1 | NO_RB_TRAIL_TOUGHRUN | band80 | 4/554 | 0.000 (0.287) | 0.818 | 0.781 | 0.182 | 0.00982 [0.0023, 0.0212]; [0.0023, 0.0212] | 0.02910 [0.0062, 0.0645]; [0.0062, 0.0645] | 0.28700 [0.2426, 0.3358]; [0.2443, 0.3241] |
| F1 | NO_RB_TRAIL_TOUGHRUN | band90 | 0/13 | NA | NA | NA | NA | NA | NA | NA |
| F1 | NO_TE_LOWTGT_COVER | band80 | 7/554 | 0.143 (0.287) | 0.813 | 0.680 | 0.044 | -0.01036 [-0.0516, 0.0624]; [-0.0511, 0.0600] | -0.02614 [-0.1221, 0.1622]; [-0.1235, 0.1592] | 0.14415 [-0.2310, 0.3172]; [-0.2119, 0.3114] |
| F1 | NO_TE_LOWTGT_COVER | band90 | 0/13 | NA | NA | NA | NA | NA | NA | NA |
| F1 | NO_WR_LOWVOL_BLITZ | band80 | 4/554 | 0.500 (0.287) | 0.814 | 0.743 | -0.314 | 0.06358 [0.0147, 0.1090]; [0.0150, 0.1090] | 0.16582 [0.0355, 0.2743]; [0.0162, 0.2743] | -0.21300 [-0.7291, 0.3062]; [-0.7283, 0.2977] |
| F1 | NO_WR_LOWVOL_BLITZ | band90 | 0/13 | NA | NA | NA | NA | NA | NA | NA |
| F2 | YES_RB_RUN_FUNNEL_CARRY | band80 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| F2 | YES_RB_RUN_FUNNEL_CARRY | band90 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| F2 | YES_RB_TOUGH_RUN_LOWLINE | band80 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| F2 | YES_RB_TOUGH_RUN_LOWLINE | band90 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| F2 | YES_RB_LEAD_SCRIPT | band80 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| F2 | YES_RB_LEAD_SCRIPT | band90 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| F2 | YES_WR_WEAK_PASSD | band80 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| F2 | YES_WR_WEAK_PASSD | band90 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| F2 | YES_TE_BLITZ_HOT | band80 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| F2 | YES_TE_BLITZ_HOT | band90 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| F2 | NO_WR_DEEP_PRESSURE | band80 | 0/10 | NA | NA | NA | NA | NA | NA | NA |
| F2 | NO_WR_DEEP_PRESSURE | band90 | 0/3 | NA | NA | NA | NA | NA | NA | NA |
| F2 | NO_WR_DEEP_SHUTDOWN | band80 | 0/10 | NA | NA | NA | NA | NA | NA | NA |
| F2 | NO_WR_DEEP_SHUTDOWN | band90 | 0/3 | NA | NA | NA | NA | NA | NA | NA |
| F2 | NO_RB_TRAIL_TOUGHRUN | band80 | 0/10 | NA | NA | NA | NA | NA | NA | NA |
| F2 | NO_RB_TRAIL_TOUGHRUN | band90 | 0/3 | NA | NA | NA | NA | NA | NA | NA |
| F2 | NO_TE_LOWTGT_COVER | band80 | 0/10 | NA | NA | NA | NA | NA | NA | NA |
| F2 | NO_TE_LOWTGT_COVER | band90 | 0/3 | NA | NA | NA | NA | NA | NA | NA |
| F2 | NO_WR_LOWVOL_BLITZ | band80 | 0/10 | NA | NA | NA | NA | NA | NA | NA |
| F2 | NO_WR_LOWVOL_BLITZ | band90 | 0/3 | NA | NA | NA | NA | NA | NA | NA |

### 5.4 Sensitivity: all matching legs (no price band), useful for power but not gate
| Fold | Bucket | n_sel/base | Hit (bust) | mean ask | mean p_cal | realized-ask | dBrier vs B1 | dLL vs B1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | YES_RB_RUN_FUNNEL_CARRY | 80/13568 | 0.537 (0.463) | 0.561 | 0.500 | -0.023 | -0.00546 | -0.01043 |
| F1 | YES_RB_TOUGH_RUN_LOWLINE | 52/13568 | 0.692 (0.308) | 0.541 | 0.484 | 0.151 | -0.00301 | -0.00687 |
| F1 | YES_RB_LEAD_SCRIPT | 12/13568 | 0.500 (0.500) | 0.583 | 0.534 | -0.083 | 0.00026 | 0.00299 |
| F1 | YES_WR_WEAK_PASSD | 81/13568 | 0.654 (0.346) | 0.692 | 0.642 | -0.038 | -0.00675 | -0.01492 |
| F1 | YES_TE_BLITZ_HOT | 9/13568 | 0.556 (0.444) | 0.699 | 0.640 | -0.143 | -0.00231 | -0.00434 |
| F1 | NO_WR_DEEP_PRESSURE | 80/13568 | 0.475 (0.525) | 0.604 | 0.544 | -0.129 | -0.01592 | -0.03292 |
| F1 | NO_WR_DEEP_SHUTDOWN | 23/13568 | 0.565 (0.435) | 0.616 | 0.581 | -0.051 | -0.03894 | -0.07912 |
| F1 | NO_RB_TRAIL_TOUGHRUN | 64/13568 | 0.844 (0.156) | 0.582 | 0.595 | 0.262 | 0.02106 | 0.04498 |
| F1 | NO_TE_LOWTGT_COVER | 45/13568 | 0.733 (0.267) | 0.613 | 0.543 | 0.120 | -0.04631 | -0.09596 |
| F1 | NO_WR_LOWVOL_BLITZ | 48/13568 | 0.479 (0.521) | 0.610 | 0.556 | -0.131 | 0.00958 | 0.02121 |
| F2 | YES_RB_RUN_FUNNEL_CARRY | 57/14584 | 0.579 (0.421) | 0.533 | 0.521 | 0.046 | 0.00848 | 0.01732 |
| F2 | YES_RB_TOUGH_RUN_LOWLINE | 38/14584 | 0.526 (0.474) | 0.538 | 0.509 | -0.012 | 0.02101 | 0.04254 |
| F2 | YES_RB_LEAD_SCRIPT | 7/14584 | 0.571 (0.429) | 0.526 | 0.546 | 0.045 | -0.02326 | -0.04698 |
| F2 | YES_WR_WEAK_PASSD | 47/14584 | 0.532 (0.468) | 0.574 | 0.524 | -0.042 | 0.00275 | 0.00559 |
| F2 | YES_TE_BLITZ_HOT | 9/14584 | 0.556 (0.444) | 0.545 | 0.508 | 0.011 | 0.02441 | 0.05025 |
| F2 | NO_WR_DEEP_PRESSURE | 43/14584 | 0.651 (0.349) | 0.531 | 0.496 | 0.121 | -0.00970 | -0.01959 |
| F2 | NO_WR_DEEP_SHUTDOWN | 47/14584 | 0.660 (0.340) | 0.529 | 0.534 | 0.130 | 0.01284 | 0.02593 |
| F2 | NO_RB_TRAIL_TOUGHRUN | 47/14584 | 0.745 (0.255) | 0.535 | 0.600 | 0.210 | 0.01160 | 0.02215 |
| F2 | NO_TE_LOWTGT_COVER | 39/14584 | 0.667 (0.333) | 0.535 | 0.529 | 0.132 | 0.01110 | 0.02266 |
| F2 | NO_WR_LOWVOL_BLITZ | 37/14584 | 0.595 (0.405) | 0.619 | 0.568 | -0.025 | -0.00887 | -0.01870 |

### 5.5 F3 Dec-2026 taker/maker ROI status
- F3 NFL player-prop taker ROI: **not estimable**. `quote_time_log` Dec-2026 NFL series are ['KXNFLGAME', 'KXNFLSPREAD', 'KXNFLTOTAL'] (game-level only) and `results.jsonl` has 0 NFL tickers; the global F3 panel (28,643 tickers, 21 date tokens) covers NBA/NCAAM/NHL props only. No real NFL player-prop ask or settlement exists for the ceil-fee taker score.
- F3 NFL maker ROI: **not estimable**. Verified `shadow_quotes.db` has 0 NFL rows in `meta_ticker`; the CoS-064 fill-conditional adverse-selection simulation cannot be run and no maker ROI is claimed.

## 6. Multiplicity and verdict
- Formal tests (finite p): 96 / 96 (tail-band tests=0, all-legs sensitivity tests=96); BH q<=0.05 significant cells: 0.
- No pre-registered bucket x band cell reached the MIN_SEL=20 threshold in F1/F2 (all tail-band bucket cells have n_sel < 20), so the tail-band gate tests are not estimable. Cells are still reported descriptively above.
- Strongest raw (all-legs sensitivity) cells before multiplicity: F1|NO_RB_TRAIL_TOUGHRUN|date|bust_reduction n=64 est=0.3245 p=0.0010 q_BH=0.0959; F1|NO_TE_LOWTGT_COVER|date|bust_reduction n=45 est=0.2141 p=0.0020 q_BH=0.0959; F1|NO_RB_TRAIL_TOUGHRUN|game|bust_reduction n=64 est=0.3245 p=0.0040 q_BH=0.1199.
- **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False, F3 NFL prop coverage gate=False, global F3 dates=21, shadow maker estimable=False).
  - No Dec-2026 NFL player-prop Kalshi quotes/settlements exist locally (quote_time_log has only KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME; results.jsonl has 0 NFL tickers), so F3 NFL taker/maker ROI cannot be estimated and the F3 coverage gate is False.
  - Verified shadow_quotes.db has zero NFL rows in meta_ticker, so the CoS-064 maker adverse-selection simulation is not estimable for NFL.
  - Historical real-vig NFL prop tails are thin: max ask is ~0.89 YES / ~0.98 NO, zero YES legs at >=0.90, and F2 (2025) has 0 YES band80 legs and only 10 NO band80 legs; band90 has 0 YES and 19 NO legs over three seasons.
  - Hard zero-bust floor (last-20 min >= line) is nearly absent in available NFL lines (23 contract rows over 3 seasons), and high-ask (>=0.80) legs actually bust 22-29% in F1/F2.
  - No pre-registered bucket clears the F1+F2 clustered tail bust-reduction and B1 Brier/log-loss improvement gate with BH q<=0.05.

### 6.1 Gate flag summary by bucket
| Bucket | bust_red F1F2 | brier F1F2 | ll F1F2 | F3 ROI | EDGE | DEPLOYABLE |
|---|---|---|---|---|---|---|
| YES_RB_RUN_FUNNEL_CARRY | False | False | False | False | False | False |
| YES_RB_TOUGH_RUN_LOWLINE | False | False | False | False | False | False |
| YES_RB_LEAD_SCRIPT | False | False | False | False | False | False |
| YES_WR_WEAK_PASSD | False | False | False | False | False | False |
| YES_TE_BLITZ_HOT | False | False | False | False | False | False |
| NO_WR_DEEP_PRESSURE | False | False | False | False | False | False |
| NO_WR_DEEP_SHUTDOWN | False | False | False | False | False | False |
| NO_RB_TRAIL_TOUGHRUN | False | False | False | False | False | False |
| NO_TE_LOWTGT_COVER | False | False | False | False | False | False |
| NO_WR_LOWVOL_BLITZ | False | False | False | False | False | False |

## 7. Artifacts and hygiene
- Outputs: `fbq412_cos065_nfl_coverage_run_funnel_matchup_locks.py/.json/.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- Read-only inputs only; SQLite only on `data/odds_hist.db` and verified `shadow_quotes.db` via `?mode=ro`; no `master.db`/`pm.db`/`snapshots.db`/WAL/SHM touched; no bets, no live APIs, no secrets, no live processes, no git push.
- No intermediate raw prediction dumps retained (only compact JSON, markdown, and script).
