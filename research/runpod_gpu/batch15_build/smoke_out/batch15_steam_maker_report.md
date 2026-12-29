# Runpod GPU Batch 15 (batch15_v1): Cross-Venue Sportsbook-to-Kalshi Steam/Lag & Passive Maker Limit-Order Execution with GPU Adverse-Selection Filtering

Generated 2026-12-27 11:57:51 UTC. Script SHA-256 `73e80088d834cb62e5012e0dbbf7f5ae0a1fc9fc61c7e9710f8b8a3fef574959`. Research / paper only. Runtime 1862.8s. Device: NVIDIA RTX 2000 Ada Generation (cuda). Smoke: True.

## Holdout, inputs, coverage
- Kalshi snapshots: 1501903 paired yes/no quotes, 66405 tickers, ticker dates 2026-12-03 to 2026-12-26 (cutoff 2026-12-27, asserted). Dropped on/after cutoff: 25100. Protected tickers in snapshots: 0.
- Settled snapshot tickers with >= 2 pregame snapshots: 42235 of 66405 (settled total 42962). Settlement sources: {"box": 27007, "score": 14984, "graded": 244}.
- Settled by sport|kind: {"NBA|moneyline": 256, "NBA|prop": 21947, "NBA|spread": 4125, "NBA|total": 3625, "NCAAB|moneyline": 277, "NCAAB|spread": 1755, "NCAAB|total": 2277, "NFL|moneyline": 32, "NFL|spread": 415, "NFL|total": 305, "NHL|moneyline": 268, "NHL|prop": 5211, "NHL|spread": 536, "NHL|total": 1206}
- Score/box settlement vs graded legs: {"agree": 3183, "conflict": 7}; event score match: {"box_match": 262, "final_string": 154, "unmatched": 663, "team_events": 1079}; prop box settlement: {"prop_tickers": 29837, "settled": 27608, "dnp_unsettled": 305, "unmapped": 1909, "ambiguous": 15}.
- Sportsbook as-of coverage: rows with contract-level book prob 140406, tickers 7576, sources {"none": 801551, "ladder": 82455, "prop": 44379, "h2h": 13572}, rows with a prior book observation 12411. Lookahead violations: 0 (asserted 0). Match reasons (tickers): {"event_found_no_contract_quote_asof": 30350, "matched": 7576, "college_event_unmapped": 4309}.
- Sportsbook game snapshots: {"rows_raw": 1515041, "rows_pregame_before_cutoff": 1515041, "events": 796, "timestamps": 548, "snap_min": "2026-12-01 00:05:36+00:00", "snap_max": "2026-12-26 23:05:36+00:00"}; event odds: {"rows_raw": 5442994, "rows_kept": 1111815, "events": 881, "kinds": {"close": 767825, "close_alts": 194842, "open": 149148}}.

## Stage A: sportsbook-minus-Kalshi gap and sportsbook movement vs subsequent Kalshi move and settlement
Decision rows with book prob and a later snapshot: 132783 (7498 tickers). By sport|kind: {"NBA|moneyline": 5808, "NBA|prop": 38315, "NBA|spread": 32671, "NBA|total": 29140, "NFL|moneyline": 1124, "NFL|spread": 2923, "NFL|total": 2147, "NHL|moneyline": 8048, "NHL|prop": 3346, "NHL|spread": 2812, "NHL|total": 6449}.

| slice | n | corr gap~next move | corr gap~close move | share next move toward book (gap>=2c) | Brier Kalshi mid | Brier book | Brier blend | logloss book - mid | min clustered t |
|---|---|---|---|---|---|---|---|---|---|
| ALL_incl_ncaab | 132783 | 0.0141 | 0.0254 | 0.5151 | 0.1936 | 0.1960 | 0.1945 | 0.0057 | 2.98 |
| MAIN | 132783 | 0.0141 | 0.0254 | 0.5151 | 0.1936 | 0.1960 | 0.1945 | 0.0057 | 2.98 |
| MAIN_wf_segment | 63729 | -0.0080 | -0.0232 | 0.5049 | 0.1903 | 0.1933 | 0.1916 | 0.0078 | 2.64 |
| MAIN_forward_segment | 69054 | 0.0303 | 0.0700 | 0.5257 | 0.1967 | 0.1986 | 0.1973 | 0.0037 | 1.53 |
| NCAAB_shadow | 0 | - | - | - | - | - | - | - | - |
| MAIN_moneyline | 14980 | 0.0171 | 0.0787 | 0.5374 | 0.2274 | 0.2301 | 0.2287 | 0.0059 | 3.18 |
| MAIN_spread | 38406 | 0.0113 | 0.1232 | 0.5219 | 0.1754 | 0.1783 | 0.1766 | 0.0053 | 0.98 |
| MAIN_total | 37736 | 0.0137 | -0.0417 | 0.5183 | 0.1538 | 0.1564 | 0.1548 | 0.0082 | 1.78 |
| MAIN_prop | 41661 | 0.0153 | -0.0078 | 0.5047 | 0.2343 | 0.2361 | 0.2348 | 0.0038 | 2.36 |

MAIN gap buckets (gap = book no-vig - Kalshi mid):

| gap bucket | n | yes rate | mean mid | mean book | mean next move | mean close move |
|---|---|---|---|---|---|---|
| (-1.0, -0.06] | 2941 | 0.6726 | 0.6271 | 0.5388 | -0.0002 | -0.0031 |
| (-0.06, -0.03] | 10511 | 0.7053 | 0.6585 | 0.6168 | -0.0002 | -0.0003 |
| (-0.03, -0.01] | 20061 | 0.5922 | 0.5953 | 0.5767 | -0.0001 | -0.0004 |
| (-0.01, 0.01] | 38142 | 0.4504 | 0.4656 | 0.4662 | 0.0000 | 0.0003 |
| (0.01, 0.03] | 36331 | 0.2842 | 0.3217 | 0.3411 | 0.0000 | -0.0004 |
| (0.03, 0.06] | 20054 | 0.2492 | 0.2834 | 0.3239 | 0.0003 | 0.0004 |
| (0.06, 1.0] | 4743 | 0.3291 | 0.3399 | 0.4261 | -0.0000 | 0.0006 |

Steam-triggered taker (first decision per ticker x side, recorded ask + taker fee 0.07*P*(1-P)):

