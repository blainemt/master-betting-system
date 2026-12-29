# FBQ-786 - NHL deployment regime: offensive-zone shot share and score effects

Run: 2026-12-26T22:55:07.505467 | elapsed 24.2s | B=1000 | seed=7862026

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## Strongest counterargument (addressed first)

- Deployment is plausibly already priced: prior offensive on-ice shot share is correlated with prior TOI (r=0.080), prior SOG rate (r=0.181), and the prop line (r=0.056). We therefore test the residual over logit(real-vig market) and prior rates, not the raw deployment correlation. Favored/underdog score effects are also observable pregame and may be priced into the line.
- The decision tests below are out-of-sample anchored logistic residuals; descriptive quartile gaps that vanish after conditioning on the line do not support an edge.

## Guardrails and data

- Historical panel: real-vig `book_contract` YES legs only (`translated_main_fair` used=0; available rows=0); spread proxy `|ask-fair| <= 0.05`; Nov 28-29 excluded; exact ceil taker fee `ceil(7*p*(1-p))/100`; DNP/scalar excluded.
- F1/F2 panel: 10,031 YES legs, 290 games, 288 dates; outcomes match dataset SOG=1.000, points=1.000.
- F3a 2026-27 YTD real-vig contracts: 3,903 legs / 96 games / 14 ET dates (2026-10-07..2026-10-20), mean vig 0.0692, spread proxy <= 0.06; coverage gate (>=15 dates & >=23k legs) = **False**.
- F3b Dec-2026 Kalshi KXNHLPTS: 2,109 settled YES legs / 14 ET dates raw; feature-matched 1,646 legs / 10 dates; coverage gate (>=15 dates & >=23k legs) = **False**. Secondary execution check only; no F3 ROI/EDGE claim.
- Deployment features use same-game on-ice data lagged to strictly prior player-games; source cutoff 2026-10-20 (later 2026-27 rows are masked to avoid stale values). Paid-feed Evolving-Hockey snapshot (captured 2026-12-26 09:25 PT) is unused (no post-capture forward games scored here).
- Reads only derived files plus read-only SQLite `data/odds_hist.db?mode=ro`; no live endpoints, orders, daemons or secrets touched.

## Fixed chronological walk-forward folds

| Fold | Train | Test | n train | n test | test games | test dates |
|---|---|---|---:|---:|---:|---:|
| F1 | 2023-24 | 2024-25 | 3965 | 3005 | 95 | 95 |
| F2 | 2023-24+2024-25 | 2025-26 | 6970 | 3061 | 91 | 91 |
| F3a | 2023-24+2024-25+2025-26 (frozen) | 2026-27 YTD real-vig | 10031 | 3903 | 96 | 14 |
| F3b | 2023-24+2024-25+2025-26 (frozen) | Dec-2026 Kalshi KXNHLPTS | 10031 | 1646 | 78 | 10 |

## Descriptive deployment regime (prior on-ice CF share quartiles, out-of-fold F1/F2 tests)

Quartile edges from 2023-24 train: 0.4795, 0.5214, 0.5542

| Market | Prior OZ-share quartile | n | mean OZ share | mean TOI prior | mean SOG/60 prior | mean actual stat | mean hit | mean fair | resid hit-fair |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| player_shots_on_goal | Q1_low | 822 | 0.449 | 17.61 | 7.143 | 2.141 | 0.476 | 0.505 | -0.0288 |
| player_shots_on_goal | Q2 | 918 | 0.502 | 18.13 | 7.376 | 2.154 | 0.469 | 0.505 | -0.0355 |
| player_shots_on_goal | Q3 | 636 | 0.538 | 18.13 | 7.657 | 2.244 | 0.480 | 0.504 | -0.0240 |
| player_shots_on_goal | Q4_high | 643 | 0.586 | 18.08 | 7.874 | 2.322 | 0.507 | 0.506 | 0.0011 |
| player_points | Q1_low | 879 | 0.448 | 17.69 | 6.851 | 0.661 | 0.449 | 0.462 | -0.0125 |
| player_points | Q2 | 950 | 0.501 | 18.13 | 7.097 | 0.647 | 0.443 | 0.469 | -0.0255 |
| player_points | Q3 | 604 | 0.537 | 18.20 | 7.370 | 0.632 | 0.437 | 0.481 | -0.0441 |
| player_points | Q4_high | 612 | 0.586 | 18.11 | 7.710 | 0.727 | 0.464 | 0.489 | -0.0252 |

