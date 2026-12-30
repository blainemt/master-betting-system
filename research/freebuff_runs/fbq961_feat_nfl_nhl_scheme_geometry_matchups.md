# FBQ-961: Scheme and shot-diet geometry — NFL route-depth distribution and NHL shot-location shifts

Run date: 2026-12-29. Research only: no bets, no trading APIs, no DB writes (odds_hist.db read-only mode=ro), no secrets, no live edits. All new files inside `research/freebuff_runs/`. Heavy walk-forward/bootstrap ran on Agent37 Tier 2; local code built compact panels only.

## 0. Bottom line (strongest counterargument first)

1. **Strongest counterargument:** scheme/shot-diet geometry is public play-by-play and the market prices it before any lag can persist; vig+fees (exact taker fee, spread<=0.05 gate) then consume any remainder. The data cannot falsify this at the distributional level: the study-specific PBP files do not overlap in time with any real-vig price panel (see coverage).
2. **Primary tests (preregistered P-NFL/P-NHL distributional mismatch): INCONCLUSIVE by construction.** NFL `nfl_plays.parquet` = [40025, 230, '2026-09-09', '2026-12-26', 1] (single season row-set, 2026-09-09..2026-12-26) vs NFL book props <=2026-01-04 and no KXNFL player-prop series in Dec-2026 Kalshi results. NHL `nhl_plays.parquet` = [6777, 21, '2026-03-28', '2026-03-29', 2] (21 games, 2 ET dates, 2026-03-28..29): no prior-only history window and no Dec-2026 geometry. Overlap of PBP geometry with a contemporaneous real price = empty for both sports.
3. **Secondary real-price proxies (labelled, cannot confirm the distribution hypothesis):** 59 tests in one BH/Holm ledger; BH q<=0.05: 0; Holm<=0.05: 0; min BH q=0.9623, min Holm p=1.0000. No proxy ROI cell passes the full EDGE gate (see gate table).
4. **Within-2026 NFL diagnostic (continuous, no prices, no ROI claim):** geometry mismatch features vs prior-volume control in expanding-by-week WF — see table; these are forecasts of actual yards only and cannot support an EDGE/ROI claim.
5. **Verdict: INCONCLUSIVE** (required PBP×price data missing). Proxy evidence shows no gate-passing edge, so this is not a hidden positive: confidence high that no EDGE can be claimed from available data; moderate that the proxy nulls generalize. Next branches: (i) obtain multi-season NFL PBP (pass location/depth by down/zone) joined to book/Kalshi player props and rerun the frozen preregistered P-NFL; (ii) obtain multi-season NHL shot-location PBP (x/y by shooter×defending team) with >=1 prior season before Dec-2026-style tests.

## 1. Data verification and guardrails

- NFL PBP: [40025, 230, '2026-09-09', '2026-12-26', 1]; NHL PBP: [6777, 21, '2026-03-28', '2026-03-29', 2]; NFL prop parquet: [144692, '2023-09-07', '2026-01-04']; NHL Dec F3 derived panel: [12466, '2026-12-03', '2026-12-27', 18].
- Results series counts (results.jsonl full scan): {'KXNBA3PT': 4573, 'KXNBAAST': 3430, 'KXNBAPTS': 4606, 'KXNBAREB': 4999, 'KXNCAAMBGAME': 447, 'KXNCAAMBSPREAD': 6801, 'KXNCAAMBTOTAL': 7851, 'KXNHLPTS': 2801} — no KXNFL player-prop series; KXNHLPTS present but geometry PBP is Mar-2026 only, so Dec-2026 F3 geometry test is INCONCLUSIVE (full Design B folds documented in fbq911_canonical_dec2026_split.json; no fit on Nov 28-29).
- NFL proxy join: {'rows': 20769, 'cons_matched': 11155, 'spread_le_05': 5899}; NHL proxy join: {'rows': 12866, 'cons_matched': 11959, 'spread_le_05': 5725}. Consensus rebuilt from odds_hist.db mode=ro (latest pregame per book, books>=2, median no-vig fair, best ask per side). translated_main_fair used = 0. ET dates via America/New_York from commence_time UTC. No maker-ROI claim.

