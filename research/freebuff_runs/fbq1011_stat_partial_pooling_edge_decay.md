# FBQ-1011: Empirical-Bayes pooling to distinguish persistent lanes from discovery winners

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: moderate.

**Strongest counterargument (first):** Market devig/fair already absorbs most systematic bias per market/side/band; EB shrinkage pulls small-sample residuals toward zero (especially where game-cluster variance is large), so any apparent positive delta is likely noise or already priced into vig. Additionally B1_market_close is unavailable for a strict beat-B1 gate and F3 market mapping differs from fs_parlay markets.

Research only. Read-only derived inputs (`fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz` schema-checked, quote_time_log snapshots, `results.jsonl`, `data/lake/lake.duckdb` read-only, `research/feature_mart/pbp/nba_player_box.parquet`). No DB writes, no bets, no trading APIs, no live models/daemons touched. No synthetic-ask ROI claims (`translated_main_fair` excluded; 0 fair==ask rows in used data).

## Preregistration (before scoring)
- Primary: H1 normal-normal EB shrinkage of game-clustered residual delta = mean(hit-fair) per fixed cell (sport, market, side, price_band), sport-specific tau2; expanding walk-forward OOS. p_model = clip(fair + delta_shrunk,0.01,0.99).
- H2: AR(1) decay of cell residuals across seasons (rho * last-season delta).
- H3: compare EB vs unshrunk cell-selection (train z>1.0, n_games>=10) vs raw market.
- Hierarchy: sport -> market -> side -> price_band; bands ['0.05-0.35', '0.35-0.45', '0.45-0.55', '0.55-0.65', '0.65-0.75', '0.75-0.85', '0.85-0.95', '0.95-0.99'].
- Split: train 2023-24 -> test 2024-25; train 2023-24+2024-25 -> test 2025-26 (per sport where available). No Nov 28-29 2026 fit. F3 Dec 2026 secondary expanding-date check.

## Data
- fs_parlay_legs real-vig rows (translated_main_fair excluded): 318,415 rows, sports=['NBA', 'NCAAB', 'NFL', 'NHL'], seasons=['2023-24', '2024-25', '2025-26'], dates 2023-09-07..2026-04-16.
- F3 real Kalshi panel (quote_time_log + results.jsonl, latest pregame snapshot per ticker, spread<=0.05, ask_valid): 35,904 rows, 24 ET dates (2026-12-03..2026-12-29).
- NBA lake join coverage for feature discovery: n/a of NBA rows (0 rows).
- Maker-fill sim: NOT run (shadow_sim.parquet unavailable per instructions); no maker-ROI claim.

