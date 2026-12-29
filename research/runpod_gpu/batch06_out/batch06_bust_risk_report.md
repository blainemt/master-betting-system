# Runpod GPU Batch 06 — High-Probability Bust-Risk & Protected-Leg Failure Model (batch06_v1)

- version: `batch06_v1`  smoke: False  GPU: NVIDIA RTX A4000 (CUDA used: True)
- script SHA-256: `969730c819e203efb935ad1bb11be290a6245a52760adafa30ac2cd468a9df2d`
- holdout rule: all inputs filtered to date < 2026-12-27; forward window 2026-12-18..2026-12-26
- input files:
  - `freebuff_runs/fs_parlay_legs.parquet`: 35211977 bytes, mtime 2026-12-27T07:23:57+00:00, sha256 `cb573abd134eaaa7`
  - `freebuff_runs/fs_parlay_forward_legs.parquet`: 633839 bytes, mtime 2026-12-27T07:23:57+00:00, sha256 `cdb255c882867f3f`
  - `freebuff_runs/fs_nhl_dataset.parquet`: 36276534 bytes, mtime 2026-12-27T07:23:57+00:00, sha256 `7cd31cdfb1e1430c`
  - `loss_autopsy/legs_all.jsonl`: 9984710 bytes, mtime 2026-12-27T07:23:57+00:00, sha256 `8c33520849c097e2`
  - `claude_handoff/real_ticket_legs_export.csv`: 3576602 bytes, mtime 2026-12-27T07:23:57+00:00, sha256 `29c02b2aa1c9212f`
- date ranges (min .. max, n):
  - fwd_kalshi_legs: 2026-10-29 .. 2026-12-16 (n=33979)
  - hist_book: 2023-09-07 .. 2026-04-16 (n=426089)
  - legs_all: 2026-12-01 .. 2026-12-25 (n=4626)
  - ticket_export: 2026-10-21 .. 2026-12-26 (n=3398)
  - legs_all_raw: 2026-12-01 .. 2026-12-25 (n=8194)
  - ticket_export_raw: 2026-10-21 .. 2026-12-26 (n=14253)
- models: {"xgb": "xgboost hist device=cuda, market-logit base_margin residual", "catboost": "CatBoost GPU, baseline=market logit", "mlp": "PyTorch focal residual MLP seeds=[0, 1, 2, 3, 4], base=logit(1-ask)", "ensemble": "mean(xgb, cat, mlp)"}
- features (78): ask, fair, ask_minus_fair, model_p, model_minus_ask, cal_p, line, min_mean, min_sd, min_cv, pct_min_low, l5_min, season_min, role_shift_min, toi_prior, toi_trend, usage_prior, backup, starter, stat_mean, stat_sd, z_line, prior_hit_rate, prior_miss, n_prior, exp_margin_abs, blowout_rate, game_total, pace, spread_pre, rest_days, rest_from_hist, b2b, b2b_hist, three_in_four, travel, lead_h, placed_in_game, injury_listed, lu_n_listed, lu_n_absent_reg, lu_vacated, pl_prior_n, pl_prior_bust, pl_side_prior_bust, mkt_prior_bust, side_no, protected, real_kalshi, ask_logit, mkt_bust, sport=NBA, sport=NCAAB, sport=NCAAF, sport=NFL, sport=NHL, market_family=ast, market_family=goals, market_family=moneyline, market_family=other, market_family=pass, market_family=pra, market_family=pts, market_family=reb, market_family=rec, market_family=rush, market_family=spread, market_family=td, market_family=team_total, market_family=threes, market_family=total, ask_band=0.75-0.80, ask_band=0.80-0.85, ask_band=0.85-0.90, ask_band=0.90-0.95, ask_band=0.95+, side=no, side=yes
- excluded leakage columns: minutes, actual, game_margin_abs, team_margin, margin, dnp, dnp_reason, final, closing_market_price, result, kalshi_outcome, ticket_won, ticket_pnl

## Stage A — walk-forward bust-risk classifier (real Kalshi OOS legs)

