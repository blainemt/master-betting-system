# Runpod GPU Batch 06 — High-Probability Bust-Risk & Protected-Leg Failure Model (batch06_v1)

- version: `batch06_v1`  smoke: True  GPU: cpu (CUDA used: False)
- script SHA-256: `969730c819e203efb935ad1bb11be290a6245a52760adafa30ac2cd468a9df2d`
- holdout rule: all inputs filtered to date < 2026-12-27; forward window 2026-12-18..2026-12-26
- input files:
  - `freebuff_runs/fs_parlay_legs.parquet`: 35211977 bytes, mtime 2026-12-27T07:23:57.824581+00:00, sha256 `cb573abd134eaaa7`
  - `freebuff_runs/fs_parlay_forward_legs.parquet`: 633839 bytes, mtime 2026-12-27T07:23:57.824581+00:00, sha256 `cdb255c882867f3f`
  - `freebuff_runs/fs_nhl_dataset.parquet`: 36276534 bytes, mtime 2026-12-27T07:23:57.868581+00:00, sha256 `7cd31cdfb1e1430c`
  - `loss_autopsy/legs_all.jsonl`: 9984710 bytes, mtime 2026-12-27T07:23:57.888581+00:00, sha256 `8c33520849c097e2`
  - `claude_handoff/real_ticket_legs_export.csv`: 3576602 bytes, mtime 2026-12-27T07:23:57.892581+00:00, sha256 `29c02b2aa1c9212f`
- date ranges (min .. max, n):
  - fwd_kalshi_legs: 2026-10-29 .. 2026-12-16 (n=33979)
  - hist_book: 2023-09-10 .. 2026-04-12 (n=40000)
  - legs_all: 2026-12-01 .. 2026-12-25 (n=4626)
  - ticket_export: 2026-10-21 .. 2026-12-26 (n=3398)
  - legs_all_raw: 2026-12-01 .. 2026-12-25 (n=8194)
  - ticket_export_raw: 2026-10-21 .. 2026-12-26 (n=14253)
- models: {"xgb": "xgboost hist device=cuda, market-logit base_margin residual", "catboost": "CatBoost GPU, baseline=market logit", "mlp": "PyTorch focal residual MLP seeds=[0, 1], base=logit(1-ask)", "ensemble": "mean(xgb, cat, mlp)"}
- features (78): ask, fair, ask_minus_fair, model_p, model_minus_ask, cal_p, line, min_mean, min_sd, min_cv, pct_min_low, l5_min, season_min, role_shift_min, toi_prior, toi_trend, usage_prior, backup, starter, stat_mean, stat_sd, z_line, prior_hit_rate, prior_miss, n_prior, exp_margin_abs, blowout_rate, game_total, pace, spread_pre, rest_days, rest_from_hist, b2b, b2b_hist, three_in_four, travel, lead_h, placed_in_game, injury_listed, lu_n_listed, lu_n_absent_reg, lu_vacated, pl_prior_n, pl_prior_bust, pl_side_prior_bust, mkt_prior_bust, side_no, protected, real_kalshi, ask_logit, mkt_bust, sport=NBA, sport=NCAAB, sport=NCAAF, sport=NFL, sport=NHL, market_family=ast, market_family=goals, market_family=moneyline, market_family=other, market_family=pass, market_family=pra, market_family=pts, market_family=reb, market_family=rec, market_family=rush, market_family=spread, market_family=td, market_family=team_total, market_family=threes, market_family=total, ask_band=0.75-0.80, ask_band=0.80-0.85, ask_band=0.85-0.90, ask_band=0.90-0.95, ask_band=0.95+, side=no, side=yes
- excluded leakage columns: minutes, actual, game_margin_abs, team_margin, margin, dnp, dnp_reason, final, closing_market_price, result, kalshi_outcome, ticket_won, ticket_pnl

## Stage A — walk-forward bust-risk classifier (real Kalshi OOS legs)

