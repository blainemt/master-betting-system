# FBQ-320: Pre-registered low-multiplicity audit of NHL same-team high-usage Points-NO stacks (K=2, K=3) x game regimes

## Bottom line
**Verdict: DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True).

- Pre-registered 12 cells = 2 K values x 3 game regimes x 2 lines (line 0.5 primary, line 1.5 stability).
- High-usage rule: top-3 players per `(gid, team)` by strictly-prior rolling `toi_prior`; exact `pp_unit==1` does not exist because `pp_unit` is a continuous PP-time share (min=0.000, max=0.667).
- Regimes: all games; road underdog (team away and home close win prob `close_p_ml > 0.5`); low implied total / tight defensive (`close_tot <= 5.5`).
- Empirical RFQ haircut: K=2 H=0.982554128699368 (n=1); K=3 nearest <=4-leg H=0.9679919268889534 (n=2); <=10-leg standard H=0.9660454582842902. Primary grid H: K=2 -> 0.9825, K=3 -> 0.9660.
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 zero-refit 2026-27 (available contracts 2026-10-07..2026-10-20). Zero gid overlap and strict date order in all folds; Nov 28-29 excluded.
- Full-family multiplicity over 144 non-empty tests (all 12 cells x folds x 6 metrics/clusters where bootstrap is defined): BH q<=0.05=38, Holm<=0.05=0, min BH q=0.008462126109184934, min Holm p=0.14385614385614387.

## Folds
| Fold | Train | Test | gid overlap | test games | test date range |
|---|---|---|---:|---:|---|
| F1 | 2023-24 | 2024-25 | 0 | 96 | 2024-10-04..2025-04-17 |
| F2 | 2023-24, 2024-25 | 2025-26 | 0 | 92 | 2025-10-07..2026-04-16 |
| F3 | 2023-24, 2024-25, 2025-26 | 2026-27 | 0 | 96 | 2026-10-07..2026-10-20 |

## Primary line 0.5 results (F1 and F2)
Points-NO stacks. Lift = joint NO hit / product of mean marginal NO probs. ROI is post-fee taker at primary H (K=2 H=0.9825; K=3 H=0.9660) with combo price = prod(NO asks)/H. CIs are B=1000 gid/date cluster bootstrap.

