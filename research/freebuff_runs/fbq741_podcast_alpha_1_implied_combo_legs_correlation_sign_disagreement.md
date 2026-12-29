# FBQ-741: Podcast Alpha #1 - fbq741_podcast_alpha_1_implied_combo_legs_correlation_sign_disagreement

## Objective
Audit archived true 2-leg/3-leg Kalshi combo quotes: implied correlation sign sign(P_quote - prod(leg side asks)) (RFQ: sign(1-ratio), ratio=prod_ask/yes_price per rfq_collect.py) vs multi-season empirical phi sign from real-vig historical legs; post-fee taker ROI with exact ceil fee OOS. Creative variables A/B/C walk-forward tested as probability models (no synthetic-pair ROI).

## Data inventory (read-only)
- real_kalshi_combos.jsonl rows=1923; raw 2/3-leg candidate rows=7; unique archived tickets=6
- RFQ files scanned: {'rfq_quotes.json': 272, 'c1_rfq_quotes.json': 275, 'lpe_rfq_dataset.json': 202}; primary rfq_quotes records=272; unique 2/3-leg RFQ records=4; quote snapshots=39
- fs_parlay_legs.parquet real-vig only (consensus_main/book_contract/book_game_contract, alt_dist=0); translated_main_fair excluded rows=631421
- F3 settled valid panel: ET dates=18, side-legs=56700, tickers=28490, game_keys=857, game_ids=760, gate=PASS; quote_time_log manifest rows=3074300
- F3 NBA main-line proxy panel: side-legs=10478, tickers=5239, games=109, ET dates=17, avg ask=0.5096, avg YES mid=0.4209
- shadow_sim.parquet rows=9989 dates=10 (diagnostic count only; no maker claim)

## Funnel
- drop_no_et_date: 0
- drop_no_leg_baseline: 0
- drop_no_quote_price: 0
- f3_selected_nov28_29_excluded_side_legs: 0
- f3_selected_settled_side_legs: 58948
- real_2leg_candidate: 4
- real_3leg_candidate: 3
- real_candidate_rows_with_legs: 7
- real_rows: 1923
- real_unique_2leg_tickets: 3
- real_unique_3leg_tickets: 3
- real_unique_tickets: 6
- rfq_23leg_matched_to_ticket: 4
- rfq_23leg_unmatched: 0
- rfq_2leg_candidate: 1
- rfq_3leg_candidate: 3
- rfq_quote_snapshots: 39
- rfq_quote_snapshots_negative_sign: 0
- rfq_quote_snapshots_positive_sign: 39
- rfq_quote_snapshots_zero_sign: 0
- rfq_records: 272
- rfq_unique_23leg_records: 4

## Core archived combos (unique tickets, exact ceil fee)
- reportable=6 quote_testable=6 empirical_sign_testable=2 sign_disagreements=0 sign_disagree_roi_testable=0
- core sign-disagree ROI=None CI95=[None, None]; all 6 archived tickets mean post-fee ROI=-0.745547, date-cluster CI95=[-1.0, -0.3456924754634679], ticket-bootstrap CI95=[-1.0, -0.23664122137404578]