| fold | kind | test window | train n (real) | test n | game overlap | market LL | ens LL | market Brier | ens Brier | market AUC | ens AUC | xgb AUC | cat AUC | mlp AUC |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| wf1 | wf | 2026-10-21..2026-11-06 | 426089 (0) | 5058 | 0 | 0.3961 | 0.4155 | 0.1146 | 0.1249 | 0.656 | 0.656 | 0.645 | 0.655 | 0.629 |
| wf2 | wf | 2026-11-07..2026-11-16 | 431147 (5058) | 6772 | 0 | 0.3561 | 0.3657 | 0.1049 | 0.1073 | 0.691 | 0.689 | 0.687 | 0.688 | 0.686 |
| wf3 | wf | 2026-11-17..2026-11-26 | 437919 (11830) | 8180 | 0 | 0.3655 | 0.3758 | 0.1072 | 0.1106 | 0.674 | 0.666 | 0.661 | 0.665 | 0.663 |
| wf4 | wf | 2026-11-27..2026-12-06 | 446099 (20010) | 8907 | 0 | 0.3523 | 0.3739 | 0.1021 | 0.1089 | 0.660 | 0.653 | 0.657 | 0.646 | 0.640 |
| wf5 | wf | 2026-12-07..2026-12-17 | 455006 (28917) | 9731 | 0 | 0.3784 | 0.3843 | 0.1119 | 0.1138 | 0.656 | 0.648 | 0.645 | 0.647 | 0.643 |
| forward | forward | 2026-12-18..2026-12-26 | 464737 (38648) | 2483 | 0 | 0.3661 | 0.3737 | 0.1078 | 0.1096 | 0.639 | 0.634 | 0.611 | 0.626 | 0.635 |

### wf
- all_real_highprob: n=38648 bust_rate=0.1282 market LL=0.3681 ens LL=0.3809 market Brier=0.1077 ens Brier=0.1123 ens AUC=0.655
- protected_or_ask85: n=27698 bust_rate=0.0926 market LL=0.3068 ens LL=0.3207 market Brier=0.0831 ens Brier=0.0878 ens AUC=0.609
- protected: n=16 bust_rate=0.2500 market LL=0.4912 ens LL=0.4991 market Brier=0.1707 ens Brier=0.1681 ens AUC=0.792
- by sport: NBA: n=8430 ens AUC=0.618 ens LL=0.3997 mkt LL=0.3836; NCAAB: n=27870 ens AUC=0.669 ens LL=0.3737 mkt LL=0.3627; NCAAF: n=46 ens AUC=0.415 ens LL=0.4275 mkt LL=0.4070; NFL: n=452 ens AUC=0.667 ens LL=0.4251 mkt LL=0.4110; NHL: n=1850 ens AUC=0.603 ens LL=0.3928 mkt LL=0.3679
- by ask band: 0.75-0.80: n=5259 bust=0.239 ens AUC=0.517; 0.80-0.85: n=5698 bust=0.200 ens AUC=0.518; 0.85-0.90: n=9446 bust=0.134 ens AUC=0.535; 0.90-0.95: n=10130 bust=0.086 ens AUC=0.527; 0.95+: n=8115 bust=0.052 ens AUC=0.555
- by side: no: n=25278 bust=0.123 ens AUC=0.660; yes: n=13370 bust=0.139 ens AUC=0.644

### forward
- all_real_highprob: n=2483 bust_rate=0.1269 market LL=0.3661 ens LL=0.3737 market Brier=0.1078 ens Brier=0.1096 ens AUC=0.634
- protected_or_ask85: n=2131 bust_rate=0.1164 market LL=0.3466 ens LL=0.3537 market Brier=0.1002 ens Brier=0.1017 ens AUC=0.629
- protected: n=713 bust_rate=0.1627 market LL=0.4323 ens LL=0.4245 market Brier=0.1335 ens Brier=0.1313 ens AUC=0.640
- by sport: NBA: n=1926 ens AUC=0.627 ens LL=0.3747 mkt LL=0.3675; NCAAB: n=76 ens AUC=0.366 ens LL=0.3597 mkt LL=0.3457; NCAAF: n=6 ens AUC=0.900 ens LL=0.4430 mkt LL=0.4207; NFL: n=277 ens AUC=0.693 ens LL=0.4102 mkt LL=0.4123; NHL: n=198 ens AUC=0.604 ens LL=0.3165 mkt LL=0.2937
- by ask band: 0.75-0.80: n=71 bust=0.296 ens AUC=0.609; 0.80-0.85: n=439 bust=0.200 ens AUC=0.531; 0.85-0.90: n=775 bust=0.133 ens AUC=0.528; 0.90-0.95: n=894 bust=0.105 ens AUC=0.523; 0.95+: n=304 bust=0.030 ens AUC=0.573
- by side: no: n=1333 bust=0.103 ens AUC=0.610; yes: n=1150 bust=0.155 ens AUC=0.639