| Cell | Fold | n | games | joint | prod_m | lift [gid CI] / [date CI] | phi | h_crit_pre | h_crit_taker | ROI taker [gid CI] / [date CI] | q_lift_gid | q_roi_gid |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|
| line0.5_K2_all | F1 | 576 | 96 | 0.3073 | 0.2520 | 1.2194 [1.021, 1.418] / [1.036, 1.417] | 0.1651 | 0.9315755368221269 | 0.9946246230999907 | -0.0114 [-0.171, 0.149] / [-0.159, 0.150] | 0.07192807192807192 | 0.6135682499318863 |
| line0.5_K2_all | F2 | 552 | 92 | 0.3496 | 0.2603 | 1.3432 [1.127, 1.588] / [1.130, 1.569] | 0.2031 | 0.8438236191834769 | 0.8942834468310967 | 0.0938 [-0.082, 0.293] / [-0.081, 0.278] | 0.024802783423473078 | 0.27433032084194875 |
| line0.5_K2_road_underdog | F1 | 177 | 59 | 0.2938 | 0.2739 | 1.0727 [0.727, 1.480] / [0.746, 1.439] | 0.0484 | 1.0615434734214246 | 1.1365093806447208 | -0.1286 [-0.410, 0.194] / [-0.394, 0.167] | 0.46722508260969803 | 0.8369812006175643 |
| line0.5_K2_road_underdog | F2 | 180 | 60 | 0.3667 | 0.2800 | 1.3095 [0.943, 1.638] / [0.953, 1.674] | 0.2607 | 0.8618024042421927 | 0.9113757199164352 | 0.0744 [-0.226, 0.344] / [-0.218, 0.375] | 0.13393503048675462 | 0.44770183087940096 |
| line0.5_K2_low_total_tight | F1 | 318 | 53 | 0.3050 | 0.2501 | 1.2195 [0.969, 1.470] / [0.992, 1.491] | 0.0960 | 0.9332788087948808 | 0.9973344106324051 | -0.0139 [-0.217, 0.191] / [-0.199, 0.201] | 0.13393503048675462 | 0.6127612845170097 |
| line0.5_K2_low_total_tight | F2 | 228 | 38 | 0.3816 | 0.2712 | 1.4072 [1.067, 1.792] / [1.065, 1.757] | 0.1723 | 0.8069737259547167 | 0.8516098272447883 | 0.1455 [-0.130, 0.457] / [-0.133, 0.431] | 0.049213943950786064 | 0.27433032084194875 |
| line0.5_K3_all | F1 | 192 | 96 | 0.2031 | 0.1261 | 1.6112 [1.194, 2.015] / [1.200, 2.073] | 0.1631 | 0.7508679704690417 | 0.8132144084502257 | 0.1867 [-0.122, 0.488] / [-0.117, 0.525] | 0.015984015984015984 | 0.25894105894105895 |
| line0.5_K3_all | F2 | 184 | 92 | 0.2609 | 0.1319 | 1.9776 [1.520, 2.489] / [1.519, 2.445] | 0.2100 | 0.6114409568246922 | 0.6564340399817765 | 0.4593 [0.128, 0.839] / [0.124, 0.797] | 0.008462126109184934 | 0.024802783423473078 |
| line0.5_K3_road_underdog | F1 | 59 | 59 | 0.1695 | 0.1432 | 1.1838 [0.570, 1.905] / [0.569, 1.964] | 0.0481 | 1.0293480952974765 | 1.1188566253233438 | -0.1331 [-0.585, 0.393] / [-0.583, 0.438] | 0.44770183087940096 | 0.7512487512487513 |
| line0.5_K3_road_underdog | F2 | 60 | 60 | 0.2833 | 0.1474 | 1.9225 [1.269, 2.688] / [1.224, 2.673] | 0.2641 | 0.6198712568128486 | 0.6635901363865506 | 0.4372 [-0.047, 1.017] / [-0.087, 1.006] | 0.024802783423473078 | 0.13393503048675462 |
| line0.5_K3_low_total_tight | F1 | 106 | 53 | 0.2075 | 0.1246 | 1.6656 [1.096, 2.217] / [1.078, 2.244] | 0.0949 | 0.7290814066330932 | 0.7889715172615861 | 0.2233 [-0.192, 0.628] / [-0.206, 0.646] | 0.04795204795204795 | 0.27433032084194875 |
| line0.5_K3_low_total_tight | F2 | 76 | 38 | 0.2763 | 0.1401 | 1.9718 [1.270, 2.782] / [1.292, 2.719] | 0.2034 | 0.6166646617465646 | 0.6607121375856049 | 0.4467 [-0.065, 1.035] / [-0.054, 0.999] | 0.024802783423473078 | 0.13393503048675462 |

