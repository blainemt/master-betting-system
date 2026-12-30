# FBQ-953: Ticket-level custom losses vs leg-level loss on correlated-parlay failure

**Verdict: NO EDGE** | EDGE=False | DEPLOYABLE_FIX=False | confidence: high against any executable parlay ROI edge (no archived executable combo RFQ ask; same-game products of single-leg prices are diagnostic only).

- **Generated:** 2026-12-29 (research only; no bets, no API calls, no SQLite, no DB writes, no git push).
- **Strongest counterargument first:** The market may already price same-game correlation, and fees plus spread exceed any remaining residual advantage; moreover no executable same-game parlay quote is archived, so any ticket ROI here is a single-leg-price diagnostic, not a tradable edge. All fee-adjusted executable single-leg ROI cells at real Dec-2026 Kalshi asks fail the gate.

## 1. Preregistered primary test and data

- Preregistered before scoring in `fbq953_preregistration.json`: primary contrast is H2 (train 2023-24..2024-25 -> test 2025-26, NBA+NHL pooled) ticket Brier delta **TICKET_ASYM minus LEG_FOCAL** (negative = ticket asymmetric missed-tail loss better), both directions reported, game- and ET-date-clustered 95% bootstrap CIs, global BH/Holm.

- Historical leg/ticket panel: legs=74753 tickets=36357 games=1654 ET dates=529; ticket strata={'cross_team': 13160, 'same_player': 10092, 'same_team': 13105}; by season={'2023': 11284, '2024': 11952, '2025': 11585, '2026': 1536}.
- F3 Dec-2026 panel (FBQ-945 derived from full quote_time_log + results.jsonl; independent read-only raw audit: tickers=34828, quote_rows=1480755, ET dates=23): legs=37437 tickets=6509 games=565 ET dates=20; Design B fold ticket counts={'0': 1520, '1': 2289, '2': 1080, '3': 1620}; NBA/NHL box feature match frac=0.895.
- Ticket builder (frozen): same-game K=2 tickets from modal main real-vig consensus legs (books>=2, overround>1.02; DNP/void excluded), over/yes side, strata same_player/same_team/cross_team with per-game cap 8; ticket outcome = both legs hit; whole games stay in one fold.

## 2. Models and losses

- Residual over market logit: `p_i=sigmoid(logit(market_p_i)+theta0+theta.x_i)`; ticket joint `J_t=prod_i p_i` (independent product of adjusted leg probabilities) and `P_t=sigmoid(logit(J_t)+phi.q_t)` with `q=['q_same_player', 'q_same_team', 'q_same_market']`; L2=1.0; train-fold standardisation only.
- Pre-registered features: `['f_stat_trend3_10', 'f_stat_vol8', 'f_team_totvol5', 'f_min_cv5', 'f_rest']` (same as FBQ-928). New discovery candidates: `['cand_stat_cv8', 'cand_vig']` (trailing 8-game stat CV; real-vig consensus vig).
- Losses: LEG_BCE (leg log loss), LEG_FOCAL (leg focal gamma=2.0), TICKET_FOCAL gamma=2.0, TICKET_ASYM (BCE + 4.0*(1-y)*max(P-0.5,0)^2), TICKET_EV_KELLY (log-wealth Kelly, cost=prod(leg price+exact ceil fee), fmax=0.25, kappa=25.0). Each ticket arm also gets a price-matched placebo (training ticket outcomes permuted within ET-date x market-joint-quintile).

## 3. Primary test result (H2, pooled NBA+NHL tickets)

- **TICKET_ASYM vs LEG_FOCAL ticket Brier:** delta=-0.000037 (game CI [-0.000061, -0.000012], date CI [-0.000063, -0.000012]), p=0.0046, BH q=0.0437, Holm=1.0000, n=11585.

## 4. Fold-level ticket and leg proper scores

| fold | panel | arm | n_test_legs | n_test_tickets | test_games | test_dates | ticket_brier | ticket_logloss | leg_brier | leg_logloss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H1 | ALL | LEG_BCE | 25271 | 11952 | 532 | 174 | 0.17525 | 0.53400 | 0.24482 | 0.68260 |
| H1 | ALL | LEG_FOCAL | 25271 | 11952 | 532 | 174 | 0.17526 | 0.53404 | 0.24487 | 0.68272 |
| H1 | ALL | TICKET_FOCAL | 25271 | 11952 | 532 | 174 | 0.17807 | 0.54116 | 0.24733 | 0.68772 |
| H1 | ALL | TICKET_ASYM | 25271 | 11952 | 532 | 174 | 0.17526 | 0.53402 | 0.24492 | 0.68281 |
| H1 | ALL | TICKET_EV_KELLY | 25271 | 11952 | 532 | 174 | 0.17529 | 0.53415 | 0.24473 | 0.68242 |
| H2 | ALL | LEG_BCE | 23940 | 11585 | 520 | 172 | 0.17417 | 0.53144 | 0.24542 | 0.68389 |
| H2 | ALL | LEG_FOCAL | 23940 | 11585 | 520 | 172 | 0.17423 | 0.53161 | 0.24552 | 0.68410 |
| H2 | ALL | TICKET_FOCAL | 23940 | 11585 | 520 | 172 | 0.17745 | 0.53986 | 0.24828 | 0.68974 |
| H2 | ALL | TICKET_ASYM | 23940 | 11585 | 520 | 172 | 0.17419 | 0.53150 | 0.24551 | 0.68408 |
| H2 | ALL | TICKET_EV_KELLY | 23940 | 11585 | 520 | 172 | 0.17409 | 0.53123 | 0.24523 | 0.68349 |
| H3_NHL | NHL | LEG_BCE | 1888 | 1536 | 96 | 14 | 0.15776 | 0.48946 | 0.23108 | 0.65425 |
| H3_NHL | NHL | LEG_FOCAL | 1888 | 1536 | 96 | 14 | 0.15767 | 0.48932 | 0.23121 | 0.65455 |
| H3_NHL | NHL | TICKET_FOCAL | 1888 | 1536 | 96 | 14 | 0.15939 | 0.49540 | 0.23330 | 0.65896 |
| H3_NHL | NHL | TICKET_ASYM | 1888 | 1536 | 96 | 14 | 0.15767 | 0.48924 | 0.23123 | 0.65458 |
| H3_NHL | NHL | TICKET_EV_KELLY | 1888 | 1536 | 96 | 14 | 0.15832 | 0.49075 | 0.23091 | 0.65386 |
| F3_fold1 | F3 | LEG_BCE | 12100 | 2289 | 214 | 7 | 0.08714 | 0.30394 | 0.14019 | 0.44382 |
| F3_fold1 | F3 | LEG_FOCAL | 12100 | 2289 | 214 | 7 | 0.08710 | 0.30368 | 0.14018 | 0.44384 |
| F3_fold1 | F3 | TICKET_FOCAL | 12100 | 2289 | 214 | 7 | 0.08653 | 0.30062 | 0.14032 | 0.44432 |
| F3_fold1 | F3 | TICKET_ASYM | 12100 | 2289 | 214 | 7 | 0.08701 | 0.30320 | 0.14018 | 0.44383 |
| F3_fold1 | F3 | TICKET_EV_KELLY | 12100 | 2289 | 214 | 7 | 0.08761 | 0.30642 | 0.14025 | 0.44395 |
| F3_fold2 | F3 | LEG_BCE | 7324 | 1080 | 86 | 3 | 0.09584 | 0.32679 | 0.13612 | 0.43593 |
| F3_fold2 | F3 | LEG_FOCAL | 7324 | 1080 | 86 | 3 | 0.09582 | 0.32685 | 0.13622 | 0.43617 |
| F3_fold2 | F3 | TICKET_FOCAL | 7324 | 1080 | 86 | 3 | 0.09480 | 0.32357 | 0.13640 | 0.43671 |
| F3_fold2 | F3 | TICKET_ASYM | 7324 | 1080 | 86 | 3 | 0.09554 | 0.32584 | 0.13617 | 0.43604 |
| F3_fold2 | F3 | TICKET_EV_KELLY | 7324 | 1080 | 86 | 3 | 0.09646 | 0.32886 | 0.13616 | 0.43606 |
| F3_fold3 | F3 | LEG_BCE | 10502 | 1620 | 121 | 6 | 0.09015 | 0.30638 | 0.13393 | 0.42776 |
| F3_fold3 | F3 | LEG_FOCAL | 10502 | 1620 | 121 | 6 | 0.09010 | 0.30623 | 0.13388 | 0.42765 |
| F3_fold3 | F3 | TICKET_FOCAL | 10502 | 1620 | 121 | 6 | 0.08994 | 0.30496 | 0.13400 | 0.42802 |
| F3_fold3 | F3 | TICKET_ASYM | 10502 | 1620 | 121 | 6 | 0.09004 | 0.30577 | 0.13391 | 0.42770 |
| F3_fold3 | F3 | TICKET_EV_KELLY | 10502 | 1620 | 121 | 6 | 0.09038 | 0.30753 | 0.13402 | 0.42801 |

## 5. Contrasts vs unchanged market baseline and leg baselines