## H1/H2/H3 fold results (fs_parlay_legs real-vig, OOS)
| fold | sport | model | n | dates | games | logloss | brier | delta vs market logloss |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| train_2023-24_test_2024-25 | NBA | market_fair | 50510 | 162 | 439 | 0.682447 | 0.244764 | +0.000000 |
| train_2023-24_test_2024-25 | NBA | eb_shrunk | 50510 | 162 | 439 | 0.682447 | 0.244764 | -0.000000 |
| train_2023-24_test_2024-25 | NBA | ar1 | 50510 | 162 | 439 | 0.682447 | 0.244764 | -0.000000 |
| train_2023-24_test_2024-25 | NBA | unshrunk | 50510 | 162 | 439 | 0.682245 | 0.244676 | -0.000202 |
| train_2023-24_test_2024-25 | NFL | market_fair | 27650 | 51 | 193 | 0.675234 | 0.241326 | +0.000000 |
| train_2023-24_test_2024-25 | NFL | eb_shrunk | 27650 | 51 | 193 | 0.675398 | 0.241413 | +0.000164 |
| train_2023-24_test_2024-25 | NFL | ar1 | 27650 | 51 | 193 | 0.675234 | 0.241326 | -0.000000 |
| train_2023-24_test_2024-25 | NFL | unshrunk | 27650 | 51 | 193 | 0.676241 | 0.241793 | +0.001007 |
| train_2023-24_test_2024-25 | NHL | market_fair | 6070 | 96 | 96 | 0.681351 | 0.244204 | +0.000000 |
| train_2023-24_test_2024-25 | NHL | eb_shrunk | 6070 | 96 | 96 | 0.681351 | 0.244204 | -0.000000 |
| train_2023-24_test_2024-25 | NHL | ar1 | 6070 | 96 | 96 | 0.681351 | 0.244204 | -0.000000 |
| train_2023-24_test_2024-25 | NHL | unshrunk | 6070 | 96 | 96 | 0.683358 | 0.244876 | +0.002006 |
| train_2023-24_2024-25_test_2025-26 | NBA | market_fair | 47950 | 161 | 435 | 0.683785 | 0.245371 | +0.000000 |
| train_2023-24_2024-25_test_2025-26 | NBA | eb_shrunk | 47950 | 161 | 435 | 0.683785 | 0.245371 | -0.000000 |
| train_2023-24_2024-25_test_2025-26 | NBA | ar1 | 47950 | 161 | 435 | 0.683864 | 0.245234 | +0.000079 |
| train_2023-24_2024-25_test_2025-26 | NBA | unshrunk | 47950 | 161 | 435 | 0.684050 | 0.245219 | +0.000265 |
| train_2023-24_2024-25_test_2025-26 | NCAAB | market_fair | 33867 | 147 | 5748 | 0.640950 | 0.227256 | +0.000000 |
| train_2023-24_2024-25_test_2025-26 | NCAAB | eb_shrunk | 33867 | 147 | 5748 | 0.640950 | 0.227256 | -0.000000 |
| train_2023-24_2024-25_test_2025-26 | NCAAB | ar1 | 33867 | 147 | 5748 | 0.640950 | 0.227256 | -0.000000 |
| train_2023-24_2024-25_test_2025-26 | NCAAB | unshrunk | 33867 | 147 | 5748 | 0.640852 | 0.227298 | -0.000099 |
| train_2023-24_2024-25_test_2025-26 | NFL | market_fair | 29168 | 48 | 195 | 0.688439 | 0.247672 | +0.000000 |
| train_2023-24_2024-25_test_2025-26 | NFL | eb_shrunk | 29168 | 48 | 195 | 0.688500 | 0.247697 | +0.000060 |
| train_2023-24_2024-25_test_2025-26 | NFL | ar1 | 29168 | 48 | 195 | 0.688463 | 0.247684 | +0.000024 |
| train_2023-24_2024-25_test_2025-26 | NFL | unshrunk | 29168 | 48 | 195 | 0.688986 | 0.247906 | +0.000546 |
| train_2023-24_2024-25_test_2025-26 | NHL | market_fair | 6186 | 92 | 92 | 0.674694 | 0.240936 | +0.000000 |
| train_2023-24_2024-25_test_2025-26 | NHL | eb_shrunk | 6186 | 92 | 92 | 0.674694 | 0.240936 | -0.000000 |
| train_2023-24_2024-25_test_2025-26 | NHL | ar1 | 6186 | 92 | 92 | 0.680315 | 0.243607 | +0.005621 |
| train_2023-24_2024-25_test_2025-26 | NHL | unshrunk | 6186 | 92 | 92 | 0.673206 | 0.240189 | -0.001488 |

## Pooled OOS (all folds/sports)
- EB shrunk: logloss=0.675425, brier=0.241794 (n=201,401)
- Market fair: logloss=0.675394, brier=0.241779
- Unshrunk: logloss=0.675622
- AR(1): logloss=0.675589
- EB minus market logloss: +0.000031 (negative=EB better)

## ROI (real-vig ask, exact taker fee, EV>0 bets)
- EB-shrunk pooled: n_bets=0, dates=0, games=0, ROI=None
- Date-clustered 95% CI: [None, None], p=1.0000; Game-clustered 95% CI: [None, None], p=1.0000
- Consistent fold direction: False; fold ROIs: []
- Price-matched placebo ROI mean=None, 95% CI=[None, None]

| sport | n_bets | dates | ROI | date CI | game CI |
|---|---:|---:|---:|---:|---:|