## 2. Preregistered design

- P-NFL/P-NHL distributional mismatch (primary, INCONCLUSIVE on coverage), secondary ADOT/suppression proxies with rebuilt best asks, NFL-2026 continuous diagnostic, candidates C1-C13 + D1-D6 in one multiplicity ledger. Expanding season WF, zero game overlap by fold (see folds json). Models: offset logit over B1 market close (M0 recalibration, Mctrl prior-volume controls, Mprim + mismatch, C* one-at-a-time over Mctrl).

## 3. Results (compact)

| family | cell | metric | est | CI game | CI date | p (max cluster) | BH q | Holm | n |
|---|---|---|---:|---|---|---:|---:|---:|---:|
| diag2026_continuous | nfl2026_D2_middle_mismatch_vs_ctrl | mae_improvement | 0.00842183 | [-0.002152,0.01893] | [-0.001973,0.01959] | 0.0580 | 0.9623 | 1.0000 | 2056 |
| proper_score | nhlsog_M0_vs_B1 | brier | 0.000284816 | [-0.0004067,0.001005] | [-0.0003651,0.001015] | 0.2110 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_M0_vs_B1 | logloss | 0.000580025 | [-0.0008413,0.002051] | [-0.0007401,0.002054] | 0.2110 | 0.9623 | 1.0000 | 4178 |
| proper_score | nfl_Mprim_vs_Mctrl | brier | 4.50914e-05 | [-5.81e-05,0.0001488] | [-7.903e-05,0.0001641] | 0.2540 | 0.9623 | 1.0000 | 7395 |
| proper_score | nfl_Mprim_vs_Mctrl | logloss | 9.02718e-05 | [-0.0001166,0.0002978] | [-0.0001588,0.0003286] | 0.2540 | 0.9623 | 1.0000 | 7395 |
| proper_score | nhlsog_Mctrl_vs_B1 | brier | 0.000229166 | [-0.0005214,0.0009814] | [-0.0004332,0.0009223] | 0.2590 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_C11_pdo10_vs_B1 | brier | 0.000237497 | [-0.0005159,0.0009849] | [-0.000433,0.0009181] | 0.2610 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_C11_pdo10_vs_B1 | logloss | 0.000477469 | [-0.001062,0.002007] | [-0.0008836,0.001875] | 0.2610 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_Mctrl_vs_B1 | logloss | 0.000460927 | [-0.001069,0.002001] | [-0.0008888,0.001889] | 0.2620 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_C12_opp_pdo10_vs_B1 | brier | 0.000219503 | [-0.0005196,0.0009476] | [-0.0004468,0.0009175] | 0.2680 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_C12_opp_pdo10_vs_B1 | logloss | 0.000441802 | [-0.001056,0.001943] | [-0.0009098,0.001868] | 0.2680 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_C13_sog_trend_vs_B1 | brier | 0.000157822 | [-0.0005924,0.0009212] | [-0.0005265,0.0008854] | 0.3160 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_C13_sog_trend_vs_B1 | logloss | 0.0003135 | [-0.001209,0.001874] | [-0.001059,0.00179] | 0.3190 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlpts_M0_vs_B1 | logloss | 0.000332755 | [-0.001238,0.002047] | [-0.001233,0.001883] | 0.3460 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlpts_Mprim_vs_B1 | logloss | 0.000369378 | [-0.001448,0.002337] | [-0.001462,0.002296] | 0.3580 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlpts_Mprim_vs_B1 | brier | 0.000178047 | [-0.0006931,0.001136] | [-0.0006973,0.001093] | 0.3590 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlpts_M0_vs_B1 | brier | 0.000142606 | [-0.0006162,0.0009582] | [-0.0006211,0.0008733] | 0.3600 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlsog_C10_opp_shot_luck_vs_B1 | brier | 0.000108556 | [-0.0006844,0.0008473] | [-0.0006023,0.0008874] | 0.3850 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_C10_opp_shot_luck_vs_B1 | logloss | 0.000214485 | [-0.001394,0.001737] | [-0.001228,0.001795] | 0.3870 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlpts_Mctrl_vs_B1 | logloss | 0.0002436 | [-0.001393,0.002002] | [-0.001349,0.001859] | 0.3910 | 0.9623 | 1.0000 | 4734 |
| roi | nfl_Mprim_edge02 | roi_postfee | 0.0108828 | [-0.06141,0.08785] | [-0.05504,0.07676] | 0.3940 | 0.9623 | 1.0000 | 200 |
| proper_score | nhlpts_Mctrl_vs_B1 | brier | 0.000117551 | [-0.000669,0.0009804] | [-0.0006437,0.0008876] | 0.3950 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlsog_Mprim_vs_B1 | brier | 0.000100625 | [-0.0005503,0.0007997] | [-0.0005203,0.0007551] | 0.4050 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_Mprim_vs_B1 | logloss | 0.000198461 | [-0.001133,0.001627] | [-0.001056,0.001514] | 0.4070 | 0.9623 | 1.0000 | 4178 |
| diag2026_continuous | nfl2026_D6_yac_drift_vs_ctrl | mae_improvement | 0.012372 | [-0.07112,0.09078] | [-0.07735,0.1063] | 0.4160 | 0.9623 | 1.0000 | 2056 |
| proper_score | nhlpts_C10p_opp_shot_luck_vs_B1 | brier | 6.48169e-05 | [-0.0009058,0.001121] | [-0.0009749,0.001206] | 0.4550 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlpts_C10p_opp_shot_luck_vs_B1 | logloss | 0.000127582 | [-0.001895,0.002365] | [-0.002068,0.002497] | 0.4560 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlpts_C12p_opp_pdo10_vs_B1 | brier | 3.78751e-05 | [-0.0008094,0.000946] | [-0.0008352,0.0009606] | 0.4700 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlpts_C12p_opp_pdo10_vs_B1 | logloss | 8.01417e-05 | [-0.001681,0.002011] | [-0.001759,0.001997] | 0.4730 | 0.9623 | 1.0000 | 4734 |
| roi | nhlpts_Mprim_edge02 | roi_postfee | 0.000436336 | [-0.05984,0.06081] | [-0.04433,0.05013] | 0.5090 | 0.9910 | 1.0000 | 328 |
| roi | nfl_Mctrl_edge02 | roi_postfee | -0.0109681 | [-0.08902,0.06466] | [-0.0845,0.06013] | 0.6010 | 0.9910 | 1.0000 | 180 |
| proper_score | nfl_C6_opp_resid_recyds_vs_B1 | brier | -0.000122575 | [-0.0008796,0.0007003] | [-0.0008956,0.0005698] | 0.6150 | 0.9910 | 1.0000 | 7395 |
| roi | nhlsog_Mprim_edge0 | roi_postfee | -0.00252854 | [-0.02523,0.01998] | [-0.02204,0.01716] | 0.6160 | 0.9910 | 1.0000 | 1538 |
| proper_score | nfl_C6_opp_resid_recyds_vs_B1 | logloss | -0.000251098 | [-0.001772,0.001398] | [-0.001799,0.001132] | 0.6180 | 0.9910 | 1.0000 | 7395 |
| diag2026_continuous | nfl2026_D4_late_deep_vs_ctrl | mae_improvement | -0.00541748 | [-0.03365,0.02068] | [-0.02668,0.01232] | 0.6900 | 0.9910 | 1.0000 | 2056 |
| proper_score | nfl_C1_adot_ma20_vs_B1 | logloss | -0.000446245 | [-0.001732,0.001029] | [-0.001793,0.0007983] | 0.7490 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_C1_adot_ma20_vs_B1 | brier | -0.000222789 | [-0.0008656,0.0005132] | [-0.0008935,0.0003968] | 0.7500 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_C4_yac_ma20_vs_B1 | brier | -0.000331619 | [-0.001077,0.0004317] | [-0.001062,0.0003812] | 0.8340 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_C4_yac_ma20_vs_B1 | logloss | -0.000665225 | [-0.002161,0.0008644] | [-0.002126,0.0007618] | 0.8340 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_C5_route_proxy_vs_B1 | logloss | -0.000694537 | [-0.001822,0.0006677] | [-0.001973,0.0005632] | 0.8530 | 0.9910 | 1.0000 | 7395 |

