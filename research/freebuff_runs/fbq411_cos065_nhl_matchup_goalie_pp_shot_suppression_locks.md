# FBQ-411 / CoS-065 Tier-0 Matchup #2 — NHL Goalie, PP-Unit & Shot-Suppression Matchups for Near-Certain YES Floors & Extreme NO Ceilings

Generated: 2026-12-24T04:03:22+00:00  |  Seed: 4112026  |  B=1000  |  Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## Objective & Hypothesis

NHL prop tails are driven by discrete matchup levers: PP1 volume shooters facing penalty-prone / high-shots-against opponents achieve near-certain YES floors, while low-TOI bottom-6 skaters facing top shot-suppression and high-save% opponents create extreme NO ceilings. Pre-registered causal pre-tip matchup buckets are tested on F1/F2 walk-forward folds vs closing market B1 and scored on 14-16 date Dec-2026 F3 real Kalshi asks.


## Data, Guards & Coverage

- **Historical F1/F2 (real-vig, no synthetic zero-vig):** 9444 contracts / 18888 YES+NO legs from `fs_nhl_contracts_features.parquet` (2023-24..2025-26). `translated_main_fair` excluded (0 rows used). Audit: {'contracts_rows_23_26': 9449, 'nov_28_29_excluded': 100, 'books_lt2_excluded': 600, 'ask_out_of_range_excluded': 5, 'vig_out_of_range_excluded': 0, 'ask_fair_out_of_range_excluded': 0, 'translated_main_fair_excluded_rows': 0, 'price_source': 'real-vig multi-book sportsbook consensus (fs_nhl_contracts_features: over_decimal/under_decimal include vig; market_p is proportional de-vig fair)', 'near_certain_band_counts_by_season': {'2023-24': {'YES_band80': 13, 'YES_band90': 0, 'NO_band80': 471, 'NO_band90': 270, 'YES_fair_ge80': 3, 'NO_fair_ge80': 358}, '2024-25': {'YES_band80': 0, 'YES_band90': 0, 'NO_band80': 1, 'NO_band90': 1, 'YES_fair_ge80': 0, 'NO_fair_ge80': 1}, '2025-26': {'YES_band80': 0, 'YES_band90': 0, 'NO_band80': 0, 'NO_band90': 0, 'YES_fair_ge80': 0, 'NO_fair_ge80': 0}}}
- **ET slate_date joins:** all UTC timestamps converted to America/New_York; dataset/team_games dates verified identical to ET conversion; box `startTimeUTC` converted to ET slate_date; Nov 28-29 excluded.
- **F3 real Kalshi (`quote_time_log` + `results.jsonl`):** NHL snapshots files=327, filtered pre-tip tickers=5356, dates=16; settled binary tickers=2123, settled dates=14, void/scalar excluded=26, box-matched tickers=2083 (agreement with result=0.99951992318771), legs after ask/spread filter=4128 (band80=1396, band90=620).
- **Global F3 coverage audit:** results.jsonl unique tickers=28643 across 21 Dec-2026 dates (satisfies 15+ dates / 23k+ legs at panel level). NHL KXNHLPTS settled dates = 14 (14 < 15 strict subset threshold).
- **Verified pre-tip goalie confirmations:** rows=40 games=27 dates=['2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22'] rejected={'post_tip_or_unstamped': 0, 'non_confirmed': 32, 'no_start': 0}; dfo_lines DB not opened; post-puck-drop rows dropped.
- **F3 confirmed-goalie coverage:** tickers with opponent goalie CONFIRMED pre-tip = 186 / 2083.

## Causal Pre-Tip Matchup Features

- `opp_sog_a10`: opponent shots allowed/game (prior-10 team games, shrunk to 30) = shot-suppression proxy.
- `opp_pen10`: opponent penalties taken/game (prior-10; 2026-27 box pim/2 proxy beyond team_games coverage).
- `opp_sv10`: opponent team save% proxy (prior-10, 100-shot shrinkage to .900).
- `opp_goalie_sv10`: starting-goalie prior save% from strictly prior starts (historical retrospective starter identity; F3 only when pre-tip CONFIRMED matches, else team proxy).
- Player roles strictly prior: `pp_share_prior`, `toi_prior`, `sog_rate60_prior`, `point_rate60_prior`, `goal_rate60_prior`, `assist_rate60_prior`.
- `p_cal`: prior-season logistic model + chronological isotonic calibration (70/30 by date), refit only on train folds; zero refit on F3.