## ROI across RFQ haircut grid H in {0.85, 0.90, 0.9660, 0.9825} (taker / maker)
| Cell | Fold | n | H=0.85 T/M | H=0.90 T/M | H=0.9660 T/M | H=0.9825 T/M | h_crit_taker |
|---|---|---:|---|---|---|---|---:|
| line0.5_K2_all | F1 | 576 | -0.1385/-0.1139 | -0.0906/-0.0633 | -0.0271/0.0031 | -0.0114/0.0197 | 0.9946246230999907 |
| line0.5_K2_all | F2 | 552 | -0.0473/-0.0209 | 0.0061/0.0350 | 0.0763/0.1085 | 0.0938/0.1268 | 0.8942834468310967 |
| line0.5_K2_road_underdog | F1 | 177 | -0.2407/-0.2205 | -0.1984/-0.1760 | -0.1425/-0.1173 | -0.1286/-0.1027 | 1.1365093806447208 |
| line0.5_K2_road_underdog | F2 | 180 | -0.0640/-0.0395 | -0.0118/0.0154 | 0.0572/0.0877 | 0.0744/0.1057 | 0.9113757199164352 |
| line0.5_K2_low_total_tight | F1 | 318 | -0.1403/-0.1156 | -0.0926/-0.0652 | -0.0296/0.0011 | -0.0139/0.0176 | 0.9973344106324051 |
| line0.5_K2_low_total_tight | F2 | 228 | -0.0018/0.0250 | 0.0537/0.0836 | 0.1273/0.1607 | 0.1455/0.1799 | 0.8516098272447883 |
| line0.5_K3_all | F1 | 192 | 0.0450/0.0723 | 0.1046/0.1318 | 0.1867/0.2099 | 0.2057/0.2293 | 0.8132144084502257 |
| line0.5_K3_all | F2 | 184 | 0.2838/0.3198 | 0.3590/0.3933 | 0.4593/0.4897 | 0.4841/0.5136 | 0.6564340399817765 |
| line0.5_K3_road_underdog | F1 | 59 | -0.2331/-0.2126 | -0.1901/-0.1686 | -0.1331/-0.1108 | -0.1187/-0.0964 | 1.1188566253233438 |
| line0.5_K3_road_underdog | F2 | 60 | 0.2651/0.3080 | 0.3408/0.3811 | 0.4372/0.4771 | 0.4636/0.5010 | 0.6635901363865506 |
| line0.5_K3_low_total_tight | F1 | 106 | 0.0763/0.1038 | 0.1380/0.1651 | 0.2233/0.2454 | 0.2433/0.2654 | 0.7889715172615861 |
| line0.5_K3_low_total_tight | F2 | 76 | 0.2739/0.3129 | 0.3463/0.3862 | 0.4467/0.4824 | 0.4726/0.5064 | 0.6607121375856049 |

## Shutout diagnostic (does same-team shutout frequency explain the lift?)
Team shutout = sum of skater goals for the team in the game equals 0. In a shutout, every Points-NO leg hits. Non-shutout lift tests residual co-movement after removing shutout games.
| Cell | Fold | shutout freq | hit in shutout | lift all | lift if shutout-only | non-shutout lift [gid CI] / [date CI] | non-shutout ROI taker | excess share explained |
|---|---|---:|---:|---:|---:|---|---:|---:|
| line0.5_K2_all | F1 | 0.036458333333333336 | 1.0 | 1.2193502379704708 | 1.108417210084041 | 1.1151057807482452 [0.933, 1.317] / [0.930, 1.311] | -0.09625303915839864 | 0.4942652950239168 |
| line0.5_K2_all | F2 | 0.059782608695652176 | 1.0 | 1.343191423134558 | 1.1647213001689285 | 1.1908656144094036 [0.967, 1.414] / [0.966, 1.411] | -0.029850623440917868 | 0.479969163169747 |
| line0.5_K2_road_underdog | F1 | 0.0 | None | 1.0727405233060683 | 1.0 | 1.0727405233060683 [0.741, 1.425] / [0.755, 1.419] | -0.12859100017262565 | 0.0 |
| line0.5_K2_road_underdog | F2 | 0.05 | 1.0 | 1.3094900378020153 | 1.1193205028770148 | 1.2021459379440445 [0.867, 1.577] / [0.847, 1.567] | -0.014541525915277867 | 0.3855390749389663 |
| line0.5_K2_low_total_tight | F1 | 0.02830188679245283 | 1.0 | 1.2195404661018154 | 1.0857651872148144 | 1.1375422943851723 [0.898, 1.405] / [0.880, 1.397] | -0.0802300386630955 | 0.3906577622689359 |
| line0.5_K2_low_total_tight | F2 | 0.06578947368421052 | 1.0 | 1.407240750914149 | 1.1803028001769003 | 1.2420219482079597 [0.887, 1.590] / [0.898, 1.586] | 0.012083852820395745 | 0.44274252950415083 |
| line0.5_K3_all | F1 | 0.036458333333333336 | 1.0 | 1.611165836651401 | 1.253383172131313 | 1.3710670272059802 [0.981, 1.786] / [0.950, 1.769] | 0.009013013436153045 | 0.41458988205166725 |
| line0.5_K3_all | F2 | 0.059782608695652176 | 1.0 | 1.9775938519935314 | 1.385163180973266 | 1.6356793782146708 [1.184, 2.100] / [1.194, 2.094] | 0.20970491942722294 | 0.39399100166989875 |
| line0.5_K3_road_underdog | F1 | 0.0 | None | 1.183764232383962 | 1.0 | 1.183764232383962 [0.560, 1.915] / [0.555, 1.934] | -0.1331316766009818 | 0.0 |
| line0.5_K3_road_underdog | F2 | 0.05 | 1.0 | 1.9224755141500547 | 1.2751962277719204 | 1.6915851030529878 [0.973, 2.389] / [0.948, 2.423] | 0.2634367829008241 | 0.2983236124435011 |
| line0.5_K3_low_total_tight | F1 | 0.02830188679245283 | 1.0 | 1.6656230520429816 | 1.200234140216516 | 1.4782521126315968 [0.990, 2.087] / [0.949, 2.042] | 0.08573749352719748 | 0.3008221238761818 |
| line0.5_K3_low_total_tight | F2 | 0.06578947368421052 | 1.0 | 1.971754684533314 | 1.4082800058319491 | 1.6001980325496323 [0.887, 2.368] / [0.907, 2.389] | 0.1779960314305658 | 0.42014719592324473 |