Collinearity: corr(deploy_oz_share, toi_prior)=0.080, corr(deploy_oz_share, sog_rate60_prior)=0.181, corr(deploy_oz_share, point_rate60_prior)=0.076, corr(deploy_oz_share, fair)=0.056, corr(deploy_oz_share, shifts_prior)=0.059

- SOG favored: n=2400, mean OZ share=0.526, hit=0.471, fair=0.505, resid=-0.0336
- SOG underdog: n=2335, mean OZ share=0.502, hit=0.489, fair=0.505, resid=-0.0161

## Model comparison (anchored logistic on parent features + deployment variants; probability metrics)

| Fold | Variant | n | Brier | LogLoss | Brier mkt | LL mkt | dBrier vs parent | dLL vs parent | Selected ROI (n) | Stake $ | P&L $ |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| F1 | parent | 3005 | 0.2529 | 0.7007 | 0.2444 | 0.6817 | 0.0000 | 0.0000 | -0.1571 (362) | 191.01 | -30.01 |
| F1 | H1_leg | 3005 | 0.2531 | 0.7012 | 0.2444 | 0.6817 | -0.0002 | -0.0004 | -0.1470 (363) | 192.26 | -28.26 |
| F1 | H2_leg | 3005 | 0.2551 | 0.7056 | 0.2444 | 0.6817 | -0.0022 | -0.0049 | -0.1689 (378) | 199.73 | -33.73 |
| F1 | H3_leg | 3005 | 0.2547 | 0.7047 | 0.2444 | 0.6817 | -0.0018 | -0.0040 | -0.1482 (393) | 208.98 | -30.98 |
| F1 | cand_deploy_oz_trend | 3005 | 0.2529 | 0.7007 | 0.2444 | 0.6817 | 0.0000 | 0.0000 | -0.1578 (362) | 191.16 | -30.16 |
| F1 | cand_deploy_oncf60_prior10 | 3005 | 0.2533 | 0.7016 | 0.2444 | 0.6817 | -0.0004 | -0.0008 | -0.1446 (374) | 198.74 | -28.74 |
| F1 | cand_deploy_icf60_prior10 | 3005 | 0.2532 | 0.7014 | 0.2444 | 0.6817 | -0.0003 | -0.0007 | -0.1628 (366) | 194.69 | -31.69 |
| F1 | cand_deploy_shifts60_prior10 | 3005 | 0.2530 | 0.7008 | 0.2444 | 0.6817 | -0.0000 | -0.0001 | -0.1631 (372) | 197.16 | -32.16 |
| F1 | cand_deploy_oz_x_dev | 3005 | 0.2540 | 0.7033 | 0.2444 | 0.6817 | -0.0011 | -0.0025 | -0.1535 (366) | 193.74 | -29.74 |
| F1 | cand_deploy_oz_x_fav | 3005 | 0.2542 | 0.7034 | 0.2444 | 0.6817 | -0.0012 | -0.0027 | -0.1615 (374) | 197.98 | -31.98 |
| F1 | cand_pbp_oz_share_prior10 | 3005 | 0.2531 | 0.7011 | 0.2444 | 0.6817 | -0.0002 | -0.0004 | -0.1555 (358) | 189.46 | -29.46 |
| F1 | cand_pbp_icf_pp_share_prior10 | 3005 | 0.2531 | 0.7011 | 0.2444 | 0.6817 | -0.0001 | -0.0003 | -0.1364 (367) | 194.53 | -26.53 |
| F1 | cand_pbp_pp_min_share_prior10 | 3005 | 0.2532 | 0.7014 | 0.2444 | 0.6817 | -0.0003 | -0.0006 | -0.1686 (363) | 192.45 | -32.45 |
| F1 | cand_odds_over_move | 3005 | 0.2529 | 0.7007 | 0.2444 | 0.6817 | 0.0000 | 0.0000 | -0.1571 (362) | 191.01 | -30.01 |
| F1 | cand_odds_close_vig | 3005 | 0.2531 | 0.7011 | 0.2444 | 0.6817 | -0.0002 | -0.0004 | -0.1642 (328) | 172.29 | -28.29 |
| F2 | parent | 3061 | 0.2444 | 0.6820 | 0.2411 | 0.6751 | 0.0000 | 0.0000 | -0.0387 (135) | 65.53 | -2.53 |
| F2 | H1_leg | 3061 | 0.2446 | 0.6823 | 0.2411 | 0.6751 | -0.0001 | -0.0002 | -0.0388 (132) | 64.50 | -2.50 |
| F2 | H2_leg | 3061 | 0.2447 | 0.6826 | 0.2411 | 0.6751 | -0.0003 | -0.0006 | -0.1755 (164) | 81.26 | -14.26 |
| F2 | H3_leg | 3061 | 0.2447 | 0.6826 | 0.2411 | 0.6751 | -0.0003 | -0.0005 | -0.0795 (147) | 71.70 | -5.70 |
| F2 | cand_deploy_oz_trend | 3061 | 0.2446 | 0.6823 | 0.2411 | 0.6751 | -0.0001 | -0.0003 | -0.0375 (132) | 64.42 | -2.42 |
| F2 | cand_deploy_oncf60_prior10 | 3061 | 0.2445 | 0.6821 | 0.2411 | 0.6751 | -0.0000 | -0.0001 | -0.0904 (144) | 70.36 | -6.36 |
| F2 | cand_deploy_icf60_prior10 | 3061 | 0.2446 | 0.6823 | 0.2411 | 0.6751 | -0.0001 | -0.0003 | -0.0764 (143) | 69.29 | -5.29 |
| F2 | cand_deploy_shifts60_prior10 | 3061 | 0.2445 | 0.6822 | 0.2411 | 0.6751 | -0.0001 | -0.0001 | -0.0343 (132) | 64.20 | -2.20 |
| F2 | cand_deploy_oz_x_dev | 3061 | 0.2445 | 0.6821 | 0.2411 | 0.6751 | -0.0001 | -0.0001 | -0.0053 (134) | 65.34 | -0.34 |
| F2 | cand_deploy_oz_x_fav | 3061 | 0.2444 | 0.6820 | 0.2411 | 0.6751 | 0.0000 | 0.0001 | -0.0883 (143) | 70.20 | -6.20 |
| F2 | cand_pbp_oz_share_prior10 | 3061 | 0.2445 | 0.6821 | 0.2411 | 0.6751 | -0.0000 | -0.0000 | -0.0476 (136) | 66.15 | -3.15 |
| F2 | cand_pbp_icf_pp_share_prior10 | 3061 | 0.2445 | 0.6821 | 0.2411 | 0.6751 | -0.0000 | -0.0000 | -0.0029 (134) | 65.19 | -0.19 |
| F2 | cand_pbp_pp_min_share_prior10 | 3061 | 0.2444 | 0.6820 | 0.2411 | 0.6751 | 0.0000 | 0.0000 | -0.0232 (137) | 66.55 | -1.55 |
| F2 | cand_odds_over_move | 3061 | 0.2445 | 0.6822 | 0.2411 | 0.6751 | -0.0001 | -0.0001 | -0.0574 (137) | 66.84 | -3.84 |
| F2 | cand_odds_close_vig | 3061 | 0.2444 | 0.6819 | 0.2411 | 0.6751 | 0.0001 | 0.0001 | -0.0655 (141) | 68.49 | -4.49 |
| F3a | parent | 3903 | 0.2357 | 0.6633 | 0.2321 | 0.6558 | 0.0000 | 0.0000 | -0.1751 (91) | 35.16 | -6.16 |
| F3a | H1_leg | 3903 | 0.2354 | 0.6628 | 0.2321 | 0.6558 | 0.0002 | 0.0005 | -0.1899 (87) | 33.33 | -6.33 |
| F3a | H2_leg | 3903 | 0.2354 | 0.6626 | 0.2321 | 0.6558 | 0.0003 | 0.0007 | -0.1562 (97) | 39.11 | -6.11 |
| F3a | H3_leg | 3903 | 0.2360 | 0.6639 | 0.2321 | 0.6558 | -0.0003 | -0.0006 | -0.1539 (101) | 39.00 | -6.00 |
| F3b | parent | 1646 | 0.1413 | 0.4511 | 0.1403 | 0.4475 | None | None | -0.1491 (94) | 24.68 | -3.68 |