| fold | kind | test window | train n (real) | test n | game overlap | market LL | ens LL | market Brier | ens Brier | market AUC | ens AUC | xgb AUC | cat AUC | mlp AUC |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| wf1 | wf | 2026-10-21..2026-11-21 | 40000 (0) | 16114 | 0 | 0.3728 | 0.3681 | 0.1091 | 0.1088 | 0.675 | 0.675 | 0.672 | 0.674 | 0.674 |
| wf2 | wf | 2026-11-22..2026-12-17 | 56114 (16114) | 22534 | 0 | 0.3647 | 0.3657 | 0.1068 | 0.1076 | 0.660 | 0.661 | 0.661 | 0.660 | 0.660 |
| forward | forward | 2026-12-18..2026-12-26 | 78648 (38648) | 2483 | 0 | 0.3661 | 0.3682 | 0.1078 | 0.1083 | 0.639 | 0.640 | 0.638 | 0.641 | 0.640 |

### wf
- all_real_highprob: n=38648 bust_rate=0.1282 market LL=0.3681 ens LL=0.3667 market Brier=0.1077 ens Brier=0.1081 ens AUC=0.666
- protected_or_ask85: n=27698 bust_rate=0.0926 market LL=0.3068 ens LL=0.3038 market Brier=0.0831 ens Brier=0.0832 ens AUC=0.620
- protected: n=16 bust_rate=0.2500 market LL=0.4912 ens LL=0.4556 market Brier=0.1707 ens Brier=0.1554 ens AUC=0.938
- by sport: NBA: n=8430 ens AUC=0.646 ens LL=0.3856 mkt LL=0.3836; NCAAB: n=27870 ens AUC=0.674 ens LL=0.3597 mkt LL=0.3627; NCAAF: n=46 ens AUC=0.352 ens LL=0.4023 mkt LL=0.4070; NFL: n=452 ens AUC=0.685 ens LL=0.4107 mkt LL=0.4110; NHL: n=1850 ens AUC=0.639 ens LL=0.3743 mkt LL=0.3679
- by ask band: 0.75-0.80: n=5259 bust=0.239 ens AUC=0.524; 0.80-0.85: n=5698 bust=0.200 ens AUC=0.542; 0.85-0.90: n=9446 bust=0.134 ens AUC=0.552; 0.90-0.95: n=10130 bust=0.086 ens AUC=0.532; 0.95+: n=8115 bust=0.052 ens AUC=0.538
- by side: no: n=25278 bust=0.123 ens AUC=0.672; yes: n=13370 bust=0.139 ens AUC=0.652

### forward
- all_real_highprob: n=2483 bust_rate=0.1269 market LL=0.3661 ens LL=0.3682 market Brier=0.1078 ens Brier=0.1083 ens AUC=0.640
- protected_or_ask85: n=2131 bust_rate=0.1164 market LL=0.3466 ens LL=0.3474 market Brier=0.1002 ens Brier=0.1003 ens AUC=0.635
- protected: n=713 bust_rate=0.1627 market LL=0.4323 ens LL=0.4197 market Brier=0.1335 ens Brier=0.1301 ens AUC=0.655
- by sport: NBA: n=1926 ens AUC=0.634 ens LL=0.3692 mkt LL=0.3675; NCAAB: n=76 ens AUC=0.381 ens LL=0.3539 mkt LL=0.3457; NCAAF: n=6 ens AUC=0.700 ens LL=0.4364 mkt LL=0.4207; NFL: n=277 ens AUC=0.677 ens LL=0.4089 mkt LL=0.4123; NHL: n=198 ens AUC=0.649 ens LL=0.3052 mkt LL=0.2937
- by ask band: 0.75-0.80: n=71 bust=0.296 ens AUC=0.583; 0.80-0.85: n=439 bust=0.200 ens AUC=0.563; 0.85-0.90: n=775 bust=0.133 ens AUC=0.556; 0.90-0.95: n=894 bust=0.105 ens AUC=0.511; 0.95+: n=304 bust=0.030 ens AUC=0.702
- by side: no: n=1333 bust=0.103 ens AUC=0.627; yes: n=1150 bust=0.155 ens AUC=0.645