### all
- all_real_highprob: n=41131 bust_rate=0.1281 market LL=0.3680 ens LL=0.3805 market Brier=0.1077 ens Brier=0.1121 ens AUC=0.654
- protected_or_ask85: n=29829 bust_rate=0.0943 market LL=0.3096 ens LL=0.3231 market Brier=0.0843 ens Brier=0.0888 ens AUC=0.611
- protected: n=729 bust_rate=0.1646 market LL=0.4335 ens LL=0.4262 market Brier=0.1343 ens Brier=0.1321 ens AUC=0.645
- by sport: NBA: n=10356 ens AUC=0.620 ens LL=0.3950 mkt LL=0.3806; NCAAB: n=27946 ens AUC=0.668 ens LL=0.3736 mkt LL=0.3626; NCAAF: n=52 ens AUC=0.479 ens LL=0.4293 mkt LL=0.4086; NFL: n=729 ens AUC=0.676 ens LL=0.4194 mkt LL=0.4115; NHL: n=2048 ens AUC=0.605 ens LL=0.3854 mkt LL=0.3607
- by ask band: 0.75-0.80: n=5330 bust=0.240 ens AUC=0.518; 0.80-0.85: n=6137 bust=0.200 ens AUC=0.519; 0.85-0.90: n=10221 bust=0.134 ens AUC=0.534; 0.90-0.95: n=11024 bust=0.088 ens AUC=0.525; 0.95+: n=8419 bust=0.052 ens AUC=0.557
- by side: no: n=26611 bust=0.122 ens AUC=0.658; yes: n=14520 bust=0.140 ens AUC=0.642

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
| drop_top_5pct | 3554 | 0.8841 | 3553 | 0.8840 | -0.00 | 0.000 | -0.0135 | -0.0135 | -0.0000 | -1.08 | -1.15 | -2.08 | 2014 | 0.8838 | -0.0170 | -1.87 |
| drop_top_10pct | 3554 | 0.8841 | 3542 | 0.8848 | 0.07 | 0.333 | -0.0131 | -0.0135 | 0.0004 | 0.63 | 0.72 | -2.12 | 2003 | 0.8852 | -0.0163 | -1.92 |
| drop_top_15pct | 3554 | 0.8841 | 3523 | 0.8856 | 0.15 | 0.290 | -0.0128 | -0.0135 | 0.0007 | 0.67 | 0.72 | -2.14 | 1985 | 0.8866 | -0.0157 | -1.93 |
| drop_top_20pct | 3554 | 0.8841 | 3484 | 0.8861 | 0.20 | 0.214 | -0.0134 | -0.0135 | 0.0001 | 0.09 | 0.13 | -2.20 | 1955 | 0.8875 | -0.0163 | -1.95 |
| drop_top_30pct | 3554 | 0.8841 | 3314 | 0.8908 | 0.67 | 0.208 | -0.0123 | -0.0135 | 0.0012 | 0.52 | 0.62 | -2.08 | 1813 | 0.8952 | -0.0143 | -1.68 |
| drop_top_40pct | 3554 | 0.8841 | 3153 | 0.8944 | 1.03 | 0.197 | -0.0116 | -0.0135 | 0.0019 | 0.67 | 0.68 | -1.72 | 1696 | 0.8968 | -0.0162 | -1.64 |