## H3: unshrunk discovery selection vs EB
- train_2023-24_test_2024-25 NBA: unshrunk-selection ROI=-0.02201273650174254 n=51 dates=44 CI_date=[-0.2143086474143448,0.18906141850512584]
- train_2023-24_test_2024-25 NFL: unshrunk-selection ROI=-0.03331683426036861 n=717 dates=51 CI_date=[-0.24846175053240802,0.013573729916397135]
- train_2023-24_test_2024-25 NHL: unshrunk-selection ROI=-0.08262719352960284 n=129 dates=73 CI_date=[-0.18276961143205833,0.0882392952891305]
- train_2023-24_2024-25_test_2025-26 NBA: unshrunk-selection ROI=0.0670325800715375 n=61 dates=55 CI_date=[-0.15411064998622526,0.22012724884673962]
- train_2023-24_2024-25_test_2025-26 NCAAB: unshrunk-selection ROI=None n=0 dates=0 CI_date=[None,None]
- train_2023-24_2024-25_test_2025-26 NFL: unshrunk-selection ROI=-0.11386079468503299 n=313 dates=46 CI_date=[-0.25849077070052057,0.046744906170297314]
- train_2023-24_2024-25_test_2025-26 NHL: unshrunk-selection ROI=-0.11720180630465477 n=369 dates=90 CI_date=[-0.2498719587047387,0.004188470719124469]

## F3 secondary (real Kalshi, Dec 2026, mid as market proxy; NOT B1-close certified)
- F3 is secondary real-Kalshi check. Market prob proxy=fair_proxy(mid). B1_market_close not separately available; cannot certify EDGE gate requiring beat B1_market_close.
- f3_fold1: n=10928 dates=7 delta_logloss(EB-mid)=+0.012777 delta_brier=+0.002433 ROI=-0.049771657415864534 n_bets=1915 bet_dates=7 CI_date=[-0.08865023955045152,-0.025403932971772347] CI_game=[-0.06269549237863153,0.0384090895932135]
- f3_fold2: n=9422 dates=6 delta_logloss(EB-mid)=+0.001596 delta_brier=+0.000218 ROI=0.001502532841074959 n_bets=275 bet_dates=5 CI_date=[-0.0363599988035596,0.05533941572610997] CI_game=[-0.08679311656653373,0.04408879502494045]
- f3_fold3: n=6386 dates=4 delta_logloss(EB-mid)=-0.000170 delta_brier=-0.000088 ROI=0.023224153119244008 n_bets=326 bet_dates=4 CI_date=[-0.022378905889478905,0.060670392434437975] CI_game=[-0.043549438903846494,0.08750844347412799]