Full ledger (all tests):

| family | cell | metric | est | p | BH q | Holm | n |
|---|---|---|---:|---:|---:|---:|---:|
| proper_score | nfl_M0_vs_B1 | brier | -0.000435191 | 0.9860 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_M0_vs_B1 | logloss | -0.000871465 | 0.9860 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_Mctrl_vs_B1 | brier | -0.000361138 | 0.9090 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_Mctrl_vs_B1 | logloss | -0.000723047 | 0.9090 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_Mprim_vs_B1 | brier | -0.000316047 | 0.8760 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_Mprim_vs_B1 | logloss | -0.000632775 | 0.8760 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_C1_adot_ma20_vs_B1 | brier | -0.000222789 | 0.7500 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_C1_adot_ma20_vs_B1 | logloss | -0.000446245 | 0.7490 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_C2_adot_vol_vs_B1 | brier | -0.000369647 | 0.9080 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_C2_adot_vol_vs_B1 | logloss | -0.000740082 | 0.9080 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_C3_adot_tail_vs_B1 | brier | -0.000318487 | 0.8590 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_C3_adot_tail_vs_B1 | logloss | -0.000637597 | 0.8590 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_C4_yac_ma20_vs_B1 | brier | -0.000331619 | 0.8340 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_C4_yac_ma20_vs_B1 | logloss | -0.000665225 | 0.8340 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_C5_route_proxy_vs_B1 | brier | -0.000346566 | 0.8540 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_C5_route_proxy_vs_B1 | logloss | -0.000694537 | 0.8530 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_C6_opp_resid_recyds_vs_B1 | brier | -0.000122575 | 0.6150 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_C6_opp_resid_recyds_vs_B1 | logloss | -0.000251098 | 0.6180 | 0.9910 | 1.0000 | 7395 |
| proper_score | nfl_Mprim_vs_Mctrl | brier | 4.50914e-05 | 0.2540 | 0.9623 | 1.0000 | 7395 |
| proper_score | nfl_Mprim_vs_Mctrl | logloss | 9.02718e-05 | 0.2540 | 0.9623 | 1.0000 | 7395 |
| roi | nfl_Mprim_edge0 | roi_postfee | -0.0292661 | 0.9820 | 0.9910 | 1.0000 | 1411 |
| roi | nfl_Mprim_edge02 | roi_postfee | 0.0108828 | 0.3940 | 0.9623 | 1.0000 | 200 |
| roi | nfl_Mctrl_edge0 | roi_postfee | -0.0346153 | 0.9910 | 0.9910 | 1.0000 | 1400 |
| roi | nfl_Mctrl_edge02 | roi_postfee | -0.0109681 | 0.6010 | 0.9910 | 1.0000 | 180 |
| residual | nfl_Mprim_highmismatch_over | hit_minus_B1 | -0.0328317 | 0.9790 | 0.9910 | 1.0000 | 2476 |
| proper_score | nhlsog_M0_vs_B1 | brier | 0.000284816 | 0.2110 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_M0_vs_B1 | logloss | 0.000580025 | 0.2110 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_Mctrl_vs_B1 | brier | 0.000229166 | 0.2590 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_Mctrl_vs_B1 | logloss | 0.000460927 | 0.2620 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_Mprim_vs_B1 | brier | 0.000100625 | 0.4050 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_Mprim_vs_B1 | logloss | 0.000198461 | 0.4070 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_C10_opp_shot_luck_vs_B1 | brier | 0.000108556 | 0.3850 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_C10_opp_shot_luck_vs_B1 | logloss | 0.000214485 | 0.3870 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_C11_pdo10_vs_B1 | brier | 0.000237497 | 0.2610 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_C11_pdo10_vs_B1 | logloss | 0.000477469 | 0.2610 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_C12_opp_pdo10_vs_B1 | brier | 0.000219503 | 0.2680 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_C12_opp_pdo10_vs_B1 | logloss | 0.000441802 | 0.2680 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_C13_sog_trend_vs_B1 | brier | 0.000157822 | 0.3160 | 0.9623 | 1.0000 | 4178 |
| proper_score | nhlsog_C13_sog_trend_vs_B1 | logloss | 0.0003135 | 0.3190 | 0.9623 | 1.0000 | 4178 |
| roi | nhlsog_Mprim_edge0 | roi_postfee | -0.00252854 | 0.6160 | 0.9910 | 1.0000 | 1538 |
| roi | nhlsog_Mprim_edge02 | roi_postfee | -0.0345133 | 0.9400 | 0.9910 | 1.0000 | 370 |
| proper_score | nhlpts_M0_vs_B1 | brier | 0.000142606 | 0.3600 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlpts_M0_vs_B1 | logloss | 0.000332755 | 0.3460 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlpts_Mctrl_vs_B1 | brier | 0.000117551 | 0.3950 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlpts_Mctrl_vs_B1 | logloss | 0.0002436 | 0.3910 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlpts_Mprim_vs_B1 | brier | 0.000178047 | 0.3590 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlpts_Mprim_vs_B1 | logloss | 0.000369378 | 0.3580 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlpts_C10p_opp_shot_luck_vs_B1 | brier | 6.48169e-05 | 0.4550 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlpts_C10p_opp_shot_luck_vs_B1 | logloss | 0.000127582 | 0.4560 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlpts_C12p_opp_pdo10_vs_B1 | brier | 3.78751e-05 | 0.4700 | 0.9623 | 1.0000 | 4734 |
| proper_score | nhlpts_C12p_opp_pdo10_vs_B1 | logloss | 8.01417e-05 | 0.4730 | 0.9623 | 1.0000 | 4734 |
| roi | nhlpts_Mprim_edge0 | roi_postfee | -0.0376554 | 0.9910 | 0.9910 | 1.0000 | 1028 |
| roi | nhlpts_Mprim_edge02 | roi_postfee | 0.000436336 | 0.5090 | 0.9910 | 1.0000 | 328 |
| diag2026_continuous | nfl2026_D1_deep_mismatch_vs_ctrl | mae_improvement | -0.0108356 | 0.9380 | 0.9910 | 1.0000 | 2056 |
| diag2026_continuous | nfl2026_D2_middle_mismatch_vs_ctrl | mae_improvement | 0.00842183 | 0.0580 | 0.9623 | 1.0000 | 2056 |
| diag2026_continuous | nfl2026_D3_rz_mismatch_vs_ctrl | mae_improvement | -0.0139698 | 0.9690 | 0.9910 | 1.0000 | 2056 |
| diag2026_continuous | nfl2026_D4_late_deep_vs_ctrl | mae_improvement | -0.00541748 | 0.6900 | 0.9910 | 1.0000 | 2056 |
| diag2026_continuous | nfl2026_D5_entropy_x_oppdeep_vs_ctrl | mae_improvement | -0.00917705 | 0.9180 | 0.9910 | 1.0000 | 2056 |
| diag2026_continuous | nfl2026_D6_yac_drift_vs_ctrl | mae_improvement | 0.012372 | 0.4160 | 0.9623 | 1.0000 | 2056 |