Per-market metrics for primary hypotheses (test folds):

| Fold | Variant | Market | n | dBrier vs mkt | dLL vs mkt | dBrier vs parent | dLL vs parent |
|---|---|---|---:|---:|---:|---:|---:|
| F1 | parent | points | 1494 | -0.0150 | -0.0337 | None | None |
| F1 | parent | SOG | 1511 | -0.0022 | -0.0046 | None | None |
| F1 | H1_leg | points | 1494 | -0.0151 | -0.0340 | -0.0001 | -0.0003 |
| F1 | H1_leg | SOG | 1511 | -0.0024 | -0.0051 | -0.0002 | -0.0005 |
| F1 | H2_leg | points | 1494 | -0.0171 | -0.0385 | -0.0021 | -0.0049 |
| F1 | H2_leg | SOG | 1511 | -0.0045 | -0.0095 | -0.0023 | -0.0048 |
| F1 | H3_leg | points | 1494 | -0.0176 | -0.0394 | -0.0026 | -0.0058 |
| F1 | H3_leg | SOG | 1511 | -0.0032 | -0.0068 | -0.0010 | -0.0022 |
| F2 | parent | points | 1552 | -0.0007 | -0.0015 | None | None |
| F2 | parent | SOG | 1509 | -0.0060 | -0.0126 | None | None |
| F2 | H1_leg | points | 1552 | -0.0007 | -0.0016 | -0.0001 | -0.0001 |
| F2 | H1_leg | SOG | 1509 | -0.0062 | -0.0129 | -0.0002 | -0.0004 |
| F2 | H2_leg | points | 1552 | -0.0010 | -0.0021 | -0.0003 | -0.0006 |
| F2 | H2_leg | SOG | 1509 | -0.0063 | -0.0131 | -0.0002 | -0.0005 |
| F2 | H3_leg | points | 1552 | -0.0012 | -0.0024 | -0.0005 | -0.0010 |
| F2 | H3_leg | SOG | 1509 | -0.0061 | -0.0126 | -0.0000 | -0.0001 |