## Pre-Registered Buckets (10)

| Bucket | Side | Definition |
|---|---|---|
| YES_PP1_PEN_SOG | YES | YES; pp_share>=q60 & opp_pen10>=q50 & opp_sog_a10>=q50 |
| YES_SOG_LOOSE | YES | YES; sog_rate>=q75 & opp_sog_a10>=q67 & opp_sv10<=q50 |
| YES_PP1_WEAKSV | YES | YES; pp_share>=q60 & opp_sv10<=q33 |
| YES_PTS_LOOSE | YES | YES; point_rate>=q75 & opp_sog_a10>=q67 |
| YES_PP1_PEN | YES | YES; pp_share>=q60 & opp_pen10>=q67 |
| NO_LOWTOI_LOWPEN | NO | NO; toi<=q25 & pp_share<=q33 & opp_pen10<=q33 |
| NO_LOWTOI_SUPP | NO | NO; toi<=q25 & opp_sog_a10<=q33 & opp_sv10>=q67 |
| NO_LOWSHT_SUPP | NO | NO; sog_rate<=q25 & opp_sog_a10<=q33 & opp_sv10>=q50 |
| NO_BOTTOM6_ELITE | NO | NO; toi<=q25 & pp_share<=q33 & opp_sv10>=q67 |
| NO_LOWPP_SUPP | NO | NO; pp_share<=q33 & opp_pen10<=q33 & opp_sog_a10<=q33 |

Thresholds computed on training seasons only per fold/stat; bands: band80 ask∈[0.80,0.99], band90 ask∈[0.90,0.99].


## F1 / F2 OOS Results vs Closing Market B1

### F1 (test season 2024-25)

Note: historical book-consensus near-certain ask bands are nearly empty in the test seasons (2024-25: YES_band80=0, NO_band80=1, YES_band90=0, NO_band90=1; 2025-26: YES_band80=0, NO_band80=0, YES_band90=0, NO_band90=0); the `all` rows are the full valid-leg sensitivity (no ask band).
| Bucket | Band | n | hit | bust | mean_ask | mean_p_cal | hit-ask | ΔBrier(cal-B1) | ΔLL(cal-B1) | bust_red CI(game) | Brier_imp CI(game) | LL_imp CI(game) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| YES_PP1_PEN_SOG | all | 162 | 0.463 | 0.537 | 0.542 | 0.528 | -0.079 | +0.0365 | +0.1323 | [-0.125,0.079] | [-0.0575,-0.0173] | [-0.2277,-0.0488] |
| YES_SOG_LOOSE | all | 29 | 0.517 | 0.483 | 0.546 | 0.557 | -0.028 | +0.0374 | +0.1528 | [-0.227,0.227] | [-0.0803,-0.0031] | [-0.4316,-0.0014] |
| YES_PP1_WEAKSV | all | 430 | 0.474 | 0.526 | 0.550 | 0.544 | -0.076 | +0.0284 | +0.0949 | [-0.065,0.046] | [-0.0410,-0.0161] | [-0.1577,-0.0472] |
| YES_PTS_LOOSE | all | 58 | 0.466 | 0.534 | 0.550 | 0.614 | -0.084 | +0.0025 | +0.1001 | [-0.161,0.091] | [-0.0409,0.0207] | [-0.1714,-0.0280] |
| YES_PP1_PEN | all | 344 | 0.509 | 0.491 | 0.543 | 0.523 | -0.034 | +0.0223 | +0.0845 | [-0.027,0.071] | [-0.0428,-0.0059] | [-0.1723,-0.0186] |
| NO_LOWTOI_LOWPEN | all | 238 | 0.546 | 0.454 | 0.580 | 0.479 | -0.034 | +0.0346 | +0.1246 | [-0.046,0.097] | [-0.0629,-0.0112] | [-0.2475,-0.0317] |
| NO_LOWTOI_LOWPEN | band80 | 1 | 1.000 | 0.000 | 0.935 | 0.465 | +0.065 | +0.2722 | +0.6409 | [0.000,0.000] | [-0.2722,-0.2722] | [-0.6409,-0.6409] |
| NO_LOWTOI_LOWPEN | band90 | 1 | 1.000 | 0.000 | 0.935 | 0.465 | +0.065 | +0.2722 | +0.6409 | [0.000,0.000] | [-0.2722,-0.2722] | [-0.6409,-0.6409] |
| NO_LOWTOI_SUPP | all | 106 | 0.538 | 0.462 | 0.570 | 0.511 | -0.032 | +0.0541 | +0.1455 | [-0.093,0.134] | [-0.0926,-0.0223] | [-0.2743,-0.0597] |
| NO_LOWSHT_SUPP | all | 184 | 0.565 | 0.435 | 0.566 | 0.463 | -0.001 | +0.0258 | +0.1020 | [-0.028,0.119] | [-0.0555,-0.0010] | [-0.2236,-0.0201] |
| NO_BOTTOM6_ELITE | all | 109 | 0.550 | 0.450 | 0.578 | 0.487 | -0.028 | +0.0413 | +0.1350 | [-0.060,0.130] | [-0.0773,-0.0123] | [-0.2532,-0.0491] |
| NO_LOWPP_SUPP | all | 357 | 0.563 | 0.437 | 0.586 | 0.486 | -0.023 | +0.0257 | +0.0886 | [-0.005,0.102] | [-0.0482,-0.0070] | [-0.1704,-0.0235] |
| NO_LOWPP_SUPP | band80 | 1 | 1.000 | 0.000 | 0.935 | 0.465 | +0.065 | +0.2722 | +0.6409 | [0.000,0.000] | [-0.2722,-0.2722] | [-0.6409,-0.6409] |
| NO_LOWPP_SUPP | band90 | 1 | 1.000 | 0.000 | 0.935 | 0.465 | +0.065 | +0.2722 | +0.6409 | [0.000,0.000] | [-0.2722,-0.2722] | [-0.6409,-0.6409] |