| ticker | rfq_id | n | ET date | P_quote | prod_asks | ratio | implied | emp | empirical available | outcome | fee | ROI | cross-game | pair types |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXMVECROSSCATEGORY-S2026YHC33OGMDB3PRI2X-POZ7W6MIQ |  | 2 | 2026-10-28 | 0.001200 | 0.001200 | 1.0000 | 0 |  | all_pairs_cross_game | 0 | 0.0100 | -1.0000 | True | diff_player_same |
| KXMVECROSSCATEGORY-S2026GF3O6JT2A42N26WN-LNKOA6JIM | 22d1a3a3-3f79-446f-a4d2-4af1a2c14c84 | 2 | 2026-11-14 | 0.635000 | 0.624100 | 0.9828 | 1 |  | historical_phi_unavailable_for_same_game_pair | 1 | 0.0200 | 0.5267 | False | game_lines |
| KXMVECROSSCATEGORY-S2026GTZUNHPF6XX4PRQ6-NYW3NZKF4 | 132e4e9d-e4ee-4e45-8706-bf18d8a5af87 | 3 | 2026-11-14 | 0.567000 | 0.564570 | 0.9957 | 1 |  | historical_phi_unavailable_for_same_game_pair | 0 | 0.0200 | -1.0000 | True | game_lines,game_lines,game_lines |
| KXMVECROSSCATEGORY-S2026BYQU6DDGB6U2DTRJ-L3CEE6RLF | f987796f-88d6-429a-9abc-ae023414eb38 | 3 | 2026-11-23 | 0.017000 | 0.016128 | 0.9487 | 1 | 1 | yes | 0 | 0.0100 | -1.0000 | False | diff_player_diff,diff_player_diff,diff_player_same |
| KXMVECROSSCATEGORY-S2026GIFFXKWAK6AAYEP7-O6Z5PDBOT | fd8c6e4c-c74c-4470-af5d-cc8dfa4e4fad | 3 | 2026-11-23 | 0.017000 | 0.015525 | 0.9132 | 1 | 1 | yes | 0 | 0.0100 | -1.0000 | False | diff_player_same,diff_player_same,diff_player_same |
| KXMVECROSSCATEGORY-S2026KMZ2JKG2G3275DN4-KIVSNQIMD |  | 2 | 2026-12-03 | 0.729000 | 0.729800 | 1.0011 | -1 |  | all_pairs_cross_game | 0 | 0.0200 | -1.0000 | True | game_lines |

## Archived RFQ quote sign audit
All 2/3-leg RFQ quote snapshots use ratio=prod_ask/yes_price; ratio<1 implies P_quote>prod(asks) = positive implied correlation sign.
- total snapshots=39: positive=39, negative=0, zero=0; ratio range=0.061..0.996
- rfq 132e4e9d-e4ee-4e45-8706-bf18d8a5af87: n=3, date=2026-11-14, quotes=12, ratio range=0.694..0.996, all_positive=True, ratio_filled=0.996, matched=KXMVECROSSCATEGORY-S2026GTZUNHPF6XX4PRQ6-NYW3NZKF4
- rfq 22d1a3a3-3f79-446f-a4d2-4af1a2c14c84: n=2, date=2026-11-14, quotes=10, ratio range=0.794..0.983, all_positive=True, ratio_filled=0.983, matched=KXMVECROSSCATEGORY-S2026GF3O6JT2A42N26WN-LNKOA6JIM
- rfq f987796f-88d6-429a-9abc-ae023414eb38: n=3, date=2026-11-23, quotes=9, ratio range=0.173..0.949, all_positive=True, ratio_filled=0.949, matched=KXMVECROSSCATEGORY-S2026BYQU6DDGB6U2DTRJ-L3CEE6RLF
- rfq fd8c6e4c-c74c-4470-af5d-cc8dfa4e4fad: n=3, date=2026-11-23, quotes=8, ratio range=0.061..0.913, all_positive=True, ratio_filled=0.913, matched=KXMVECROSSCATEGORY-S2026GIFFXKWAK6AAYEP7-O6Z5PDBOT