## Feature discovery (>=5 candidates, walk-forward, included in BH/Holm)
| feature | fold | sport | n_test | dates | delta_logloss | CI | p |
|---|---|---|---:|---:|---:|---:|---:|
| rest_days_all__NBA | train_2023-24_test_2024-25 | NBA | 49898 | 160 | -0.000000 | [-1.4901161193847657e-09,1.4901161193847656e-08] | 0.1140 |
| rest_days_all__NBA | train_2023-24_2024-25_test_2025-26 | NBA | 47274 | 159 | +0.000000 | [-8.996927513266509e-09,6.75706743444286e-09] | 0.8380 |
| b2b_all__NBA | train_2023-24_test_2024-25 | NBA | 50510 | 162 | -0.000000 | [-5.151018684293017e-09,8.830317744502314e-09] | 0.6680 |
| b2b_all__NHL | train_2023-24_test_2024-25 | NHL | 6070 | 96 | +0.000000 | [0.0,0.0] | 1.0000 |
| b2b_all__NBA | train_2023-24_2024-25_test_2025-26 | NBA | 47950 | 161 | -0.000000 | [-5.553227774104716e-09,9.634850188071675e-09] | 0.7160 |
| b2b_all__NHL | train_2023-24_2024-25_test_2025-26 | NHL | 6186 | 92 | +0.000000 | [0.0,0.0] | 1.0000 |
| abs_spread_all__NFL | train_2023-24_test_2024-25 | NFL | 27650 | 51 | +0.000000 | [0.0,0.0] | 1.0000 |
| abs_spread_all__NFL | train_2023-24_2024-25_test_2025-26 | NFL | 29168 | 48 | +0.000000 | [0.0,0.0] | 1.0000 |
| n_prior_all__NBA | train_2023-24_test_2024-25 | NBA | 50510 | 162 | -0.000000 | [-5.151018684293017e-09,9.198247650523244e-09] | 0.6420 |
| n_prior_all__NBA | train_2023-24_2024-25_test_2025-26 | NBA | 47950 | 161 | -0.000000 | [-9.25537962350786e-09,8.153989448310418e-09] | 0.9200 |
| alt_line_all__NBA | train_2023-24_test_2024-25 | NBA | 50510 | 162 | -0.000000 | [-2.5755093421465083e-09,1.1405827086648823e-08] | 0.2600 |
| alt_line_all__NFL | train_2023-24_test_2024-25 | NFL | 27650 | 51 | +0.000000 | [0.0,0.0] | 1.0000 |
| alt_line_all__NHL | train_2023-24_test_2024-25 | NHL | 6070 | 96 | +0.000000 | [0.0,0.0] | 1.0000 |
| alt_line_all__NBA | train_2023-24_2024-25_test_2025-26 | NBA | 47950 | 161 | +0.000000 | [-7.774518883746603e-09,6.66387332892566e-09] | 0.9640 |
| alt_line_all__NCAAB | train_2023-24_2024-25_test_2025-26 | NCAAB | 33867 | 147 | -0.000000 | [-1.9746572792935533e-07,-7.699946967922915e-08] | 0.0000 |
| alt_line_all__NFL | train_2023-24_2024-25_test_2025-26 | NFL | 29168 | 48 | +0.000000 | [0.0,0.0] | 1.0000 |
| alt_line_all__NHL | train_2023-24_2024-25_test_2025-26 | NHL | 6186 | 92 | +0.000000 | [0.0,0.0] | 1.0000 |
| zscore_all__NBA | train_2023-24_test_2024-25 | NBA | 50334 | 162 | +0.000000 | [-6.999866462048189e-09,8.4715860861319e-09] | 0.8660 |
| zscore_all__NBA | train_2023-24_2024-25_test_2025-26 | NBA | 47748 | 161 | +0.000000 | [-9.625594808448175e-09,5.923442959045031e-09] | 0.7180 |
| prior_over_all__NBA | train_2023-24_test_2024-25 | NBA | 50350 | 162 | +0.000000 | [-6.9906682143976655e-09,7.726528026439525e-09] | 0.9560 |
| prior_over_all__NBA | train_2023-24_2024-25_test_2025-26 | NBA | 47752 | 161 | +0.000000 | [-1.1846885918090061e-08,4.072367034343459e-09] | 0.3300 |

## Multiplicity
- Tests total: 62 (primary+feature_discovery+f3_secondary). BH q<=0.05: 12. Holm<=0.05: 12.
- Note: the 12 BH/Holm 'significant' rows are numerical artifacts (near-zero logloss deltas ~1e-9 with degenerate bootstrap) or a *negative*-ROI F3 fold (f3_fold1 ROI -4.98%, CI below zero). No positive-ROI cell passes the EDGE gate. EB tau2 collapsed to ~0 for NBA/NCAAB/NHL (no stable residual variance after game-clustered noise subtraction), so EB produced ~0 EV>0 bets on fs_parlay folds.
- H1_eb_vs_market_logloss|NBA|train_2023-24_test_2024-25: p=0 q_bh=0 holm=0 value=-2.2683042111282248e-09
- H2_ar1_vs_market_logloss|NBA|train_2023-24_test_2024-25: p=0 q_bh=0 holm=0 value=-2.2683042111282248e-09
- H2_ar1_vs_market_logloss|NFL|train_2023-24_test_2024-25: p=0 q_bh=0 holm=0 value=-5.042102069197085e-09
- H1_eb_vs_market_logloss|NHL|train_2023-24_test_2024-25: p=0 q_bh=0 holm=0 value=-3.3798012166741387e-09
- H2_ar1_vs_market_logloss|NHL|train_2023-24_test_2024-25: p=0 q_bh=0 holm=0 value=-3.3798012166741387e-09
- H1_eb_vs_market_logloss|NBA|train_2023-24_2024-25_test_2025-26: p=0 q_bh=0 holm=0 value=-2.471704840800726e-09
- H1_eb_vs_market_logloss|NCAAB|train_2023-24_2024-25_test_2025-26: p=0 q_bh=0 holm=0 value=-8.532428874552522e-09
- H2_ar1_vs_market_logloss|NCAAB|train_2023-24_2024-25_test_2025-26: p=0 q_bh=0 holm=0 value=-8.532428874552522e-09
- H1_eb_vs_market_logloss|NHL|train_2023-24_2024-25_test_2025-26: p=0 q_bh=0 holm=0 value=-3.5347530458196275e-09
- H2_ar1_vs_market_logloss|NHL|train_2023-24_2024-25_test_2025-26: p=0 q_bh=0 holm=0 value=0.0056206217412272386
- alt_line_all__NCAAB|train_2023-24_2024-25_test_2025-26: p=0 q_bh=0 holm=0 value=-5.960464477539063e-08
- F3_f3_fold1_roi: p=0 q_bh=0 holm=0 value=-0.049771657415864534