## Hypothesis and variant gates (F1/F2 dual baseline, cluster CI, BH/Holm)

| Variant | Brier F1/F2 vs parent/market pointwise>0 | LogLoss F1/F2 vs parent/market pointwise>0 | sig_pred | ROI selected F1/F2 (n, ROI, stake, P&L) | ROI gate | any global pass |
|---|---|---|---|---|---|---|
| H1_leg | False | False | False | F1: n=363, roi=-0.1470, stake=192.26, pnl=-28.26, ci_gid=[-0.2730, -0.0140]; F2: n=132, roi=-0.0388, stake=64.50, pnl=-2.50, ci_gid=[-0.2588, 0.2447] | False | False |
| H2_leg | False | False | False | F1: n=378, roi=-0.1689, stake=199.73, pnl=-33.73, ci_gid=[-0.2999, -0.0273]; F2: n=164, roi=-0.1755, stake=81.26, pnl=-14.26, ci_gid=[-0.3856, 0.0602] | False | False |
| H3_leg | False | False | False | F1: n=393, roi=-0.1482, stake=208.98, pnl=-30.98, ci_gid=[-0.2736, -0.0169]; F2: n=147, roi=-0.0795, stake=71.70, pnl=-5.70, ci_gid=[-0.2911, 0.1472] | False | False |
| cand_deploy_oz_trend | False | False | False | F1: n=362, roi=-0.1578, stake=191.16, pnl=-30.16, ci_gid=[-0.2909, -0.0339]; F2: n=132, roi=-0.0375, stake=64.42, pnl=-2.42, ci_gid=[-0.2651, 0.2514] | False | False |
| cand_deploy_oncf60_prior10 | False | False | False | F1: n=374, roi=-0.1446, stake=198.74, pnl=-28.74, ci_gid=[-0.2729, -0.0147]; F2: n=144, roi=-0.0904, stake=70.36, pnl=-6.36, ci_gid=[-0.3065, 0.1969] | False | False |
| cand_deploy_icf60_prior10 | False | False | False | F1: n=366, roi=-0.1628, stake=194.69, pnl=-31.69, ci_gid=[-0.2922, -0.0275]; F2: n=143, roi=-0.0764, stake=69.29, pnl=-5.29, ci_gid=[-0.2848, 0.1466] | False | False |
| cand_deploy_shifts60_prior10 | False | False | False | F1: n=372, roi=-0.1631, stake=197.16, pnl=-32.16, ci_gid=[-0.2969, -0.0341]; F2: n=132, roi=-0.0343, stake=64.20, pnl=-2.20, ci_gid=[-0.2419, 0.2394] | False | False |
| cand_deploy_oz_x_dev | False | False | False | F1: n=366, roi=-0.1535, stake=193.74, pnl=-29.74, ci_gid=[-0.2801, -0.0202]; F2: n=134, roi=-0.0053, stake=65.34, pnl=-0.34, ci_gid=[-0.2260, 0.2692] | False | False |
| cand_deploy_oz_x_fav | False | False | False | F1: n=374, roi=-0.1615, stake=197.98, pnl=-31.98, ci_gid=[-0.2949, -0.0279]; F2: n=143, roi=-0.0883, stake=70.20, pnl=-6.20, ci_gid=[-0.3110, 0.1759] | False | False |
| cand_pbp_oz_share_prior10 | False | False | False | F1: n=358, roi=-0.1555, stake=189.46, pnl=-29.46, ci_gid=[-0.2811, -0.0138]; F2: n=136, roi=-0.0476, stake=66.15, pnl=-3.15, ci_gid=[-0.2565, 0.2186] | False | False |
| cand_pbp_icf_pp_share_prior10 | False | False | False | F1: n=367, roi=-0.1364, stake=194.53, pnl=-26.53, ci_gid=[-0.2583, -0.0180]; F2: n=134, roi=-0.0029, stake=65.19, pnl=-0.19, ci_gid=[-0.2289, 0.2619] | False | False |
| cand_pbp_pp_min_share_prior10 | False | False | False | F1: n=363, roi=-0.1686, stake=192.45, pnl=-32.45, ci_gid=[-0.3044, -0.0283]; F2: n=137, roi=-0.0232, stake=66.55, pnl=-1.55, ci_gid=[-0.2331, 0.2183] | False | False |
| cand_odds_over_move | False | False | False | F1: n=362, roi=-0.1571, stake=191.01, pnl=-30.01, ci_gid=[-0.2946, -0.0252]; F2: n=137, roi=-0.0574, stake=66.84, pnl=-3.84, ci_gid=[-0.2937, 0.2072] | False | False |
| cand_odds_close_vig | False | False | False | F1: n=328, roi=-0.1642, stake=172.29, pnl=-28.29, ci_gid=[-0.2998, -0.0206]; F2: n=141, roi=-0.0655, stake=68.49, pnl=-4.49, ci_gid=[-0.2796, 0.1643] | False | False |