## 4. ROI cells, folds, diagnostic

- Folds: {"nfl_proxy": [{"train": "2023-24", "test": "2024-25", "n_train": 3760, "n_test": 3084, "gid_overlap": 0}, {"train": "2023-24+2024-25", "test": "2025-26", "n_train": 6844, "n_test": 4311, "gid_overlap": 0}], "nhl_player_shots_on_goal": [{"train": "2023-24", "test": "2024-25", "n_train": 1470, "n_test": 1298, "gid_overlap": 0}, {"train": "2023-24+2024-25", "test": "2025-26", "n_train": 2768, "n_test": 1332, "gid_overlap": 0}, {"train": "2023-24+2024-25+2025-26", "test": "2026-27", "n_train": 4100, "n_test": 1548, "gid_overlap": 0}], "nhl_player_points": [{"train": "2023-24", "test": "2024-25", "n_train": 1577, "n_test": 1415, "gid_overlap": 0}, {"train": "2023-24+2024-25", "test": "2025-26", "n_train": 2992, "n_test": 1466, "gid_overlap": 0}, {"train": "2023-24+2024-25+2025-26", "test": "2026-27", "n_train": 4458, "n_test": 1853, "gid_overlap": 0}]}
- ROI detail: {"nfl_Mprim_edge0": {"n": 1411, "dates": 97, "roi": -0.029266108720623137, "ci_game": [-0.05653797603390882, -0.0006592052152097008], "ci_date": [-0.05878309448558988, -0.0036798627167164834], "p_game": 0.979, "p_date": 0.982, "placebo_mean": -0.029285187447939794, "placebo_p": 0.465, "mean_ask": 0.5174163567716508, "hit": 0.5081502480510276}, "nfl_Mprim_edge02": {"n": 200, "dates": 72, "roi": 0.010882761627681647, "ci_game": [-0.06141037061466647, 0.08785408101079684], "ci_date": [-0.055040127263401906, 0.076757778347782], "p_game": 0.394, "p_date": 0.383, "placebo_mean": 0.01086299255354073, "placebo_p": 0.47, "mean_ask": 0.5141172383723184, "hit": 0.545}, "nfl_Mctrl_edge0": {"n": 1400, "dates": 97, "roi": -0.03461533702237806, "ci_game": [-0.06500472470628876, -0.008368649284747495], "ci_date": [-0.06577536039355751, -0.006459647199632161], "p_game": 0.991, "p_date": 0.989, "placebo_mean": -0.03463732042388075, "placebo_p": 0.485, "mean_ask": 0.5174724798795208, "hit": 0.5028571428571429}, "nfl_Mctrl_edge02": {"n": 180, "dates": 70, "roi": -0.010968131797033006, "ci_game": [-0.08902013791806151, 0.0646575598058868], "ci_date": [-0.0845035313089039, 0.060132748374929504], "p_game": 0.571, "p_date": 0.601, "placebo_mean": -0.0109931796013021, "placebo_p": 0.455, "mean_ask": 0.5131903540192553, "hit": 0.5222222222222223}, "nhlsog_Mprim_edge0": {"n": 1538, "dates": 193, "roi": -0.0025285364664641838, "ci_game": [-0.02522829973925912, 0.01998200597974034], "ci_date": [-0.022041223048284306, 0.017158968834771998], "p_game": 0.561, "p_date": 0.616, "placebo_mean": -0.002549882315888061, "placebo_p": 0.49, "mean_ask": 0.4961826326953328, "hit": 0.5136540962288687}, "nhlsog_Mprim_edge02": {"n": 370, "dates": 126, "roi": -0.034513291338265466, "ci_game": [-0.08492657722372846, 0.014889972949654969], "ci_date": [-0.08343935632504426, 0.007256583054689515], "p_game": 0.921, "p_date": 0.94, "placebo_mean": -0.03454564448895848, "placebo_p": 0.47, "mean_ask": 0.4739727507977249, "hit": 0.4594594594594595}, "nhlpts_Mprim_edge0": {"n": 1028, "dates": 129, "roi": -0.037655364870971667, "ci_game": [-0.07064315038328128, -0.0030300425806121713], "ci_date": [-0.06828945242602455, -0.006245916324890351], "p_game": 0.984, "p_date": 0.991, "placebo_mean": -0.03767134778244935, "placebo_p": 0.465, "mean_ask": 0.5050191781005436, "hit": 0.48735408560311283}, "nhlpts_Mprim_edge02": {"n": 328, "dates": 57, "roi": 0.0004363361311380644, "ci_game": [-0.05983884530304175, 0.06081020836642133], "ci_date": [-0.04432842164818219, 0.05013163727754918], "p_game": 0.472, "p_date": 0.509, "placebo_mean": 0.0004301475028506441, "placebo_p": 0.495, "mean_ask": 0.4887404931371546, "hit": 0.5091463414634146}}
- NFL-2026 diagnostic: {"n": 2521, "games": 199, "dates": 46, "weeks": [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16], "base_mae": 20.109868900781265, "n_test": 2056, "D1_deep_mismatch": {"mae": 20.12070451191029, "mae_imp": -0.010835611129021979}, "D2_middle_mismatch": {"mae": 20.101447075431366, "mae_imp": 0.008421825349897164}, "D3_rz_mismatch": {"mae": 20.123838699592554, "mae_imp": -0.013969798811289182}, "D4_late_deep": {"mae": 20.115286380916043, "mae_imp": -0.005417480134774231}, "D5_entropy_x_oppdeep": {"mae": 20.11904594985682, "mae_imp": -0.009177049075551749}, "D6_yac_drift": {"mae": 20.097496892204, "mae_imp": 0.01237200857727097}}
- Residuals: {"nfl_highmismatch": {"n": 2476, "resid": -0.03283169440143332}}