### F2 (test season 2025-26)

Note: historical book-consensus near-certain ask bands are nearly empty in the test seasons (2024-25: YES_band80=0, NO_band80=1, YES_band90=0, NO_band90=1; 2025-26: YES_band80=0, NO_band80=0, YES_band90=0, NO_band90=0); the `all` rows are the full valid-leg sensitivity (no ask band).
| Bucket | Band | n | hit | bust | mean_ask | mean_p_cal | hit-ask | ΔBrier(cal-B1) | ΔLL(cal-B1) | bust_red CI(game) | Brier_imp CI(game) | LL_imp CI(game) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| YES_PP1_PEN_SOG | all | 151 | 0.444 | 0.556 | 0.561 | 0.425 | -0.117 | +0.0034 | +0.0107 | [-0.098,0.063] | [-0.0347,0.0253] | [-0.0746,0.0555] |
| YES_SOG_LOOSE | all | 64 | 0.312 | 0.688 | 0.561 | 0.433 | -0.248 | -0.0082 | -0.0162 | [-0.281,-0.003] | [-0.0302,0.0519] | [-0.0623,0.1019] |
| YES_PP1_WEAKSV | all | 598 | 0.445 | 0.555 | 0.557 | 0.465 | -0.112 | +0.0149 | +0.0340 | [-0.052,0.026] | [-0.0301,-0.0012] | [-0.0640,-0.0034] |
| YES_PTS_LOOSE | all | 157 | 0.459 | 0.541 | 0.546 | 0.450 | -0.088 | +0.0386 | +0.0865 | [-0.089,0.090] | [-0.0623,-0.0168] | [-0.1403,-0.0420] |
| YES_PP1_PEN | all | 357 | 0.398 | 0.602 | 0.560 | 0.456 | -0.162 | +0.0119 | +0.0412 | [-0.116,-0.005] | [-0.0327,0.0086] | [-0.0977,0.0152] |
| NO_LOWTOI_LOWPEN | all | 187 | 0.540 | 0.460 | 0.582 | 0.556 | -0.042 | +0.0334 | +0.0835 | [-0.086,0.082] | [-0.0570,-0.0109] | [-0.1506,-0.0240] |
| NO_LOWTOI_SUPP | all | 41 | 0.537 | 0.463 | 0.593 | 0.550 | -0.056 | +0.0504 | +0.1625 | [-0.157,0.114] | [-0.0810,-0.0152] | [-0.2954,-0.0382] |
| NO_LOWSHT_SUPP | all | 91 | 0.637 | 0.363 | 0.580 | 0.549 | +0.057 | +0.0105 | +0.0725 | [-0.004,0.184] | [-0.0480,0.0275] | [-0.2486,0.0536] |
| NO_BOTTOM6_ELITE | all | 70 | 0.529 | 0.471 | 0.584 | 0.555 | -0.055 | +0.0554 | +0.1522 | [-0.153,0.099] | [-0.1002,-0.0131] | [-0.2901,-0.0278] |
| NO_LOWPP_SUPP | all | 199 | 0.548 | 0.452 | 0.593 | 0.552 | -0.045 | +0.0319 | +0.1142 | [-0.059,0.081] | [-0.0638,-0.0001] | [-0.2637,-0.0014] |