## Empirical sign availability
- NFL same-game 3-leg combos: all pairs have historical real-vig phi; empirical sign matches implied positive sign (0 disagreements).
- NHL game-line/spread/total combos: fs_parlay_legs has no NHL game_lines, so phi unavailable for same-game pairs; T2 same-game untestable; T3 has one same-game pair (FLASTL spread+total) with missing phi and two cross-game pairs.
- NCAAB QDa and NHL longshot: all pairs cross-game; empirical same-game phi not applicable; sign measured against product asks only.
- arm test F1|C_diff_player_diff: n_pairs=2076264 n_gids=438 delta_brier=2.672432691391835e-06 CI95=[-1.086045612583832e-06, 6.246054268124833e-06] p=0.175912043978011 (brier_indep=0.1848043190103795, brier_emp=0.1848016465776881)
- arm test F1|B_diff_player_same: n_pairs=694028 n_gids=439 delta_brier=9.645561783122591e-06 CI95=[6.550645456624912e-06, 1.2545972887143887e-05] p=0.0009995002498750624 (brier_indep=0.1848618766664473, brier_emp=0.18485223110466417)
- arm test F1|A_same_player_diff: n_pairs=145856 n_gids=438 delta_brier=0.002919155925811795 CI95=[0.0026671597477561037, 0.0031902205868055] p=0.0009995002498750624 (brier_indep=0.18478535957452816, brier_emp=0.18186620364871636)
- arm test F2|C_diff_player_diff: n_pairs=1893668 n_gids=435 delta_brier=5.08133201215788e-06 CI95=[1.8044739479372831e-06, 8.574414324131242e-06] p=0.001999000499750125 (brier_indep=0.1851921239878051, brier_emp=0.18518704265579294)
- arm test F2|B_diff_player_same: n_pairs=634984 n_gids=435 delta_brier=3.0863061086794374e-06 CI95=[-3.094612172900247e-06, 9.450386989876653e-06] p=0.33383308345827084 (brier_indep=0.18529705142950878, brier_emp=0.1852939651234001)
- arm test F2|A_same_player_diff: n_pairs=135840 n_gids=435 delta_brier=0.0032729707289961274 CI95=[0.002992288430740897, 0.003547092256659567] p=0.0009995002498750624 (brier_indep=0.1850919166470647, brier_emp=0.18181894591806858)
- arm test F3|C_diff_player_diff: n_pairs=353164 n_gids=109 delta_brier=2.4550834651082543e-06 CI95=[-4.2856887827872685e-06, 8.846357362187148e-06] p=0.4357821089455272 (brier_indep=0.14633238801047105, brier_emp=0.14632993292700594)
- arm test F3|B_diff_player_same: n_pairs=118760 n_gids=109 delta_brier=9.357670096576953e-07 CI95=[-1.1018959103077174e-05, 1.1994990444906402e-05] p=0.9035482258870565 (brier_indep=0.1465300205787302, brier_emp=0.14652908481172056)
- arm test F3|A_same_player_diff: n_pairs=28888 n_gids=109 delta_brier=0.0009631502971012562 CI95=[0.0005162806252553303, 0.001455698782051485] p=0.0009995002498750624 (brier_indep=0.14651127172736084, brier_emp=0.14554812143025958)

## Creative walk-forward arms (Brier delta = indep - emp, gid-clustered B=2000)
Positive delta means empirical-phi model beats the product baseline. F1/F2 baseline B1_market_close (consensus fair product); F3 baseline Kalshi ask product. No ROI claimed from synthetic pairs. Nov 28-29 2026 excluded in F3 panel.
- F1|C_diff_player_diff: n_pairs=2076264 n_gids=438 delta_brier=2.6724327e-06 CI95=[-1.0860456e-06, 6.2460543e-06] p=0.175912
- F1|B_diff_player_same: n_pairs=694028 n_gids=439 delta_brier=9.6455618e-06 CI95=[6.5506455e-06, 1.2545973e-05] p=0.0009995
- F1|A_same_player_diff: n_pairs=145856 n_gids=438 delta_brier=0.0029191559 CI95=[0.0026671597, 0.0031902206] p=0.0009995
- F2|C_diff_player_diff: n_pairs=1893668 n_gids=435 delta_brier=5.081332e-06 CI95=[1.8044739e-06, 8.5744143e-06] p=0.001999
- F2|B_diff_player_same: n_pairs=634984 n_gids=435 delta_brier=3.0863061e-06 CI95=[-3.0946122e-06, 9.450387e-06] p=0.333833
- F2|A_same_player_diff: n_pairs=135840 n_gids=435 delta_brier=0.0032729707 CI95=[0.0029922884, 0.0035470923] p=0.0009995
- F3|C_diff_player_diff: n_pairs=353164 n_gids=109 delta_brier=2.4550835e-06 CI95=[-4.2856888e-06, 8.8463574e-06] p=0.435782
- F3|B_diff_player_same: n_pairs=118760 n_gids=109 delta_brier=9.3576701e-07 CI95=[-1.1018959e-05, 1.199499e-05] p=0.903548
- F3|A_same_player_diff: n_pairs=28888 n_gids=109 delta_brier=0.0009631503 CI95=[0.00051628063, 0.0014556988] p=0.0009995