| family | fold | panel | model | baseline | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n | n_dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ticket_vs_mkt | H1 | ALL | LEG_BCE | MKT_IND | brier | -0.000043 | -0.000128 | -0.000128 | 0.311481 | 0.571049 | 1.000000 | 11952 | 174 |
| leg_vs_market | H1 | ALL | LEG_BCE | B1_MARKET | brier | -0.000089 | -0.000145 | -0.000141 | 0.001862 | 0.022187 | 0.489664 | 25271 | 174 |
| ticket_vs_legfocal | H1 | ALL | LEG_BCE | LEG_FOCAL | brier | -0.000019 | -0.000079 | -0.000074 | 0.527047 | 0.712054 | 1.000000 | 11952 | 174 |
| ticket_vs_mkt | H1 | ALL | LEG_BCE | MKT_IND | logloss | -0.000105 | -0.000349 | -0.000332 | 0.373246 | 0.618444 | 1.000000 | 11952 | 174 |
| leg_vs_market | H1 | ALL | LEG_BCE | B1_MARKET | logloss | -0.000182 | -0.000296 | -0.000288 | 0.001673 | 0.020808 | 0.441766 | 25271 | 174 |
| ticket_vs_legfocal | H1 | ALL | LEG_BCE | LEG_FOCAL | logloss | -0.000043 | -0.000208 | -0.000195 | 0.607713 | 0.765873 | 1.000000 | 11952 | 174 |
| ticket_vs_mkt | H1 | ALL | LEG_FOCAL | MKT_IND | brier | -0.000024 | -0.000053 | -0.000056 | 0.097720 | 0.291123 | 1.000000 | 11952 | 174 |
| leg_vs_market | H1 | ALL | LEG_FOCAL | B1_MARKET | brier | -0.000033 | -0.000055 | -0.000056 | 0.004736 | 0.043691 | 1.000000 | 25271 | 174 |
| ticket_vs_legbce | H1 | ALL | LEG_FOCAL | LEG_BCE | brier | 0.000019 | -0.000042 | -0.000044 | 0.527047 | 0.712054 | 1.000000 | 11952 | 174 |
| ticket_vs_mkt | H1 | ALL | LEG_FOCAL | MKT_IND | logloss | -0.000063 | -0.000139 | -0.000151 | 0.116591 | 0.317571 | 1.000000 | 11952 | 174 |
| leg_vs_market | H1 | ALL | LEG_FOCAL | B1_MARKET | logloss | -0.000067 | -0.000112 | -0.000114 | 0.004266 | 0.042068 | 1.000000 | 25271 | 174 |
| ticket_vs_legbce | H1 | ALL | LEG_FOCAL | LEG_BCE | logloss | 0.000043 | -0.000132 | -0.000127 | 0.607713 | 0.765873 | 1.000000 | 11952 | 174 |
| ticket_vs_mkt | H1 | ALL | TICKET_FOCAL | MKT_IND | brier | 0.002779 | 0.001764 | 0.001733 | 0.000000 | 0.000001 | 0.000010 | 11952 | 174 |
| leg_vs_market | H1 | ALL | TICKET_FOCAL | B1_MARKET | brier | 0.002420 | 0.001951 | 0.001955 | 0.000000 | 0.000000 | 0.000000 | 25271 | 174 |
| ticket_vs_legbce | H1 | ALL | TICKET_FOCAL | LEG_BCE | brier | 0.002823 | 0.001736 | 0.001697 | 0.000000 | 0.000005 | 0.000065 | 11952 | 174 |
| ticket_vs_legfocal | H1 | ALL | TICKET_FOCAL | LEG_FOCAL | brier | 0.002804 | 0.001777 | 0.001741 | 0.000000 | 0.000001 | 0.000016 | 11952 | 174 |
| ticket_vs_mkt | H1 | ALL | TICKET_FOCAL | MKT_IND | logloss | 0.007053 | 0.004440 | 0.004192 | 0.000000 | 0.000002 | 0.000024 | 11952 | 174 |
| leg_vs_market | H1 | ALL | TICKET_FOCAL | B1_MARKET | logloss | 0.004932 | 0.003994 | 0.003978 | 0.000000 | 0.000000 | 0.000000 | 25271 | 174 |
| ticket_vs_legbce | H1 | ALL | TICKET_FOCAL | LEG_BCE | logloss | 0.007158 | 0.004287 | 0.004066 | 0.000001 | 0.000010 | 0.000159 | 11952 | 174 |
| ticket_vs_legfocal | H1 | ALL | TICKET_FOCAL | LEG_FOCAL | logloss | 0.007116 | 0.004430 | 0.004189 | 0.000000 | 0.000003 | 0.000038 | 11952 | 174 |
| ticket_vs_mkt | H1 | ALL | TICKET_ASYM | MKT_IND | brier | -0.000031 | -0.000062 | -0.000062 | 0.059827 | 0.222214 | 1.000000 | 11952 | 174 |
| leg_vs_market | H1 | ALL | TICKET_ASYM | B1_MARKET | brier | 0.000013 | -0.000015 | -0.000010 | 0.315766 | 0.571576 | 1.000000 | 25271 | 174 |
| ticket_vs_legbce | H1 | ALL | TICKET_ASYM | LEG_BCE | brier | 0.000012 | -0.000068 | -0.000070 | 0.764471 | 0.860783 | 1.000000 | 11952 | 174 |
| ticket_vs_legfocal | H1 | ALL | TICKET_ASYM | LEG_FOCAL | brier | -0.000007 | -0.000046 | -0.000043 | 0.717214 | 0.841373 | 1.000000 | 11952 | 174 |
| ticket_vs_mkt | H1 | ALL | TICKET_ASYM | MKT_IND | logloss | -0.000079 | -0.000167 | -0.000170 | 0.084558 | 0.257272 | 1.000000 | 11952 | 174 |
| leg_vs_market | H1 | ALL | TICKET_ASYM | B1_MARKET | logloss | 0.000027 | -0.000031 | -0.000019 | 0.314519 | 0.571576 | 1.000000 | 25271 | 174 |
| ticket_vs_legbce | H1 | ALL | TICKET_ASYM | LEG_BCE | logloss | 0.000026 | -0.000192 | -0.000210 | 0.814481 | 0.882355 | 1.000000 | 11952 | 174 |
| ticket_vs_legfocal | H1 | ALL | TICKET_ASYM | LEG_FOCAL | logloss | -0.000017 | -0.000115 | -0.000113 | 0.746125 | 0.848199 | 1.000000 | 11952 | 174 |
| ticket_vs_mkt | H1 | ALL | TICKET_EV_KELLY | MKT_IND | brier | -0.000002 | -0.000314 | -0.000306 | 0.989480 | 0.992952 | 1.000000 | 11952 | 174 |
| leg_vs_market | H1 | ALL | TICKET_EV_KELLY | B1_MARKET | brier | -0.000178 | -0.000341 | -0.000324 | 0.035326 | 0.162955 | 1.000000 | 25271 | 174 |
| ticket_vs_legbce | H1 | ALL | TICKET_EV_KELLY | LEG_BCE | brier | 0.000041 | -0.000191 | -0.000175 | 0.739259 | 0.848199 | 1.000000 | 11952 | 174 |
| ticket_vs_legfocal | H1 | ALL | TICKET_EV_KELLY | LEG_FOCAL | brier | 0.000022 | -0.000261 | -0.000253 | 0.883533 | 0.908958 | 1.000000 | 11952 | 174 |
| ticket_vs_mkt | H1 | ALL | TICKET_EV_KELLY | MKT_IND | logloss | 0.000052 | -0.000851 | -0.000773 | 0.911881 | 0.931422 | 1.000000 | 11952 | 174 |
| leg_vs_market | H1 | ALL | TICKET_EV_KELLY | B1_MARKET | logloss | -0.000368 | -0.000691 | -0.000668 | 0.033294 | 0.156100 | 1.000000 | 25271 | 174 |
| ticket_vs_legbce | H1 | ALL | TICKET_EV_KELLY | LEG_BCE | logloss | 0.000157 | -0.000522 | -0.000454 | 0.658209 | 0.790957 | 1.000000 | 11952 | 174 |
| ticket_vs_legfocal | H1 | ALL | TICKET_EV_KELLY | LEG_FOCAL | logloss | 0.000114 | -0.000713 | -0.000634 | 0.793108 | 0.865759 | 1.000000 | 11952 | 174 |
| arm_vs_placebo | H1 | ALL | TICKET_FOCAL | TICKET_FOCAL_PLACEBO | brier | -0.000049 | -0.000084 | -0.000089 | 0.008853 | 0.066634 | 1.000000 | 11952 | 174 |
| arm_vs_placebo | H1 | ALL | TICKET_FOCAL | TICKET_FOCAL_PLACEBO | logloss | -0.000120 | -0.000209 | -0.000221 | 0.010129 | 0.072781 | 1.000000 | 11952 | 174 |
| arm_vs_placebo | H1 | ALL | TICKET_ASYM | TICKET_ASYM_PLACEBO | brier | -0.000021 | -0.000059 | -0.000055 | 0.263789 | 0.535061 | 1.000000 | 11952 | 174 |
| arm_vs_placebo | H1 | ALL | TICKET_ASYM | TICKET_ASYM_PLACEBO | logloss | -0.000055 | -0.000159 | -0.000154 | 0.297031 | 0.555055 | 1.000000 | 11952 | 174 |
| arm_vs_placebo | H1 | ALL | TICKET_EV_KELLY | TICKET_EV_KELLY_PLACEBO | brier | -0.000005 | -0.000033 | -0.000032 | 0.747364 | 0.848199 | 1.000000 | 11952 | 174 |
| arm_vs_placebo | H1 | ALL | TICKET_EV_KELLY | TICKET_EV_KELLY_PLACEBO | logloss | -0.000008 | -0.000089 | -0.000089 | 0.852763 | 0.901225 | 1.000000 | 11952 | 174 |
| candidate_discovery | H1 | ALL | LEG_BCE+cand_stat_cv8 | LEG_BCE_BASE | brier | -0.000009 | -0.000017 | -0.000017 | 0.067784 | 0.245014 | 1.000000 | 11952 | 174 |
| candidate_discovery | H1 | ALL | LEG_BCE+cand_stat_cv8 | LEG_BCE_BASE | brier | -0.000005 | -0.000011 | -0.000012 | 0.143330 | 0.369301 | 1.000000 | 25271 | 174 |
| candidate_discovery | H1 | ALL | LEG_BCE+cand_stat_cv8 | LEG_BCE_BASE | logloss | -0.000024 | -0.000050 | -0.000049 | 0.088414 | 0.266171 | 1.000000 | 11952 | 174 |
| candidate_discovery | H1 | ALL | LEG_BCE+cand_stat_cv8 | LEG_BCE_BASE | logloss | -0.000010 | -0.000022 | -0.000025 | 0.172378 | 0.421369 | 1.000000 | 25271 | 174 |
| candidate_discovery | H1 | ALL | LEG_BCE+cand_vig | LEG_BCE_BASE | brier | 0.000000 | -0.000000 | -0.000000 | 0.404932 | 0.619308 | 1.000000 | 11952 | 174 |
| candidate_discovery | H1 | ALL | LEG_BCE+cand_vig | LEG_BCE_BASE | brier | 0.000000 | -0.000000 | -0.000000 | 0.645382 | 0.788801 | 1.000000 | 25271 | 174 |
| candidate_discovery | H1 | ALL | LEG_BCE+cand_vig | LEG_BCE_BASE | logloss | 0.000000 | -0.000000 | -0.000000 | 0.409572 | 0.623072 | 1.000000 | 11952 | 174 |
| candidate_discovery | H1 | ALL | LEG_BCE+cand_vig | LEG_BCE_BASE | logloss | 0.000000 | -0.000000 | -0.000000 | 0.642089 | 0.788143 | 1.000000 | 25271 | 174 |
| ticket_vs_mkt | H2 | ALL | LEG_BCE | MKT_IND | brier | -0.000069 | -0.000138 | -0.000130 | 0.046579 | 0.182664 | 1.000000 | 11585 | 172 |
| leg_vs_market | H2 | ALL | LEG_BCE | B1_MARKET | brier | -0.000118 | -0.000165 | -0.000170 | 0.000003 | 0.000050 | 0.000838 | 23940 | 172 |
| ticket_vs_legfocal | H2 | ALL | LEG_BCE | LEG_FOCAL | brier | -0.000061 | -0.000120 | -0.000113 | 0.031005 | 0.150473 | 1.000000 | 11585 | 172 |
| ticket_vs_mkt | H2 | ALL | LEG_BCE | MKT_IND | logloss | -0.000192 | -0.000379 | -0.000358 | 0.043765 | 0.182664 | 1.000000 | 11585 | 172 |
| leg_vs_market | H2 | ALL | LEG_BCE | B1_MARKET | logloss | -0.000242 | -0.000338 | -0.000348 | 0.000003 | 0.000045 | 0.000723 | 23940 | 172 |
| ticket_vs_legfocal | H2 | ALL | LEG_BCE | LEG_FOCAL | logloss | -0.000168 | -0.000330 | -0.000305 | 0.031568 | 0.150473 | 1.000000 | 11585 | 172 |
| ticket_vs_mkt | H2 | ALL | LEG_FOCAL | MKT_IND | brier | -0.000008 | -0.000025 | -0.000028 | 0.430113 | 0.637369 | 1.000000 | 11585 | 172 |
| leg_vs_market | H2 | ALL | LEG_FOCAL | B1_MARKET | brier | -0.000018 | -0.000033 | -0.000037 | 0.044721 | 0.182664 | 1.000000 | 23940 | 172 |
| ticket_vs_legbce | H2 | ALL | LEG_FOCAL | LEG_BCE | brier | 0.000061 | 0.000003 | 0.000005 | 0.031005 | 0.150473 | 1.000000 | 11585 | 172 |
| ticket_vs_mkt | H2 | ALL | LEG_FOCAL | MKT_IND | logloss | -0.000024 | -0.000072 | -0.000076 | 0.385612 | 0.618444 | 1.000000 | 11585 | 172 |
| leg_vs_market | H2 | ALL | LEG_FOCAL | B1_MARKET | logloss | -0.000037 | -0.000066 | -0.000074 | 0.045708 | 0.182664 | 1.000000 | 23940 | 172 |
| ticket_vs_legbce | H2 | ALL | LEG_FOCAL | LEG_BCE | logloss | 0.000168 | 0.000008 | 0.000020 | 0.031568 | 0.150473 | 1.000000 | 11585 | 172 |
| ticket_vs_mkt | H2 | ALL | TICKET_FOCAL | MKT_IND | brier | 0.003214 | 0.002259 | 0.002346 | 0.000000 | 0.000000 | 0.000000 | 11585 | 172 |
| leg_vs_market | H2 | ALL | TICKET_FOCAL | B1_MARKET | brier | 0.002742 | 0.002268 | 0.002209 | 0.000000 | 0.000000 | 0.000000 | 23940 | 172 |
| ticket_vs_legbce | H2 | ALL | TICKET_FOCAL | LEG_BCE | brier | 0.003283 | 0.002257 | 0.002363 | 0.000000 | 0.000000 | 0.000000 | 11585 | 172 |
| ticket_vs_legfocal | H2 | ALL | TICKET_FOCAL | LEG_FOCAL | brier | 0.003222 | 0.002254 | 0.002354 | 0.000000 | 0.000000 | 0.000000 | 11585 | 172 |
| ticket_vs_mkt | H2 | ALL | TICKET_FOCAL | MKT_IND | logloss | 0.008235 | 0.005773 | 0.005981 | 0.000000 | 0.000000 | 0.000000 | 11585 | 172 |
| leg_vs_market | H2 | ALL | TICKET_FOCAL | B1_MARKET | logloss | 0.005604 | 0.004642 | 0.004515 | 0.000000 | 0.000000 | 0.000000 | 23940 | 172 |
| ticket_vs_legbce | H2 | ALL | TICKET_FOCAL | LEG_BCE | logloss | 0.008427 | 0.005785 | 0.006108 | 0.000000 | 0.000000 | 0.000000 | 11585 | 172 |
| ticket_vs_legfocal | H2 | ALL | TICKET_FOCAL | LEG_FOCAL | logloss | 0.008259 | 0.005768 | 0.006053 | 0.000000 | 0.000000 | 0.000000 | 11585 | 172 |
| ticket_vs_mkt | H2 | ALL | TICKET_ASYM | MKT_IND | brier | -0.000045 | -0.000082 | -0.000082 | 0.020952 | 0.119846 | 1.000000 | 11585 | 172 |
| leg_vs_market | H2 | ALL | TICKET_ASYM | B1_MARKET | brier | -0.000026 | -0.000052 | -0.000056 | 0.106819 | 0.301457 | 1.000000 | 23940 | 172 |
| ticket_vs_legbce | H2 | ALL | TICKET_ASYM | LEG_BCE | brier | 0.000024 | -0.000028 | -0.000023 | 0.345525 | 0.613790 | 1.000000 | 11585 | 172 |
| ticket_vs_legfocal | H2 | ALL | TICKET_ASYM | LEG_FOCAL | brier | -0.000037 | -0.000061 | -0.000063 | 0.004583 | 0.043691 | 1.000000 | 11585 | 172 |
| ticket_vs_mkt | H2 | ALL | TICKET_ASYM | MKT_IND | logloss | -0.000129 | -0.000229 | -0.000229 | 0.015212 | 0.096683 | 1.000000 | 11585 | 172 |
| leg_vs_market | H2 | ALL | TICKET_ASYM | B1_MARKET | logloss | -0.000052 | -0.000105 | -0.000113 | 0.109621 | 0.301457 | 1.000000 | 23940 | 172 |
| ticket_vs_legbce | H2 | ALL | TICKET_ASYM | LEG_BCE | logloss | 0.000064 | -0.000074 | -0.000072 | 0.369470 | 0.618444 | 1.000000 | 11585 | 172 |
| ticket_vs_legfocal | H2 | ALL | TICKET_ASYM | LEG_FOCAL | logloss | -0.000105 | -0.000168 | -0.000176 | 0.003162 | 0.033498 | 0.822227 | 11585 | 172 |
| ticket_vs_mkt | H2 | ALL | TICKET_EV_KELLY | MKT_IND | brier | -0.000148 | -0.000476 | -0.000447 | 0.352360 | 0.618444 | 1.000000 | 11585 | 172 |
| leg_vs_market | H2 | ALL | TICKET_EV_KELLY | B1_MARKET | brier | -0.000313 | -0.000479 | -0.000496 | 0.000619 | 0.008428 | 0.164605 | 23940 | 172 |
| ticket_vs_legbce | H2 | ALL | TICKET_EV_KELLY | LEG_BCE | brier | -0.000079 | -0.000349 | -0.000303 | 0.532796 | 0.712054 | 1.000000 | 11585 | 172 |
| ticket_vs_legfocal | H2 | ALL | TICKET_EV_KELLY | LEG_FOCAL | brier | -0.000140 | -0.000467 | -0.000413 | 0.364784 | 0.618444 | 1.000000 | 11585 | 172 |
| ticket_vs_mkt | H2 | ALL | TICKET_EV_KELLY | MKT_IND | logloss | -0.000404 | -0.001365 | -0.001204 | 0.368223 | 0.618444 | 1.000000 | 11585 | 172 |
| leg_vs_market | H2 | ALL | TICKET_EV_KELLY | B1_MARKET | logloss | -0.000645 | -0.000987 | -0.001016 | 0.000547 | 0.007827 | 0.146137 | 23940 | 172 |
| ticket_vs_legbce | H2 | ALL | TICKET_EV_KELLY | LEG_BCE | logloss | -0.000212 | -0.000993 | -0.000851 | 0.556857 | 0.723963 | 1.000000 | 11585 | 172 |
| ticket_vs_legfocal | H2 | ALL | TICKET_EV_KELLY | LEG_FOCAL | logloss | -0.000380 | -0.001311 | -0.001159 | 0.384381 | 0.618444 | 1.000000 | 11585 | 172 |
| arm_vs_placebo | H2 | ALL | TICKET_FOCAL | TICKET_FOCAL_PLACEBO | brier | -0.000026 | -0.000044 | -0.000045 | 0.010710 | 0.072931 | 1.000000 | 11585 | 172 |
| arm_vs_placebo | H2 | ALL | TICKET_FOCAL | TICKET_FOCAL_PLACEBO | logloss | -0.000066 | -0.000111 | -0.000115 | 0.008819 | 0.066634 | 1.000000 | 11585 | 172 |
| arm_vs_placebo | H2 | ALL | TICKET_ASYM | TICKET_ASYM_PLACEBO | brier | -0.000011 | -0.000040 | -0.000040 | 0.480622 | 0.673813 | 1.000000 | 11585 | 172 |
| arm_vs_placebo | H2 | ALL | TICKET_ASYM | TICKET_ASYM_PLACEBO | logloss | -0.000035 | -0.000112 | -0.000113 | 0.421317 | 0.627586 | 1.000000 | 11585 | 172 |
| arm_vs_placebo | H2 | ALL | TICKET_EV_KELLY | TICKET_EV_KELLY_PLACEBO | brier | -0.000010 | -0.000029 | -0.000027 | 0.283211 | 0.549927 | 1.000000 | 11585 | 172 |
| arm_vs_placebo | H2 | ALL | TICKET_EV_KELLY | TICKET_EV_KELLY_PLACEBO | logloss | -0.000032 | -0.000086 | -0.000081 | 0.234541 | 0.496879 | 1.000000 | 11585 | 172 |
| candidate_discovery | H2 | ALL | LEG_BCE+cand_stat_cv8 | LEG_BCE_BASE | brier | -0.000002 | -0.000016 | -0.000017 | 0.832560 | 0.895034 | 1.000000 | 11585 | 172 |
| candidate_discovery | H2 | ALL | LEG_BCE+cand_stat_cv8 | LEG_BCE_BASE | brier | 0.000005 | -0.000005 | -0.000006 | 0.392294 | 0.618444 | 1.000000 | 23940 | 172 |
| candidate_discovery | H2 | ALL | LEG_BCE+cand_stat_cv8 | LEG_BCE_BASE | logloss | -0.000007 | -0.000049 | -0.000053 | 0.746725 | 0.848199 | 1.000000 | 11585 | 172 |
| candidate_discovery | H2 | ALL | LEG_BCE+cand_stat_cv8 | LEG_BCE_BASE | logloss | 0.000010 | -0.000010 | -0.000013 | 0.396132 | 0.618444 | 1.000000 | 23940 | 172 |
| candidate_discovery | H2 | ALL | LEG_BCE+cand_vig | LEG_BCE_BASE | brier | 0.000000 | -0.000003 | -0.000002 | 0.853958 | 0.901225 | 1.000000 | 11585 | 172 |
| candidate_discovery | H2 | ALL | LEG_BCE+cand_vig | LEG_BCE_BASE | brier | 0.000001 | -0.000002 | -0.000001 | 0.399640 | 0.618444 | 1.000000 | 23940 | 172 |
| candidate_discovery | H2 | ALL | LEG_BCE+cand_vig | LEG_BCE_BASE | logloss | 0.000001 | -0.000007 | -0.000006 | 0.770946 | 0.863986 | 1.000000 | 11585 | 172 |
| candidate_discovery | H2 | ALL | LEG_BCE+cand_vig | LEG_BCE_BASE | logloss | 0.000002 | -0.000003 | -0.000003 | 0.418221 | 0.626237 | 1.000000 | 23940 | 172 |
| ticket_vs_mkt | H3_NHL | NHL | LEG_BCE | MKT_IND | brier | 0.000156 | -0.000138 | -0.000013 | 0.320979 | 0.577358 | 1.000000 | 1536 | 14 |
| leg_vs_market | H3_NHL | NHL | LEG_BCE | B1_MARKET | brier | 0.000022 | -0.000220 | -0.000203 | 0.869772 | 0.908958 | 1.000000 | 1888 | 14 |
| ticket_vs_legfocal | H3_NHL | NHL | LEG_BCE | LEG_FOCAL | brier | 0.000097 | -0.000189 | -0.000153 | 0.530422 | 0.712054 | 1.000000 | 1536 | 14 |
| ticket_vs_mkt | H3_NHL | NHL | LEG_BCE | MKT_IND | logloss | 0.000401 | -0.000453 | -0.000060 | 0.369082 | 0.618444 | 1.000000 | 1536 | 14 |
| leg_vs_market | H3_NHL | NHL | LEG_BCE | B1_MARKET | logloss | 0.000046 | -0.000456 | -0.000429 | 0.870452 | 0.908958 | 1.000000 | 1888 | 14 |
| ticket_vs_legfocal | H3_NHL | NHL | LEG_BCE | LEG_FOCAL | logloss | 0.000138 | -0.000812 | -0.000674 | 0.782421 | 0.863986 | 1.000000 | 1536 | 14 |
| ticket_vs_mkt | H3_NHL | NHL | LEG_FOCAL | MKT_IND | brier | 0.000059 | -0.000150 | -0.000186 | 0.609143 | 0.765873 | 1.000000 | 1536 | 14 |
| leg_vs_market | H3_NHL | NHL | LEG_FOCAL | B1_MARKET | brier | 0.000152 | -0.000094 | -0.000063 | 0.258751 | 0.533960 | 1.000000 | 1888 | 14 |
| ticket_vs_legbce | H3_NHL | NHL | LEG_FOCAL | LEG_BCE | brier | -0.000097 | -0.000391 | -0.000385 | 0.530422 | 0.712054 | 1.000000 | 1536 | 14 |
| ticket_vs_mkt | H3_NHL | NHL | LEG_FOCAL | MKT_IND | logloss | 0.000262 | -0.000367 | -0.000486 | 0.443460 | 0.647090 | 1.000000 | 1536 | 14 |
| leg_vs_market | H3_NHL | NHL | LEG_FOCAL | B1_MARKET | logloss | 0.000348 | -0.000184 | -0.000100 | 0.217388 | 0.478253 | 1.000000 | 1888 | 14 |
| ticket_vs_legbce | H3_NHL | NHL | LEG_FOCAL | LEG_BCE | logloss | -0.000138 | -0.001116 | -0.001144 | 0.782421 | 0.863986 | 1.000000 | 1536 | 14 |
| ticket_vs_mkt | H3_NHL | NHL | TICKET_FOCAL | MKT_IND | brier | 0.001785 | -0.001091 | -0.000647 | 0.285738 | 0.549927 | 1.000000 | 1536 | 14 |
| leg_vs_market | H3_NHL | NHL | TICKET_FOCAL | B1_MARKET | brier | 0.002243 | 0.000517 | 0.000937 | 0.016458 | 0.098064 | 1.000000 | 1888 | 14 |
| ticket_vs_legbce | H3_NHL | NHL | TICKET_FOCAL | LEG_BCE | brier | 0.001629 | -0.001439 | -0.001031 | 0.368392 | 0.618444 | 1.000000 | 1536 | 14 |
| ticket_vs_legfocal | H3_NHL | NHL | TICKET_FOCAL | LEG_FOCAL | brier | 0.001726 | -0.001141 | -0.000725 | 0.303430 | 0.559877 | 1.000000 | 1536 | 14 |
| ticket_vs_mkt | H3_NHL | NHL | TICKET_FOCAL | MKT_IND | logloss | 0.006340 | -0.001971 | 0.000008 | 0.164850 | 0.409376 | 1.000000 | 1536 | 14 |
| leg_vs_market | H3_NHL | NHL | TICKET_FOCAL | B1_MARKET | logloss | 0.004752 | 0.001144 | 0.001923 | 0.015706 | 0.097653 | 1.000000 | 1888 | 14 |
| ticket_vs_legbce | H3_NHL | NHL | TICKET_FOCAL | LEG_BCE | logloss | 0.005940 | -0.003014 | -0.001296 | 0.231226 | 0.493513 | 1.000000 | 1536 | 14 |
| ticket_vs_legfocal | H3_NHL | NHL | TICKET_FOCAL | LEG_FOCAL | logloss | 0.006078 | -0.002056 | -0.000137 | 0.178806 | 0.429736 | 1.000000 | 1536 | 14 |
| ticket_vs_mkt | H3_NHL | NHL | TICKET_ASYM | MKT_IND | brier | 0.000066 | -0.000092 | -0.000075 | 0.414008 | 0.625516 | 1.000000 | 1536 | 14 |
| leg_vs_market | H3_NHL | NHL | TICKET_ASYM | B1_MARKET | brier | 0.000174 | -0.000014 | 0.000002 | 0.079240 | 0.251807 | 1.000000 | 1888 | 14 |
| ticket_vs_legbce | H3_NHL | NHL | TICKET_ASYM | LEG_BCE | brier | -0.000090 | -0.000310 | -0.000305 | 0.498473 | 0.685400 | 1.000000 | 1536 | 14 |
| ticket_vs_legfocal | H3_NHL | NHL | TICKET_ASYM | LEG_FOCAL | brier | 0.000008 | -0.000236 | -0.000294 | 0.964285 | 0.971076 | 1.000000 | 1536 | 14 |
| ticket_vs_mkt | H3_NHL | NHL | TICKET_ASYM | MKT_IND | logloss | 0.000186 | -0.000256 | -0.000236 | 0.445886 | 0.647327 | 1.000000 | 1536 | 14 |
| leg_vs_market | H3_NHL | NHL | TICKET_ASYM | B1_MARKET | logloss | 0.000371 | -0.000010 | 0.000011 | 0.073265 | 0.245975 | 1.000000 | 1888 | 14 |
| ticket_vs_legbce | H3_NHL | NHL | TICKET_ASYM | LEG_BCE | logloss | -0.000215 | -0.000811 | -0.000822 | 0.556895 | 0.723963 | 1.000000 | 1536 | 14 |
| ticket_vs_legfocal | H3_NHL | NHL | TICKET_ASYM | LEG_FOCAL | logloss | -0.000077 | -0.000827 | -0.000985 | 0.882463 | 0.908958 | 1.000000 | 1536 | 14 |
| ticket_vs_mkt | H3_NHL | NHL | TICKET_EV_KELLY | MKT_IND | brier | 0.000709 | -0.000291 | 0.000034 | 0.185497 | 0.442100 | 1.000000 | 1536 | 14 |
| leg_vs_market | H3_NHL | NHL | TICKET_EV_KELLY | B1_MARKET | brier | -0.000146 | -0.000750 | -0.000782 | 0.656407 | 0.790957 | 1.000000 | 1888 | 14 |
| ticket_vs_legbce | H3_NHL | NHL | TICKET_EV_KELLY | LEG_BCE | brier | 0.000553 | -0.000193 | 0.000050 | 0.166041 | 0.409376 | 1.000000 | 1536 | 14 |
| ticket_vs_legfocal | H3_NHL | NHL | TICKET_EV_KELLY | LEG_FOCAL | brier | 0.000650 | -0.000353 | -0.000045 | 0.228834 | 0.492080 | 1.000000 | 1536 | 14 |
| ticket_vs_mkt | H3_NHL | NHL | TICKET_EV_KELLY | MKT_IND | logloss | 0.001695 | -0.001343 | -0.000176 | 0.298876 | 0.555055 | 1.000000 | 1536 | 14 |
| leg_vs_market | H3_NHL | NHL | TICKET_EV_KELLY | B1_MARKET | logloss | -0.000342 | -0.001659 | -0.001732 | 0.623678 | 0.772173 | 1.000000 | 1888 | 14 |
| ticket_vs_legbce | H3_NHL | NHL | TICKET_EV_KELLY | LEG_BCE | logloss | 0.001294 | -0.001117 | -0.000256 | 0.298691 | 0.555055 | 1.000000 | 1536 | 14 |
| ticket_vs_legfocal | H3_NHL | NHL | TICKET_EV_KELLY | LEG_FOCAL | logloss | 0.001432 | -0.001836 | -0.000838 | 0.402205 | 0.618444 | 1.000000 | 1536 | 14 |
| arm_vs_placebo | H3_NHL | NHL | TICKET_FOCAL | TICKET_FOCAL_PLACEBO | brier | 0.000026 | -0.000098 | -0.000066 | 0.661122 | 0.791134 | 1.000000 | 1536 | 14 |
| arm_vs_placebo | H3_NHL | NHL | TICKET_FOCAL | TICKET_FOCAL_PLACEBO | logloss | 0.000108 | -0.000201 | -0.000119 | 0.458997 | 0.662995 | 1.000000 | 1536 | 14 |
| arm_vs_placebo | H3_NHL | NHL | TICKET_ASYM | TICKET_ASYM_PLACEBO | brier | -0.000054 | -0.000139 | -0.000132 | 0.199076 | 0.465265 | 1.000000 | 1536 | 14 |
| arm_vs_placebo | H3_NHL | NHL | TICKET_ASYM | TICKET_ASYM_PLACEBO | logloss | -0.000130 | -0.000379 | -0.000359 | 0.284690 | 0.549927 | 1.000000 | 1536 | 14 |
| arm_vs_placebo | H3_NHL | NHL | TICKET_EV_KELLY | TICKET_EV_KELLY_PLACEBO | brier | -0.000035 | -0.000074 | -0.000067 | 0.062994 | 0.230977 | 1.000000 | 1536 | 14 |
| arm_vs_placebo | H3_NHL | NHL | TICKET_EV_KELLY | TICKET_EV_KELLY_PLACEBO | logloss | -0.000101 | -0.000220 | -0.000207 | 0.075411 | 0.245975 | 1.000000 | 1536 | 14 |
| candidate_discovery | H3_NHL | NHL | LEG_BCE+cand_stat_cv8 | LEG_BCE_BASE | brier | 0.000015 | -0.000068 | -0.000065 | 0.728174 | 0.848199 | 1.000000 | 1536 | 14 |
| candidate_discovery | H3_NHL | NHL | LEG_BCE+cand_stat_cv8 | LEG_BCE_BASE | brier | 0.000057 | -0.000044 | -0.000028 | 0.262920 | 0.535061 | 1.000000 | 1888 | 14 |
| candidate_discovery | H3_NHL | NHL | LEG_BCE+cand_stat_cv8 | LEG_BCE_BASE | logloss | 0.000057 | -0.000202 | -0.000238 | 0.672061 | 0.800873 | 1.000000 | 1536 | 14 |
| candidate_discovery | H3_NHL | NHL | LEG_BCE+cand_stat_cv8 | LEG_BCE_BASE | logloss | 0.000129 | -0.000090 | -0.000044 | 0.239787 | 0.504258 | 1.000000 | 1888 | 14 |
| candidate_discovery | H3_NHL | NHL | LEG_BCE+cand_vig | LEG_BCE_BASE | brier | -0.000008 | -0.000052 | -0.000035 | 0.695895 | 0.822422 | 1.000000 | 1536 | 14 |
| candidate_discovery | H3_NHL | NHL | LEG_BCE+cand_vig | LEG_BCE_BASE | brier | 0.000039 | -0.000005 | -0.000006 | 0.109401 | 0.301457 | 1.000000 | 1888 | 14 |
| candidate_discovery | H3_NHL | NHL | LEG_BCE+cand_vig | LEG_BCE_BASE | logloss | -0.000032 | -0.000154 | -0.000106 | 0.610556 | 0.765873 | 1.000000 | 1536 | 14 |
| candidate_discovery | H3_NHL | NHL | LEG_BCE+cand_vig | LEG_BCE_BASE | logloss | 0.000077 | -0.000011 | -0.000014 | 0.127779 | 0.341540 | 1.000000 | 1888 | 14 |
| f3_ticket_vs_mid | F3_fold1 | F3 | LEG_BCE | MID_IND | brier | 0.000024 | -0.000025 | -0.000034 | 0.373502 | 0.618444 | 1.000000 | 2289 | 7 |
| f3_leg_vs_mid | F3_fold1 | F3 | LEG_BCE | KALSHI_MID | brier | 0.000026 | -0.000026 | -0.000032 | 0.401272 | 0.618444 | 1.000000 | 12100 | 7 |
| f3_ticket_vs_mid | F3_fold1 | F3 | LEG_BCE | MID_IND | logloss | 0.000067 | -0.000113 | -0.000114 | 0.476686 | 0.673813 | 1.000000 | 2289 | 7 |
| f3_leg_vs_mid | F3_fold1 | F3 | LEG_BCE | KALSHI_MID | logloss | 0.000086 | -0.000066 | -0.000106 | 0.360152 | 0.618444 | 1.000000 | 12100 | 7 |
| f3_ticket_vs_mid | F3_fold1 | F3 | LEG_FOCAL | MID_IND | brier | -0.000018 | -0.000114 | -0.000088 | 0.738953 | 0.848199 | 1.000000 | 2289 | 7 |
| f3_leg_vs_mid | F3_fold1 | F3 | LEG_FOCAL | KALSHI_MID | brier | 0.000022 | -0.000096 | -0.000149 | 0.746966 | 0.848199 | 1.000000 | 12100 | 7 |
| f3_ticket_vs_legbce | F3_fold1 | F3 | LEG_FOCAL | LEG_BCE | brier | -0.000042 | -0.000148 | -0.000108 | 0.437795 | 0.642099 | 1.000000 | 2289 | 7 |
| f3_ticket_vs_mid | F3_fold1 | F3 | LEG_FOCAL | MID_IND | logloss | -0.000193 | -0.000598 | -0.000644 | 0.377504 | 0.618444 | 1.000000 | 2289 | 7 |
| f3_leg_vs_mid | F3_fold1 | F3 | LEG_FOCAL | KALSHI_MID | logloss | 0.000112 | -0.000247 | -0.000347 | 0.541232 | 0.719965 | 1.000000 | 12100 | 7 |
| f3_ticket_vs_legbce | F3_fold1 | F3 | LEG_FOCAL | LEG_BCE | logloss | -0.000260 | -0.000740 | -0.000715 | 0.276723 | 0.545813 | 1.000000 | 2289 | 7 |
| f3_ticket_vs_mid | F3_fold1 | F3 | TICKET_FOCAL | MID_IND | brier | -0.000587 | -0.001104 | -0.001565 | 0.100287 | 0.292675 | 1.000000 | 2289 | 7 |
| f3_leg_vs_mid | F3_fold1 | F3 | TICKET_FOCAL | KALSHI_MID | brier | 0.000159 | -0.000031 | -0.000160 | 0.200256 | 0.465265 | 1.000000 | 12100 | 7 |
| f3_ticket_vs_legbce | F3_fold1 | F3 | TICKET_FOCAL | LEG_BCE | brier | -0.000611 | -0.001103 | -0.001568 | 0.076545 | 0.245975 | 1.000000 | 2289 | 7 |
| f3_ticket_vs_mid | F3_fold1 | F3 | TICKET_FOCAL | MID_IND | logloss | -0.003248 | -0.005494 | -0.007357 | 0.047028 | 0.182664 | 1.000000 | 2289 | 7 |
| f3_leg_vs_mid | F3_fold1 | F3 | TICKET_FOCAL | KALSHI_MID | logloss | 0.000587 | 0.000066 | -0.000276 | 0.075921 | 0.245975 | 1.000000 | 12100 | 7 |
| f3_ticket_vs_legbce | F3_fold1 | F3 | TICKET_FOCAL | LEG_BCE | logloss | -0.003315 | -0.005567 | -0.007233 | 0.038988 | 0.174229 | 1.000000 | 2289 | 7 |
| f3_ticket_vs_mid | F3_fold1 | F3 | TICKET_ASYM | MID_IND | brier | -0.000105 | -0.000199 | -0.000299 | 0.178008 | 0.429736 | 1.000000 | 2289 | 7 |
| f3_leg_vs_mid | F3_fold1 | F3 | TICKET_ASYM | KALSHI_MID | brier | 0.000022 | -0.000046 | -0.000098 | 0.650497 | 0.790957 | 1.000000 | 12100 | 7 |
| f3_ticket_vs_legbce | F3_fold1 | F3 | TICKET_ASYM | LEG_BCE | brier | -0.000129 | -0.000217 | -0.000277 | 0.040886 | 0.179900 | 1.000000 | 2289 | 7 |
| f3_ticket_vs_mid | F3_fold1 | F3 | TICKET_ASYM | MID_IND | logloss | -0.000673 | -0.001139 | -0.001582 | 0.069393 | 0.245014 | 1.000000 | 2289 | 7 |
| f3_leg_vs_mid | F3_fold1 | F3 | TICKET_ASYM | KALSHI_MID | logloss | 0.000097 | -0.000107 | -0.000237 | 0.478869 | 0.673813 | 1.000000 | 12100 | 7 |
| f3_ticket_vs_legbce | F3_fold1 | F3 | TICKET_ASYM | LEG_BCE | logloss | -0.000740 | -0.001209 | -0.001574 | 0.029733 | 0.150473 | 1.000000 | 2289 | 7 |
| f3_ticket_vs_mid | F3_fold1 | F3 | TICKET_EV_KELLY | MID_IND | brier | 0.000487 | 0.000226 | 0.000263 | 0.007143 | 0.058372 | 1.000000 | 2289 | 7 |
| f3_leg_vs_mid | F3_fold1 | F3 | TICKET_EV_KELLY | KALSHI_MID | brier | 0.000088 | -0.000037 | 0.000019 | 0.147508 | 0.376671 | 1.000000 | 12100 | 7 |
| f3_ticket_vs_legbce | F3_fold1 | F3 | TICKET_EV_KELLY | LEG_BCE | brier | 0.000463 | 0.000192 | 0.000221 | 0.016221 | 0.098064 | 1.000000 | 2289 | 7 |
| f3_ticket_vs_mid | F3_fold1 | F3 | TICKET_EV_KELLY | MID_IND | logloss | 0.002552 | 0.001136 | 0.001321 | 0.004078 | 0.041652 | 1.000000 | 2289 | 7 |
| f3_leg_vs_mid | F3_fold1 | F3 | TICKET_EV_KELLY | KALSHI_MID | logloss | 0.000223 | -0.000143 | 0.000020 | 0.215979 | 0.478253 | 1.000000 | 12100 | 7 |
| f3_ticket_vs_legbce | F3_fold1 | F3 | TICKET_EV_KELLY | LEG_BCE | logloss | 0.002485 | 0.001161 | 0.001245 | 0.006683 | 0.056219 | 1.000000 | 2289 | 7 |
| arm_vs_placebo | F3_fold1 | F3 | TICKET_FOCAL | TICKET_FOCAL_PLACEBO | brier | 0.000079 | 0.000002 | 0.000029 | 0.049274 | 0.185427 | 1.000000 | 2289 | 7 |
| arm_vs_placebo | F3_fold1 | F3 | TICKET_FOCAL | TICKET_FOCAL_PLACEBO | logloss | 0.000344 | -0.000042 | 0.000131 | 0.070249 | 0.245014 | 1.000000 | 2289 | 7 |
| arm_vs_placebo | F3_fold1 | F3 | TICKET_ASYM | TICKET_ASYM_PLACEBO | brier | -0.000013 | -0.000101 | -0.000162 | 0.823424 | 0.888676 | 1.000000 | 2289 | 7 |
| arm_vs_placebo | F3_fold1 | F3 | TICKET_ASYM | TICKET_ASYM_PLACEBO | logloss | -0.000084 | -0.000430 | -0.000513 | 0.655588 | 0.790957 | 1.000000 | 2289 | 7 |
| arm_vs_placebo | F3_fold1 | F3 | TICKET_EV_KELLY | TICKET_EV_KELLY_PLACEBO | brier | 0.000115 | 0.000029 | 0.000048 | 0.013461 | 0.087499 | 1.000000 | 2289 | 7 |
| arm_vs_placebo | F3_fold1 | F3 | TICKET_EV_KELLY | TICKET_EV_KELLY_PLACEBO | logloss | 0.000484 | 0.000160 | 0.000240 | 0.002474 | 0.028307 | 0.648293 | 2289 | 7 |
| f3_ticket_vs_mid | F3_fold2 | F3 | LEG_BCE | MID_IND | brier | 0.000007 | -0.000019 | -0.000029 | 0.785675 | 0.864243 | 1.000000 | 1080 | 3 |
| f3_leg_vs_mid | F3_fold2 | F3 | LEG_BCE | KALSHI_MID | brier | -0.000027 | -0.000076 | -0.000091 | 0.366023 | 0.618444 | 1.000000 | 7324 | 3 |
| f3_ticket_vs_mid | F3_fold2 | F3 | LEG_BCE | MID_IND | logloss | 0.000030 | -0.000068 | -0.000020 | 0.566280 | 0.732833 | 1.000000 | 1080 | 3 |
| f3_leg_vs_mid | F3_fold2 | F3 | LEG_BCE | KALSHI_MID | logloss | -0.000072 | -0.000221 | -0.000243 | 0.365426 | 0.618444 | 1.000000 | 7324 | 3 |
| f3_ticket_vs_mid | F3_fold2 | F3 | LEG_FOCAL | MID_IND | brier | -0.000009 | -0.000116 | -0.000016 | 0.875154 | 0.908958 | 1.000000 | 1080 | 3 |
| f3_leg_vs_mid | F3_fold2 | F3 | LEG_FOCAL | KALSHI_MID | brier | 0.000067 | -0.000082 | -0.000061 | 0.506459 | 0.693049 | 1.000000 | 7324 | 3 |
| f3_ticket_vs_legbce | F3_fold2 | F3 | LEG_FOCAL | LEG_BCE | brier | -0.000016 | -0.000136 | -0.000065 | 0.778798 | 0.863986 | 1.000000 | 1080 | 3 |
| f3_ticket_vs_mid | F3_fold2 | F3 | LEG_FOCAL | MID_IND | logloss | 0.000087 | -0.000297 | -0.000220 | 0.759374 | 0.858422 | 1.000000 | 1080 | 3 |
| f3_leg_vs_mid | F3_fold2 | F3 | LEG_FOCAL | KALSHI_MID | logloss | 0.000165 | -0.000257 | -0.000263 | 0.618300 | 0.768843 | 1.000000 | 7324 | 3 |
| f3_ticket_vs_legbce | F3_fold2 | F3 | LEG_FOCAL | LEG_BCE | logloss | 0.000057 | -0.000322 | -0.000203 | 0.838703 | 0.895034 | 1.000000 | 1080 | 3 |
| f3_ticket_vs_mid | F3_fold2 | F3 | TICKET_FOCAL | MID_IND | brier | -0.001037 | -0.002203 | -0.001226 | 0.047901 | 0.182664 | 1.000000 | 1080 | 3 |
| f3_leg_vs_mid | F3_fold2 | F3 | TICKET_FOCAL | KALSHI_MID | brier | 0.000247 | -0.000033 | 0.000044 | 0.161262 | 0.404570 | 1.000000 | 7324 | 3 |
| f3_ticket_vs_legbce | F3_fold2 | F3 | TICKET_FOCAL | LEG_BCE | brier | -0.001044 | -0.002204 | -0.001298 | 0.046644 | 0.182664 | 1.000000 | 1080 | 3 |
| f3_ticket_vs_mid | F3_fold2 | F3 | TICKET_FOCAL | MID_IND | logloss | -0.003186 | -0.007632 | -0.005110 | 0.102605 | 0.294927 | 1.000000 | 1080 | 3 |
| f3_leg_vs_mid | F3_fold2 | F3 | TICKET_FOCAL | KALSHI_MID | logloss | 0.000710 | -0.000137 | 0.000004 | 0.213372 | 0.476752 | 1.000000 | 7324 | 3 |
| f3_ticket_vs_legbce | F3_fold2 | F3 | TICKET_FOCAL | LEG_BCE | logloss | -0.003216 | -0.007646 | -0.005090 | 0.100149 | 0.292675 | 1.000000 | 1080 | 3 |
| f3_ticket_vs_mid | F3_fold2 | F3 | TICKET_ASYM | MID_IND | brier | -0.000298 | -0.000614 | -0.000304 | 0.036520 | 0.165790 | 1.000000 | 1080 | 3 |
| f3_leg_vs_mid | F3_fold2 | F3 | TICKET_ASYM | KALSHI_MID | brier | 0.000015 | -0.000108 | -0.000060 | 0.845860 | 0.899316 | 1.000000 | 7324 | 3 |
| f3_ticket_vs_legbce | F3_fold2 | F3 | TICKET_ASYM | LEG_BCE | brier | -0.000305 | -0.000626 | -0.000358 | 0.031568 | 0.150473 | 1.000000 | 1080 | 3 |
| f3_ticket_vs_mid | F3_fold2 | F3 | TICKET_ASYM | MID_IND | logloss | -0.000923 | -0.002175 | -0.001491 | 0.081085 | 0.252834 | 1.000000 | 1080 | 3 |
| f3_leg_vs_mid | F3_fold2 | F3 | TICKET_ASYM | KALSHI_MID | logloss | 0.000037 | -0.000340 | -0.000228 | 0.875783 | 0.908958 | 1.000000 | 7324 | 3 |
| f3_ticket_vs_legbce | F3_fold2 | F3 | TICKET_ASYM | LEG_BCE | logloss | -0.000953 | -0.002161 | -0.001471 | 0.071440 | 0.245975 | 1.000000 | 1080 | 3 |
| f3_ticket_vs_mid | F3_fold2 | F3 | TICKET_EV_KELLY | MID_IND | brier | 0.000629 | 0.000142 | 0.000519 | 0.010179 | 0.072781 | 1.000000 | 1080 | 3 |
| f3_leg_vs_mid | F3_fold2 | F3 | TICKET_EV_KELLY | KALSHI_MID | brier | 0.000008 | -0.000088 | -0.000065 | 0.882935 | 0.908958 | 1.000000 | 7324 | 3 |
| f3_ticket_vs_legbce | F3_fold2 | F3 | TICKET_EV_KELLY | LEG_BCE | brier | 0.000622 | 0.000149 | 0.000547 | 0.010673 | 0.072931 | 1.000000 | 1080 | 3 |
| f3_ticket_vs_mid | F3_fold2 | F3 | TICKET_EV_KELLY | MID_IND | logloss | 0.002102 | 0.000249 | 0.001379 | 0.022936 | 0.128624 | 1.000000 | 1080 | 3 |
| f3_leg_vs_mid | F3_fold2 | F3 | TICKET_EV_KELLY | KALSHI_MID | logloss | 0.000052 | -0.000225 | -0.000263 | 0.790452 | 0.865759 | 1.000000 | 7324 | 3 |
| f3_ticket_vs_legbce | F3_fold2 | F3 | TICKET_EV_KELLY | LEG_BCE | logloss | 0.002073 | 0.000207 | 0.001364 | 0.024001 | 0.130074 | 1.000000 | 1080 | 3 |
| arm_vs_placebo | F3_fold2 | F3 | TICKET_FOCAL | TICKET_FOCAL_PLACEBO | brier | 0.000019 | -0.000043 | -0.000032 | 0.732526 | 0.848199 | 1.000000 | 1080 | 3 |
| arm_vs_placebo | F3_fold2 | F3 | TICKET_FOCAL | TICKET_FOCAL_PLACEBO | logloss | 0.000098 | -0.000136 | -0.000058 | 0.402001 | 0.618444 | 1.000000 | 1080 | 3 |
| arm_vs_placebo | F3_fold2 | F3 | TICKET_ASYM | TICKET_ASYM_PLACEBO | brier | -0.000086 | -0.000244 | -0.000183 | 0.212277 | 0.476752 | 1.000000 | 1080 | 3 |
| arm_vs_placebo | F3_fold2 | F3 | TICKET_ASYM | TICKET_ASYM_PLACEBO | logloss | -0.000253 | -0.000752 | -0.000509 | 0.295324 | 0.555055 | 1.000000 | 1080 | 3 |
| arm_vs_placebo | F3_fold2 | F3 | TICKET_EV_KELLY | TICKET_EV_KELLY_PLACEBO | brier | 0.000160 | 0.000055 | 0.000122 | 0.003055 | 0.033498 | 0.797345 | 1080 | 3 |
| arm_vs_placebo | F3_fold2 | F3 | TICKET_EV_KELLY | TICKET_EV_KELLY_PLACEBO | logloss | 0.000577 | 0.000181 | 0.000455 | 0.005558 | 0.049672 | 1.000000 | 1080 | 3 |
| f3_ticket_vs_mid | F3_fold3 | F3 | LEG_BCE | MID_IND | brier | -0.000011 | -0.000038 | -0.000037 | 0.415553 | 0.625516 | 1.000000 | 1620 | 6 |
| f3_leg_vs_mid | F3_fold3 | F3 | LEG_BCE | KALSHI_MID | brier | -0.000001 | -0.000034 | -0.000016 | 0.939503 | 0.952830 | 1.000000 | 10502 | 6 |
| f3_ticket_vs_mid | F3_fold3 | F3 | LEG_BCE | MID_IND | logloss | -0.000009 | -0.000086 | -0.000084 | 0.813452 | 0.882355 | 1.000000 | 1620 | 6 |
| f3_leg_vs_mid | F3_fold3 | F3 | LEG_BCE | KALSHI_MID | logloss | -0.000002 | -0.000113 | -0.000045 | 0.964131 | 0.971076 | 1.000000 | 10502 | 6 |
| f3_ticket_vs_mid | F3_fold3 | F3 | LEG_FOCAL | MID_IND | brier | -0.000059 | -0.000117 | -0.000119 | 0.072259 | 0.245975 | 1.000000 | 1620 | 6 |
| f3_leg_vs_mid | F3_fold3 | F3 | LEG_FOCAL | KALSHI_MID | brier | -0.000049 | -0.000160 | -0.000145 | 0.383327 | 0.618444 | 1.000000 | 10502 | 6 |
| f3_ticket_vs_legbce | F3_fold3 | F3 | LEG_FOCAL | LEG_BCE | brier | -0.000049 | -0.000097 | -0.000105 | 0.143264 | 0.369301 | 1.000000 | 1620 | 6 |
| f3_ticket_vs_mid | F3_fold3 | F3 | LEG_FOCAL | MID_IND | logloss | -0.000153 | -0.000436 | -0.000445 | 0.391300 | 0.618444 | 1.000000 | 1620 | 6 |
| f3_leg_vs_mid | F3_fold3 | F3 | LEG_FOCAL | KALSHI_MID | logloss | -0.000118 | -0.000422 | -0.000422 | 0.495711 | 0.684895 | 1.000000 | 10502 | 6 |
| f3_ticket_vs_legbce | F3_fold3 | F3 | LEG_FOCAL | LEG_BCE | logloss | -0.000145 | -0.000402 | -0.000439 | 0.401233 | 0.618444 | 1.000000 | 1620 | 6 |
| f3_ticket_vs_mid | F3_fold3 | F3 | TICKET_FOCAL | MID_IND | brier | -0.000225 | -0.000915 | -0.000921 | 0.595775 | 0.762658 | 1.000000 | 1620 | 6 |
| f3_leg_vs_mid | F3_fold3 | F3 | TICKET_FOCAL | KALSHI_MID | brier | 0.000069 | -0.000159 | -0.000124 | 0.550917 | 0.723897 | 1.000000 | 10502 | 6 |
| f3_ticket_vs_legbce | F3_fold3 | F3 | TICKET_FOCAL | LEG_BCE | brier | -0.000214 | -0.000904 | -0.000901 | 0.614670 | 0.767666 | 1.000000 | 1620 | 6 |
| f3_ticket_vs_mid | F3_fold3 | F3 | TICKET_FOCAL | MID_IND | logloss | -0.001426 | -0.004119 | -0.004417 | 0.464914 | 0.664827 | 1.000000 | 1620 | 6 |
| f3_leg_vs_mid | F3_fold3 | F3 | TICKET_FOCAL | KALSHI_MID | logloss | 0.000259 | -0.000382 | -0.000350 | 0.480083 | 0.673813 | 1.000000 | 10502 | 6 |
| f3_ticket_vs_legbce | F3_fold3 | F3 | TICKET_FOCAL | LEG_BCE | logloss | -0.001418 | -0.004130 | -0.004389 | 0.464355 | 0.664827 | 1.000000 | 1620 | 6 |
| f3_ticket_vs_mid | F3_fold3 | F3 | TICKET_ASYM | MID_IND | brier | -0.000122 | -0.000329 | -0.000332 | 0.333058 | 0.595342 | 1.000000 | 1620 | 6 |
| f3_leg_vs_mid | F3_fold3 | F3 | TICKET_ASYM | KALSHI_MID | brier | -0.000027 | -0.000101 | -0.000084 | 0.495144 | 0.684895 | 1.000000 | 10502 | 6 |
| f3_ticket_vs_legbce | F3_fold3 | F3 | TICKET_ASYM | LEG_BCE | brier | -0.000111 | -0.000313 | -0.000313 | 0.382771 | 0.618444 | 1.000000 | 1620 | 6 |
| f3_ticket_vs_mid | F3_fold3 | F3 | TICKET_ASYM | MID_IND | logloss | -0.000622 | -0.001396 | -0.001500 | 0.273750 | 0.545813 | 1.000000 | 1620 | 6 |
| f3_leg_vs_mid | F3_fold3 | F3 | TICKET_ASYM | KALSHI_MID | logloss | -0.000065 | -0.000280 | -0.000254 | 0.570615 | 0.735117 | 1.000000 | 10502 | 6 |
| f3_ticket_vs_legbce | F3_fold3 | F3 | TICKET_ASYM | LEG_BCE | logloss | -0.000613 | -0.001407 | -0.001471 | 0.268611 | 0.541006 | 1.000000 | 1620 | 6 |
| f3_ticket_vs_mid | F3_fold3 | F3 | TICKET_EV_KELLY | MID_IND | brier | 0.000215 | -0.000132 | -0.000177 | 0.286500 | 0.549927 | 1.000000 | 1620 | 6 |
| f3_leg_vs_mid | F3_fold3 | F3 | TICKET_EV_KELLY | KALSHI_MID | brier | 0.000088 | 0.000009 | 0.000007 | 0.084388 | 0.257272 | 1.000000 | 10502 | 6 |
| f3_ticket_vs_legbce | F3_fold3 | F3 | TICKET_EV_KELLY | LEG_BCE | brier | 0.000226 | -0.000118 | -0.000165 | 0.259512 | 0.533960 | 1.000000 | 1620 | 6 |
| f3_ticket_vs_mid | F3_fold3 | F3 | TICKET_EV_KELLY | MID_IND | logloss | 0.001144 | -0.000123 | -0.000571 | 0.197871 | 0.465265 | 1.000000 | 1620 | 6 |
| f3_leg_vs_mid | F3_fold3 | F3 | TICKET_EV_KELLY | KALSHI_MID | logloss | 0.000245 | 0.000010 | -0.000001 | 0.121363 | 0.327451 | 1.000000 | 10502 | 6 |
| f3_ticket_vs_legbce | F3_fold3 | F3 | TICKET_EV_KELLY | LEG_BCE | logloss | 0.001153 | -0.000151 | -0.000564 | 0.201724 | 0.465265 | 1.000000 | 1620 | 6 |
| arm_vs_placebo | F3_fold3 | F3 | TICKET_FOCAL | TICKET_FOCAL_PLACEBO | brier | -0.000053 | -0.000110 | -0.000104 | 0.103121 | 0.294927 | 1.000000 | 1620 | 6 |
| arm_vs_placebo | F3_fold3 | F3 | TICKET_FOCAL | TICKET_FOCAL_PLACEBO | logloss | -0.000096 | -0.000346 | -0.000348 | 0.548225 | 0.723897 | 1.000000 | 1620 | 6 |
| arm_vs_placebo | F3_fold3 | F3 | TICKET_ASYM | TICKET_ASYM_PLACEBO | brier | -0.000064 | -0.000136 | -0.000146 | 0.129141 | 0.341985 | 1.000000 | 1620 | 6 |
| arm_vs_placebo | F3_fold3 | F3 | TICKET_ASYM | TICKET_ASYM_PLACEBO | logloss | -0.000230 | -0.000508 | -0.000550 | 0.220980 | 0.479021 | 1.000000 | 1620 | 6 |
| arm_vs_placebo | F3_fold3 | F3 | TICKET_EV_KELLY | TICKET_EV_KELLY_PLACEBO | brier | 0.000019 | -0.000047 | -0.000056 | 0.631589 | 0.778596 | 1.000000 | 1620 | 6 |
| arm_vs_placebo | F3_fold3 | F3 | TICKET_EV_KELLY | TICKET_EV_KELLY_PLACEBO | logloss | 0.000194 | -0.000060 | -0.000080 | 0.206296 | 0.469293 | 1.000000 | 1620 | 6 |

