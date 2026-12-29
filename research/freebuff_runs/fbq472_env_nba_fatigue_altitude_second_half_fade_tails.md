# FBQ-472: NBA Fatigue, Altitude & Travel Micro-Regimes: 2H Scoring/3PT Fade & Starter Minutes Truncation in Tail Bands

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Study tests stacked fatigue, 2H/3PT fade, starter-minutes truncation and creative PBP/DuckDB variables against B1 on F1/F2 real-vig consensus_main and Dec-2026 F3 real Kalshi asks (15+ ET dates).

Artifacts: `research/freebuff_runs/fbq472_env_nba_fatigue_altitude_second_half_fade_tails.py`, `fbq472_env_nba_fatigue_altitude_second_half_fade_tails.json`, this report, and a 5-line verified summary in `MASTER_FINDINGS.md`.

## 1. Premise corrections and data coverage
- **Altitude + 2+ timezone eastward travel cannot co-occur on one game-on-game trip.** Denver/Utah are Mountain time (UTC-7); every NBA city west of them is Pacific (UTC-8) = +1 zone eastward, and every city east of them is westward travel. The literal 4-way stack `three_in_four & altitude_visitor & tz_shift>=2 & age>=30 starter` is therefore structurally empty (0 observations in all local panels). We test the feasible stacks `stack_travel3 = 3-in-4 & eastward>=2 & age>=30 starter`, `stack_alt30 = altitude_visitor & age>=30 starter`, `stack_3in4_alt`, additive `fatigue_stack_count`, and all components separately.
- **Historical F1/F2 YES 80-92c band is structurally absent in real-vig consensus_main.** F1/F2 use `fs_parlay_legs` `consensus_main` only (zero `translated_main_fair` rows); consensus_main has 0 YES-side asks >=0.80 (only 203 NO-side sides in 80-92c). F3 real Kalshi player props provide the 80-92c YES floor-bust panel (2,439 legs, 16 ET dates).
- **`odds_hist.db` has player-prop lines only, no game spreads; KXNBASPREAD is absent from `results.jsonl`.** F3 underdog alt-spread outcomes are derived from ET-dated `data/raw/nba_box` team totals; favorite is identified by same-line YES mid; the underdog cover leg is the NO side of the favorite's 'wins by over L' ticker.

| Panel | Legs | Active/band | Games | ET dates | Notes |
|---|---|---|---|---|---|
| Hist NBA consensus_main F1/F2 | 146,289 | 130,999 | 1284 | 472 | seasons {'2023-24': 49163, '2024-25': 50030, '2025-26': 47096}; bad dates excluded=1594; translated_main_fair used=0 |
| F3 NBA player props (KXNBA PTS/REB/AST/3PT) | 26,817 | 26,538 | 104 | 16 | 2026-12-03..2026-12-23; DNP dropped=0; box_cov=1.000; scalar dropped=339 |
| F3 80-92c YES floor-bust tail arm | 2,439 | 2,439 | 104 | 16 | real Kalshi asks (spread<=0.05, pregame>=5m) |
| F3 KXNBASPREAD underdog cover (all) | 714 | 557 | 117 | 18 | 35-65c band; all legs dates 2026-12-03..2026-12-23 |
| F3 35-65c player props (secondary) | 1,253 | 649 YES | - | - | descriptive |

- **F3 coverage gate:** global results binary tickers=30,423, dates=21; F3 NBA player props legs=26,817, dates=16; gate=True.
- **Feature coverage (mean across feature list):** F1=0.96, F2=0.96, F3=0.88.

