# FBQ-632 — NHL PP1 dual-assist shared-goal containment vs Kalshi RFQ

- Generated: 2026-12-26T03:42:37.292572+00:00
- Verdict: **NO EDGE**
- Reasons: F3 coverage below gate: 13 ET slate dates (<15) / 602 pair rows; Does not beat B1_market_close-independent baseline on all F1/F2 Brier/logloss with gid-clustered BH q<=0.05; Does not beat B1 baseline on date-clustered BH q<=0.05 (or insufficient); Does not beat Kalshi-mid independent baseline on F3 Brier/logloss with clustered BH q<=0.05; B1_market_close combo baseline unavailable in Dec-2026 F3 quote logs (only Kalshi mid/ask available); cannot satisfy B1+mid F3 requirement; No positive net-of-fee/RFQ taker ROI with clustered 95% CI>0 on F3

## Data
- NHL points contracts (real-vig devig B1 close proxy): 7572 rows
- Pair rows (same team/game, line=0.5, n_prior>=3): 26535 | seasons={'2023-24': 4747, '2024-25': 4876, '2025-26': 5409, '2026-27': 11503}
- Mean y_joint=0.21597889579800264 mean p_ind=0.20951261977218552 uplift=0.006466276025817119
- PP1 proxy rate (both prior pp_share>=0.5): 0.1821368004522329
- F3 valid pregame quote rows: 159296 | entry rows=5307 | dates=16 (['2026-12-03', '2026-12-04', '2026-12-05'] ... ['2026-12-18', '2026-12-21', '2026-12-22'])
- F3 pair rows: 602 | dates=13

## F1/F2 OOS (B1_market_close independent baseline = product of devig actual-over probs)

| fold | model | n | brier | logloss | mean_pred | mean_y |
|---|---:|---:|---:|---:|---:|---:|
| F1 | B1_independent | 4876 | 0.192270 | 0.570719 | 0.2287 | 0.2683 |
| F1 | gaussian_copula | 4876 | 0.190855 | 0.566939 | 0.2549 | 0.2683 |
| F1 | shared_event_logistic | 4876 | 0.192969 | 0.571761 | 0.2967 | 0.2683 |
| F1 | shared_poisson_lambda | 4876 | 0.190789 | 0.566875 | 0.2523 | 0.2683 |
| F2 | B1_independent | 5409 | 0.167657 | 0.516297 | 0.2262 | 0.2170 |
| F2 | gaussian_copula | 5409 | 0.168940 | 0.519598 | 0.2540 | 0.2170 |
| F2 | shared_event_logistic | 5409 | 0.175835 | 0.535020 | 0.2954 | 0.2170 |
| F2 | shared_poisson_lambda | 5409 | 0.170385 | 0.522990 | 0.2665 | 0.2170 |

## Deltas vs B1 independent (negative = model better)