## Stability across line 0.5 vs line 1.5 (line 1.5 cells, F1/F2/F3)
Line 1.5 requires 3 players with a line-1.5 contract in the team-game; many team-games have fewer than 3, so line-1.5 samples are far below the n>=50 gate. Reported as pre-registered stability cells, not deployable candidates.

| Cell | Fold | n | lift | ROI taker primary | below_min_n_gate |
|---|---|---:|---:|---:|---|
| line1.5_K2_all | F1 | 12 | 1.5667525082030003 | 0.30041848628257084 | True |
| line1.5_K2_all | F2 | 9 | 2.6209955368892395 | 1.180967330553277 | True |
| line1.5_K2_all | F3 | 21 | 1.3892285823009178 | 0.13902008385851353 | True |
| line1.5_K2_low_total_tight | F1 | 3 | 0.0 | -1.0 | True |
| line1.5_K3_all | F1 | 4 | 2.202344675247806 | 0.6547792888909234 | True |
| line1.5_K3_all | F2 | 3 | 4.301502266069109 | 2.2181068712487995 | True |
| line1.5_K3_all | F3 | 7 | 2.1469509400831503 | 0.5767520791862696 | True |
| line1.5_K3_low_total_tight | F1 | 1 | 0.0 | -1.0 | True |

## F3 zero-refit 2026-27 sanity (line 0.5, secondary)
Available verified contracts for 2026-27 run 2026-10-07..2026-10-20; no Dec-2026 contract rows exist in the parquet, so this is an early-2026-27 proxy check, not a Dec-2026 real-ask evaluation.

| Cell | n | games | lift [gid CI] / [date CI] | ROI taker primary | ROI grid H=0.85..0.9825 (taker) |
|---|---:|---:|---|---:|---|
| line0.5_K2_all | 576 | 96 | 1.1344 [0.984, 1.281] / [0.977, 1.317] | -0.07381946051792107 | -0.1935 / -0.1483 / -0.0886 / -0.0738 |
| line0.5_K2_road_underdog | 201 | 67 | 1.2454 [0.970, 1.527] / [1.076, 1.409] | 0.019532910199821896 | -0.1123 / -0.0623 / 0.0032 / 0.0195 |
| line0.5_K2_low_total_tight | 198 | 33 | 1.2437 [1.009, 1.482] / [1.086, 1.444] | 0.012447908589396059 | -0.1182 / -0.0688 / -0.0037 / 0.0124 |
| line0.5_K3_all | 192 | 96 | 1.3735 [1.063, 1.705] / [1.022, 1.730] | 0.0016840256569566156 | -0.1149 / -0.0652 / 0.0017 / 0.0176 |
| line0.5_K3_road_underdog | 67 | 67 | 1.6513 [1.077, 2.226] / [1.306, 1.999] | 0.20922763830754865 | 0.0669 / 0.1273 / 0.2092 / 0.2285 |
| line0.5_K3_low_total_tight | 66 | 33 | 1.5639 [1.092, 2.055] / [1.263, 1.938] | 0.1366276295185236 | 0.0034 / 0.0599 / 0.1366 / 0.1548 |