## 2. Feature taxonomy
- **Pre-registered cores (16):** three_in_four, altitude_visitor, east_tz2, age30_starter, b2b, rest_days, fatigue_stack_count, stack_travel3, stack_alt30, t_q4_fade10, t_q4_fade_trend, t_3p_pct10, t_3p_trend, t_starter_trunc, p_min_trend, p_blowout_min_gap.
- **Additional PBP/box fade & truncation (22):** four_in_six, travel_miles, tz_abs, two_plus_fatigue, three_plus_fatigue, stack_3in4_alt, rest_adv, t_q4_fade5, t_q3_collapse15, t_q3_comeback15, t_3pa_share10, t_bench_share10, t_q4_lead_starter_min10, t_q4_clutch_starter_min10, p_min20, p_min_sd20, p_b2b_min_drop, p_3p_trend, p_tpa_trend, p_tpa_per_min10, prior_start_rate10, p_min_slope20.
- **Opponent features (5):** opp_rest_days, opp_b2b, opp_three_in_four, opp_t_q4_fade10, opp_t_3p_trend.
- **Interactions (10):** alt_x_q4_fade, east2_x_q4_fade, three_in4_x_starter_trunc, age30_x_min_trend, age30_x_blowout_gap, fatigue_x_3p_trend, alt_x_3p_trend, three_in4_x_q4_fade, fatigue_x_min_drop, age30_x_fatigue.
- **Creative DuckDB odds_hist microstructure t2735u (8):** duck_n_books_latest, duck_line_std_latest, duck_line_span_latest, duck_vig_latest, duck_ou_skew, duck_line_move, duck_line_vel, duck_n_snaps.

## 3. F1/F2 OOS vs B1 (real-vig consensus_main only)
| Fold | Train n | Test n | Test games | Test dates | B1 Brier | Raw market Brier | B1 logloss |
|---|---|---|---|---|---|---|---|
| F1 | 39,723 | 46,918 | 435 | 161 | 0.24479 | 0.24502 | 0.68251 |
| F2 | 86,641 | 44,358 | 428 | 159 | 0.24522 | 0.24546 | 0.68347 |

Top F1/F2 features by OOS delta-Brier vs B1 (negative = better; full grid in JSON formal_tests):
| Fold | Feature | n | dBrier [gid CI] | dBrier [date CI] | dLogLoss | coef |
|---|---|---|---|---|---|---|
| F1 | p_min_trend | 46918 | -3.533e-05 [-0.000063, -0.000005] | [-0.000064, -0.000007] | -7.114e-05 | -0.007 |
| F1 | t_q3_comeback15 | 46918 | -1.835e-05 [-0.000082, 0.000051] | [-0.000087, 0.000052] | -3.743e-05 | 0.019 |
| F1 | p_min_slope20 | 46918 | -1.334e-05 [-0.000073, 0.000046] | [-0.000073, 0.000050] | -2.488e-05 | 0.017 |
| F1 | stack_travel3 | 46918 | -1.250e-05 [-0.000118, 0.000081] | [-0.000119, 0.000080] | -2.466e-05 | 0.012 |
| F1 | three_plus_fatigue | 46918 | -1.250e-05 [-0.000118, 0.000081] | [-0.000119, 0.000080] | -2.466e-05 | 0.012 |
| F1 | t_3p_trend | 46918 | -1.169e-05 [-0.000057, 0.000032] | [-0.000053, 0.000029] | -2.413e-05 | 0.015 |
| F1 | stack_alt30 | 46918 | -1.108e-05 [-0.000073, 0.000039] | [-0.000074, 0.000040] | -2.295e-05 | -0.016 |
| F1 | altitude_visitor | 46918 | -1.043e-05 [-0.000036, 0.000008] | [-0.000036, 0.000009] | -2.159e-05 | -0.008 |
| F2 | opp_three_in_four | 44358 | -6.536e-05 [-0.000180, 0.000044] | [-0.000175, 0.000040] | -0.000136 | 0.034 |
| F2 | opp_t_q4_fade10 | 44358 | -2.678e-05 [-0.000098, 0.000041] | [-0.000102, 0.000044] | -5.608e-05 | -0.017 |
| F2 | b2b | 44358 | -2.117e-05 [-0.000054, 0.000009] | [-0.000050, 0.000006] | -4.300e-05 | -0.009 |
| F2 | t_q4_lead_starter_min10 | 44358 | -2.078e-05 [-0.000057, 0.000018] | [-0.000061, 0.000019] | -4.356e-05 | -0.020 |
| F2 | duck_ou_skew | 44358 | -2.058e-05 [-0.000102, 0.000062] | [-0.000104, 0.000067] | -4.099e-05 | -0.063 |
| F2 | four_in_six | 44358 | -1.834e-05 [-0.000041, 0.000005] | [-0.000039, 0.000002] | -3.755e-05 | -0.007 |
| F2 | prior_start_rate10 | 44358 | -1.558e-05 [-0.000039, 0.000008] | [-0.000039, 0.000007] | -3.178e-05 | 0.011 |
| F2 | fatigue_stack_count | 44358 | -1.519e-05 [-0.000032, 0.000002] | [-0.000033, 0.000002] | -3.068e-05 | -0.006 |