| fold | model | subset | metric | delta | gid CI95 | date CI95 | BH q | n |
|---|---|---|---|---:|---:|---:|---:|---:|
| F1 | gaussian_copula | all | brier | -0.001416 | [-0.003167,0.000310] | [-0.003159,0.000266] | 0.18388635258749664 | 4876 |
| F1 | gaussian_copula | all | brier | -0.001416 | [-0.003159,0.000266] | [-0.003159,0.000266] | 0.18388635258749664 | 4876 |
| F1 | gaussian_copula | all | logloss | -0.003780 | [-0.008736,0.000651] | [-0.008698,0.000899] | 0.18388635258749664 | 4876 |
| F1 | gaussian_copula | all | logloss | -0.003780 | [-0.008698,0.000899] | [-0.008698,0.000899] | 0.18388635258749664 | 4876 |
| F1 | shared_event_logistic | all | brier | 0.000699 | [-0.004441,0.005900] | [-0.004650,0.005575] | 0.9998177652761643 | 4876 |
| F1 | shared_event_logistic | all | brier | 0.000699 | [-0.004650,0.005575] | [-0.004650,0.005575] | 0.9998177652761643 | 4876 |
| F1 | shared_event_logistic | all | logloss | 0.001042 | [-0.011525,0.012949] | [-0.012401,0.012837] | 0.9998177652761643 | 4876 |
| F1 | shared_event_logistic | all | logloss | 0.001042 | [-0.012401,0.012837] | [-0.012401,0.012837] | 0.9998177652761643 | 4876 |
| F1 | shared_poisson_lambda | all | brier | -0.001481 | [-0.003376,0.000252] | [-0.003339,0.000216] | 0.18388635258749664 | 4876 |
| F1 | shared_poisson_lambda | all | brier | -0.001481 | [-0.003339,0.000216] | [-0.003339,0.000216] | 0.18388635258749664 | 4876 |
| F1 | shared_poisson_lambda | all | logloss | -0.003844 | [-0.008327,0.000655] | [-0.008233,0.000508] | 0.18388635258749664 | 4876 |
| F1 | shared_poisson_lambda | all | logloss | -0.003844 | [-0.008233,0.000508] | [-0.008233,0.000508] | 0.18388635258749664 | 4876 |
| F2 | gaussian_copula | all | brier | 0.001283 | [-0.000507,0.002918] | [-0.000419,0.002862] | 0.9998177652761643 | 5409 |
| F2 | gaussian_copula | all | brier | 0.001283 | [-0.000419,0.002862] | [-0.000419,0.002862] | 0.9998177652761643 | 5409 |
| F2 | gaussian_copula | all | logloss | 0.003301 | [-0.001736,0.007933] | [-0.001426,0.007945] | 0.9998177652761643 | 5409 |
| F2 | gaussian_copula | all | logloss | 0.003301 | [-0.001426,0.007945] | [-0.001426,0.007945] | 0.9998177652761643 | 5409 |
| F2 | shared_event_logistic | all | brier | 0.008178 | [0.003785,0.012778] | [0.003482,0.012656] | 0.9998177652761643 | 5409 |
| F2 | shared_event_logistic | all | brier | 0.008178 | [0.003482,0.012656] | [0.003482,0.012656] | 0.9998177652761643 | 5409 |
| F2 | shared_event_logistic | all | logloss | 0.018723 | [0.006766,0.030146] | [0.007570,0.030532] | 0.9998177652761643 | 5409 |
| F2 | shared_event_logistic | all | logloss | 0.018723 | [0.007570,0.030532] | [0.007570,0.030532] | 0.9998177652761643 | 5409 |
| F2 | shared_poisson_lambda | all | brier | 0.002728 | [0.000201,0.005060] | [0.000240,0.005074] | 0.9998177652761643 | 5409 |
| F2 | shared_poisson_lambda | all | brier | 0.002728 | [0.000240,0.005074] | [0.000240,0.005074] | 0.9998177652761643 | 5409 |
| F2 | shared_poisson_lambda | all | logloss | 0.006693 | [-0.000151,0.013105] | [-0.000276,0.013575] | 0.9998177652761643 | 5409 |
| F2 | shared_poisson_lambda | all | logloss | 0.006693 | [-0.000276,0.013575] | [-0.000276,0.013575] | 0.9998177652761643 | 5409 |

## F3 real Kalshi asks (Dec 2026, 15+ ET slate dates)

- Dates (13): ['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']
- Baseline: Kalshi mid independent product (B1_market_close unavailable in quote logs).
- RFQ cut used for taker combo ask: 1.0854 (canonical; no pure NHL combo RFQ sample in real_kalshi_combos.jsonl).