## F3 Dec-2026 Real Kalshi Asks (KXNHLPTS points, real ask + exact ceil fee)

| Bucket / All | Band | n | dates | mean_ask | mean_p_cal | hit | bust | hit-ask | taker ROI | ROI CI(game) | ROI CI(date) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| ALL|YES | band80 | 5 | 4 | 0.824 | 0.731 | 1.000 | 0.000 | +0.176 | 0.1942 | [0.1818181818181818, 0.21671826625386995] | [0.18150684931506847, 0.21671826625386995] |
| ALL|NO | band80 | 1391 | 14 | 0.883 | 0.952 | 0.888 | 0.112 | +0.004 | -0.0077 | [-0.03320822642515666, 0.015144137499743734] | [-0.029693496973237633, 0.014773451389036494] |
| ALL|NO | band90 | 620 | 14 | 0.926 | 0.982 | 0.916 | 0.084 | -0.009 | -0.021 | [-0.0506814419915179, 0.005200952178843249] | [-0.044157106914784826, 0.0021639299153445937] |
| ALL|YES | all | 2064 | 14 | 0.201 | 0.121 | 0.187 | 0.813 | -0.014 | -0.1422 | [-0.26276082253426886, -0.016636002499676183] | [-0.23622462508575906, -0.03475580383574032] |
| ALL|NO | all | 2064 | 14 | 0.818 | 0.879 | 0.813 | 0.187 | -0.005 | -0.0232 | [-0.05458140205867368, 0.0049079506375830405] | [-0.048314158880793184, 0.0016795600744634208] |
| YES_PP1_PEN_SOG | band80 | 2 | 1 | 0.835 | 0.990 | 1.000 | 0.000 | +0.165 | 0.17964071856287422 | [0.17964071856287422, 0.17964071856287422] | [0.17964071856287422, 0.17964071856287422] |
| YES_PP1_WEAKSV | band80 | 1 | 1 | 0.830 | 0.503 | 1.000 | 0.000 | +0.170 | 0.19277108433734944 | [0.19277108433734944, 0.19277108433734944] | [0.19277108433734944, 0.19277108433734944] |
| YES_PTS_LOOSE | band80 | 2 | 1 | 0.835 | 0.990 | 1.000 | 0.000 | +0.165 | 0.17964071856287422 | [0.17964071856287422, 0.17964071856287422] | [0.17964071856287422, 0.17964071856287422] |
| YES_PP1_PEN | band80 | 2 | 1 | 0.835 | 0.990 | 1.000 | 0.000 | +0.165 | 0.17964071856287422 | [0.17964071856287422, 0.17964071856287422] | [0.17964071856287422, 0.17964071856287422] |
| NO_LOWTOI_LOWPEN | band80 | 74 | 12 | 0.901 | 0.990 | 0.892 | 0.108 | -0.009 | -0.021452145214521445 | [-0.11901405752575067, 0.05205781157828308] | [-0.09031009761180259, 0.047316447929168594] |
| NO_LOWTOI_LOWPEN | band90 | 45 | 12 | 0.928 | 0.990 | 0.933 | 0.067 | +0.005 | -0.005266937993775445 | [-0.09213193986739585, 0.06401451613799079] | [-0.0789705730739766, 0.06254530878293661] |
| NO_LOWTOI_SUPP | band80 | 50 | 12 | 0.897 | 0.943 | 0.940 | 0.060 | +0.043 | 0.03612845673505798 | [-0.045493607053427365, 0.10419981635234665] | [-0.04748728310708775, 0.10343549822008412] |
| NO_LOWTOI_SUPP | band90 | 27 | 12 | 0.926 | 0.954 | 0.926 | 0.074 | +0.000 | -0.01080000000000001 | [-0.1278887413561907, 0.07306337430133093] | [-0.15999017833167806, 0.07367269613825136] |
| NO_LOWSHT_SUPP | band80 | 63 | 13 | 0.894 | 0.961 | 0.905 | 0.095 | +0.010 | -0.00035498757543485615 | [-0.1137364810122414, 0.08251051377272835] | [-0.10529423583920564, 0.10029001288439388] |
| NO_LOWSHT_SUPP | band90 | 34 | 11 | 0.929 | 0.981 | 0.912 | 0.088 | -0.017 | -0.029132362254591513 | [-0.13687208965147582, 0.06483577068690297] | [-0.10410052376540332, 0.06028869488450768] |
| NO_BOTTOM6_ELITE | band80 | 66 | 14 | 0.906 | 0.988 | 0.924 | 0.076 | +0.018 | 0.008695652173913031 | [-0.06798207451791925, 0.07683568861673223] | [-0.07514258232763756, 0.06953532693007358] |
| NO_BOTTOM6_ELITE | band90 | 45 | 13 | 0.926 | 0.990 | 0.933 | 0.067 | +0.008 | -0.002640422467594825 | [-0.0896960766006721, 0.06957027300303335] | [-0.10833326981528563, 0.06943221555994727] |
| NO_LOWPP_SUPP | band80 | 90 | 13 | 0.896 | 0.987 | 0.844 | 0.156 | -0.052 | -0.06990580069410014 | [-0.18414037747349893, 0.021805936797058362] | [-0.143008436600875, 0.01457603161348443] |
| NO_LOWPP_SUPP | band90 | 51 | 12 | 0.928 | 0.990 | 0.922 | 0.078 | -0.006 | -0.017747728713289678 | [-0.09153129702120658, 0.046120851636644575] | [-0.0636929312505047, 0.04017770929214998] |