### all
- all_real_highprob: n=41131 bust_rate=0.1281 market LL=0.3680 ens LL=0.3668 market Brier=0.1077 ens Brier=0.1081 ens AUC=0.665
- protected_or_ask85: n=29829 bust_rate=0.0943 market LL=0.3096 ens LL=0.3069 market Brier=0.0843 ens Brier=0.0844 ens AUC=0.623
- protected: n=729 bust_rate=0.1646 market LL=0.4335 ens LL=0.4205 market Brier=0.1343 ens Brier=0.1307 ens AUC=0.664
- by sport: NBA: n=10356 ens AUC=0.645 ens LL=0.3826 mkt LL=0.3806; NCAAB: n=27946 ens AUC=0.674 ens LL=0.3597 mkt LL=0.3626; NCAAF: n=52 ens AUC=0.413 ens LL=0.4063 mkt LL=0.4086; NFL: n=729 ens AUC=0.683 ens LL=0.4100 mkt LL=0.4115; NHL: n=2048 ens AUC=0.641 ens LL=0.3676 mkt LL=0.3607
- by ask band: 0.75-0.80: n=5330 bust=0.240 ens AUC=0.526; 0.80-0.85: n=6137 bust=0.200 ens AUC=0.541; 0.85-0.90: n=10221 bust=0.134 ens AUC=0.552; 0.90-0.95: n=11024 bust=0.088 ens AUC=0.533; 0.95+: n=8419 bust=0.052 ens AUC=0.538
- by side: no: n=26611 bust=0.122 ens AUC=0.671; yes: n=14520 bust=0.140 ens AUC=0.652

## Stage B — real-Kalshi bust-veto & EV counterfactual (dedup per source by ticker+side, Kalshi fee 0.07*P*(1-P))
- Baseline check, legs_all Protected raw: n=1185 hit=0.8354 mean ask=0.8938

### Source: legs_all (dedup rows 4626, with OOS prediction 4242)
- by sport: NBA: n=2838 hit=0.886 ask=0.891; NCAAB: n=556 hit=0.847 ask=0.878; NFL: n=189 hit=0.889 ask=0.885; NHL: n=659 hit=0.883 ask=0.877
- by band: 0.75-0.80: n=244 hit=0.754 ask=0.771; 0.80-0.85: n=562 hit=0.810 ask=0.824; 0.85-0.90: n=1393 hit=0.879 ask=0.872; 0.90-0.95: n=1725 hit=0.907 ask=0.920; 0.95+: n=318 hit=0.965 ask=0.966
- by side: no: n=2736 hit=0.896 ask=0.890; yes: n=1506 hit=0.852 ask=0.881
- protected flag: 0: n=3746 hit=0.886 ask=0.886; 1: n=496 hit=0.837 ask=0.888

#### slice highprob_ask75: baseline n=4242 hit=0.8805 ask=0.8866 EV/contract=-0.0130
| rule | base n | base hit | kept n | kept hit | hit lift pp | dropped bust rate | kept EV/contract | base EV/contract | EV lift | lift t(game) | lift t(date) | kept t_min | fwd kept n | fwd kept hit | fwd kept EV | fwd t_min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| drop_top_5pct | 2015 | 0.8839 | 1962 | 0.8889 | 0.50 | 0.302 | -0.0150 | -0.0169 | 0.0019 | 1.18 | 1.68 | -1.73 | 1962 | 0.8889 | -0.0150 | -1.73 |
| drop_top_10pct | 2015 | 0.8839 | 1893 | 0.8906 | 0.68 | 0.221 | -0.0164 | -0.0169 | 0.0005 | 0.18 | 0.24 | -1.94 | 1893 | 0.8906 | -0.0164 | -1.94 |
| drop_top_15pct | 2015 | 0.8839 | 1774 | 0.8940 | 1.02 | 0.191 | -0.0177 | -0.0169 | -0.0008 | -0.19 | -0.28 | -1.92 | 1774 | 0.8940 | -0.0177 | -1.92 |
| drop_top_20pct | 2015 | 0.8839 | 1656 | 0.8992 | 1.53 | 0.187 | -0.0167 | -0.0169 | 0.0002 | 0.04 | 0.07 | -1.85 | 1656 | 0.8992 | -0.0167 | -1.85 |
| drop_top_30pct | 2015 | 0.8839 | 1441 | 0.9070 | 2.31 | 0.174 | -0.0158 | -0.0169 | 0.0011 | 0.20 | 0.22 | -2.32 | 1441 | 0.9070 | -0.0158 | -2.32 |
| drop_top_40pct | 2015 | 0.8839 | 1195 | 0.9113 | 2.74 | 0.156 | -0.0192 | -0.0169 | -0.0023 | -0.39 | -0.45 | -3.69 | 1195 | 0.9113 | -0.0192 | -3.69 |