#### slice protected_or_ask85: baseline n=3544 hit=0.8964 ask=0.9023 EV/contract=-0.0119
| rule | base n | base hit | kept n | kept hit | hit lift pp | dropped bust rate | kept EV/contract | base EV/contract | EV lift | lift t(game) | lift t(date) | kept t_min | fwd kept n | fwd kept hit | fwd kept EV | fwd t_min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| drop_top_5pct | 3087 | 0.8963 | 3069 | 0.8977 | 0.13 | 0.333 | -0.0120 | -0.0127 | 0.0007 | 1.02 | 0.99 | -1.71 | 1799 | 0.8911 | -0.0188 | -2.09 |
| drop_top_10pct | 3087 | 0.8963 | 3030 | 0.8997 | 0.33 | 0.281 | -0.0112 | -0.0127 | 0.0015 | 1.18 | 1.14 | -1.67 | 1760 | 0.8943 | -0.0175 | -2.04 |
| drop_top_15pct | 3087 | 0.8963 | 2981 | 0.9024 | 0.60 | 0.274 | -0.0095 | -0.0127 | 0.0032 | 1.51 | 1.47 | -1.60 | 1715 | 0.8985 | -0.0150 | -2.06 |
| drop_top_20pct | 3087 | 0.8963 | 2946 | 0.9029 | 0.66 | 0.241 | -0.0095 | -0.0127 | 0.0031 | 1.43 | 1.61 | -1.44 | 1686 | 0.8980 | -0.0165 | -2.17 |
| drop_top_30pct | 3087 | 0.8963 | 2799 | 0.9060 | 0.97 | 0.198 | -0.0083 | -0.0127 | 0.0043 | 1.56 | 1.51 | -1.21 | 1585 | 0.9028 | -0.0142 | -1.54 |
| drop_top_40pct | 3087 | 0.8963 | 2460 | 0.9073 | 1.10 | 0.147 | -0.0111 | -0.0127 | 0.0015 | 0.42 | 0.55 | -1.63 | 1281 | 0.9048 | -0.0200 | -2.88 |

#### slice protected: baseline n=496 hit=0.8367 ask=0.8881 EV/contract=-0.0582
| rule | base n | base hit | kept n | kept hit | hit lift pp | dropped bust rate | kept EV/contract | base EV/contract | EV lift | lift t(game) | lift t(date) | kept t_min | fwd kept n | fwd kept hit | fwd kept EV | fwd t_min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| drop_top_5pct | 496 | 0.8367 | 496 | 0.8367 | 0.00 | NA | -0.0582 | -0.0582 | 0.0000 | NA | NA | -3.89 | 496 | 0.8367 | -0.0582 | -3.89 |
| drop_top_10pct | 496 | 0.8367 | 488 | 0.8422 | 0.55 | 0.500 | -0.0548 | -0.0582 | 0.0034 | 1.02 | 1.24 | -4.44 | 488 | 0.8422 | -0.0548 | -4.44 |
| drop_top_15pct | 496 | 0.8367 | 475 | 0.8484 | 1.17 | 0.429 | -0.0513 | -0.0582 | 0.0069 | 1.25 | 1.49 | -4.85 | 475 | 0.8484 | -0.0513 | -4.85 |
| drop_top_20pct | 496 | 0.8367 | 457 | 0.8534 | 1.67 | 0.359 | -0.0497 | -0.0582 | 0.0085 | 1.25 | 1.92 | -4.22 | 457 | 0.8534 | -0.0497 | -4.22 |
| drop_top_30pct | 496 | 0.8367 | 395 | 0.8633 | 2.66 | 0.267 | -0.0498 | -0.0582 | 0.0084 | 0.73 | 1.01 | -6.84 | 395 | 0.8633 | -0.0498 | -6.84 |
| drop_top_40pct | 496 | 0.8367 | 347 | 0.8674 | 3.07 | 0.235 | -0.0528 | -0.0582 | 0.0054 | 0.38 | 0.65 | -5.20 | 347 | 0.8674 | -0.0528 | -5.20 |

### Source: ticket_export (dedup rows 7969, with OOS prediction 2910)
- by sport: NBA: n=1757 hit=0.874 ask=0.877; NCAAB: n=39 hit=0.923 ask=0.898; NCAAF: n=52 hit=0.865 ask=0.896; NFL: n=540 hit=0.826 ask=0.862; NHL: n=522 hit=0.874 ask=0.860
- by band: 0.75-0.80: n=359 hit=0.758 ask=0.772; 0.80-0.85: n=680 hit=0.790 ask=0.820; 0.85-0.90: n=730 hit=0.874 ask=0.871; 0.90-0.95: n=773 hit=0.930 ask=0.920; 0.95+: n=368 hit=0.959 ask=0.963
- by side: no: n=1478 hit=0.863 ask=0.869; yes: n=1432 hit=0.868 ask=0.874
- protected flag: 0: n=2677 hit=0.869 ask=0.870; 1: n=233 hit=0.833 ask=0.895