- STEAM|taker|gap_ge_0.02: {"all": {"n": 3886, "wins": 1391, "losses": 2495, "hit_rate": 0.3579516212043232, "mean_price": 0.40151538574369533, "ev_per_contract": -0.04356376453937211, "roi_on_cost": -0.10849836914389316, "min_clustered_t": -3.663, "p_one": 0.998375991957019, "n_games": 132, "n_dates": 13, "n_tickers": 3761}, "forward": {"n": 2141, "wins": 775, "losses": 1366, "hit_rate": 0.3619803829985988, "mean_price": 0.39398666230733304, "ev_per_contract": -0.032006279308734245, "roi_on_cost": -0.08123696147807015, "min_clustered_t": -2.271, "p_one": 0.986484415720123, "n_games": 57, "n_dates": 5, "n_tickers": 2059}}
- STEAM|taker|gap_ge_0.04: {"all": {"n": 1614, "wins": 549, "losses": 1065, "hit_rate": 0.34014869888475835, "mean_price": 0.3964489467162329, "ev_per_contract": -0.056300247831474595, "roi_on_cost": -0.14201134420410694, "min_clustered_t": -2.447, "p_one": 0.9919057495570681, "n_games": 98, "n_dates": 10, "n_tickers": 1609}, "forward": {"n": 879, "wins": 328, "losses": 551, "hit_rate": 0.3731513083048919, "mean_price": 0.39240052559726957, "ev_per_contract": -0.019249217292377708, "roi_on_cost": -0.049055024233412105, "min_clustered_t": -0.71, "p_one": 0.7595030021644159, "n_games": 48, "n_dates": 5, "n_tickers": 874}}
- STEAM|taker|gap_ge_0.06: {"all": {"n": 710, "wins": 273, "losses": 437, "hit_rate": 0.3845070422535211, "mean_price": 0.40582170985915494, "ev_per_contract": -0.021314667605633806, "roi_on_cost": -0.05252224582324909, "min_clustered_t": -0.551, "p_one": 0.7082800695057931, "n_games": 65, "n_dates": 8, "n_tickers": 709}, "forward": {"n": 388, "wins": 156, "losses": 232, "hit_rate": 0.4020618556701031, "mean_price": 0.40258477319587627, "ev_per_contract": -0.0005229175257731875, "roi_on_cost": -0.001298900407042379, "min_clustered_t": -0.012, "p_one": 0.5046339435014299, "n_games": 33, "n_dates": 5, "n_tickers": 387}}
- STEAM|taker|edge_after_fee_gt_0: {"all": {"n": 4672, "wins": 1647, "losses": 3025, "hit_rate": 0.3525256849315068, "mean_price": 0.3943915920376712, "ev_per_contract": -0.041865907106164384, "roi_on_cost": -0.10615314309785151, "min_clustered_t": -5.161, "p_one": 0.9998816536742796, "n_games": 136, "n_dates": 13, "n_tickers": 4447}, "forward": {"n": 2596, "wins": 929, "losses": 1667, "hit_rate": 0.3578582434514638, "mean_price": 0.3882346744992296, "ev_per_contract": -0.030376431047765804, "roi_on_cost": -0.07824244726967602, "min_clustered_t": -2.341, "p_one": 0.9885784642859368, "n_games": 57, "n_dates": 5, "n_tickers": 2459}}
- STEAM|taker|gap_ge_0.02_and_book_move_up: {"all": {"n": 8, "wins": 3, "losses": 5, "hit_rate": 0.375, "mean_price": 0.307103375, "ev_per_contract": 0.06789662499999999, "roi_on_cost": 0.2210871990579719, "min_clustered_t": 0.346, "p_one": 0.3732750738574633, "n_games": 5, "n_dates": 4, "n_tickers": 8}, "forward": {"n": 1, "wins": 1, "losses": 0, "hit_rate": 1.0, "mean_price": 0.232012, "ev_per_contract": 0.767988, "roi_on_cost": 3.310121890247056, "min_clustered_t": null, "p_one": null, "n_games": 1, "n_dates": 1, "n_tickers": 1}}
- STEAM|taker|gap_le_-0.04_fade_other_side_note: {"all": {"n": 3131, "wins": 1996, "losses": 1135, "hit_rate": 0.6374960076652827, "mean_price": 0.6379683541999361, "ev_per_contract": -0.0004723465346534645, "roi_on_cost": -0.0007403917945833304, "min_clustered_t": -0.043, "p_one": 0.5167747589198131, "n_games": 116, "n_dates": 12, "n_tickers": 3002}, "forward": {"n": 1715, "wins": 1073, "losses": 642, "hit_rate": 0.6256559766763848, "mean_price": 0.6396567119533528, "ev_per_contract": -0.014000735276967928, "roi_on_cost": -0.021887889262059267, "min_clustered_t": -0.904, "p_one": 0.8150001471197107, "n_games": 55, "n_dates": 5, "n_tickers": 1643}}

## Stage B: passive maker fills and adverse selection (MAIN sports; all decision snapshots with later paths)
Orders simulated: {'orders': 4880641, 'tickers': 36652, 'by_placement': {'mid': 1393567, 'bid': 1389352, 'askm1': 1387759, 'bid1': 709963}, 'fill_rate_touch': 0.6780414703724368, 'fill_rate_through': 0.6780414703724368, 'decision_snapshots_with_later_path': 899722}