## 6. Feature discovery (new candidate variables, WF OOS)

| fold | panel | candidate | scope | metric | estimate | ci_game_lo | ci_date_lo | p_value | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H1 | ALL | cand_stat_cv8 | ticket | brier | -0.000009 | -0.000017 | -0.000017 | 0.067784 | 11952 |
| H1 | ALL | cand_stat_cv8 | leg | brier | -0.000005 | -0.000011 | -0.000012 | 0.143330 | 25271 |
| H1 | ALL | cand_stat_cv8 | ticket | logloss | -0.000024 | -0.000050 | -0.000049 | 0.088414 | 11952 |
| H1 | ALL | cand_stat_cv8 | leg | logloss | -0.000010 | -0.000022 | -0.000025 | 0.172378 | 25271 |
| H1 | ALL | cand_vig | ticket | brier | 0.000000 | -0.000000 | -0.000000 | 0.404932 | 11952 |
| H1 | ALL | cand_vig | leg | brier | 0.000000 | -0.000000 | -0.000000 | 0.645382 | 25271 |
| H1 | ALL | cand_vig | ticket | logloss | 0.000000 | -0.000000 | -0.000000 | 0.409572 | 11952 |
| H1 | ALL | cand_vig | leg | logloss | 0.000000 | -0.000000 | -0.000000 | 0.642089 | 25271 |
| H2 | ALL | cand_stat_cv8 | ticket | brier | -0.000002 | -0.000016 | -0.000017 | 0.832560 | 11585 |
| H2 | ALL | cand_stat_cv8 | leg | brier | 0.000005 | -0.000005 | -0.000006 | 0.392294 | 23940 |
| H2 | ALL | cand_stat_cv8 | ticket | logloss | -0.000007 | -0.000049 | -0.000053 | 0.746725 | 11585 |
| H2 | ALL | cand_stat_cv8 | leg | logloss | 0.000010 | -0.000010 | -0.000013 | 0.396132 | 23940 |
| H2 | ALL | cand_vig | ticket | brier | 0.000000 | -0.000003 | -0.000002 | 0.853958 | 11585 |
| H2 | ALL | cand_vig | leg | brier | 0.000001 | -0.000002 | -0.000001 | 0.399640 | 23940 |
| H2 | ALL | cand_vig | ticket | logloss | 0.000001 | -0.000007 | -0.000006 | 0.770946 | 11585 |
| H2 | ALL | cand_vig | leg | logloss | 0.000002 | -0.000003 | -0.000003 | 0.418221 | 23940 |
| H3_NHL | NHL | cand_stat_cv8 | ticket | brier | 0.000015 | -0.000068 | -0.000065 | 0.728174 | 1536 |
| H3_NHL | NHL | cand_stat_cv8 | leg | brier | 0.000057 | -0.000044 | -0.000028 | 0.262920 | 1888 |
| H3_NHL | NHL | cand_stat_cv8 | ticket | logloss | 0.000057 | -0.000202 | -0.000238 | 0.672061 | 1536 |
| H3_NHL | NHL | cand_stat_cv8 | leg | logloss | 0.000129 | -0.000090 | -0.000044 | 0.239787 | 1888 |
| H3_NHL | NHL | cand_vig | ticket | brier | -0.000008 | -0.000052 | -0.000035 | 0.695895 | 1536 |
| H3_NHL | NHL | cand_vig | leg | brier | 0.000039 | -0.000005 | -0.000006 | 0.109401 | 1888 |
| H3_NHL | NHL | cand_vig | ticket | logloss | -0.000032 | -0.000154 | -0.000106 | 0.610556 | 1536 |
| H3_NHL | NHL | cand_vig | leg | logloss | 0.000077 | -0.000011 | -0.000014 | 0.127779 | 1888 |