| segment | model | n | metric/value |
|---|---|---:|---:|
| F3_all | B1_independent_mid | 602 | brier=0.174495 logloss=0.524342 mean_pred=0.2712 mean_y=0.2824 |
| F3_all | gaussian_copula | 602 | brier=0.174581 logloss=0.523903 mean_pred=0.2956 mean_y=0.2824 |
| F3_all | shared_poisson_lambda | 602 | brier=0.174490 logloss=0.523789 mean_pred=0.2902 mean_y=0.2824 |
| F3_roi_all | B1_independent_mid | 602 | pnl/\$1=-0.03757 gidCI=[-0.06522,-0.00769] dateCI=[-0.06489,-0.02090] hit=0.2824 |
| F3_roi_model_positive_edge | B1_independent_mid | 0 | insufficient_n |
| F3_roi_all | gaussian_copula | 602 | pnl/\$1=-0.03757 gidCI=[-0.06727,-0.00670] dateCI=[-0.06325,-0.02059] hit=0.2824 |
| F3_roi_model_positive_edge | gaussian_copula | 143 | pnl/\$1=-0.03165 gidCI=[-0.08248,0.02332] dateCI=[-0.09440,0.02986] hit=0.0839 |
| F3_roi_all | shared_poisson_lambda | 602 | pnl/\$1=-0.03757 gidCI=[-0.06721,-0.00778] dateCI=[-0.06294,-0.02077] hit=0.2824 |
| F3_roi_model_positive_edge | shared_poisson_lambda | 130 | pnl/\$1=-0.02176 gidCI=[-0.07344,0.04036] dateCI=[-0.07791,0.02954] hit=0.0923 |

## F3 deltas vs Kalshi-mid independent

| model | metric | delta | gid CI95 | date CI95 | BH q | n |
|---|---|---:|---:|---:|---:|---:|
| gaussian_copula | brier | 0.000086 | [-0.001419,0.001518] | [-0.000704,0.001399] | 0.5456040388322162 | 602 |
| gaussian_copula | logloss | -0.000439 | [-0.004718,0.003759] | [-0.004851,0.005335] | 0.5456040388322162 | 602 |
| shared_poisson_lambda | brier | -0.000005 | [-0.000988,0.000942] | [-0.000715,0.001006] | 0.5456040388322162 | 602 |
| shared_poisson_lambda | logloss | -0.000553 | [-0.004572,0.003651] | [-0.004669,0.004863] | 0.5456040388322162 | 602 |

## Maker fill simulation (shadow_sim.parquet; CoS-064 guardrail 3)

```json
{
  "status": "ok",
  "n_rows": 564,
  "dates": [
    "2026-12-08",
    "2026-12-09",
    "2026-12-11",
    "2026-12-16",
    "2026-12-17",
    "2026-12-21"
  ],
  "n_dates": 6,
  "bid_L": {
    "n_all": 564,
    "n_filled": 97,
    "fill_rate": 0.17198581560283688,
    "E_y_all": 0.5,
    "E_y_all_ci95_gid": [
      0.5,
      0.5
    ],
    "E_y_filled": 0.35051546391752575,
    "E_y_filled_ci95_gid": [
      0.2571245421245421,
      0.4512597791072248
    ],
    "adverse_selection_pp": -14.948453608247425,
    "maker_pnl_per_filled": -0.06340206185567011,
    "maker_pnl_per_filled_ci95_gid": [
      -0.12464007936507934,
      0.00598291393686715
    ],
    "maker_pnl_per_filled_ci95_date": [
      -0.12155172413793103,
      -0.018846153846153863
    ],
    "maker_pnl_opportunity_adjusted": -0.010904255319148938,
    "maker_pnl_opp_ci95_gid": [
      -0.023604366063697847,
      0.0013806731744421816
    ],
    "avg_L_filled": 0.4039175257731959,
    "avg_spread_filled": 0.011752577319587633
  },
  "bid_plus_1c": {
    "n_all": 564,
    "n_filled": 402,
    "fill_rate": 0.7127659574468085,
    "E_y_all": 0.5,
    "E_y_all_ci95_gid": [
      0.5,
      0.5
    ],
    "E_y_filled": 0.48756218905472637,
    "E_y_filled_ci95_gid": [
      0.46488676999935197,
      0.5129759506260998
    ],
    "adverse_selection_pp": -1.243781094527363,
    "maker_pnl_per_filled": -0.0018407960199005053,
    "maker_pnl_per_filled_ci95_gid": [
      -0.01901015597790935,
      0.015682349415642772
    ],
    "maker_pnl_per_filled_ci95_date": [
      -0.02013636363636364,
      0.012399999999999987
    ],
    "maker_pnl_opportunity_adjusted": -0.0013120567375886592,
    "maker_pnl_opp_ci95_gid": [
      -0.013205950599273078,
      0.011564915210688581
    ],
    "avg_L_filled": 0.47940298507462686,
    "avg_spread_filled": 0.012910447761194028
  }
}
```