#### slice protected_or_ask85: baseline n=3544 hit=0.8964 ask=0.9023 EV/contract=-0.0119
| rule | base n | base hit | kept n | kept hit | hit lift pp | dropped bust rate | kept EV/contract | base EV/contract | EV lift | lift t(game) | lift t(date) | kept t_min | fwd kept n | fwd kept hit | fwd kept EV | fwd t_min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| drop_top_5pct | 1817 | 0.8888 | 1529 | 0.9032 | 1.44 | 0.188 | -0.0168 | -0.0199 | 0.0031 | 0.64 | 0.81 | -2.44 | 1529 | 0.9032 | -0.0168 | -2.44 |
| drop_top_10pct | 1817 | 0.8888 | 1435 | 0.9080 | 1.92 | 0.183 | -0.0150 | -0.0199 | 0.0049 | 0.92 | 1.08 | -2.24 | 1435 | 0.9080 | -0.0150 | -2.24 |
| drop_top_15pct | 1817 | 0.8888 | 1355 | 0.9107 | 2.19 | 0.175 | -0.0148 | -0.0199 | 0.0051 | 0.85 | 1.08 | -2.60 | 1355 | 0.9107 | -0.0148 | -2.60 |
| drop_top_20pct | 1817 | 0.8888 | 1260 | 0.9135 | 2.47 | 0.167 | -0.0150 | -0.0199 | 0.0049 | 0.81 | 0.87 | -2.27 | 1260 | 0.9135 | -0.0150 | -2.27 |
| drop_top_30pct | 1817 | 0.8888 | 1063 | 0.9125 | 2.37 | 0.145 | -0.0223 | -0.0199 | -0.0024 | -0.34 | -0.38 | -5.10 | 1063 | 0.9125 | -0.0223 | -5.10 |
| drop_top_40pct | 1817 | 0.8888 | 873 | 0.9198 | 3.10 | 0.140 | -0.0213 | -0.0199 | -0.0014 | -0.17 | -0.24 | -5.44 | 873 | 0.9198 | -0.0213 | -5.44 |

#### slice protected: baseline n=496 hit=0.8367 ask=0.8881 EV/contract=-0.0582
| rule | base n | base hit | kept n | kept hit | hit lift pp | dropped bust rate | kept EV/contract | base EV/contract | EV lift | lift t(game) | lift t(date) | kept t_min | fwd kept n | fwd kept hit | fwd kept EV | fwd t_min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| drop_top_5pct | 496 | 0.8367 | 476 | 0.8508 | 1.41 | 0.500 | -0.0490 | -0.0582 | 0.0092 | 1.68 | 1.46 | -5.30 | 476 | 0.8508 | -0.0490 | -5.30 |
| drop_top_10pct | 496 | 0.8367 | 452 | 0.8540 | 1.73 | 0.341 | -0.0503 | -0.0582 | 0.0079 | 0.92 | 1.85 | -4.37 | 452 | 0.8540 | -0.0503 | -4.37 |
| drop_top_15pct | 496 | 0.8367 | 406 | 0.8571 | 2.04 | 0.256 | -0.0548 | -0.0582 | 0.0034 | 0.29 | 0.54 | -4.52 | 406 | 0.8571 | -0.0548 | -4.52 |
| drop_top_20pct | 496 | 0.8367 | 361 | 0.8643 | 2.76 | 0.237 | -0.0548 | -0.0582 | 0.0034 | 0.23 | 0.57 | -4.03 | 361 | 0.8643 | -0.0548 | -4.03 |
| drop_top_30pct | 496 | 0.8367 | 314 | 0.8790 | 4.23 | 0.236 | -0.0472 | -0.0582 | 0.0109 | 0.77 | 1.52 | -4.16 | 314 | 0.8790 | -0.0472 | -4.16 |
| drop_top_40pct | 496 | 0.8367 | 274 | 0.8759 | 3.92 | 0.212 | -0.0562 | -0.0582 | 0.0020 | 0.13 | 0.18 | -6.05 | 274 | 0.8759 | -0.0562 | -6.05 |