## 7. ROI cells (diagnostic vs executable, real asks where executable)

| family | fold | model | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n | n_dates | note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hist_ticket_diagnostic_roi | H1 | TICKET_FOCAL | roi | -0.1479 | -0.2603 | -0.2556 | 0.0122 | 0.0810 | 1.0000 | 1823 | 167 | diagnostic non-executable same-game single-leg price product |
| hist_ticket_diagnostic_roi | H2 | TICKET_FOCAL | roi | -0.2293 | -0.3293 | -0.3305 | 0.0000 | 0.0003 | 0.0045 | 1884 | 161 | diagnostic non-executable same-game single-leg price product |
| hist_ticket_diagnostic_roi | H3_NHL | TICKET_FOCAL | roi | -0.2174 | -0.3476 | -0.2994 | 0.0009 | 0.0112 | 0.2284 | 1244 | 14 | diagnostic non-executable same-game single-leg price product |
| f3_leg_taker_roi | F3_fold1 | LEG_FOCAL | roi | 1.2249 | 1.2249 | 1.2249 | 1.0000 | 1.0000 | 1.0000 | 3 | 1 | executable single-leg taker ROI at real asks, exact ceil fee |
| f3_leg_taker_roi | F3_fold1 | TICKET_FOCAL | roi | -0.0284 | -0.1505 | -0.1363 | 0.7178 | 0.8414 | 1.0000 | 644 | 7 | executable single-leg taker ROI at real asks, exact ceil fee |
| f3_ticket_diag_roi | F3_fold1 | TICKET_FOCAL | roi | 0.0546 | -0.5891 | -0.5217 | 0.8946 | 0.9171 | 1.0000 | 203 | 7 | NON-EXECUTABLE same-game single-leg ask product diagnostic only |
| f3_leg_taker_roi | F3_fold2 | TICKET_FOCAL | roi | -0.1163 | -0.2885 | -0.1617 | 0.1503 | 0.3805 | 1.0000 | 579 | 3 | executable single-leg taker ROI at real asks, exact ceil fee |
| f3_ticket_diag_roi | F3_fold2 | TICKET_FOCAL | roi | -0.6447 | -0.9074 | -0.9409 | 0.0742 | 0.2460 | 1.0000 | 138 | 3 | NON-EXECUTABLE same-game single-leg ask product diagnostic only |
| f3_leg_taker_roi | F3_fold3 | TICKET_FOCAL | roi | -0.0057 | -0.1478 | -0.0750 | 0.9360 | 0.9526 | 1.0000 | 477 | 5 | executable single-leg taker ROI at real asks, exact ceil fee |
| f3_ticket_diag_roi | F3_fold3 | TICKET_FOCAL | roi | -0.1394 | -0.5690 | -0.3445 | 0.5973 | 0.7627 | 1.0000 | 163 | 6 | NON-EXECUTABLE same-game single-leg ask product diagnostic only |