## Feature ablation (WF, vs B1 independent)

| fold | feature | metric | delta | CI95 gid | n |
|---|---|---|---:|---:|---:|
| F1 | pp1_proxy | brier | 0.000134 | [-0.005432,0.005087] | 4876 |
| F1 | pp1_proxy | logloss | 0.000189 | [-0.013592,0.012718] | 4876 |
| F1 | pp1_proxy_soft | brier | 0.000011 | [-0.005265,0.004932] | 4876 |
| F1 | pp1_proxy_soft | logloss | -0.000136 | [-0.013624,0.012800] | 4876 |
| F1 | pp_share_sum | brier | 0.000024 | [-0.004803,0.005020] | 4876 |
| F1 | pp_share_sum | logloss | -0.000088 | [-0.012247,0.012235] | 4876 |
| F1 | pp_share_min | brier | 0.000031 | [-0.005399,0.005133] | 4876 |
| F1 | pp_share_min | logloss | -0.000155 | [-0.013135,0.012477] | 4876 |
| F1 | pp_toi_sum | brier | 0.000029 | [-0.005349,0.005288] | 4876 |
| F1 | pp_toi_sum | logloss | -0.000072 | [-0.012650,0.011675] | 4876 |
| F1 | ppg_prior_sum | brier | 0.000029 | [-0.005370,0.005028] | 4876 |
| F1 | ppg_prior_sum | logloss | -0.000072 | [-0.012409,0.012454] | 4876 |
| F1 | assist_synergy | brier | -0.001481 | [-0.003285,0.000313] | 4876 |
| F1 | assist_synergy | logloss | -0.003844 | [-0.008316,0.000857] | 4876 |
| F1 | toi_sum | brier | -0.000116 | [-0.005591,0.005140] | 4876 |
| F1 | toi_sum | logloss | -0.000438 | [-0.013212,0.011921] | 4876 |
| F1 | goal_sum | brier | 0.000004 | [-0.005161,0.005346] | 4876 |
| F1 | goal_sum | logloss | -0.000152 | [-0.013274,0.012540] | 4876 |
| F1 | ast_sum | brier | 0.000003 | [-0.005578,0.005024] | 4876 |
| F1 | ast_sum | logloss | -0.000150 | [-0.012506,0.012570] | 4876 |
| F1 | same_defense | brier | -0.000019 | [-0.005598,0.005155] | 4876 |
| F1 | same_defense | logloss | -0.000198 | [-0.013713,0.011086] | 4876 |
| F1 | b2b_any | brier | 0.000637 | [-0.004312,0.005469] | 4876 |
| F1 | b2b_any | logloss | 0.001043 | [-0.011617,0.012440] | 4876 |
| F1 | rest_min | brier | 0.000034 | [-0.005206,0.005056] | 4876 |
| F1 | rest_min | logloss | -0.000079 | [-0.013132,0.012434] | 4876 |
| F1 | pts_std_mean | brier | 0.000099 | [-0.005337,0.005323] | 4876 |
| F1 | pts_std_mean | logloss | 0.000066 | [-0.012828,0.012331] | 4876 |
| F1 | pp_share_trend_sum | brier | 0.000135 | [-0.005217,0.005748] | 4876 |
| F1 | pp_share_trend_sum | logloss | 0.000183 | [-0.012839,0.012261] | 4876 |
| F1 | toi_trend_sum | brier | 0.000043 | [-0.005247,0.005021] | 4876 |
| F1 | toi_trend_sum | logloss | -0.000043 | [-0.013111,0.012101] | 4876 |
| F2 | pp1_proxy | brier | 0.008050 | [0.003256,0.012521] | 5409 |
| F2 | pp1_proxy | logloss | 0.018417 | [0.006747,0.030288] | 5409 |
| F2 | pp1_proxy_soft | brier | 0.008027 | [0.002843,0.012712] | 5409 |
| F2 | pp1_proxy_soft | logloss | 0.018392 | [0.006691,0.029805] | 5409 |
| F2 | pp_share_sum | brier | 0.008069 | [0.003284,0.012729] | 5409 |
| F2 | pp_share_sum | logloss | 0.018484 | [0.006482,0.029731] | 5409 |
| F2 | pp_share_min | brier | 0.008034 | [0.003564,0.012704] | 5409 |
| F2 | pp_share_min | logloss | 0.018333 | [0.005667,0.030133] | 5409 |
| F2 | pp_toi_sum | brier | 0.008065 | [0.003290,0.012660] | 5409 |
| F2 | pp_toi_sum | logloss | 0.018480 | [0.006911,0.029337] | 5409 |
| F2 | ppg_prior_sum | brier | 0.008065 | [0.003438,0.012612] | 5409 |
| F2 | ppg_prior_sum | logloss | 0.018480 | [0.007757,0.030010] | 5409 |
| F2 | assist_synergy | brier | 0.002728 | [0.000361,0.005018] | 5409 |
| F2 | assist_synergy | logloss | 0.006693 | [-0.000378,0.013091] | 5409 |
| F2 | toi_sum | brier | 0.008328 | [0.003670,0.012778] | 5409 |
| F2 | toi_sum | logloss | 0.019056 | [0.007498,0.030773] | 5409 |
| F2 | goal_sum | brier | 0.008106 | [0.003527,0.012398] | 5409 |
| F2 | goal_sum | logloss | 0.018542 | [0.005963,0.030305] | 5409 |
| F2 | ast_sum | brier | 0.008101 | [0.003409,0.012575] | 5409 |
| F2 | ast_sum | logloss | 0.018532 | [0.006417,0.030538] | 5409 |
| F2 | same_defense | brier | 0.008132 | [0.003510,0.012837] | 5409 |
| F2 | same_defense | logloss | 0.018644 | [0.006923,0.030222] | 5409 |
| F2 | b2b_any | brier | 0.008089 | [0.003772,0.012611] | 5409 |
| F2 | b2b_any | logloss | 0.018611 | [0.007819,0.030259] | 5409 |
| F2 | rest_min | brier | 0.008112 | [0.003559,0.012619] | 5409 |
| F2 | rest_min | logloss | 0.018619 | [0.006314,0.030000] | 5409 |
| F2 | pts_std_mean | brier | 0.008093 | [0.003390,0.012518] | 5409 |
| F2 | pts_std_mean | logloss | 0.018547 | [0.006335,0.030035] | 5409 |