| slice | fill def | orders | fill rate | filled | win filled | win unfilled | mean limit filled | limit - win filled (adverse) | EV filled maker fee | EV filled taker fee | taker EV same decisions |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL_incl_ncaab | fill_touch | 4880641 | 0.6780 | 3309277 | 0.4915 | 0.5441 | 0.4960 | 0.0045 | -0.0077 | -0.0174 | -0.0365 |
| ALL_incl_ncaab | fill_through | 4880641 | 0.6780 | 3309277 | 0.4915 | 0.5441 | 0.4960 | 0.0045 | -0.0077 | -0.0174 | -0.0365 |
| MAIN|bid | fill_touch | 1231416 | 0.4826 | 594328 | 0.4869 | 0.5493 | 0.4931 | 0.0062 | -0.0095 | -0.0194 | -0.0410 |
| MAIN|bid | fill_through | 1231416 | 0.4826 | 594328 | 0.4869 | 0.5493 | 0.4931 | 0.0062 | -0.0095 | -0.0194 | -0.0410 |
| MAIN|bid|yes | fill_touch | 603120 | 0.5039 | 303903 | 0.4231 | 0.4740 | 0.4308 | 0.0077 | -0.0110 | -0.0209 | -0.0417 |
| MAIN|bid|yes | fill_through | 603120 | 0.5039 | 303903 | 0.4231 | 0.4740 | 0.4308 | 0.0077 | -0.0110 | -0.0209 | -0.0417 |
| MAIN|bid|no | fill_touch | 628296 | 0.4622 | 290425 | 0.5538 | 0.6160 | 0.5584 | 0.0046 | -0.0079 | -0.0179 | -0.0402 |
| MAIN|bid|no | fill_through | 628296 | 0.4622 | 290425 | 0.5538 | 0.6160 | 0.5584 | 0.0046 | -0.0079 | -0.0179 | -0.0402 |
| MAIN|bid|10-20 | fill_touch | 200826 | 0.5138 | 103177 | 0.1424 | 0.1697 | 0.1468 | 0.0043 | -0.0065 | -0.0130 | -0.0368 |
| MAIN|bid|10-20 | fill_through | 200826 | 0.5138 | 103177 | 0.1424 | 0.1697 | 0.1468 | 0.0043 | -0.0065 | -0.0130 | -0.0368 |
| MAIN|bid|20-40 | fill_touch | 269861 | 0.5041 | 136049 | 0.2924 | 0.3362 | 0.3034 | 0.0111 | -0.0147 | -0.0256 | -0.0481 |
| MAIN|bid|20-40 | fill_through | 269861 | 0.5041 | 136049 | 0.2924 | 0.3362 | 0.3034 | 0.0111 | -0.0147 | -0.0256 | -0.0481 |
| MAIN|bid|40-60 | fill_touch | 277130 | 0.4870 | 134957 | 0.4903 | 0.5377 | 0.5064 | 0.0161 | -0.0204 | -0.0333 | -0.0512 |
| MAIN|bid|40-60 | fill_through | 277130 | 0.4870 | 134957 | 0.4903 | 0.5377 | 0.5064 | 0.0161 | -0.0204 | -0.0333 | -0.0512 |
| MAIN|bid|60-80 | fill_touch | 283127 | 0.4784 | 135444 | 0.7058 | 0.7434 | 0.7068 | 0.0010 | -0.0045 | -0.0152 | -0.0378 |
| MAIN|bid|60-80 | fill_through | 283127 | 0.4784 | 135444 | 0.7058 | 0.7434 | 0.7068 | 0.0010 | -0.0045 | -0.0152 | -0.0378 |
| MAIN|bid|80-90 | fill_touch | 200472 | 0.4225 | 84701 | 0.8638 | 0.8825 | 0.8569 | -0.0069 | 0.0047 | -0.0017 | -0.0234 |
| MAIN|bid|80-90 | fill_through | 200472 | 0.4225 | 84701 | 0.8638 | 0.8825 | 0.8569 | -0.0069 | 0.0047 | -0.0017 | -0.0234 |
| MAIN|bid1 | fill_touch | 600236 | 0.8726 | 523747 | 0.5073 | 0.5686 | 0.5035 | -0.0038 | 0.0007 | -0.0087 | -0.0334 |
| MAIN|bid1 | fill_through | 600236 | 0.8726 | 523747 | 0.5073 | 0.5686 | 0.5035 | -0.0038 | 0.0007 | -0.0087 | -0.0334 |
| MAIN|bid1|yes | fill_touch | 295718 | 0.8675 | 256534 | 0.4255 | 0.5075 | 0.4236 | -0.0019 | -0.0012 | -0.0106 | -0.0348 |
| MAIN|bid1|yes | fill_through | 295718 | 0.8675 | 256534 | 0.4255 | 0.5075 | 0.4236 | -0.0019 | -0.0012 | -0.0106 | -0.0348 |
| MAIN|bid1|no | fill_touch | 304518 | 0.8775 | 267213 | 0.5859 | 0.6327 | 0.5803 | -0.0057 | 0.0025 | -0.0069 | -0.0321 |
| MAIN|bid1|no | fill_through | 304518 | 0.8775 | 267213 | 0.5859 | 0.6327 | 0.5803 | -0.0057 | 0.0025 | -0.0069 | -0.0321 |
| MAIN|bid1|10-20 | fill_touch | 116954 | 0.8912 | 104227 | 0.1433 | 0.1961 | 0.1457 | 0.0024 | -0.0046 | -0.0110 | -0.0371 |
| MAIN|bid1|10-20 | fill_through | 116954 | 0.8912 | 104227 | 0.1433 | 0.1961 | 0.1457 | 0.0024 | -0.0046 | -0.0110 | -0.0371 |
| MAIN|bid1|20-40 | fill_touch | 132607 | 0.8745 | 115971 | 0.2999 | 0.3622 | 0.2981 | -0.0017 | -0.0019 | -0.0127 | -0.0385 |
| MAIN|bid1|20-40 | fill_through | 132607 | 0.8745 | 115971 | 0.2999 | 0.3622 | 0.2981 | -0.0017 | -0.0019 | -0.0127 | -0.0385 |
| MAIN|bid1|40-60 | fill_touch | 95642 | 0.8599 | 82240 | 0.5072 | 0.5698 | 0.5087 | 0.0016 | -0.0059 | -0.0188 | -0.0408 |
| MAIN|bid1|40-60 | fill_through | 95642 | 0.8599 | 82240 | 0.5072 | 0.5698 | 0.5087 | 0.0016 | -0.0059 | -0.0188 | -0.0408 |
| MAIN|bid1|60-80 | fill_touch | 142335 | 0.8570 | 121976 | 0.7206 | 0.7600 | 0.7122 | -0.0084 | 0.0049 | -0.0057 | -0.0315 |
| MAIN|bid1|60-80 | fill_through | 142335 | 0.8570 | 121976 | 0.7206 | 0.7600 | 0.7122 | -0.0084 | 0.0049 | -0.0057 | -0.0315 |
| MAIN|bid1|80-90 | fill_touch | 112698 | 0.8814 | 99333 | 0.8698 | 0.8874 | 0.8582 | -0.0116 | 0.0095 | 0.0031 | -0.0198 |
| MAIN|bid1|80-90 | fill_through | 112698 | 0.8814 | 99333 | 0.8698 | 0.8874 | 0.8582 | -0.0116 | 0.0095 | 0.0031 | -0.0198 |
| MAIN|mid | fill_touch | 1233450 | 0.7137 | 880358 | 0.4922 | 0.5355 | 0.4957 | 0.0035 | -0.0067 | -0.0164 | -0.0337 |
| MAIN|mid | fill_through | 1233450 | 0.7137 | 880358 | 0.4922 | 0.5355 | 0.4957 | 0.0035 | -0.0067 | -0.0164 | -0.0337 |
| MAIN|mid|yes | fill_touch | 613759 | 0.7263 | 445781 | 0.4232 | 0.4712 | 0.4276 | 0.0044 | -0.0076 | -0.0173 | -0.0345 |
| MAIN|mid|yes | fill_through | 613759 | 0.7263 | 445781 | 0.4232 | 0.4712 | 0.4276 | 0.0044 | -0.0076 | -0.0173 | -0.0345 |
| MAIN|mid|no | fill_touch | 619691 | 0.7013 | 434577 | 0.5631 | 0.5939 | 0.5655 | 0.0025 | -0.0057 | -0.0154 | -0.0328 |
| MAIN|mid|no | fill_through | 619691 | 0.7013 | 434577 | 0.5631 | 0.5939 | 0.5655 | 0.0025 | -0.0057 | -0.0154 | -0.0328 |
| MAIN|mid|10-20 | fill_touch | 209204 | 0.7851 | 164239 | 0.1415 | 0.1645 | 0.1465 | 0.0050 | -0.0071 | -0.0136 | -0.0324 |
| MAIN|mid|10-20 | fill_through | 209204 | 0.7851 | 164239 | 0.1415 | 0.1645 | 0.1465 | 0.0050 | -0.0071 | -0.0136 | -0.0324 |
| MAIN|mid|20-40 | fill_touch | 275445 | 0.7235 | 199278 | 0.2949 | 0.3310 | 0.3019 | 0.0070 | -0.0106 | -0.0215 | -0.0399 |
| MAIN|mid|20-40 | fill_through | 275445 | 0.7235 | 199278 | 0.2949 | 0.3310 | 0.3019 | 0.0070 | -0.0106 | -0.0215 | -0.0399 |
| MAIN|mid|40-60 | fill_touch | 274848 | 0.6366 | 174969 | 0.4946 | 0.5303 | 0.5053 | 0.0107 | -0.0150 | -0.0280 | -0.0433 |
| MAIN|mid|40-60 | fill_through | 274848 | 0.6366 | 174969 | 0.4946 | 0.5303 | 0.5053 | 0.0107 | -0.0150 | -0.0280 | -0.0433 |
| MAIN|mid|60-80 | fill_touch | 277595 | 0.7129 | 197906 | 0.7096 | 0.7265 | 0.7086 | -0.0010 | -0.0025 | -0.0132 | -0.0304 |
| MAIN|mid|60-80 | fill_through | 277595 | 0.7129 | 197906 | 0.7096 | 0.7265 | 0.7086 | -0.0010 | -0.0025 | -0.0132 | -0.0304 |
| MAIN|mid|80-90 | fill_touch | 196358 | 0.7332 | 143966 | 0.8638 | 0.8709 | 0.8580 | -0.0058 | 0.0037 | -0.0026 | -0.0196 |
| MAIN|mid|80-90 | fill_through | 196358 | 0.7332 | 143966 | 0.8638 | 0.8709 | 0.8580 | -0.0058 | 0.0037 | -0.0026 | -0.0196 |
| MAIN|askm1 | fill_touch | 1230258 | 0.7288 | 896585 | 0.4818 | 0.5327 | 0.4919 | 0.0101 | -0.0133 | -0.0230 | -0.0330 |
| MAIN|askm1 | fill_through | 1230258 | 0.7288 | 896585 | 0.4818 | 0.5327 | 0.4919 | 0.0101 | -0.0133 | -0.0230 | -0.0330 |
| MAIN|askm1|yes | fill_touch | 617682 | 0.7456 | 460565 | 0.4135 | 0.4677 | 0.4245 | 0.0110 | -0.0142 | -0.0238 | -0.0339 |
| MAIN|askm1|yes | fill_through | 617682 | 0.7456 | 460565 | 0.4135 | 0.4677 | 0.4245 | 0.0110 | -0.0142 | -0.0238 | -0.0339 |
| MAIN|askm1|no | fill_touch | 612576 | 0.7118 | 436020 | 0.5540 | 0.5906 | 0.5631 | 0.0091 | -0.0124 | -0.0221 | -0.0320 |
| MAIN|askm1|no | fill_through | 612576 | 0.7118 | 436020 | 0.5540 | 0.5906 | 0.5631 | 0.0091 | -0.0124 | -0.0221 | -0.0320 |
| MAIN|askm1|10-20 | fill_touch | 211002 | 0.8023 | 169287 | 0.1359 | 0.1634 | 0.1468 | 0.0109 | -0.0131 | -0.0196 | -0.0301 |
| MAIN|askm1|10-20 | fill_through | 211002 | 0.8023 | 169287 | 0.1359 | 0.1634 | 0.1468 | 0.0109 | -0.0131 | -0.0196 | -0.0301 |
| MAIN|askm1|20-40 | fill_touch | 278965 | 0.7410 | 206709 | 0.2866 | 0.3303 | 0.3016 | 0.0151 | -0.0187 | -0.0296 | -0.0399 |
| MAIN|askm1|20-40 | fill_through | 278965 | 0.7410 | 206709 | 0.2866 | 0.3303 | 0.3016 | 0.0151 | -0.0187 | -0.0296 | -0.0399 |
| MAIN|askm1|40-60 | fill_touch | 275059 | 0.6481 | 178270 | 0.4896 | 0.5282 | 0.5034 | 0.0138 | -0.0181 | -0.0310 | -0.0410 |
| MAIN|askm1|40-60 | fill_through | 275059 | 0.6481 | 178270 | 0.4896 | 0.5282 | 0.5034 | 0.0138 | -0.0181 | -0.0310 | -0.0410 |
| MAIN|askm1|60-80 | fill_touch | 273055 | 0.7264 | 198360 | 0.7014 | 0.7237 | 0.7087 | 0.0073 | -0.0108 | -0.0215 | -0.0312 |
| MAIN|askm1|60-80 | fill_through | 273055 | 0.7264 | 198360 | 0.7014 | 0.7237 | 0.7087 | 0.0073 | -0.0108 | -0.0215 | -0.0312 |
| MAIN|askm1|80-90 | fill_touch | 192177 | 0.7491 | 143959 | 0.8569 | 0.8690 | 0.8580 | 0.0011 | -0.0032 | -0.0096 | -0.0191 |
| MAIN|askm1|80-90 | fill_through | 192177 | 0.7491 | 143959 | 0.8569 | 0.8690 | 0.8580 | 0.0011 | -0.0032 | -0.0096 | -0.0191 |
| MAIN|kind=moneyline | fill_touch | 126992 | 0.6096 | 77411 | 0.4889 | 0.5173 | 0.4973 | 0.0083 | -0.0123 | -0.0242 | -0.0349 |
| MAIN|kind=moneyline | fill_through | 126992 | 0.6096 | 77411 | 0.4889 | 0.5173 | 0.4973 | 0.0083 | -0.0123 | -0.0242 | -0.0349 |
| MAIN|kind=spread | fill_touch | 735594 | 0.6772 | 498173 | 0.4900 | 0.5449 | 0.4959 | 0.0059 | -0.0093 | -0.0193 | -0.0378 |
| MAIN|kind=spread | fill_through | 735594 | 0.6772 | 498173 | 0.4900 | 0.5449 | 0.4959 | 0.0059 | -0.0093 | -0.0193 | -0.0378 |
| MAIN|kind=total | fill_touch | 802136 | 0.7065 | 566673 | 0.4904 | 0.5549 | 0.4983 | 0.0078 | -0.0110 | -0.0206 | -0.0396 |
| MAIN|kind=total | fill_through | 802136 | 0.7065 | 566673 | 0.4904 | 0.5549 | 0.4983 | 0.0078 | -0.0110 | -0.0206 | -0.0396 |
| MAIN|kind=prop | fill_touch | 2630638 | 0.6663 | 1752761 | 0.4910 | 0.5407 | 0.4943 | 0.0033 | -0.0064 | -0.0160 | -0.0326 |
| MAIN|kind=prop | fill_through | 2630638 | 0.6663 | 1752761 | 0.4910 | 0.5407 | 0.4943 | 0.0033 | -0.0064 | -0.0160 | -0.0326 |
| sport=NBA | fill_touch | 3368443 | 0.6950 | 2340935 | 0.4898 | 0.5495 | 0.4944 | 0.0046 | -0.0078 | -0.0174 | -0.0357 |
| sport=NBA | fill_through | 3368443 | 0.6950 | 2340935 | 0.4898 | 0.5495 | 0.4944 | 0.0046 | -0.0078 | -0.0174 | -0.0357 |
| sport=NHL | fill_touch | 786522 | 0.6058 | 476502 | 0.4972 | 0.5210 | 0.4997 | 0.0025 | -0.0058 | -0.0157 | -0.0288 |
| sport=NHL | fill_through | 786522 | 0.6058 | 476502 | 0.4972 | 0.5210 | 0.4997 | 0.0025 | -0.0058 | -0.0157 | -0.0288 |
| sport=NFL | fill_touch | 140395 | 0.5526 | 77581 | 0.4759 | 0.5446 | 0.4997 | 0.0238 | -0.0271 | -0.0369 | -0.0483 |
| sport=NFL | fill_through | 140395 | 0.5526 | 77581 | 0.4759 | 0.5446 | 0.4997 | 0.0238 | -0.0271 | -0.0369 | -0.0483 |
| NCAAB_shadow | fill_touch | 585281 | 0.7078 | 414259 | 0.4972 | 0.5535 | 0.5001 | 0.0028 | -0.0061 | -0.0160 | -0.0473 |
| NCAAB_shadow | fill_through | 585281 | 0.7078 | 414259 | 0.4972 | 0.5535 | 0.5001 | 0.0028 | -0.0061 | -0.0160 | -0.0473 |
| MAIN|bid|book_gap_ge_0.02 | fill_touch | 70676 | 0.4798 | 33910 | 0.3226 | 0.3544 | 0.3736 | 0.0510 | -0.0546 | -0.0656 | -0.0796 |
| MAIN|bid|book_gap_ge_0.02 | fill_through | 70676 | 0.4798 | 33910 | 0.3226 | 0.3544 | 0.3736 | 0.0510 | -0.0546 | -0.0656 | -0.0796 |
| MAIN|bid|book_gap_lt_-0.02 | fill_touch | 40178 | 0.4890 | 19647 | 0.6788 | 0.7061 | 0.6331 | -0.0457 | 0.0421 | 0.0314 | 0.0194 |
| MAIN|bid|book_gap_lt_-0.02 | fill_through | 40178 | 0.4890 | 19647 | 0.6788 | 0.7061 | 0.6331 | -0.0457 | 0.0421 | 0.0314 | 0.0194 |
| MAIN|bid1|book_gap_ge_0.02 | fill_touch | 15863 | 0.8582 | 13613 | 0.2991 | 0.4040 | 0.3502 | 0.0511 | -0.0546 | -0.0651 | -0.0783 |
| MAIN|bid1|book_gap_ge_0.02 | fill_through | 15863 | 0.8582 | 13613 | 0.2991 | 0.4040 | 0.3502 | 0.0511 | -0.0546 | -0.0651 | -0.0783 |
| MAIN|bid1|book_gap_lt_-0.02 | fill_touch | 14340 | 0.8757 | 12557 | 0.6992 | 0.7106 | 0.6532 | -0.0460 | 0.0425 | 0.0321 | 0.0210 |
| MAIN|bid1|book_gap_lt_-0.02 | fill_through | 14340 | 0.8757 | 12557 | 0.6992 | 0.7106 | 0.6532 | -0.0460 | 0.0425 | 0.0321 | 0.0210 |
| MAIN|mid|book_gap_ge_0.02 | fill_touch | 63349 | 0.5915 | 37472 | 0.3115 | 0.3556 | 0.3653 | 0.0538 | -0.0574 | -0.0682 | -0.0792 |
| MAIN|mid|book_gap_ge_0.02 | fill_through | 63349 | 0.5915 | 37472 | 0.3115 | 0.3556 | 0.3653 | 0.0538 | -0.0574 | -0.0682 | -0.0792 |
| MAIN|mid|book_gap_lt_-0.02 | fill_touch | 45577 | 0.6282 | 28632 | 0.6814 | 0.6980 | 0.6390 | -0.0425 | 0.0389 | 0.0283 | 0.0176 |
| MAIN|mid|book_gap_lt_-0.02 | fill_through | 45577 | 0.6282 | 28632 | 0.6814 | 0.6980 | 0.6390 | -0.0425 | 0.0389 | 0.0283 | 0.0176 |
| MAIN|askm1|book_gap_ge_0.02 | fill_touch | 62230 | 0.5900 | 36717 | 0.3090 | 0.3549 | 0.3639 | 0.0549 | -0.0585 | -0.0693 | -0.0794 |
| MAIN|askm1|book_gap_ge_0.02 | fill_through | 62230 | 0.5900 | 36717 | 0.3090 | 0.3549 | 0.3639 | 0.0549 | -0.0585 | -0.0693 | -0.0794 |
| MAIN|askm1|book_gap_lt_-0.02 | fill_touch | 46794 | 0.6422 | 30052 | 0.6778 | 0.6978 | 0.6371 | -0.0407 | 0.0371 | 0.0265 | 0.0167 |
| MAIN|askm1|book_gap_lt_-0.02 | fill_through | 46794 | 0.6422 | 30052 | 0.6778 | 0.6978 | 0.6371 | -0.0407 | 0.0371 | 0.0265 | 0.0167 |