Selected-bet counts by arm (cells with 0 selections had no positive-EV ticket/leg after fees):

| family | fold | LEG_BCE | LEG_FOCAL | TICKET_ASYM | TICKET_EV_KELLY | TICKET_FOCAL |
| --- | --- | --- | --- | --- | --- | --- |
| f3_leg_taker_roi | F3_fold1 | 0 | 3 | 0 | 0 | 644 |
| f3_leg_taker_roi | F3_fold2 | 0 | 0 | 0 | 0 | 579 |
| f3_leg_taker_roi | F3_fold3 | 0 | 0 | 0 | 0 | 477 |
| f3_ticket_diag_roi | F3_fold1 | 0 | 0 | 0 | 0 | 203 |
| f3_ticket_diag_roi | F3_fold2 | 0 | 0 | 0 | 0 | 138 |
| f3_ticket_diag_roi | F3_fold3 | 0 | 0 | 0 | 0 | 163 |
| hist_ticket_diagnostic_roi | H1 | 0 | 0 | 0 | 0 | 1823 |
| hist_ticket_diagnostic_roi | H2 | 0 | 0 | 0 | 0 | 1884 |
| hist_ticket_diagnostic_roi | H3_NHL | 0 | 0 | 0 | 0 | 1244 |

## 8. Frozen evaluator and blind recompute