#### slice highprob_ask75: baseline n=2910 hit=0.8656 ask=0.8716 EV/contract=-0.0136
| rule | base n | base hit | kept n | kept hit | hit lift pp | dropped bust rate | kept EV/contract | base EV/contract | EV lift | lift t(game) | lift t(date) | kept t_min | fwd kept n | fwd kept hit | fwd kept EV | fwd t_min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| drop_top_5pct | 2333 | 0.8624 | 2314 | 0.8634 | 0.10 | 0.263 | -0.0171 | -0.0173 | 0.0003 | 0.37 | 0.46 | -2.12 | 461 | 0.8308 | -0.0457 | -2.79 |
| drop_top_10pct | 2333 | 0.8624 | 2263 | 0.8661 | 0.37 | 0.257 | -0.0164 | -0.0173 | 0.0010 | 0.43 | 1.00 | -2.06 | 446 | 0.8341 | -0.0446 | -2.62 |
| drop_top_15pct | 2333 | 0.8624 | 2169 | 0.8672 | 0.48 | 0.201 | -0.0190 | -0.0173 | -0.0016 | -0.69 | -0.96 | -2.33 | 418 | 0.8349 | -0.0482 | -2.52 |
| drop_top_20pct | 2333 | 0.8624 | 2092 | 0.8743 | 1.19 | 0.241 | -0.0147 | -0.0173 | 0.0026 | 0.86 | 1.20 | -1.90 | 392 | 0.8495 | -0.0380 | -2.14 |
| drop_top_30pct | 2333 | 0.8624 | 1901 | 0.8858 | 2.34 | 0.241 | -0.0094 | -0.0173 | 0.0079 | 1.70 | 1.54 | -1.19 | 322 | 0.8789 | -0.0228 | -1.66 |
| drop_top_40pct | 2333 | 0.8624 | 1679 | 0.8934 | 3.10 | 0.217 | -0.0089 | -0.0173 | 0.0084 | 1.52 | 1.24 | -1.01 | 265 | 0.8792 | -0.0353 | -2.07 |

#### slice protected_or_ask85: baseline n=1928 hit=0.9066 ask=0.9066 EV/contract=-0.0057
| rule | base n | base hit | kept n | kept hit | hit lift pp | dropped bust rate | kept EV/contract | base EV/contract | EV lift | lift t(game) | lift t(date) | kept t_min | fwd kept n | fwd kept hit | fwd kept EV | fwd t_min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| drop_top_5pct | 1556 | 0.9042 | 1524 | 0.9081 | 0.39 | 0.281 | -0.0061 | -0.0080 | 0.0020 | 1.21 | 1.63 | -0.84 | 283 | 0.8657 | -0.0451 | -5.56 |
| drop_top_10pct | 1556 | 0.9042 | 1510 | 0.9113 | 0.70 | 0.326 | -0.0036 | -0.0080 | 0.0044 | 1.55 | 1.27 | -0.50 | 269 | 0.8810 | -0.0335 | -2.84 |
| drop_top_15pct | 1556 | 0.9042 | 1458 | 0.9143 | 1.00 | 0.245 | -0.0020 | -0.0080 | 0.0060 | 1.52 | 1.29 | -0.27 | 253 | 0.8854 | -0.0327 | -1.78 |
| drop_top_20pct | 1556 | 0.9042 | 1414 | 0.9173 | 1.30 | 0.225 | -0.0004 | -0.0080 | 0.0076 | 1.77 | 1.80 | -0.06 | 242 | 0.8884 | -0.0318 | -2.42 |
| drop_top_30pct | 1556 | 0.9042 | 1283 | 0.9244 | 2.02 | 0.190 | 0.0021 | -0.0080 | 0.0101 | 2.12 | 2.48 | 0.24 | 207 | 0.9034 | -0.0252 | -5.92 |
| drop_top_40pct | 1556 | 0.9042 | 1113 | 0.9263 | 2.21 | 0.151 | -0.0021 | -0.0080 | 0.0059 | 1.01 | 1.42 | -0.27 | 183 | 0.9016 | -0.0335 | -8.27 |