## Stage C: GPU walk-forward adverse-selection filter
Folds: [{"fold": 0, "start": "2026-12-11", "end": "2026-12-19", "n_train": 2234064, "n_test": 1651031, "n_train_filled": 1552595, "train_max_date": "2026-12-10"}, {"fold": 1, "start": "2026-12-20", "end": "2026-12-26", "n_train": 3885095, "n_test": 995546, "n_train_filled": 2664179, "train_max_date": "2026-12-19"}]

OOS accuracy: {"fill_brier_xgb": 0.17035507623467502, "fill_brier_cat": 0.170037586455489, "fill_brier_baserate": 0.22318389366188515, "win_given_fill_brier_p_win_xgb": 0.18473019622199857, "win_given_fill_logloss_p_win_xgb": 0.5515010716142956, "win_given_fill_brier_p_win_cat": 0.1855615318534125, "win_given_fill_logloss_p_win_cat": 0.5530724271435455, "win_given_fill_brier_p_win_torch": 0.18322924834648402, "win_given_fill_logloss_p_win_torch": 0.547220821269097, "win_given_fill_brier_p_win_ens": 0.18381118709646319, "win_given_fill_logloss_p_win_ens": 0.5485630957320581, "win_given_fill_brier_limit": 0.18323302885781265, "win_given_fill_logloss_limit": 0.5472299492769994, "win_given_fill_brier_book_subset": 0.2099866656248609, "win_given_fill_brier_limit_subset": 0.2070189974990297, "win_given_fill_brier_ens_subset": 0.20889871935310503, "n_oos_filled_touch": 1756682, "n_oos_orders": 2646577}