## Limits / honesty
- No pure NHL player-prop combos found in data/real_kalshi_combos.jsonl (NHL legs appear only mixed with NBA); RFQ cut cannot be estimated NHL-specifically from combos.
- B1_market_close combo baseline unavailable in Dec-2026 F3 quote logs; F3 uses Kalshi-mid independent baseline and real asks only.
- DNP exclusion in F3 is partial: settled result join excludes unresolved; no explicit DNP flag in results.jsonl for NHLPTS.
- PP1 identity is proxied by prior pp_share>=0.5 (no true PP-unit roster labels in box/quotes); this is a causal but noisy proxy.
- Shared-goal same-event is not directly observable from box scores (only per-player game totals available); model is a statistical shared-event proxy.
- Historical F1/F2 uses contract actual_over/under devig as B1_market_close proxy (real-vig), not translated_main_fair.

## Verdict
- **NO EDGE**
- F3 coverage below gate: 13 ET slate dates (<15) / 602 pair rows
- Does not beat B1_market_close-independent baseline on all F1/F2 Brier/logloss with gid-clustered BH q<=0.05
- Does not beat B1 baseline on date-clustered BH q<=0.05 (or insufficient)
- Does not beat Kalshi-mid independent baseline on F3 Brier/logloss with clustered BH q<=0.05
- B1_market_close combo baseline unavailable in Dec-2026 F3 quote logs (only Kalshi mid/ask available); cannot satisfy B1+mid F3 requirement
- No positive net-of-fee/RFQ taker ROI with clustered 95% CI>0 on F3