#### slice protected: baseline n=233 hit=0.8326 ask=0.8952 EV/contract=-0.0689
| rule | base n | base hit | kept n | kept hit | hit lift pp | dropped bust rate | kept EV/contract | base EV/contract | EV lift | lift t(game) | lift t(date) | kept t_min | fwd kept n | fwd kept hit | fwd kept EV | fwd t_min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| drop_top_5pct | 233 | 0.8326 | 226 | 0.8407 | 0.81 | 0.429 | -0.0640 | -0.0689 | 0.0049 | 0.86 | 0.30 | -2.77 | 210 | 0.8476 | -0.0594 | -2.81 |
| drop_top_10pct | 233 | 0.8326 | 215 | 0.8465 | 1.39 | 0.333 | -0.0624 | -0.0689 | 0.0065 | 0.96 | 0.37 | -2.74 | 199 | 0.8543 | -0.0574 | -2.48 |
| drop_top_15pct | 233 | 0.8326 | 205 | 0.8439 | 1.13 | 0.250 | -0.0687 | -0.0689 | 0.0001 | 0.01 | 0.01 | -3.10 | 189 | 0.8519 | -0.0641 | -2.86 |
| drop_top_20pct | 233 | 0.8326 | 199 | 0.8543 | 2.17 | 0.294 | -0.0608 | -0.0689 | 0.0081 | 0.69 | 0.41 | -3.19 | 183 | 0.8634 | -0.0552 | -3.00 |
| drop_top_30pct | 233 | 0.8326 | 186 | 0.8710 | 3.83 | 0.319 | -0.0495 | -0.0689 | 0.0194 | 1.11 | 0.59 | -4.92 | 171 | 0.8772 | -0.0468 | -18.93 |
| drop_top_40pct | 233 | 0.8326 | 166 | 0.8735 | 4.09 | 0.269 | -0.0537 | -0.0689 | 0.0151 | 0.66 | 0.38 | -4.17 | 153 | 0.8824 | -0.0490 | -4.88 |

## Bust drivers (permutation log-loss increase on real Kalshi forward legs)
- forward real n=2483 busts=315 protected n=713 base LL=0.3722
- family gain: schedule_rest: 0.00052; role_change: 0.00005; blowout_script: 0.00000; minutes_injury_usage: -0.00011; sport_market: -0.00035; player_history_bust: -0.00074; market_structure: -0.00099
- top features: lu_n_listed: 0.00188; pl_prior_n: 0.00129; lead_h: 0.00075; model_minus_ask: 0.00048; cal_p: 0.00015; role_shift_min: 0.00012; ask_band=0.95+: 0.00003; sport=NHL: 0.00001; side=yes: 0.00001; ask_logit: 0.00001; ask_band=0.85-0.90: 0.00001; fair: 0.00000; ask_minus_fair: 0.00000; min_sd: 0.00000; min_cv: 0.00000; pct_min_low: 0.00000; toi_prior: 0.00000; toi_trend: 0.00000; usage_prior: 0.00000; backup: 0.00000

## Stage C — hardened promotion gate
- gate: {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_cluster_t_min": 2.0, "forward_cluster_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05, "positive_ev_after_kalshi_fee": true, "real_market_asks_only": true, "ncaab_never_promote": true}
- PROMOTE 0 / SHADOW 0 / REJECT 36 (Bonferroni over 36 tests)