### Source: ticket_export (dedup rows 7969, with OOS prediction 2910)
- by sport: NBA: n=1757 hit=0.874 ask=0.877; NCAAB: n=39 hit=0.923 ask=0.898; NCAAF: n=52 hit=0.865 ask=0.896; NFL: n=540 hit=0.826 ask=0.862; NHL: n=522 hit=0.874 ask=0.860
- by band: 0.75-0.80: n=359 hit=0.758 ask=0.772; 0.80-0.85: n=680 hit=0.790 ask=0.820; 0.85-0.90: n=730 hit=0.874 ask=0.871; 0.90-0.95: n=773 hit=0.930 ask=0.920; 0.95+: n=368 hit=0.959 ask=0.963
- by side: no: n=1478 hit=0.863 ask=0.869; yes: n=1432 hit=0.868 ask=0.874
- protected flag: 0: n=2677 hit=0.869 ask=0.870; 1: n=233 hit=0.833 ask=0.895

#### slice highprob_ask75: baseline n=2910 hit=0.8656 ask=0.8716 EV/contract=-0.0136
| rule | base n | base hit | kept n | kept hit | hit lift pp | dropped bust rate | kept EV/contract | base EV/contract | EV lift | lift t(game) | lift t(date) | kept t_min | fwd kept n | fwd kept hit | fwd kept EV | fwd t_min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| drop_top_5pct | 1478 | 0.8620 | 1386 | 0.8665 | 0.45 | 0.207 | -0.0164 | -0.0144 | -0.0020 | -0.67 | -1.28 | -1.55 | 448 | 0.8326 | -0.0467 | -2.46 |
| drop_top_10pct | 1478 | 0.8620 | 1285 | 0.8786 | 1.66 | 0.249 | -0.0107 | -0.0144 | 0.0037 | 0.88 | 0.99 | -1.05 | 398 | 0.8518 | -0.0362 | -3.57 |
| drop_top_15pct | 1478 | 0.8620 | 1179 | 0.8931 | 3.12 | 0.261 | -0.0027 | -0.0144 | 0.0117 | 2.10 | 1.77 | -0.29 | 342 | 0.8713 | -0.0272 | -4.41 |
| drop_top_20pct | 1478 | 0.8620 | 1089 | 0.9036 | 4.16 | 0.254 | 0.0021 | -0.0144 | 0.0165 | 2.45 | 1.75 | 0.18 | 307 | 0.8795 | -0.0265 | -2.04 |
| drop_top_30pct | 1478 | 0.8620 | 930 | 0.9129 | 5.09 | 0.224 | 0.0016 | -0.0144 | 0.0160 | 2.40 | 1.46 | 0.12 | 249 | 0.8835 | -0.0357 | -2.89 |
| drop_top_40pct | 1478 | 0.8620 | 794 | 0.9307 | 6.88 | 0.218 | 0.0106 | -0.0144 | 0.0250 | 3.09 | 2.02 | 0.72 | 208 | 0.8942 | -0.0351 | -4.02 |

#### slice protected_or_ask85: baseline n=1928 hit=0.9066 ask=0.9066 EV/contract=-0.0057
| rule | base n | base hit | kept n | kept hit | hit lift pp | dropped bust rate | kept EV/contract | base EV/contract | EV lift | lift t(game) | lift t(date) | kept t_min | fwd kept n | fwd kept hit | fwd kept EV | fwd t_min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| drop_top_5pct | 972 | 0.9043 | 831 | 0.9290 | 2.47 | 0.241 | 0.0112 | -0.0037 | 0.0149 | 2.33 | 2.03 | 0.87 | 215 | 0.8977 | -0.0301 | -3.42 |
| drop_top_10pct | 972 | 0.9043 | 790 | 0.9316 | 2.73 | 0.214 | 0.0113 | -0.0037 | 0.0150 | 1.99 | 1.97 | 0.81 | 204 | 0.8971 | -0.0332 | -4.58 |
| drop_top_15pct | 972 | 0.9043 | 760 | 0.9342 | 2.99 | 0.203 | 0.0120 | -0.0037 | 0.0157 | 2.10 | 1.94 | 0.83 | 193 | 0.8964 | -0.0366 | -5.33 |
| drop_top_20pct | 972 | 0.9043 | 722 | 0.9377 | 3.34 | 0.192 | 0.0130 | -0.0037 | 0.0167 | 2.12 | 2.40 | 0.95 | 184 | 0.9022 | -0.0330 | -8.44 |
| drop_top_30pct | 972 | 0.9043 | 654 | 0.9419 | 3.76 | 0.173 | 0.0128 | -0.0037 | 0.0165 | 2.09 | 2.97 | 1.15 | 170 | 0.9176 | -0.0210 | -3.87 |
| drop_top_40pct | 972 | 0.9043 | 561 | 0.9376 | 3.33 | 0.141 | 0.0024 | -0.0037 | 0.0060 | 0.70 | 0.82 | 0.24 | 153 | 0.9216 | -0.0210 | -2.95 |