## F3 sensitivity (not included in formal 9-test multiplicity; diagnostic only)
- central_yes_mid_0.35_0.65: legs=1210 tickers=605 gids=107 dates=17
  - C_diff_player_diff: n_pairs=5964 n_gids=95 delta_brier=2.0420756e-05 CI95=[-3.904936807873246e-05, 8.386209304522692e-05] p=0.523738
  - B_diff_player_same: n_pairs=2092 n_gids=82 delta_brier=2.3011702e-05 CI95=[-0.00013470496665790124, 0.00016854006377699926] p=0.714643
  - A_same_player_diff: n_pairs=712 n_gids=63 delta_brier=-0.00024277358 CI95=[-0.005383506869348964, 0.003945168452130343] p=0.934533
- mid_yes_mid_0.25_0.75: legs=5568 tickers=2784 gids=109 dates=17
  - C_diff_player_diff: n_pairs=100732 n_gids=109 delta_brier=6.544405e-07 CI95=[-1.7047954567395917e-05, 1.6531929491031765e-05] p=0.922539
  - B_diff_player_same: n_pairs=35172 n_gids=109 delta_brier=2.7646114e-06 CI95=[-2.3117293027698666e-05, 2.6649011675426866e-05] p=0.794603
  - A_same_player_diff: n_pairs=8312 n_gids=109 delta_brier=0.0029200299 CI95=[0.0018331658082314777, 0.004001986762555702] p=0.0009995

## Multiplicity (BH/Holm over 9 arm-fold tests; core not testable)
- F1|C_diff_player_diff: BH_q=0.263868 Holm_q=0.703648
- F1|B_diff_player_same: BH_q=0.00224888 Holm_q=0.0089955
- F1|A_same_player_diff: BH_q=0.00224888 Holm_q=0.0089955
- F2|C_diff_player_diff: BH_q=0.0035982 Holm_q=0.009995
- F2|B_diff_player_same: BH_q=0.429214 Holm_q=1
- F2|A_same_player_diff: BH_q=0.00224888 Holm_q=0.0089955
- F3|C_diff_player_diff: BH_q=0.490255 Holm_q=1
- F3|B_diff_player_same: BH_q=0.903548 Holm_q=1
- F3|A_same_player_diff: BH_q=0.00224888 Holm_q=0.0089955

## Strongest counterargument (tested head-on)
Exp327/SLQ-049: FBQ-435 F3 2-leg +16.10% ROI came from sub-1.00 RFQ cuts (23/215); cut>=1.00 gives -6.29% (CI [-11.73%,-0.85%]). All 39 archived 2/3-leg RFQ snapshots here have ratio<1 (P_quote>prod(asks); ratio range 0.061..0.996), and the two non-RFQ archived fill quotes are at/above prod(asks) (longshot ratio 1.000; QDa ratio 1.0011). Thus implied positive correlation is not an executable discount after exact ceil fees; archived sign-disagreement count is zero. F3 Arm A Brier gain is a probability-model diagnostic only: no archived same-player RFQ tickets, no post-fee ROI, and Kalshi milestone-ladder rung selection is not a true 0.5 main-line panel (central rung subset is underpowered).

## Pass/fail gate (fail-closed)
- FAIL: combo-specific F3 ET coverage 4 < 15
- FAIL: sign-disagreement ROI-testable OOS N=0 < 30
- FAIL: core post-fee ROI None < +2% (or untestable)
- FAIL: core clustered 95% CI does not exclude 0

## Verdict: **NO EDGE**

## Artifacts
- `fbq741_podcast_alpha_1_implied_combo_legs_correlation_sign_disagreement.md`
- `fbq741_podcast_alpha_1_implied_combo_legs_correlation_sign_disagreement.json`
- `fbq741_podcast_alpha_1_implied_combo_legs_correlation_sign_disagreement_preds.csv`
- `fbq741_podcast_alpha_1_implied_combo_legs_correlation_sign_disagreement.py`