## Feature discovery - new deployment variables (strict WF OOS, BH/Holm)

New candidates span box-score deployment/rotation geometry, PBP r2 deployment composition, and odds_hist market microstructure. F1/F2 candidate coverage is high; F3a Oct-2026 uses prior-season/early-season features where available; Dec-2026 Kalshi deployment features are unavailable (source cutoff 2026-10-20).

| Candidate | Source | F1 dBrier vs parent (q) | F1 dLL vs parent (q) | F2 dBrier vs parent (q) | F2 dLL vs parent (q) |
|---|---|---:|---:|---:|---:|
| cand_deploy_oz_trend | box dataset: prior3 - prior10 on-ice CF share | 0.0000 (0.8866) | 0.0000 (1.0000) | -0.0001 (0.2273) | -0.0003 (0.1765) |
| cand_deploy_oncf60_prior10 | box dataset: prior 10g on-ice CF/60 | -0.0004 (0.1844) | -0.0008 (0.2039) | -0.0000 (0.9204) | -0.0001 (0.9101) |
| cand_deploy_icf60_prior10 | box dataset: prior 10g individual ICF/60 | -0.0003 (0.0281) | -0.0007 (0.0183) | -0.0001 (0.2295) | -0.0003 (0.2995) |
| cand_deploy_shifts60_prior10 | box dataset: prior 10g shifts/60 | -0.0000 (0.9011) | -0.0001 (0.9021) | -0.0001 (0.3636) | -0.0001 (0.3784) |
| cand_deploy_oz_x_dev | box dataset: OZ share x (team winprob - 0.5) | -0.0011 (0.1054) | -0.0025 (0.1066) | -0.0001 (0.4270) | -0.0001 (0.3948) |
| cand_deploy_oz_x_fav | box dataset: OZ share x favored | -0.0012 (0.0281) | -0.0027 (0.0183) | 0.0000 (0.9761) | 0.0001 (0.9897) |
| cand_pbp_oz_share_prior10 | PBP r2: prior 10g on-ice Corsi share | -0.0002 (0.6069) | -0.0004 (0.5458) | -0.0000 (0.9995) | -0.0000 (1.0000) |
| cand_pbp_icf_pp_share_prior10 | PBP r2: prior 10g PP share of ICF | -0.0001 (0.1794) | -0.0003 (0.1066) | -0.0000 (0.7502) | -0.0000 (0.6406) |
| cand_pbp_pp_min_share_prior10 | PBP r2: prior 10g PP time share | -0.0003 (0.0183) | -0.0006 (0.0183) | 0.0000 (0.8877) | 0.0000 (0.8806) |
| cand_odds_over_move | odds_hist.db open->close over implied move | 0.0000 (1.0000) | 0.0000 (1.0000) | -0.0001 (0.6352) | -0.0001 (0.6014) |
| cand_odds_close_vig | odds_hist.db closing vig | -0.0002 (0.2616) | -0.0004 (0.2039) | 0.0001 (0.2722) | 0.0001 (0.3044) |