## Gate details
- EDGE candidates: []
- DEPLOYABLE_FIX candidates (full all-games universe): ['line0.5_K3_all']
- DEPLOYABLE_FIX candidates (any regime): ['line0.5_K3_all', 'line0.5_K3_low_total_tight']
- Headline primary cell (max min-F1/F2 lift, n>=50): `line0.5_K3_low_total_tight`
- Gate at each H grid value (positive ROI CI both clusters both folds; uses primary-H full-family q): {"0.85": {"positive_roi_ci_both_clusters_both_folds_exists": false, "note": "uses full-family q from primary H only; CI check at this H"}, "0.9": {"positive_roi_ci_both_clusters_both_folds_exists": false, "note": "uses full-family q from primary H only; CI check at this H"}, "0.966": {"positive_roi_ci_both_clusters_both_folds_exists": false, "note": "uses full-family q from primary H only; CI check at this H"}, "0.9825": {"positive_roi_ci_both_clusters_both_folds_exists": false, "note": "uses full-family q from primary H only; CI check at this H"}}

## Frozen evaluator
- Completed 12 compact primary line-0.5 F1/F2 variants (n>=50); metrics in `fbq320_work/eval/`. All temp prediction CSVs deleted.

## Limitations
- Contract asks are historical sportsbook reciprocal-decimal NO prices, not executable Kalshi combo asks; ROI is a proxy scaled by RFQ haircut H.
- K=3 empirical RFQ sample is absent; H3 is proxied from <=4-leg fills. K=2 exact fill sample is n=1.
- `pp_unit==1` is not present in the data; `pp_unit` is a continuous PP share. The pre-registered top-3 prior-TOI high-usage proxy is used instead.
- `close_p_ml` is a game-level home win probability (identical for both teams); road-underdog classification relies on this interpretation.
- Line 1.5 stability cells have small n because line-1.5 contracts exist for few players per team-game.
- F3 covers early 2026-27 only; no Dec-2026 real-ask rows exist in verified parquet.

## 5-line verified summary
1. FBQ-320 audited 12 pre-registered NHL same-team top-3 prior-TOI Points-NO stack cells (K=2/K=3 x all/road-underdog/low-total x line 0.5/1.5); folds F1/F2/F3 had zero gid overlap, strict date order, Nov 28-29 excluded; full-family BH+Holm over 144 tests.
2. Empirical RFQ haircut: K=2 H=0.982554128699368 (n=1); K=3 nearest <=4-leg H=0.9679919268889534 (n=2); <=10-leg standard H=0.9660454582842902; ROI evaluated at H in {0.85, 0.90, 0.9660, 0.9825}.
3. Headline `line0.5_K3_low_total_tight`: F1 lift=1.6656230520429816 CI gid=[1.0963197842343322, 2.2167346162525594] ROI_taker=0.2232865866640862 q_roi_gid=0.27433032084194875; F2 lift=1.971754684533314 CI gid=[1.2696974590689107, 2.782188788398198] ROI_taker=0.4467040912840297 q_roi_gid=0.13393503048675462.
4. Verdict: DEPLOYABLE FIX (EDGE=False, DEPLOYABLE_FIX=True); BH q<=0.05=38, Holm<=0.05=0, min BH q=0.008462126109184934; shutout-frequency diagnostic and line 0.5 vs 1.5 stability in JSON/report.
5. Artifacts: `fbq320_nhl_focused_preregistered_same_team_points_no_shutout_stacks.py/.json/.md` and compact `fbq320_work/eval/`; no SQLite opened, no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git push.