Features: limit, spread, minutes_to_tip, k_vel_side, k_vel2_side, mins_since_prev, book_gap_side, book_gap_vs_ask, book_move_side, book_age_min, ml_team_move, main_line_move, book_nobs_before, side_yes, pl_bid, pl_bid1, pl_mid, pl_askm1, sp_NBA, sp_NHL, sp_NFL, sp_NCAAB, sp_NCAAF, kd_moneyline, kd_spread, kd_total, kd_prop, logit_limit

## Predeclared paper strategies and promotion gate
Gate: {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_min_clustered_t_min": 2.0, "forward_min_clustered_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05, "positive_ev_after_fees": true, "maker_only_requires_verified_maker_fee_and_conservative_through_fill": true, "real_quotes_and_verified_fills_only": true, "ncaab_never_promote": true}. Tests: 33. Promoted: []. Status counts: {"PROMOTE": 0, "PAPER": 7, "REJECT": 26}.

| candidate | type | fill | fee | status | all n | all EV | WF n | WF EV | WF min t | FWD n | FWD W/L | FWD EV | FWD min t | Bonf p | BH q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MAKER|bid|all|touch|makerfee | maker | fill_touch | maker_0.0175 | REJECT | 18859 | -0.0052 | 11192 | -0.0037 | -0.71 | 7667 | 3562/4105 | -0.0074 | -1.18 | 1.0000 | 1.0000 |
| MAKER|bid|all|through|makerfee | maker | fill_through | maker_0.0175 | REJECT | 18859 | -0.0052 | 11192 | -0.0037 | -0.71 | 7667 | 3562/4105 | -0.0074 | -1.18 | 1.0000 | 1.0000 |
| MAKER|bid1|all|touch|makerfee | maker | fill_touch | maker_0.0175 | PAPER | 25942 | 0.0019 | 15436 | 0.0017 | 0.46 | 10506 | 5149/5357 | 0.0022 | 0.69 | 1.0000 | 1.0000 |
| MAKER|bid1|all|through|makerfee | maker | fill_through | maker_0.0175 | PAPER | 25942 | 0.0019 | 15436 | 0.0017 | 0.46 | 10506 | 5149/5357 | 0.0022 | 0.69 | 1.0000 | 1.0000 |
| MAKER|mid|all|touch|makerfee | maker | fill_touch | maker_0.0175 | REJECT | 32230 | -0.0112 | 19413 | -0.0131 | -8.63 | 12817 | 6185/6632 | -0.0082 | -3.09 | 1.0000 | 1.0000 |
| MAKER|mid|all|through|makerfee | maker | fill_through | maker_0.0175 | REJECT | 32230 | -0.0112 | 19413 | -0.0131 | -8.63 | 12817 | 6185/6632 | -0.0082 | -3.09 | 1.0000 | 1.0000 |
| MAKER|askm1|all|touch|makerfee | maker | fill_touch | maker_0.0175 | REJECT | 34709 | -0.0326 | 21162 | -0.0354 | -8.92 | 13547 | 6435/7112 | -0.0282 | -7.41 | 1.0000 | 1.0000 |
| MAKER|askm1|all|through|makerfee | maker | fill_through | maker_0.0175 | REJECT | 34709 | -0.0326 | 21162 | -0.0354 | -8.92 | 13547 | 6435/7112 | -0.0282 | -7.41 | 1.0000 | 1.0000 |
| MAKER|bid1|model_edge_gt_0|touch|makerfee | maker | fill_touch | maker_0.0175 | REJECT | 15692 | 0.0034 | 9242 | 0.0059 | 1.21 | 6450 | 3574/2876 | -0.0001 | -0.03 | 1.0000 | 1.0000 |
| MAKER|bid1|model_edge_gt_0|through|makerfee | maker | fill_through | maker_0.0175 | REJECT | 15692 | 0.0034 | 9242 | 0.0059 | 1.21 | 6450 | 3574/2876 | -0.0001 | -0.03 | 1.0000 | 1.0000 |
| MAKER|bid1|model_edge_gt_0.02|touch|makerfee | maker | fill_touch | maker_0.0175 | PAPER | 4221 | 0.0058 | 2775 | 0.0038 | 0.28 | 1446 | 850/596 | 0.0095 | 0.54 | 1.0000 | 1.0000 |
| MAKER|bid1|book_gap_ge_0.01|touch|makerfee | maker | fill_touch | maker_0.0175 | REJECT | 3977 | -0.0320 | 1937 | -0.0390 | -4.21 | 2040 | 748/1292 | -0.0254 | -1.76 | 1.0000 | 1.0000 |
| MAKER|bid1|book_gap_ge_0.03|touch|makerfee | maker | fill_touch | maker_0.0175 | REJECT | 1895 | -0.0537 | 943 | -0.0664 | -5.55 | 952 | 311/641 | -0.0412 | -1.72 | 1.0000 | 1.0000 |
| MAKER|bid1|low_fill_prob|touch|makerfee | maker | fill_touch | maker_0.0175 | PAPER | 21104 | 0.0030 | 12367 | 0.0028 | 0.57 | 8737 | 4410/4327 | 0.0032 | 0.85 | 1.0000 | 1.0000 |
| MAKER|askm1|model_edge_gt_0|touch|makerfee | maker | fill_touch | maker_0.0175 | REJECT | 13469 | -0.0082 | 8085 | -0.0108 | -2.25 | 5384 | 3288/2096 | -0.0043 | -2.65 | 1.0000 | 1.0000 |
| MAKER|askm1|model_edge_gt_0|through|makerfee | maker | fill_through | maker_0.0175 | REJECT | 13469 | -0.0082 | 8085 | -0.0108 | -2.25 | 5384 | 3288/2096 | -0.0043 | -2.65 | 1.0000 | 1.0000 |
| MAKER|askm1|model_edge_gt_0.02|touch|makerfee | maker | fill_touch | maker_0.0175 | PAPER | 4420 | 0.0049 | 2800 | 0.0023 | 0.17 | 1620 | 967/653 | 0.0092 | 0.58 | 1.0000 | 1.0000 |
| MAKER|askm1|book_gap_ge_0.01|touch|makerfee | maker | fill_touch | maker_0.0175 | REJECT | 4964 | -0.0247 | 2327 | -0.0419 | -4.18 | 2637 | 1045/1592 | -0.0095 | -0.67 | 1.0000 | 1.0000 |
| MAKER|askm1|book_gap_ge_0.03|touch|makerfee | maker | fill_touch | maker_0.0175 | REJECT | 2497 | -0.0344 | 1205 | -0.0492 | -3.01 | 1292 | 466/826 | -0.0207 | -0.91 | 1.0000 | 1.0000 |
| MAKER|askm1|low_fill_prob|touch|makerfee | maker | fill_touch | maker_0.0175 | REJECT | 22288 | -0.0076 | 13828 | -0.0076 | -3.39 | 8460 | 4151/4309 | -0.0076 | -2.24 | 1.0000 | 1.0000 |
| MAKER|bid1|limit_ge_80c|touch|makerfee | maker | fill_touch | maker_0.0175 | PAPER | 5899 | 0.0109 | 3589 | 0.0111 | 1.60 | 2310 | 1987/323 | 0.0105 | 0.93 | 1.0000 | 1.0000 |
| MAKER|askm1|limit_ge_80c|touch|makerfee | maker | fill_touch | maker_0.0175 | REJECT | 7272 | -0.0270 | 4488 | -0.0282 | -3.23 | 2784 | 2317/467 | -0.0251 | -2.83 | 1.0000 | 1.0000 |
| MAKER|bid1|NO_side|touch|makerfee | maker | fill_touch | maker_0.0175 | REJECT | 13272 | 0.0056 | 7930 | -0.0003 | -0.04 | 5342 | 3042/2300 | 0.0142 | 1.16 | 1.0000 | 1.0000 |
| MAKER|bid1|all|touch|takerfee | maker | fill_touch | taker_0.07 | REJECT | 25942 | -0.0076 | 15436 | -0.0079 | -3.17 | 10506 | 5149/5357 | -0.0073 | -2.57 | 1.0000 | 1.0000 |
| STEAM|taker|gap_ge_0.02 | steam_taker | taker_at_recorded_ask | taker_0.07 | REJECT | 3886 | -0.0436 | 1745 | -0.0577 | -6.60 | 2141 | 775/1366 | -0.0320 | -2.27 | 1.0000 | 1.0000 |
| STEAM|taker|gap_ge_0.04 | steam_taker | taker_at_recorded_ask | taker_0.07 | REJECT | 1614 | -0.0563 | 735 | -0.1006 | -5.42 | 879 | 328/551 | -0.0192 | -0.71 | 1.0000 | 1.0000 |
| STEAM|taker|gap_ge_0.06 | steam_taker | taker_at_recorded_ask | taker_0.07 | REJECT | 710 | -0.0213 | 322 | -0.0464 | -0.78 | 388 | 156/232 | -0.0005 | -0.01 | 1.0000 | 1.0000 |
| STEAM|taker|edge_after_fee_gt_0 | steam_taker | taker_at_recorded_ask | taker_0.07 | REJECT | 4672 | -0.0419 | 2076 | -0.0562 | -6.99 | 2596 | 929/1667 | -0.0304 | -2.34 | 1.0000 | 1.0000 |
| STEAM|taker|gap_ge_0.02_and_book_move_up | steam_taker | taker_at_recorded_ask | taker_0.07 | REJECT | 8 | 0.0679 | 7 | -0.0321 | -0.23 | 1 | 1/0 | 0.7680 | - | - | - |
| STEAM|taker|gap_le_-0.04_fade_other_side_note | steam_taker | taker_at_recorded_ask | taker_0.07 | REJECT | 3131 | -0.0005 | 1416 | 0.0159 | 0.66 | 1715 | 1073/642 | -0.0140 | -0.90 | 1.0000 | 1.0000 |
| COMBO2|maker_bid1_filled_legs|makerfee | combo2 | legs_verified | maker_0.0175 | PAPER | 520 | 0.0179 | 320 | 0.0118 | 0.45 | 200 | 56/144 | 0.0278 | 0.63 | 1.0000 | 1.0000 |
| COMBO2|maker_bid1_model_edge_filled|makerfee | combo2 | legs_verified | maker_0.0175 | REJECT | 520 | -0.0214 | 320 | -0.0050 | -0.27 | 200 | 45/155 | -0.0476 | -1.74 | 1.0000 | 1.0000 |
| COMBO2|steam_taker_gap_ge_0.02|takerfee | combo2 | legs_verified | taker_0.07 | REJECT | 448 | -0.0287 | 248 | -0.0614 | -2.84 | 200 | 32/168 | 0.0118 | 0.26 | 1.0000 | 1.0000 |