- **F1 incremental L2** selected=['opp_three_in_four', 'age30_x_fatigue', 'p_min20', 'opp_t_q4_fade10', 'two_plus_fatigue']: dBrier=0.000300 gidCI=[0.000051, 0.000558] dateCI=[0.000071, 0.000537] dLogLoss=0.000615.
- **F2 incremental L2** selected=['p_min_trend', 'duck_ou_skew', 'p_tpa_trend', 't_3p_trend', 'stack_travel3']: dBrier=6.708e-05 gidCI=[-0.000091, 0.000220] dateCI=[-0.000095, 0.000231] dLogLoss=0.000137.

## 4. F3 Dec-2026 real-ask tail bands
- **80-92c YES floor-bust band:** n=2439, games=104, dates=16, hit=0.8602, bust=0.1398, mean ask=0.8626, ROI taker=-1.65% gidCI=[-3.23%, -0.02%] dateCI=[-3.28%, 0.22%].
- **F3 tail B1 baseline:** base logit Brier=0.11832, raw market mid Brier=0.11838, base logloss=0.39663, raw logloss=0.39700.
- **35-65c player-prop alt legs (secondary):** any n=1253, hit=0.4733, mean ask=0.4840, ROI=-6.10% dateCI=[-7.78%, -3.97%].

F3 80-92c YES feature OOS delta-Brier/log-loss and model-trade ROI (vs B1; top 12 by dBrier):
| Feature | n | dBrier | dBrier gid CI | dBrier date CI | dLogLoss | ROI A n/ROI | ROI C n/ROI |
|---|---|---|---|---|---|---|---|
| p_min_trend | 2439 | -6.505e-05 | [-0.000116, -0.000010] | [-0.000117, -0.000023] | -0.000265 | 0/NA | 1470/-0.06% |
| t_3p_trend | 2439 | -4.657e-05 | [-0.000096, 0.000005] | [-0.000085, -0.000004] | -0.000144 | 0/NA | 1561/-0.51% |
| fatigue_x_min_drop | 2439 | -2.674e-05 | [-0.000081, 0.000020] | [-0.000074, 0.000013] | -7.310e-05 | 0/NA | 1595/-0.40% |
| prior_start_rate10 | 2439 | -2.245e-05 | [-0.000068, 0.000021] | [-0.000082, 0.000034] | -9.040e-05 | 0/NA | 1629/-0.83% |
| p_min_sd20 | 2439 | -2.065e-05 | [-0.000049, 0.000007] | [-0.000047, 0.000003] | -9.417e-05 | 0/NA | 1647/-0.65% |
| t_3p_pct10 | 2439 | -1.912e-05 | [-0.000039, 0.000002] | [-0.000037, -0.000003] | -5.958e-05 | 0/NA | 1628/-0.20% |
| b2b | 2439 | -1.458e-05 | [-0.000073, 0.000035] | [-0.000064, 0.000022] | -5.733e-05 | 0/NA | 1637/-0.92% |
| three_in_four | 2439 | -1.403e-05 | [-0.000038, 0.000010] | [-0.000037, 0.000006] | -4.912e-05 | 0/NA | 1601/-0.93% |
| east2_x_q4_fade | 2439 | -1.365e-05 | [-0.000034, 0.000002] | [-0.000034, 0.000002] | -5.974e-05 | 0/NA | 1614/-0.68% |
| fatigue_stack_count | 2439 | -1.025e-05 | [-0.000058, 0.000034] | [-0.000044, 0.000017] | -2.023e-05 | 0/NA | 1520/-1.02% |
| stack_alt30 | 2439 | -8.319e-06 | [-0.000060, 0.000026] | [-0.000051, 0.000022] | -1.999e-05 | 0/NA | 1623/-0.62% |
| p_min20 | 2439 | -8.027e-06 | [-0.000023, 0.000007] | [-0.000025, 0.000009] | -3.466e-05 | 0/NA | 1633/-0.71% |

- **F3 incremental L2** selected=['opp_three_in_four', 't_q4_lead_starter_min10', 'four_in_six', 'opp_t_q4_fade10', 'prior_start_rate10']: dBrier=0.000140, dLogLoss=0.000616, ROI A=None (n=6), ROI C=-0.014987025366731898.