#### slice protected: baseline n=233 hit=0.8326 ask=0.8952 EV/contract=-0.0689
| rule | base n | base hit | kept n | kept hit | hit lift pp | dropped bust rate | kept EV/contract | base EV/contract | EV lift | lift t(game) | lift t(date) | kept t_min | fwd kept n | fwd kept hit | fwd kept EV | fwd t_min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| drop_top_5pct | 225 | 0.8444 | 220 | 0.8455 | 0.10 | 0.200 | -0.0614 | -0.0598 | -0.0016 | -0.33 | -0.08 | -3.30 | 212 | 0.8396 | -0.0666 | -2.99 |
| drop_top_10pct | 225 | 0.8444 | 212 | 0.8491 | 0.46 | 0.231 | -0.0612 | -0.0598 | -0.0014 | -0.19 | -0.07 | -3.37 | 204 | 0.8431 | -0.0666 | -3.06 |
| drop_top_15pct | 225 | 0.8444 | 197 | 0.8680 | 2.36 | 0.321 | -0.0485 | -0.0598 | 0.0113 | 1.18 | 0.61 | -3.27 | 189 | 0.8624 | -0.0537 | -2.82 |
| drop_top_20pct | 225 | 0.8444 | 186 | 0.8817 | 3.73 | 0.333 | -0.0394 | -0.0598 | 0.0204 | 1.20 | 0.60 | -7.54 | 178 | 0.8764 | -0.0446 | -13.75 |
| drop_top_30pct | 225 | 0.8444 | 168 | 0.8869 | 4.25 | 0.281 | -0.0418 | -0.0598 | 0.0180 | 0.86 | 0.44 | -5.31 | 160 | 0.8812 | -0.0476 | -16.72 |
| drop_top_40pct | 225 | 0.8444 | 147 | 0.8912 | 4.67 | 0.244 | -0.0456 | -0.0598 | 0.0142 | 0.56 | 0.32 | -4.84 | 139 | 0.8849 | -0.0526 | -17.40 |

## Bust drivers (permutation log-loss increase on real Kalshi forward legs)
- forward real n=2483 busts=315 protected n=713 base LL=0.3664
- family gain: minutes_injury_usage: 0.00050; schedule_rest: 0.00039; player_history_bust: 0.00013; sport_market: 0.00009; blowout_script: 0.00000; role_change: -0.00004; market_structure: -0.00048
- top features: cal_p: 0.00077; model_minus_ask: 0.00051; lead_h: 0.00024; mkt_prior_bust: 0.00023; sport=NFL: 0.00019; lu_n_listed: 0.00019; rest_from_hist: 0.00015; prior_hit_rate: 0.00012; lu_vacated: 0.00012; lu_n_absent_reg: 0.00009; pl_prior_n: 0.00008; model_p: 0.00008; min_mean: 0.00007; role_shift_min: 0.00006; season_min: 0.00003; l5_min: 0.00002; ask_band=0.80-0.85: 0.00000; fair: 0.00000; ask_minus_fair: 0.00000; min_sd: 0.00000

## Stage C — hardened promotion gate
- gate: {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_cluster_t_min": 2.0, "forward_cluster_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05, "positive_ev_after_kalshi_fee": true, "real_market_asks_only": true, "ncaab_never_promote": true}
- PROMOTE 0 / SHADOW 0 / REJECT 36 (Bonferroni over 36 tests)