## 5. Gate and verdict

- EDGE gate requires (on a primary cell): post-fee ROI>0, both clustered CI lowers>0, BH<=0.05 & Holm<=0.05, n>=50 over >=15 ET dates, consistent folds, beats B1 close and Kalshi mid on Brier+log-loss, beats price-matched placebo. Primary cells are INCONCLUSIVE (no PBP×price overlap); proxy ROI gate rows: [('nfl_Mprim_edge0', False, False, False, False, False, True), ('nhlsog_Mprim_edge0', False, False, False, False, False, True), ('nhlpts_Mprim_edge0', False, False, False, False, False, True)]. **Verdict: INCONCLUSIVE**, EDGE=False, DEPLOYABLE_FIX=False.
- Why not NO EDGE: the brief's INCONCLUSIVE is defined for missing required data/sample; the distributional PBP test—the actual hypothesis—was never evaluable. Proxy tests are reported in full above and show no gate-passing edge.
- Next branches: (1) multi-season NFL PBP with pass_location/depth by down/zone + contemporaneous props; rerun frozen P-NFL. (2) multi-season NHL shot-location PBP with defending-team suppression cells + SOG/points props.

## 6. Artifacts

- Report: `research/freebuff_runs/fbq961_feat_nfl_nhl_scheme_geometry_matchups.md`
- Metrics: `research/freebuff_runs/fbq961_feat_nfl_nhl_scheme_geometry_matchups.json`
- Script: `research/freebuff_runs/fbq961_feat_nfl_nhl_scheme_geometry_matchups.py`
- OOS predictions CSV kept: False (only for EDGE/DEPLOYABLE FIX).