### F3 35-65c underdog alt-spreads (KXNBASPREAD NO-side favorite ladder)
- Unconditional band: n=557, games=117, dates=18, hit=0.5583, mean ask=0.5197, ROI taker=3.46% gidCI=[-11.59%, 18.15%] dateCI=[-9.10%, 12.88%].

| Stratum | n | dates | hit | mean ask | ROI | gid CI | date CI |
|---|---|---|---|---|---|---|---|
| u_east_tz2 | 34 | 6 | 0.735 | 0.505 | 39.98% | [-31.04%, 97.02%] | [-39.27%, 96.27%] |
| u_t_q4_fade10_low | 199 | 12 | 0.663 | 0.522 | 22.41% | [-1.45%, 46.36%] | [7.45%, 38.85%] |
| u_t_3p_pct10_high | 279 | 14 | 0.624 | 0.515 | 16.47% | [-5.30%, 37.73%] | [-8.79%, 34.19%] |
| u_t_q4_fade_trend_high | 226 | 11 | 0.611 | 0.516 | 13.82% | [-10.41%, 37.24%] | [-10.05%, 30.59%] |
| f_t_q4_fade10_high | 150 | 13 | 0.607 | 0.517 | 13.03% | [-16.99%, 42.41%] | [-12.95%, 33.60%] |
| u_t_3p_trend_high | 307 | 15 | 0.599 | 0.516 | 11.81% | [-8.40%, 31.29%] | [-7.61%, 24.93%] |
| u_t_bench_share10_low | 280 | 17 | 0.600 | 0.524 | 10.25% | [-11.67%, 32.82%] | [-6.89%, 29.09%] |
| f_east_tz2 | 30 | 6 | 0.600 | 0.529 | 9.36% | [-54.51%, 73.91%] | [-52.66%, 74.57%] |
| f_t_3p_pct10_high | 235 | 11 | 0.583 | 0.521 | 7.66% | [-17.05%, 29.95%] | [-19.02%, 27.96%] |
| u_t_3pa_share10_high | 356 | 18 | 0.579 | 0.522 | 6.76% | [-12.32%, 26.12%] | [-9.92%, 22.07%] |
| u_t_q3_collapse15_high | 557 | 18 | 0.558 | 0.520 | 3.46% | [-12.78%, 18.84%] | [-9.21%, 13.06%] |
| f_t_q3_collapse15_high | 557 | 18 | 0.558 | 0.520 | 3.46% | [-11.34%, 19.38%] | [-7.83%, 13.01%] |
| f_t_3pa_share10_high | 325 | 18 | 0.545 | 0.520 | 0.88% | [-19.56%, 20.12%] | [-17.17%, 17.48%] |
| f_t_q4_fade_trend_high | 150 | 11 | 0.527 | 0.512 | -1.08% | [-34.72%, 28.76%] | [-27.32%, 20.84%] |
| u_t_3pa_share10_low | 201 | 13 | 0.522 | 0.516 | -2.45% | [-30.86%, 25.20%] | [-24.25%, 19.53%] |

Coefficient-transfer model arms (historical prop feature coef applied to underdog minus favorite team z):
| Team feature | policy | n_bet | ROI | gid CI | date CI |
|---|---|---|---|---|---|
| east_tz2 | roiC | 20 | 1.29% | [-80.81%, 76.99%] | [-80.81%, 76.99%] |
| b2b | roiC | 35 | -1.32% | [-59.84%, 56.78%] | [-54.27%, 28.42%] |
| travel_miles | roiC | 40 | 7.93% | [-42.88%, 65.20%] | [-56.39%, 55.59%] |
| t_3p_trend | roiC | 82 | 11.84% | [-27.34%, 49.36%] | [-13.96%, 44.68%] |

## 5. Multiplicity and gate verdict
- Formal tests=1596 (finite p=1596); BH q<=0.05=0; Holm p<=0.05=0; B=2000 gid/ET-date clustered bootstrap.
- Best F1+F2 mean dBrier=-1.340e-05 (b2b)); best F3 tail dBrier=-6.505e-05 (p_min_trend); best spread stratum ROI=39.98% (u_east_tz2).
- **EDGE=False** (candidates/edge_pass=0): requires F1 & F2 OOS Brier/log-loss improvement (both clusters, BH q<=0.05) plus positive net-of-fee real-ask taker ROI on 15+ ET-date F3 tail arms (both clusters, CI>0, q<=0.05).
- **DEPLOYABLE_FIX=False** (deploy_candidates=0): F1/F2 Brier/log-loss or F3 tail-bust calibration improvement with both clusters CI<0 and BH q<=0.05.