Proper-score evaluation only: `p_market` is the probability baseline (market joint product / devigged consensus / Kalshi mid), not an executable ask, so frozen-evaluator ROI columns are omitted here; real-ask ROI is in Section 7.

| eval | n | hit_rate | brier | log_loss | brier_skill_vs_market |
| --- | --- | --- | --- | --- | --- |
| ticket/hist | 11585 | 0.22805 | 0.17419 | 0.53150 | 0.00026 |
| ticket/F3 | 4989 | 0.16396 | 0.08984 | 0.30893 | 0.00170 |
| leg/hist | 23940 | 0.47302 | 0.24551 | 0.68408 | 0.00011 |
| leg/F3 | 29926 | 0.49666 | 0.13700 | 0.43626 | -0.00002 |

_Note: blind `PROMOTE_OK` means numbers reproduced and the point Brier skill vs the baseline probability is >0; it does not test clustered significance, BH/Holm or executable prices, so it is not an EDGE gate pass._

- blind `ticket_hist_H2`: result=PROMOTE_OK, reproduction_ok=1, promotion_edge=PASS, brier_skill_vs_market=0.00025756571099644354, n=11585.
- blind `ticket_F3`: result=PROMOTE_OK, reproduction_ok=1, promotion_edge=PASS, brier_skill_vs_market=0.0016952502552445292, n=4989.
- blind `leg_hist_H2`: result=PROMOTE_OK, reproduction_ok=1, promotion_edge=PASS, brier_skill_vs_market=0.00010598090666003035, n=23940.
- blind `leg_F3`: result=REPRO_OK_NO_EDGE, reproduction_ok=1, promotion_edge=FAIL, brier_skill_vs_market=-2.4889099815572635e-05, n=29926.
## 9. Multiplicity, gate and next branches