## F3 Shadow Maker Simulation (`shadow_quotes.db` ?mode=ro)

- **fill_at_L:** n=564, fill_rate=0.2624, E[y|ask_crosses_bid_pretip]=0.43243243243243246, y_no_fill=0.5240384615384616, y_all=0.5, adverse_selection=-0.06756756756756754
  - maker_fee0: n_filled=148, mean_L=0.458, hit=0.432, ROI=-0.056, CI_game=[-0.1754808608713932, 0.06310531898340815], CI_date=[-0.22557585385226367, 0.07427869858809087]
  - maker_fee_stress_1.75c: n_filled=148, mean_L=0.458, hit=0.432, ROI=-0.077, CI_game=[-0.19537717551170336, 0.05241361904877084], CI_date=[-0.2616717191564214, 0.05706332637439106]
- **fill_at_L_plus_1c:** n=564, fill_rate=0.7801, E[y|ask_crosses_bid_pretip]=0.5022727272727273, y_no_fill=0.49193548387096775, y_all=0.5, adverse_selection=0.002272727272727315
  - maker_fee0: n_filled=440, mean_L=0.491, hit=0.502, ROI=+0.024, CI_game=[-0.01272136040100043, 0.0605830040797718], CI_date=[-0.018759018759018788, 0.061194429566148886]
  - maker_fee_stress_1.75c: n_filled=440, mean_L=0.491, hit=0.502, ROI=+0.003, CI_game=[-0.03207957369179509, 0.043141494324236654], CI_date=[-0.036941908324807274, 0.0415683423690671]
- Shadow audit: meta tickers matched=282, sim rows=564, sim dates=['2026-12-08', '2026-12-09', '2026-12-11', '2026-12-16', '2026-12-17', '2026-12-21']