| source | slice | rule | status | fwd n | fwd W/L | fwd hit | fwd EV | fwd t_min | wf n | wf EV | wf t_min | bonf p | BH q | hit lift pp |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| legs_all | highprob_ask75 | drop_top_5pct | REJECT | 1962 | 1744/218 | 0.8889 | -0.0150 | -1.73 | 0 | NA | NA | 1.0000 | 0.9984 | 0.50 |
| legs_all | highprob_ask75 | drop_top_10pct | REJECT | 1893 | 1686/207 | 0.8906 | -0.0164 | -1.94 | 0 | NA | NA | 1.0000 | 0.9984 | 0.68 |
| legs_all | highprob_ask75 | drop_top_15pct | REJECT | 1774 | 1586/188 | 0.8940 | -0.0177 | -1.92 | 0 | NA | NA | 1.0000 | 0.9984 | 1.02 |
| legs_all | highprob_ask75 | drop_top_20pct | REJECT | 1656 | 1489/167 | 0.8992 | -0.0167 | -1.85 | 0 | NA | NA | 1.0000 | 0.9984 | 1.53 |
| legs_all | highprob_ask75 | drop_top_30pct | REJECT | 1441 | 1307/134 | 0.9070 | -0.0158 | -2.32 | 0 | NA | NA | 1.0000 | 0.9984 | 2.31 |
| legs_all | highprob_ask75 | drop_top_40pct | REJECT | 1195 | 1089/106 | 0.9113 | -0.0192 | -3.69 | 0 | NA | NA | 1.0000 | 0.9984 | 2.74 |
| legs_all | protected_or_ask85 | drop_top_5pct | REJECT | 1529 | 1381/148 | 0.9032 | -0.0168 | -2.44 | 0 | NA | NA | 1.0000 | 0.9984 | 1.44 |
| legs_all | protected_or_ask85 | drop_top_10pct | REJECT | 1435 | 1303/132 | 0.9080 | -0.0150 | -2.24 | 0 | NA | NA | 1.0000 | 0.9984 | 1.92 |
| legs_all | protected_or_ask85 | drop_top_15pct | REJECT | 1355 | 1234/121 | 0.9107 | -0.0148 | -2.60 | 0 | NA | NA | 1.0000 | 0.9984 | 2.19 |
| legs_all | protected_or_ask85 | drop_top_20pct | REJECT | 1260 | 1151/109 | 0.9135 | -0.0150 | -2.27 | 0 | NA | NA | 1.0000 | 0.9984 | 2.47 |
| legs_all | protected_or_ask85 | drop_top_30pct | REJECT | 1063 | 970/93 | 0.9125 | -0.0223 | -5.10 | 0 | NA | NA | 1.0000 | 0.9984 | 2.37 |
| legs_all | protected_or_ask85 | drop_top_40pct | REJECT | 873 | 803/70 | 0.9198 | -0.0213 | -5.44 | 0 | NA | NA | 1.0000 | 0.9984 | 3.10 |
| legs_all | protected | drop_top_5pct | REJECT | 476 | 405/71 | 0.8508 | -0.0490 | -5.30 | 0 | NA | NA | 1.0000 | 0.9984 | 1.41 |
| legs_all | protected | drop_top_10pct | REJECT | 452 | 386/66 | 0.8540 | -0.0503 | -4.37 | 0 | NA | NA | 1.0000 | 0.9984 | 1.73 |
| legs_all | protected | drop_top_15pct | REJECT | 406 | 348/58 | 0.8571 | -0.0548 | -4.52 | 0 | NA | NA | 1.0000 | 0.9984 | 2.04 |
| legs_all | protected | drop_top_20pct | REJECT | 361 | 312/49 | 0.8643 | -0.0548 | -4.03 | 0 | NA | NA | 1.0000 | 0.9984 | 2.76 |
| legs_all | protected | drop_top_30pct | REJECT | 314 | 276/38 | 0.8790 | -0.0472 | -4.16 | 0 | NA | NA | 1.0000 | 0.9984 | 4.23 |
| legs_all | protected | drop_top_40pct | REJECT | 274 | 240/34 | 0.8759 | -0.0562 | -6.05 | 0 | NA | NA | 1.0000 | 0.9984 | 3.92 |
| ticket_export | highprob_ask75 | drop_top_5pct | REJECT | 448 | 373/75 | 0.8326 | -0.0467 | -2.46 | 938 | -0.0019 | -0.16 | 1.0000 | 0.9984 | 0.45 |
| ticket_export | highprob_ask75 | drop_top_10pct | REJECT | 398 | 339/59 | 0.8518 | -0.0362 | -3.57 | 887 | 0.0008 | 0.05 | 1.0000 | 0.9984 | 1.66 |
| ticket_export | highprob_ask75 | drop_top_15pct | REJECT | 342 | 298/44 | 0.8713 | -0.0272 | -4.41 | 837 | 0.0073 | 0.57 | 1.0000 | 0.9984 | 3.12 |
| ticket_export | highprob_ask75 | drop_top_20pct | REJECT | 307 | 270/37 | 0.8795 | -0.0265 | -2.04 | 782 | 0.0134 | 1.21 | 1.0000 | 0.9984 | 4.16 |
| ticket_export | highprob_ask75 | drop_top_30pct | REJECT | 249 | 220/29 | 0.8835 | -0.0357 | -2.89 | 681 | 0.0152 | 1.49 | 1.0000 | 0.9984 | 5.09 |
| ticket_export | highprob_ask75 | drop_top_40pct | REJECT | 208 | 186/22 | 0.8942 | -0.0351 | -4.02 | 586 | 0.0268 | 2.87 | 1.0000 | 0.9984 | 6.88 |
| ticket_export | protected_or_ask85 | drop_top_5pct | REJECT | 215 | 193/22 | 0.8977 | -0.0301 | -3.42 | 616 | 0.0256 | 2.76 | 1.0000 | 0.9984 | 2.47 |
| ticket_export | protected_or_ask85 | drop_top_10pct | REJECT | 204 | 183/21 | 0.8971 | -0.0332 | -4.58 | 586 | 0.0268 | 2.87 | 1.0000 | 0.9984 | 2.73 |
| ticket_export | protected_or_ask85 | drop_top_15pct | REJECT | 193 | 173/20 | 0.8964 | -0.0366 | -5.33 | 567 | 0.0285 | 3.11 | 1.0000 | 0.9984 | 2.99 |
| ticket_export | protected_or_ask85 | drop_top_20pct | REJECT | 184 | 166/18 | 0.9022 | -0.0330 | -8.44 | 538 | 0.0287 | 3.10 | 1.0000 | 0.9984 | 3.34 |
| ticket_export | protected_or_ask85 | drop_top_30pct | REJECT | 170 | 156/14 | 0.9176 | -0.0210 | -3.87 | 484 | 0.0246 | 2.47 | 1.0000 | 0.9984 | 3.76 |
| ticket_export | protected_or_ask85 | drop_top_40pct | REJECT | 153 | 141/12 | 0.9216 | -0.0210 | -2.95 | 408 | 0.0112 | 0.97 | 1.0000 | 0.9984 | 3.33 |
| ticket_export | protected | drop_top_5pct | REJECT | 212 | 178/34 | 0.8396 | -0.0666 | -2.99 | 8 | 0.0750 | 4.55 | 1.0000 | 0.9984 | 0.10 |
| ticket_export | protected | drop_top_10pct | REJECT | 204 | 172/32 | 0.8431 | -0.0666 | -3.06 | 8 | 0.0750 | 4.55 | 1.0000 | 0.9984 | 0.46 |
| ticket_export | protected | drop_top_15pct | REJECT | 189 | 163/26 | 0.8624 | -0.0537 | -2.82 | 8 | 0.0750 | 4.55 | 1.0000 | 0.9984 | 2.36 |
| ticket_export | protected | drop_top_20pct | REJECT | 178 | 156/22 | 0.8764 | -0.0446 | -13.75 | 8 | 0.0750 | 4.55 | 1.0000 | 0.9984 | 3.73 |
| ticket_export | protected | drop_top_30pct | REJECT | 160 | 141/19 | 0.8812 | -0.0476 | -16.72 | 8 | 0.0750 | 4.55 | 1.0000 | 0.9984 | 4.25 |
| ticket_export | protected | drop_top_40pct | REJECT | 139 | 123/16 | 0.8849 | -0.0526 | -17.40 | 8 | 0.0750 | 4.55 | 1.0000 | 0.9984 | 4.67 |

runtime_secs: 119.7