- Formal ledger tests=286; global BH q<=0.05=32 (beneficial 10); Holm<=0.05=19 (beneficial 2).
- Gate: ROI cells tested=10, positive point cells=2, gate-passing ROI cells=0; F3 beats mid on Brier+logloss with both cluster CIs and BH+Holm=False; executable combo RFQ prices archived=False -> EDGE cannot pass.
- Why: ticket-level losses were fit as residual corrections over real-vig market logits. Point estimates do not beat the market baseline with clustered significance, and the primary ticket-loss vs leg-loss contrast is not significant after multiplicity. Fee+spread and absence of executable same-game combo quotes remove any tradable path.
- Next branch 1: archive real executable Kalshi same-game combo RFQ quotes over >=50 tickets and >=15 ET dates, then re-test the frozen ticket-builder and TICKET_ASYM/TICKET_EV_KELLY contrast.
- Next branch 2: obtain a larger multi-season same-game ticket outcome/quote panel (including non-modal alt lines and 3-leg tickets) with real combo prices, and test explicit correlation features (same-player usage, team total) rather than linear residual offsets.
## 10. Guardrails and disk hygiene

- read-only derived inputs; translated_main_fair rows used=0; real-vig consensus main and real Kalshi asks only; exact ceil taker fee; spread<=0.05; ask band [0.05,0.97]; DNP/void excluded; ET slate dates; no Nov 28-29 fit; no maker-ROI claim; same-game single-leg price products labelled diagnostic only; no SQLite opened/written; no bets/APIs/secrets/live edits/git push.
- Intermediate prediction/panel parquets and CSVs are deleted after frozen evaluation; preds CSV not kept (verdict NO EDGE / no certified EDGE winner).