| Bucket (maker sim) | fill | n_filled | mean_L | hit | ROI | CI(game) | CI(date) |
|---|---|---:|---:|---:|---:|---|---|
| YES_PP1_PEN_SOG | fill_at_L | 8 | nan | nan | n/a | None | None |
| YES_PP1_PEN_SOG | fill_at_L_plus_1c | 25 | 0.267 | 0.400 | 0.4970059880239521 | [-0.07453619681387373, 1.0761383861945453] | [0.13924050632911394, 1.2038567493112948] |
| YES_SOG_LOOSE | fill_at_L | 1 | nan | nan | n/a | None | None |
| YES_SOG_LOOSE | fill_at_L_plus_1c | 5 | nan | nan | n/a | None | None |
| YES_PP1_WEAKSV | fill_at_L | 24 | 0.278 | 0.208 | -0.25037481259370314 | [-0.7667737948740414, 0.8919430794430795] | [-0.5975855130784709, 0.5015015015015015] |
| YES_PP1_WEAKSV | fill_at_L_plus_1c | 53 | 0.283 | 0.358 | 0.2649800266311584 | [-0.21081930150735845, 1.0988682787383597] | [-0.23195084485407064, 0.5930485155684286] |
| YES_PTS_LOOSE | fill_at_L | 1 | nan | nan | n/a | None | None |
| YES_PTS_LOOSE | fill_at_L_plus_1c | 9 | nan | nan | n/a | None | None |
| YES_PP1_PEN | fill_at_L | 24 | 0.272 | 0.167 | -0.3865030674846627 | [-0.8621794576676949, 0.28246753246753215] | [-0.8650698461972626, 0.2552301255230125] |
| YES_PP1_PEN | fill_at_L_plus_1c | 56 | 0.272 | 0.304 | 0.11548556430446198 | [-0.4061425126184421, 0.7003077735903033] | [-0.5081967213114754, 0.5169194865810967] |
| NO_LOWTOI_LOWPEN | fill_at_L | 2 | nan | nan | n/a | None | None |
| NO_LOWTOI_LOWPEN | fill_at_L_plus_1c | 8 | nan | nan | n/a | None | None |
| NO_LOWTOI_SUPP | fill_at_L | 2 | nan | nan | n/a | None | None |
| NO_LOWTOI_SUPP | fill_at_L_plus_1c | 11 | 0.797 | 0.818 | 0.026225769669327235 | [-0.21465968586387435, 0.24826629680998605] | [-0.17664670658682632, 0.28617363344051444] |
| NO_LOWSHT_SUPP | fill_at_L | 2 | nan | nan | n/a | None | None |
| NO_LOWSHT_SUPP | fill_at_L_plus_1c | 11 | 0.729 | 0.636 | -0.1271820448877805 | [-0.5341614906832298, 0.19439942022661033] | [-0.32584269662921345, 0.3856812933025404] |
| NO_BOTTOM6_ELITE | fill_at_L | 1 | nan | nan | n/a | None | None |
| NO_BOTTOM6_ELITE | fill_at_L_plus_1c | 9 | nan | nan | n/a | None | None |
| NO_LOWPP_SUPP | fill_at_L | 5 | nan | nan | n/a | None | None |
| NO_LOWPP_SUPP | fill_at_L_plus_1c | 17 | 0.784 | 0.824 | 0.05026256564141035 | [-0.19571045576407503, 0.17493472584856398] | [-0.18509895227008147, 0.174934725848564] |

## Multiplicity & Gate