- Multiplicity ledger: 288 tests; CI>0=2; BH q<=0.05=88; Holm p<=0.05=0; global pass=0.

## Frozen F3 evaluation (secondary execution checks)

- F3a 2026-27 YTD real-vig: frozen_evaluator ran=True n=3903 brier=0.2357 log_loss=0.6633 roi_post_fee=-0.1460 blind=REPRO_OK_NO_EDGE
- F3b Dec-2026 Kalshi: frozen_evaluator ran=True n=1646 brier=0.1413 log_loss=0.4511 roi_post_fee=-0.0780 blind=REPRO_OK_NO_EDGE
- F3 coverage gates: 2026-27 YTD=False, Dec-2026 Kalshi=False; F3 verdict is INCONCLUSIVE and no F3 ROI/EDGE claim is made.

## Verdict and why

- **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- Strict EDGE gate: OOS Brier/log-loss must beat BOTH B1_market_close (real-vig) and the parent in F1/F2, fee-adjusted taker ROI >0 at the real ask with game- and date-cluster 95% CI lower bounds >0, >=50 bets, BH/Holm q<=0.05, and F3 Kalshi-mid coverage. No variant clears the F1/F2 residual gate or the F3 coverage gate.
- F3 coverage is insufficient: 2026-27 YTD real-vig panel has 14 ET dates (<15), and Dec-2026 Kalshi has 14 raw ET dates / 10 feature-matched dates (<15) and 2,109 legs (<23k); F3 is INCONCLUSIVE / secondary.
- Counterargument outcome: descriptive quartile gaps are present, but after conditioning on logit(real-vig market) and prior rates the deployment variants do not produce a dual-baseline OOS score improvement or positive fee-adjusted ROI with clustered CI lower bounds >0.
- Limitations: no maker-ROI claim; no combo RFQ ROI claim (archived NHL combo RFQ prices absent; no synthetic pricing or nth-root smearing); paid Evolving-Hockey snapshot unused (lookahead guard); no live wiring/bets/API/secrets.

## Artifacts

- `fbq786_env_nhl_deployment_zone_start_regime.py`
- `fbq786_env_nhl_deployment_zone_start_regime.json`
- `fbq786_env_nhl_deployment_zone_start_regime.md`
- OOS `_preds.csv` is removed after frozen_evaluator finishes per FBQ-667 / disk hygiene because the verdict is not EDGE or DEPLOYABLE FIX; compact eval JSON, report and script remain.
- Temporary work files and frozen_evaluator temporary prediction dumps were deleted.