## EDGE gate
- roi_gt_0: False
- ci_date_lower_gt_0: False
- ci_game_lower_gt_0: False
- bh_q_le_0_05_any_h1_roi: False
- holm_le_0_05_any_h1_roi: False
- n_ge_50: False
- dates_ge_15: False
- consistent_fold_direction: False
- beats_B1_market_close_brier_logloss: False
- beats_Kalshi_mid_brier_logloss: False
- b1_available: False
- placebo_mean_roi: None
- placebo_ci95: [None, None]
- EDGE: False
- DEPLOYABLE_FIX: False

## Limitations / why no edge
- fs_parlay_legs has no B1_market_close/Kalshi mid columns; fair is de-vig consensus/book proxy. Cannot certify B1/Kalshi-mid beat gate on this dataset.
- F3 market families (market_type) do not map 1:1 to fs_parlay market names; F3 secondary uses internal expanding-date folds and mid as market proxy.
- No 2026-27 season rows in fs_parlay_legs; only 2023-24..2025-26 available.
- NCAAB has one fold (train 2024-25 -> test 2025-26) because no 2023-24 season present.
- NHL has small 85-95 band counts; EB cells with few games are heavily shrunk.
- No maker-ROI claim: shadow_sim.parquet unavailable (offloaded).
- ROI uses real-vig ask from fs_parlay_legs (book/consensus ask) with exact taker fee formula; not executable Kalshi fills.
- AR(1) H2 limited by <=2 train seasons for most sports (only 1 transition).

## Next branches
- (1) Cell-level residuals with richer hierarchy (sport->market->side->price_band->season-phase) and minimum game-count gating, tested on real Kalshi executable ask panels with B1 close available.
- (2) Player/prop-specific EB on NBA props using lake+nfl_clean features joined at game-date grain, but only after building a real-Kalshi ask/OOS panel with B1 close and fill simulation.

## Artifacts
- script: research/freebuff_runs/fbq1011_stat_partial_pooling_edge_decay.py
- metrics: research/freebuff_runs/fbq1011_stat_partial_pooling_edge_decay.json
- report: research/freebuff_runs/fbq1011_stat_partial_pooling_edge_decay.md
- predictions: not_written_verdict_not_edge_or_deployable

## 5-line summary (for findings owner)
- OOS metric: EB-shrunk pooled logloss=0.675425 vs market_fair=0.675394; ROI=None (n_bets=0, dates=0).
- 95% CI: date=[None, None], game=[None, None]; placebo_mean=None.
- n: 201401 OOS rows, 0 bets, 0 bet dates, 0 bet games; tests=62 BH<=0.05=12 Holm<=0.05=12.
- Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=False). B1/Kalshi-mid beat not certifiable on fs_parlay; no maker-ROI claim.
- Artifacts: research/freebuff_runs/fbq1011_stat_partial_pooling_edge_decay.md, research/freebuff_runs/fbq1011_stat_partial_pooling_edge_decay.json, research/freebuff_runs/fbq1011_stat_partial_pooling_edge_decay.py, preds=not_written_verdict_not_edge_or_deployable.