## 6. Guardrail-3 shadow maker diagnostic (10 ET dates; not a 15-date gate arm)
- ok=True, shadow_cache_rows=9989, dates=10, NBA rows=5536, NBA dates=9.
- **NBA_ALL**: n=5536, fills(L_bid)=677, fill_rate=0.122, y_all=0.5004, y_fill=0.5362, AS=0.0358, ROI_fill=-3.61% dateCI=[-10.27%, 2.61%]; 1c_fill=1476 ROI_fill_1c=-2.92%.
- **NBA_80_92_YES**: n=881, fills(L_bid)=143, fill_rate=0.162, y_all=0.8558, y_fill=0.8462, AS=-0.0097, ROI_fill=-1.55% dateCI=[-8.59%, 2.73%]; 1c_fill=283 ROI_fill_1c=-1.53%.
- **NBA_35_65_ALL**: n=419, fills(L_bid)=80, fill_rate=0.191, y_all=0.4916, y_fill=0.4500, AS=-0.0416, ROI_fill=-4.94% dateCI=[-31.84%, 30.93%]; 1c_fill=130 ROI_fill_1c=-2.42%.
- **Overlap with F3 80-92c YES tail panel** (n=881, dates=9): fills=143, y_fill=0.8462, AS=-0.0097, ROI_fill=-1.55% dateCI=[-8.82%, 2.47%].
- **overlap_altitude_visitor**: n=18, fills=9, y_fill=0.7778, AS=0.0000, ROI_fill=-8.62%.

## 7. Frozen evaluator / blind recompute (primary F3 80-92c YES incremental L2)
```json
{
  "frozen_eval": {
    "variant_id": "f3_80_92_yes_incremental_l2",
    "metrics": {
      "n": 2439,
      "hit_rate": 0.8601886018860189,
      "brier": 0.11845781845104907,
      "brier_model": 0.11845781845104907,
      "brier_market": 0.1184289872898729,
      "brier_skill_vs_market": -0.0002434468269629786,
      "log_loss": 0.3972441564689548,
      "log_loss_market": 0.3969456258460506,
      "ece_10bin": 0.0058427590070866935,
      "roi_pre_fee": -0.0027616562332149807,
      "roi_post_fee": -0.016468757178418572,
      "roi_post_fee_boot95_cluster": [
        -0.033088267677184695,
        9.678854959493098e-05
      ],
      "p_value_roi_post_fee_le0": 0.9735132433783108,
      "roi_one_contract_post_fee": -0.016468757178418572,
      "cluster_col": "gid",
      "n_clusters": 104
    },
    "blind_result": "PROMOTE_OK",
    "raw_rc": 0,
    "blind_rc": 0
  }
}
```

## 8. Limitations & artifacts
- Historical F1/F2 real-vig consensus_main contains only main lines near 50-50; 80-92c YES alt-rung floor-bust calibration cannot be tested historically without synthetic asks (banned), so F1/F2 gate uses OOS Brier/log-loss on consensus_main plus high-ask tail bands; F3 real Kalshi supplies the 80-92c YES tail arm.
- F3 KXNBASPREAD is not in results.jsonl; spread outcomes are derived from ET-dated nba_box team totals (validated by box coverage; no official Kalshi settlement join exists for this series).
- F3 team Q4 margin prior uses nba_v2 box linescores (through 2026-12-21); nba_box-only Dec 22-23 games have missing current q4_margin and player/team starter-minutes truncation uses box player-minute distributions because F3 Q4 substitution PBP is not parsed.
- Maker arms are diagnostic only (shadow_sim.parquet covers 10 dates, below the 15-date gate); no maker ROI claim is used for EDGE.
- Script: `research/freebuff_runs/fbq472_env_nba_fatigue_altitude_second_half_fade_tails.py`; JSON: `fbq472_env_nba_fatigue_altitude_second_half_fade_tails.json`; raw prediction dumps and work files deleted after frozen_evaluator/blind_recompute.