## GPU Monte Carlo (date-cluster bootstrap on real orders/tickets)
Total trials: 5000010 (target >= 1000000). Device cuda.

- STEAM|taker|gap_ge_0.02_and_book_move_up: {"n": 8, "n_dates": 4, "trials": 833335, "fee_sensitivity": {"fee_x0.0": {"trials": 166667, "median_roi": 0.27659574151039124, "p05_roi": -1.0, "p95_roi": 1.4038461446762085, "p_profit": 0.6873706252587495}, "fee_x0.5": {"trials": 166667, "median_roi": 0.24822469055652618, "p05_roi": -1.0, "p95_roi": 1.184433102607727, "p_profit": 0.6869686260627479}, "fee_x1.0": {"trials": 166667, "median_roi": 0.22108721733093262, "p05_roi": -1.0, "p95_roi": 1.2996307611465454, "p_profit": 0.6864286271427457}, "fee_x1.5": {"trials": 166667, "median_roi": 0.19510458409786224, "p05_roi": -1.0, "p95_roi": 1.2508398294448853, "p_profit": 0.6879766240467519}}, "bankroll_1pct_stake": {"median_max_drawdown": 0.031193673610687256, "p95_max_drawdown": 0.05996817350387573, "median_final_bankroll": 1.0008749961853027, "p05_final_bankroll": 0.9414802193641663, "p_loss": 0.4739690520618959}}
- COMBO2|maker_bid1_filled_legs|makerfee: {"n": 520, "n_dates": 13, "trials": 833335, "fee_sensitivity": {"fee_x0.0": {"trials": 166667, "median_roi": 0.08274994045495987, "p05_roi": -0.058780487626791, "p95_roi": 0.22774088382720947, "p_profit": 0.830242339515321}, "fee_x0.5": {"trials": 166667, "median_roi": 0.07738421112298965, "p05_roi": -0.06480663269758224, "p95_roi": 0.22119084000587463, "p_profit": 0.8137963724072552}, "fee_x1.0": {"trials": 166667, "median_roi": 0.07158832997083664, "p05_roi": -0.06869744509458542, "p95_roi": 0.21469108760356903, "p_profit": 0.7980704038591923}, "fee_x1.5": {"trials": 166667, "median_roi": 0.06594644486904144, "p05_roi": -0.07512956112623215, "p95_roi": 0.20887644588947296, "p_profit": 0.7791524416951167}}, "bankroll_1pct_stake": {"median_max_drawdown": 0.48568081855773926, "p95_max_drawdown": 0.7353483438491821, "median_final_bankroll": 1.2617014646530151, "p05_final_bankroll": 0.3776398301124573, "p_loss": 0.37926524146951707}}
- MAKER|bid1|limit_ge_80c|touch|makerfee: {"n": 5899, "n_dates": 15, "trials": 833335, "fee_sensitivity": {"fee_x0.0": {"trials": 166667, "median_roi": 0.0157341156154871, "p05_roi": 0.006189760752022266, "p95_roi": 0.026327641680836678, "p_profit": 0.9978280043439913}, "fee_x0.5": {"trials": 166667, "median_roi": 0.014376143924891949, "p05_roi": 0.004834379069507122, "p95_roi": 0.02501322142779827, "p_profit": 0.9951700096599807}, "fee_x1.0": {"trials": 166667, "median_roi": 0.013046268373727798, "p05_roi": 0.003451029071584344, "p95_roi": 0.023650888353586197, "p_profit": 0.9895240209519581}, "fee_x1.5": {"trials": 166667, "median_roi": 0.011687596328556538, "p05_roi": 0.0021288737189024687, "p95_roi": 0.02235107682645321, "p_profit": 0.9794260411479178}}, "bankroll_1pct_stake": {"median_max_drawdown": 0.1962457299232483, "p95_max_drawdown": 0.3169330060482025, "median_final_bankroll": 2.02760910987854, "p05_final_bankroll": 1.1546223163604736, "p_loss": 0.01816796366407267}}
- MAKER|bid1|model_edge_gt_0.02|touch|makerfee: {"n": 4221, "n_dates": 13, "trials": 833335, "fee_sensitivity": {"fee_x0.0": {"trials": 166667, "median_roi": 0.015297078527510166, "p05_roi": -0.012868394143879414, "p95_roi": 0.04483776539564133, "p_profit": 0.8181283637432725}, "fee_x0.5": {"trials": 166667, "median_roi": 0.012268058955669403, "p05_roi": -0.015645066276192665, "p95_roi": 0.04161999747157097, "p_profit": 0.7679924640150719}, "fee_x1.0": {"trials": 166667, "median_roi": 0.009198341518640518, "p05_roi": -0.01879710704088211, "p95_roi": 0.03810911625623703, "p_profit": 0.7071585856828286}, "fee_x1.5": {"trials": 166667, "median_roi": 0.006075564306229353, "p05_roi": -0.021684464067220688, "p95_roi": 0.035141754895448685, "p_profit": 0.6394547210905578}}, "bankroll_1pct_stake": {"median_max_drawdown": 0.7138481140136719, "p95_max_drawdown": 0.9195641279220581, "median_final_bankroll": 1.015095591545105, "p05_final_bankroll": 0.13170857727527618, "p_loss": 0.4956470087059826}}
- MAKER|bid1|NO_side|touch|makerfee: {"n": 13272, "n_dates": 15, "trials": 833335, "fee_sensitivity": {"fee_x0.0": {"trials": 166667, "median_roi": 0.01585075445473194, "p05_roi": -0.0050739506259560585, "p95_roi": 0.03690153732895851, "p_profit": 0.894244211511577}, "fee_x0.5": {"trials": 166667, "median_roi": 0.012997085228562355, "p05_roi": -0.007814347743988037, "p95_roi": 0.034137748181819916, "p_profit": 0.8488903022193955}, "fee_x1.0": {"trials": 166667, "median_roi": 0.01009354554116726, "p05_roi": -0.010704077780246735, "p95_roi": 0.03097584657371044, "p_profit": 0.7877024245951508}, "fee_x1.5": {"trials": 166667, "median_roi": 0.007271226029843092, "p05_roi": -0.013385861180722713, "p95_roi": 0.02809787541627884, "p_profit": 0.7181445637108725}}, "bankroll_1pct_stake": {"median_max_drawdown": 0.9703952074050903, "p95_max_drawdown": 0.9994046092033386, "median_final_bankroll": 0.3395077586174011, "p05_final_bankroll": 0.0018186576198786497, "p_loss": 0.6382187235625528}}
- MAKER|askm1|model_edge_gt_0.02|touch|makerfee: {"n": 4420, "n_dates": 13, "trials": 833335, "fee_sensitivity": {"fee_x0.0": {"trials": 166667, "median_roi": 0.014141006395220757, "p05_roi": -0.0045275394804775715, "p95_roi": 0.04035232588648796, "p_profit": 0.8857962284075432}, "fee_x0.5": {"trials": 166667, "median_roi": 0.010946067981421947, "p05_roi": -0.00757990637794137, "p95_roi": 0.03725534304976463, "p_profit": 0.8213983572032856}, "fee_x1.0": {"trials": 166667, "median_roi": 0.007885090075433254, "p05_roi": -0.01064255926758051, "p95_roi": 0.03393538296222687, "p_profit": 0.7401045197909604}, "fee_x1.5": {"trials": 166667, "median_roi": 0.00470469705760479, "p05_roi": -0.013766000047326088, "p95_roi": 0.030787894502282143, "p_profit": 0.6440507118985762}}, "bankroll_1pct_stake": {"median_max_drawdown": 0.7444106340408325, "p95_max_drawdown": 0.9318935871124268, "median_final_bankroll": 0.7422653436660767, "p05_final_bankroll": 0.12182588130235672, "p_loss": 0.6064547870904258}}