| source | slice | rule | status | fwd n | fwd W/L | fwd hit | fwd EV | fwd t_min | wf n | wf EV | wf t_min | bonf p | BH q | hit lift pp |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| legs_all | highprob_ask75 | drop_top_5pct | REJECT | 2014 | 1780/234 | 0.8838 | -0.0170 | -1.87 | 1539 | -0.0090 | -1.04 | 1.0000 | 0.9986 | -0.00 |
| legs_all | highprob_ask75 | drop_top_10pct | REJECT | 2003 | 1773/230 | 0.8852 | -0.0163 | -1.92 | 1539 | -0.0090 | -1.04 | 1.0000 | 0.9986 | 0.07 |
| legs_all | highprob_ask75 | drop_top_15pct | REJECT | 1985 | 1760/225 | 0.8866 | -0.0157 | -1.93 | 1538 | -0.0092 | -1.05 | 1.0000 | 0.9986 | 0.15 |
| legs_all | highprob_ask75 | drop_top_20pct | REJECT | 1955 | 1735/220 | 0.8875 | -0.0163 | -1.95 | 1529 | -0.0097 | -1.13 | 1.0000 | 0.9986 | 0.20 |
| legs_all | highprob_ask75 | drop_top_30pct | REJECT | 1813 | 1623/190 | 0.8952 | -0.0143 | -1.68 | 1501 | -0.0099 | -1.19 | 1.0000 | 0.9986 | 0.67 |
| legs_all | highprob_ask75 | drop_top_40pct | REJECT | 1696 | 1521/175 | 0.8968 | -0.0162 | -1.64 | 1457 | -0.0061 | -0.79 | 1.0000 | 0.9986 | 1.03 |
| legs_all | protected_or_ask85 | drop_top_5pct | REJECT | 1799 | 1603/196 | 0.8911 | -0.0188 | -2.09 | 1270 | -0.0024 | -0.36 | 1.0000 | 0.9986 | 0.13 |
| legs_all | protected_or_ask85 | drop_top_10pct | REJECT | 1760 | 1574/186 | 0.8943 | -0.0175 | -2.04 | 1270 | -0.0024 | -0.36 | 1.0000 | 0.9986 | 0.33 |
| legs_all | protected_or_ask85 | drop_top_15pct | REJECT | 1715 | 1541/174 | 0.8985 | -0.0150 | -2.06 | 1266 | -0.0020 | -0.29 | 1.0000 | 0.9986 | 0.60 |
| legs_all | protected_or_ask85 | drop_top_20pct | REJECT | 1686 | 1514/172 | 0.8980 | -0.0165 | -2.17 | 1260 | -0.0002 | -0.03 | 1.0000 | 0.9986 | 0.66 |
| legs_all | protected_or_ask85 | drop_top_30pct | REJECT | 1585 | 1431/154 | 0.9028 | -0.0142 | -1.54 | 1214 | -0.0007 | -0.08 | 1.0000 | 0.9986 | 0.97 |
| legs_all | protected_or_ask85 | drop_top_40pct | REJECT | 1281 | 1159/122 | 0.9048 | -0.0200 | -2.88 | 1179 | -0.0015 | -0.17 | 1.0000 | 0.9986 | 1.10 |
| legs_all | protected | drop_top_5pct | REJECT | 496 | 415/81 | 0.8367 | -0.0582 | -3.89 | 0 | NA | NA | 1.0000 | 0.9986 | 0.00 |
| legs_all | protected | drop_top_10pct | REJECT | 488 | 411/77 | 0.8422 | -0.0548 | -4.44 | 0 | NA | NA | 1.0000 | 0.9986 | 0.55 |
| legs_all | protected | drop_top_15pct | REJECT | 475 | 403/72 | 0.8484 | -0.0513 | -4.85 | 0 | NA | NA | 1.0000 | 0.9986 | 1.17 |
| legs_all | protected | drop_top_20pct | REJECT | 457 | 390/67 | 0.8534 | -0.0497 | -4.22 | 0 | NA | NA | 1.0000 | 0.9986 | 1.67 |
| legs_all | protected | drop_top_30pct | REJECT | 395 | 341/54 | 0.8633 | -0.0498 | -6.84 | 0 | NA | NA | 1.0000 | 0.9986 | 2.66 |
| legs_all | protected | drop_top_40pct | REJECT | 347 | 301/46 | 0.8674 | -0.0528 | -5.20 | 0 | NA | NA | 1.0000 | 0.9986 | 3.07 |
| ticket_export | highprob_ask75 | drop_top_5pct | REJECT | 461 | 383/78 | 0.8308 | -0.0457 | -2.79 | 1853 | -0.0100 | -1.14 | 1.0000 | 0.9986 | 0.10 |
| ticket_export | highprob_ask75 | drop_top_10pct | REJECT | 446 | 372/74 | 0.8341 | -0.0446 | -2.62 | 1817 | -0.0095 | -1.08 | 1.0000 | 0.9986 | 0.37 |
| ticket_export | highprob_ask75 | drop_top_15pct | REJECT | 418 | 349/69 | 0.8349 | -0.0482 | -2.52 | 1751 | -0.0120 | -1.36 | 1.0000 | 0.9986 | 0.48 |
| ticket_export | highprob_ask75 | drop_top_20pct | REJECT | 392 | 333/59 | 0.8495 | -0.0380 | -2.14 | 1700 | -0.0093 | -1.11 | 1.0000 | 0.9986 | 1.19 |
| ticket_export | highprob_ask75 | drop_top_30pct | REJECT | 322 | 283/39 | 0.8789 | -0.0228 | -1.66 | 1579 | -0.0067 | -0.75 | 1.0000 | 0.9986 | 2.34 |
| ticket_export | highprob_ask75 | drop_top_40pct | REJECT | 265 | 233/32 | 0.8792 | -0.0353 | -2.07 | 1414 | -0.0040 | -0.42 | 1.0000 | 0.9986 | 3.10 |
| ticket_export | protected_or_ask85 | drop_top_5pct | REJECT | 283 | 245/38 | 0.8657 | -0.0451 | -5.56 | 1241 | 0.0028 | 0.36 | 1.0000 | 0.9986 | 0.39 |
| ticket_export | protected_or_ask85 | drop_top_10pct | REJECT | 269 | 237/32 | 0.8810 | -0.0335 | -2.84 | 1241 | 0.0028 | 0.36 | 1.0000 | 0.9986 | 0.70 |
| ticket_export | protected_or_ask85 | drop_top_15pct | REJECT | 253 | 224/29 | 0.8854 | -0.0327 | -1.78 | 1205 | 0.0044 | 0.57 | 1.0000 | 0.9986 | 1.00 |
| ticket_export | protected_or_ask85 | drop_top_20pct | REJECT | 242 | 215/27 | 0.8884 | -0.0318 | -2.42 | 1172 | 0.0061 | 0.75 | 1.0000 | 0.9986 | 1.30 |
| ticket_export | protected_or_ask85 | drop_top_30pct | REJECT | 207 | 187/20 | 0.9034 | -0.0252 | -5.92 | 1076 | 0.0073 | 0.79 | 1.0000 | 0.9986 | 2.02 |
| ticket_export | protected_or_ask85 | drop_top_40pct | REJECT | 183 | 165/18 | 0.9016 | -0.0335 | -8.27 | 930 | 0.0041 | 0.47 | 1.0000 | 0.9986 | 2.21 |
| ticket_export | protected | drop_top_5pct | REJECT | 210 | 178/32 | 0.8476 | -0.0594 | -2.81 | 16 | -0.1241 | -1.35 | 1.0000 | 0.9986 | 0.81 |
| ticket_export | protected | drop_top_10pct | REJECT | 199 | 170/29 | 0.8543 | -0.0574 | -2.48 | 16 | -0.1241 | -1.35 | 1.0000 | 0.9986 | 1.39 |
| ticket_export | protected | drop_top_15pct | REJECT | 189 | 161/28 | 0.8519 | -0.0641 | -2.86 | 16 | -0.1241 | -1.35 | 1.0000 | 0.9986 | 1.13 |
| ticket_export | protected | drop_top_20pct | REJECT | 183 | 158/25 | 0.8634 | -0.0552 | -3.00 | 16 | -0.1241 | -1.35 | 1.0000 | 0.9986 | 2.17 |
| ticket_export | protected | drop_top_30pct | REJECT | 171 | 150/21 | 0.8772 | -0.0468 | -18.93 | 15 | -0.0802 | -0.93 | 1.0000 | 0.9986 | 3.83 |
| ticket_export | protected | drop_top_40pct | REJECT | 153 | 135/18 | 0.8824 | -0.0490 | -4.88 | 13 | -0.1091 | -1.21 | 1.0000 | 0.9986 | 4.09 |

runtime_secs: 536.6