- Total bootstrap tests (hist OOS + F3 taker): 154; BH and Holm applied across all tests.
- Min hist BH q: 1.0000 (F1|YES_PP1_PEN_SOG|all|game|bust_reduction)
- Min F3 taker BH q: 1.0000 (ALL|band80|game, ROI=-0.0071, CI=[-0.0349,0.0168])
- Historical band-gate pass flags: {'YES_PP1_PEN_SOG': {'F1': {'band80': False, 'band90': False}, 'F2': {'band80': False, 'band90': False}}, 'YES_SOG_LOOSE': {'F1': {'band80': False, 'band90': False}, 'F2': {'band80': False, 'band90': False}}, 'YES_PP1_WEAKSV': {'F1': {'band80': False, 'band90': False}, 'F2': {'band80': False, 'band90': False}}, 'YES_PTS_LOOSE': {'F1': {'band80': False, 'band90': False}, 'F2': {'band80': False, 'band90': False}}, 'YES_PP1_PEN': {'F1': {'band80': False, 'band90': False}, 'F2': {'band80': False, 'band90': False}}, 'NO_LOWTOI_LOWPEN': {'F1': {'band80': False, 'band90': False}, 'F2': {'band80': False, 'band90': False}}, 'NO_LOWTOI_SUPP': {'F1': {'band80': False, 'band90': False}, 'F2': {'band80': False, 'band90': False}}, 'NO_LOWSHT_SUPP': {'F1': {'band80': False, 'band90': False}, 'F2': {'band80': False, 'band90': False}}, 'NO_BOTTOM6_ELITE': {'F1': {'band80': False, 'band90': False}, 'F2': {'band80': False, 'band90': False}}, 'NO_LOWPP_SUPP': {'F1': {'band80': False, 'band90': False}, 'F2': {'band80': False, 'band90': False}}}
- Historical all-legs sensitivity pass flags: {'YES_PP1_PEN_SOG': {'F1': False, 'F2': False}, 'YES_SOG_LOOSE': {'F1': False, 'F2': False}, 'YES_PP1_WEAKSV': {'F1': False, 'F2': False}, 'YES_PTS_LOOSE': {'F1': False, 'F2': False}, 'YES_PP1_PEN': {'F1': False, 'F2': False}, 'NO_LOWTOI_LOWPEN': {'F1': False, 'F2': False}, 'NO_LOWTOI_SUPP': {'F1': False, 'F2': False}, 'NO_LOWSHT_SUPP': {'F1': False, 'F2': False}, 'NO_BOTTOM6_ELITE': {'F1': False, 'F2': False}, 'NO_LOWPP_SUPP': {'F1': False, 'F2': False}}
- F3 pass flags: {'YES_PP1_PEN_SOG': {'taker_positive': False, 'maker_positive': False, 'details': {}}, 'YES_SOG_LOOSE': {'taker_positive': False, 'maker_positive': False, 'details': {}}, 'YES_PP1_WEAKSV': {'taker_positive': False, 'maker_positive': False, 'details': {}}, 'YES_PTS_LOOSE': {'taker_positive': False, 'maker_positive': False, 'details': {}}, 'YES_PP1_PEN': {'taker_positive': False, 'maker_positive': False, 'details': {}}, 'NO_LOWTOI_LOWPEN': {'taker_positive': False, 'maker_positive': False, 'details': {'band80': {'n': 74, 'taker_roi': -0.021452145214521445}, 'band90': {'n': 45, 'taker_roi': -0.005266937993775445}}}, 'NO_LOWTOI_SUPP': {'taker_positive': False, 'maker_positive': False, 'details': {'band80': {'n': 50, 'taker_roi': 0.03612845673505798}, 'band90': {'n': 27, 'taker_roi': -0.01080000000000001}}}, 'NO_LOWSHT_SUPP': {'taker_positive': False, 'maker_positive': False, 'details': {'band80': {'n': 63, 'taker_roi': -0.00035498757543485615}, 'band90': {'n': 34, 'taker_roi': -0.029132362254591513}}}, 'NO_BOTTOM6_ELITE': {'taker_positive': False, 'maker_positive': False, 'details': {'band80': {'n': 66, 'taker_roi': 0.008695652173913031}, 'band90': {'n': 45, 'taker_roi': -0.002640422467594825}}}, 'NO_LOWPP_SUPP': {'taker_positive': False, 'maker_positive': False, 'details': {'band80': {'n': 90, 'taker_roi': -0.06990580069410014}, 'band90': {'n': 51, 'taker_roi': -0.017747728713289678}}}}
- F3 coverage 15-date gate: False (NHL settled dates=14; global panel dates=21, tickers=28643)
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## Limitations & Hygiene

- F3 real Kalshi quotes cover NHL player points only (KXNHLPTS); no KXNHLSOG or goal props exist in quote_time_log/results.jsonl.
- NHL KXNHLPTS settled F3 covers 14 ET dates (Dec 3-21 2026), below the strict 15-date threshold; the global F3 panel (all sports) has 21 dates and 28,643 tickers and satisfies it.
- No true per-game xG/GSAx source is present in verified read-only inputs; verified pre-tip goalie save-rate uses strict captured_at-guarded near_tip confirmations where available and a team save% proxy otherwise.
- Historical starter-goalie SV% uses retrospective starter identity with strictly prior outcomes (no pregame confirmation timestamps exist historically); F3 uses it only when near_tip pre-tip CONFIRMED matches.
- High-danger suppression is proxied by opponent shots-against/60 (opp_sog_a10); Corsi-against/block data exists only pre-Dec-2026 and is not in the buckets.
- F3 player features on Dec 16-21 legs are carried from the last fs_nhl_dataset 2026-27 row (through Dec 15) because pp_share inputs end there; strictly prior but lagged.
- Current task brief path research/strategy_lab/shadow_quotes.db does not exist; used the verified read-only research/line_movement/shadow_logger/shadow_quotes.db.
- Read-only derived parquet/pkl/json + read-only SQLite `?mode=ro` only on `shadow_quotes.db`; odds_hist.db not opened; no master.db/pm.db/snapshots.db/WAL/SHM touched; no dfo_lines/lineups.db opened; no bets/APIs/secrets/live processes.
- No raw prediction dumps written; only this script, compact JSON and markdown report.