## Notes
- Snapshot time = game_start_utc - minutes_to_tip; sportsbook values are the latest observation with snapshot_ts <= decision time (zero lookahead, asserted).
- Maker fill strict-touch: a strictly later pregame snapshot shows opposing ask <= limit OR same-side bid < limit. Conservative-through: opposing ask < limit OR same-side bid < limit.
- Placements: bid, bid+1c (requires spread >= 2c), mid rounded down to the cent (toward bid), ask-1c; limits restricted to 10-90c and strictly below the current ask (passive).
- Maker fee 0.0175*P*(1-P) and taker fee 0.07*P*(1-P) reported separately. Maker-only promotion requires conservative-through fills under the maker fee, or positive EV under the taker fee.
- Combo prices are products of leg limits/asks (combo quotes not recorded) -> approximate.
- Contract-level sportsbook probabilities: alternate ladders / player props from event odds (open ~T-12-24h, close ~T-5min) and h2h moneylines from game snapshots; main-line moves from game snapshots used as steam context.
- Protected series are absent from the snapshot export, so Protected maker paths are not observable here.
- NCAAB is shadow-only and never promoted. Dec 27+ outcomes and the Dec 28-Feb 25 holdout untouched. fs_parlay_legs never used as Kalshi prices.
- Strategy evaluation uses one order per ticker x side (first OOS decision) to limit overlap; Stage B descriptives use all decision snapshots.
