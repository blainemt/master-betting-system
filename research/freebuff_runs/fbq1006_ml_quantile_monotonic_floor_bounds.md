# FBQ-1006: Monotonic quantile GBDT lower bounds for 85-95% legs

Generated: 2026-12-31T06:07:47.515815+00:00. Research only; no bets, no trading APIs, no live changes, no SQLite opened or written. All new files are inside `research/freebuff_runs/`.

## 1. Verdict and strongest counterargument

- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: NBA F3 85-95 sample is powered (6k+ sides over 18 ET dates); historical NBA 85-95 is n=16 raw and historical NFL/NHL 85-95 raw n=646/288 all fail the ask-fair<=0.05 spread proxy, so the historical 85-95 score/ROI/H3 cells are INCONCLUSIVE. NCAAB and F3 NFL/NHL are INCONCLUSIVE for the quantile-distribution branch due to missing underlying-stat/feature inputs.
- **Strongest counterargument first:** the market already prices prior usage, minutes and role; converting quantile curves to threshold probabilities adds its own interpolation error, and player opportunity fields are noisy. Exact taker fees plus the bid-ask spread erode any small calibration advantage.
- Primary P1 (NBA F3 Dec-2026 props 85-95% ask band, quantile model): n=471, dates=18, games=117, hit=0.851380042462845, mean ask=0.8825265392781315, fee-adjusted ROI=-0.041146496815286634, date CI=[-0.06687336608775139, -0.010346086428323529], game CI=[-0.07516951632184797, -0.007153667932718417], placebo ROI=-0.01635881104033972.
- Primary score vs Kalshi mid: dBrier=0.04768390809679648 (date CI=[0.0448947473995416, 0.05056782873661468], p=0.0004997501249375312), dLogLoss=0.12598585981813865 (date CI=[0.11778397544057387, 0.13445425615159587], p=0.0004997501249375312); beats market on both=no.
- Multiplicity: 391 formal tests; BH q<=0.05: 226; Holm q<=0.05: 0.
- Frozen evaluator (primary F3 predictions): n=6272, hit=0.8925382653061225, brier=0.14282676523965362 vs market=0.09514285714285714, brier_skill=-0.5011822172335967, roi_post_fee=-0.006576682413319474; blind_recompute=REPRO_OK_NO_EDGE.

## 2. Preregistration, fixed split and guardrails

- Preregistered before scoring: `/workspace/master-betting/research/freebuff_runs/fbq1006_work/preregistration.json` (P1_NBA_F3_8595_QUANTILE_VS_MARKET).
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> test Dec-2026 real Kalshi props. Zero game overlap asserted; Nov 28-29 never used; ET slate dates converted from UTC via America/New_York.
- Models: 7 LightGBM quantile models (0.05,0.10,0.15,0.50,0.85,0.90,0.95) of the underlying stat, noncrossing by row sort, monotone in prior-usage/mean features; threshold P(stat>=line) by monotone CDF interpolation. Direct binary GBDT uses the same features with line monotone -1.
- Guardrails: translated_main_fair used=0; real-vig consensus_main/book_contract (ask_yes+ask_no ~1.067) and real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP/void excluded; no maker-ROI claim; no same-game product-of-asks ROI claim; SQLite not opened.

## 3. Coverage and data verification

- Historical real-vig rows and 85-95 ask counts:

| sport | price_source | n | mean ask | mean fair | n ask 0.85-0.95 |
|---|---|---:|---:|---:|---:|
| NBA | consensus_main | 147886 | 0.5343 | 0.5000 | 16.0 |
| NCAAB | book_game_contract | 68286 | 0.5256 | 0.5000 | 1884.0 |
| NFL | book_contract | 82076 | 0.5333 | 0.5000 | 646.0 |
| NHL | book_contract | 20302 | 0.5333 | 0.5000 | 288.0 |

- Vig check (ask_yes+ask_no vs fair_yes+fair_no): NBA n=73943 sum_ask=1.0685 sum_fair=1.0000 fair==ask_rate=0.000000; NFL n=41038 sum_ask=1.0666 sum_fair=1.0000 fair==ask_rate=0.000000; NHL n=10151 sum_ask=1.0666 sum_fair=1.0000 fair==ask_rate=0.000000
- F3 quote_time_log + results.jsonl Dec-2026 gate: 655 quote files, 3,841,738 rows, 1,634,504 settled all-sport sides / 38,052 tickers / 24 ET dates; NBA props 1,180,156 sides / 31,690 tickers / 24 ET dates -> 15+ dates and 23k+ legs gate **True**. F3 NBA prop panel rows after box/DNP matching: 14620 (unmatched/DNP excluded 0); box actual vs Kalshi outcome mismatch rate=0.00018310546875.
- F3 NBA box join: pid match rate=1.0000 (before box_matched filter 1.0000); PBP mart available dates=['2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26'].
- **INCONCLUSIVE sub-parts:** NCAAB `book_game_contract` has no underlying stat actuals in `fs_parlay_legs.parquet` -> distributional quantile branch INCONCLUSIVE. Historical 85-95% legs (NBA raw n=16, NFL 646 sides, NHL 288 sides) all fail the ask-minus-fair <= 0.05 spread proxy (mean ask-fair 0.05-0.06 at ask 0.85-0.95), so historical 85-95% score/ROI/H3 cells are INCONCLUSIVE; the powered 85-95% real-ask/spread<=0.05 panel is F3 NBA (6,272 sides, 18 ET dates, 117 games). F3 NFL/NHL have no local 2026-27 player feature inputs -> F3 INCONCLUSIVE for those sports. PBP-mart candidates cover only 6 Dec dates -> PBP candidate branch INCONCLUSIVE.

## 4. H1: threshold probabilities vs binary GBDT and market

### Primary F3 NBA 85-95% ask band (pooled stats)

| comparison | metric | n | delta | date 95% CI | game 95% CI |
|---|---|---:|---:|---|---|
| Q_vs_market_brier | brier | 6272 | +0.04768 | [+0.04489, +0.05057] | [+0.04358, +0.05133] |
| B_vs_market_brier | brier | 6272 | +0.09127 | [+0.08776, +0.09514] | [+0.08648, +0.09570] |
| Q_vs_B_brier | brier | 6272 | -0.04359 | [-0.04606, -0.04112] | [-0.04625, -0.04056] |
| Q_vs_market_logloss | logloss | 6272 | +0.12599 | [+0.11778, +0.13445] | [+0.11395, +0.13703] |
| B_vs_market_logloss | logloss | 6272 | +0.22553 | [+0.21549, +0.23674] | [+0.21149, +0.23817] |
| Q_vs_B_logloss | logloss | 6272 | -0.09955 | [-0.10584, -0.09348] | [-0.10719, -0.09112] |

### Historical F1/F2 all-legs and 85-95% cells (NBA/NFL/NHL)

| sport | stat | fold | band | Q dBrier vs mkt | Q dLogLoss vs mkt | Q vs B dLogLoss | n |
|---|---|---|---|---:|---:|---:|---:|
| NBA | pts | F1 | all | 0.03640926052426888 | 0.09270589023971801 | 0.08345846040636273 | 13119 |
| NBA | pts | F2 | all | 0.04020040002188858 | 0.10250442321123716 | 0.09865483595322021 | 12794 |
| NBA | pts | F3 | all | 0.05226799778577403 | 0.12868210107067218 | -0.05772925097296152 | 7701 |
| NBA | pts | F3 | ask8595 | 0.05796662606008836 | 0.145969964006196 | -0.11385082125558453 | 1595 |
| NBA | reb | F1 | all | 0.027564474494870626 | 0.06758109227101447 | 0.057997315585955146 | 12934 |
| NBA | reb | F2 | all | 0.023138794572822904 | 0.054867390788670756 | 0.04814243957336346 | 12496 |
| NBA | reb | F3 | all | 0.04489824455898809 | 0.11462648114089752 | -0.03348948602741927 | 8061 |
| NBA | reb | F3 | ask8595 | 0.044693442501198034 | 0.12100504497507604 | -0.07802067418960325 | 1801 |
| NBA | ast | F1 | all | 0.01634558190675714 | 0.0397727661641501 | 0.030218949783895332 | 12548 |
| NBA | ast | F2 | all | 0.018043886279890602 | 0.04194224281520491 | 0.03570759525981157 | 11355 |
| NBA | ast | F3 | all | 0.05515702417696302 | 0.13866773341991603 | -0.06547592635272448 | 5551 |
| NBA | ast | F3 | ask8595 | 0.06302558189629281 | 0.16056500607988794 | -0.10053342695433008 | 1252 |
| NBA | tpm | F1 | all | 0.01677266702989223 | 0.03589973068958224 | 0.019149519783721935 | 11691 |
| NBA | tpm | F2 | all | 0.012820598155820232 | 0.027174804220861742 | 0.015429218700910482 | 11023 |
| NBA | tpm | F3 | all | 0.0245467013035885 | 0.06602391997160018 | -0.06325581514050825 | 7490 |
| NBA | tpm | F3 | ask8595 | 0.029073758952247744 | 0.08522398188260545 | -0.10860361849079243 | 1624 |
| NFL | player_reception_yds | F1 | all | 0.03926182943994181 | 0.09622217789535893 | 0.1467725046670286 | 13176 |
| NFL | player_reception_yds | F2 | all | 0.030695557890184275 | 0.07727417885102397 | 0.1518372925789063 | 15612 |
| NFL | player_receptions | F1 | all | 0.013922901732445692 | 0.031758770249417714 | 0.03866717318732811 | 6717 |
| NFL | player_receptions | F2 | all | 0.01006783806656142 | 0.024473435641243144 | 0.04039229380601122 | 5858 |
| NFL | player_rush_yds | F1 | all | 0.06828598901576424 | 0.1829964302515486 | 0.23571637653696892 | 6322 |
| NFL | player_rush_yds | F2 | all | 0.0367476814385223 | 0.0933789789650796 | 0.18907500069792954 | 7559 |
| NHL | player_points | F1 | all | 0.009073378217304397 | 0.019361140570673473 | -0.02268950006949418 | 3009 |
| NHL | player_points | F2 | all | 0.00011186705101824457 | 0.00017788822636174441 | -0.01768666423872446 | 3129 |
| NHL | player_shots_on_goal | F1 | all | 0.004717461303067924 | 0.009982176147172 | -0.010075927141045755 | 3048 |
| NHL | player_shots_on_goal | F2 | all | 0.010324728332905198 | 0.022078954626061725 | 0.005631886404722896 | 3053 |

## 5. H2: conformal widening on a later slice of each training season

| sport | stat | fold | conformal delta | cov90 raw | cov90 widened | Qw vs Qf dBrier (all) | Qw vs Qf dLogLoss (all) |
|---|---|---|---:|---:|---:|---:|---:|
| NBA | pts | F1 | 0.0 | 0.9117378048780488 | 0.9117378048780488 | 0.0 | 0.0 |
| NBA | pts | F2 | 0.0 | 0.9102704392684071 | 0.9102704392684071 | 0.0 | 0.0 |
| NBA | pts | F3 | 0.0 | 0.9078032449137265 | 0.9078032449137265 | 0.0 | 0.0 |
| NBA | reb | F1 | 0.0 | 0.9038342609771182 | 0.9038342609771182 | 0.0 | 0.0 |
| NBA | reb | F2 | 0.0 | 0.8990561510158375 | 0.8990561510158375 | 0.0 | 0.0 |
| NBA | reb | F3 | 0.0 | 0.881591796875 | 0.881591796875 | 0.0 | 0.0 |
| NBA | ast | F1 | 0.008486125976394254 | 0.9003490955252301 | 0.9206601079022533 | -0.00010547324214340217 | -0.0002720581972846757 |
| NBA | ast | F2 | 0.0007059252084443043 | 0.9084580577793248 | 0.9101983988861817 | -7.114063824787316e-06 | -1.8245686453433625e-05 |
| NBA | ast | F3 | 0.0 | 0.8801827125790583 | 0.8801827125790583 | 0.0 | 0.0 |
| NBA | tpm | F1 | 0.00845942882888483 | 0.8634829564630442 | 0.904319946000675 | -7.973644103728017e-05 | -0.0001882441329564313 |
| NBA | tpm | F2 | 0.0 | 0.9605805411216628 | 0.9605805411216628 | 0.0 | 0.0 |
| NBA | tpm | F3 | 0.0 | 0.9552042160737813 | 0.9552042160737813 | 0.0 | 0.0 |
| NFL | player_reception_yds | F1 | 0.04673738833328597 | 0.8992259383671681 | 0.9195268000584197 | -7.731045913549746e-05 | -0.0002296932661550187 |
| NFL | player_reception_yds | F2 | 0.0 | 0.9027351738241309 | 0.9027351738241309 | 0.0 | 0.0 |
| NFL | player_receptions | F1 | 0.030217791147771678 | 0.8879168944778567 | 0.8996719518862767 | -0.00025463439586537987 | -0.000718662938626298 |
| NFL | player_receptions | F2 | 0.05899686529927842 | 0.9096102150537635 | 0.9465725806451613 | -0.0006053385613572573 | -0.0017608813728421388 |
| NFL | player_rush_yds | F1 | 2.0 | 0.8771084337349397 | 0.8969879518072289 | -0.004597965520276451 | -0.017444750789567393 |
| NFL | player_rush_yds | F2 | 1.0 | 0.9090909090909091 | 0.9217758985200846 | -0.00165137043314725 | -0.005065960896775672 |
| NHL | player_points | F1 | 0.0 | 0.9052980132450331 | 0.9052980132450331 | 0.0 | 0.0 |
| NHL | player_points | F2 | 0.0 | 0.921455938697318 | 0.921455938697318 | 0.0 | 0.0 |
| NHL | player_shots_on_goal | F1 | 0.04240297061016328 | 0.8668852459016393 | 0.8963934426229508 | -0.0004567527922440577 | -0.001032404680332826 |
| NHL | player_shots_on_goal | F2 | 0.02050244666908441 | 0.8434839554682384 | 0.8664047151277013 | -0.00022276031083363188 | -0.0004995190533359699 |

## 6. H3: narrow predicted interval at the same ask (YES and NO apart)

| sport | fold | side | n | narrow/wide | hit narrow | hit wide | hit diff (95% CI) | ROI narrow | ROI wide | ROI diff (95% CI) |
|---|---|---|---:|---|---:|---:|---|---:|---:|---|
| NBA | F1 | YES | 0 | insufficient | | | | | | |
| NBA | F1 | NO | 1 | insufficient | | | | | | |
| NBA | F3 | YES | 2112 | 1056/1056 | 0.8949 | 0.8902 | 0.004734848484848487 ([-0.030347245815252024, 0.02936332059856881], p=0.758) | -0.0124 | -0.0145 | 0.0020738636363636384 ([-0.032917126987954196, 0.027284561844338355], p=0.904) |
| NBA | F3 | NO | 4160 | 2081/2079 | 0.8904 | 0.8947 | -0.004221064004411664 ([-0.018139079049230497, 0.011283897792299238], p=0.614) | -0.0185 | -0.0164 | -0.0020843211499473953 ([-0.015914127946950143, 0.013621648866805846], p=0.824) |
| NFL | F1 | YES | 0 | insufficient | | | | | | |
| NFL | F1 | NO | 0 | insufficient | | | | | | |

## 7. Fee-adjusted ROI cells at real prices (ask 0.85-0.95, spread<=0.05)

- No historical 85-95% leg passes the ask-minus-fair <= 0.05 spread proxy, so only F3 NBA real-ask cells are populated below (raw NFL/NHL 85-95% counts are in Section 3 and are INCONCLUSIVE after the spread gate).

| sport | fold | cell (per-stat aggregated via primary) | n | dates | ROI | date CI | game CI | placebo |
|---|---|---|---:|---:|---:|---|---|---:|
| NBA | F3 | primary_all_band | 6272 | 18 | -0.0161 | [-0.0229, -0.0086] | [-0.0240, -0.0084] | -0.015878507653061234 |
| NBA | F3 | primary_Q_ge85 | 1214 | 18 | -0.0255 | [-0.0348, -0.0136] | [-0.0468, -0.0068] | -0.01654036243822077 |
| NBA | F3 | primary_Q_edge | 471 | 18 | -0.0411 | [-0.0669, -0.0103] | [-0.0752, -0.0072] | -0.01635881104033972 |
| NBA | F3 | pts_all_band | 1595 | 18 | -0.0242 | [-0.0338, -0.0144] | [-0.0400, -0.0097] | None |
| NBA | F3 | pts_Q_ge85 | 455 | 18 | -0.0336 | [-0.0592, -0.0095] | [-0.0640, -0.0041] | -0.021142857142857165 |
| NBA | F3 | pts_Q_edge | 170 | 18 | -0.0774 | [-0.1326, -0.0222] | [-0.1363, -0.0213] | -0.017852941176470606 |
| NBA | F3 | reb_all_band | 1801 | 18 | -0.0209 | [-0.0304, -0.0113] | [-0.0331, -0.0094] | None |
| NBA | F3 | reb_Q_ge85 | 206 | 18 | -0.0341 | [-0.0670, +0.0000] | [-0.0800, +0.0124] | -0.027500000000000017 |
| NBA | F3 | reb_Q_edge | 120 | 17 | -0.0212 | [-0.0610, +0.0217] | [-0.0849, +0.0390] | -0.035083333333333334 |
| NBA | F3 | ast_all_band | 1252 | 18 | -0.0208 | [-0.0330, -0.0087] | [-0.0374, -0.0044] | None |
| NBA | F3 | ast_Q_ge85 | 128 | 18 | -0.0359 | [-0.0786, +0.0105] | [-0.0945, +0.0183] | -0.01945312500000001 |
| NBA | F3 | ast_Q_edge | 106 | 18 | -0.0294 | [-0.0806, +0.0253] | [-0.0963, +0.0333] | -0.02018867924528303 |
| NBA | F3 | tpm_all_band | 1624 | 18 | +0.0008 | [-0.0183, +0.0190] | [-0.0140, +0.0151] | None |
| NBA | F3 | tpm_Q_ge85 | 425 | 18 | -0.0095 | [-0.0342, +0.0191] | [-0.0355, +0.0155] | -0.0067411764705882435 |
| NBA | F3 | tpm_Q_edge | 75 | 18 | -0.0075 | [-0.0675, +0.0665] | [-0.0857, +0.0672] | 0.0034666666666666535 |

## 8. Autonomous candidate feature discovery (all included in BH/Holm)

| sport | candidate | fold | metric | estimate | date CI | p | n |
|---|---|---|---|---:|---|---:|---:|
| NBA | cand_min_cv_10 | F1 | logloss | 0.0001257139048668418 | [-0.0016060873365871062, 0.0018215778593256582] | 0.862 | 6560 |
| NBA | cand_usage_trend_5_10 | F1 | logloss | 0.0006534045645541825 | [-0.001142956406706146, 0.0025340894781463058] | 0.458 | 6560 |
| NBA | cand_starter_flip_rate | F1 | logloss | 0.0001195341695708097 | [-0.0012769555225451998, 0.0014638331888064515] | 0.864 | 6560 |
| NBA | cand_min_range_10 | F1 | logloss | 0.0011003726685294448 | [-0.0004951844119122994, 0.0028734151307881458] | 0.168 | 6560 |
| NBA | cand_rest_x_mincv | F1 | logloss | 0.00029395512484203015 | [-0.0017205460932550461, 0.0022196527016106154] | 0.778 | 6560 |
| NBA | cand_line_vs_mean_z | F1 | logloss | 0.00018045222226700897 | [-0.002094910408023038, 0.002443363280163727] | 0.876 | 6560 |
| NBA | cand_prior_over_3 | F1 | logloss | -4.520055897311764e-05 | [-0.001489229367822173, 0.0014248477729954965] | 0.92 | 6560 |
| NBA | cand_dnp_x_usage | F1 | logloss | 0.0015013216009179696 | [0.000225490981720378, 0.0028614517950823035] | 0.024 | 6560 |
| NBA | cand_min_cv_10 | F2 | logloss | 0.0004177503150228697 | [-0.0009648304214353031, 0.0018673918612092041] | 0.51 | 6397 |
| NBA | cand_usage_trend_5_10 | F2 | logloss | -0.00021819552402326404 | [-0.001563873490731041, 0.001113878635885621] | 0.714 | 6397 |
| NBA | cand_starter_flip_rate | F2 | logloss | -0.00046032852970171405 | [-0.0014852644049080429, 0.0005604318938187443] | 0.398 | 6397 |
| NBA | cand_min_range_10 | F2 | logloss | 0.0006752770897353865 | [-0.0005807986982351546, 0.0019061608899603895] | 0.274 | 6397 |
| NBA | cand_rest_x_mincv | F2 | logloss | -0.0001256832128495903 | [-0.0016079181136168844, 0.0014187671616052097] | 0.842 | 6397 |
| NBA | cand_line_vs_mean_z | F2 | logloss | -5.544922600050148e-06 | [-0.001487167552065366, 0.0015874044640400385] | 0.966 | 6397 |
| NBA | cand_prior_over_3 | F2 | logloss | 0.00025722245764920286 | [-0.0010103132208167636, 0.001541911141696935] | 0.628 | 6397 |
| NBA | cand_dnp_x_usage | F2 | logloss | 6.845461943421335e-05 | [-0.0008730571212162973, 0.001050162185634542] | 0.894 | 6397 |
| NBA | cand_min_cv_10 | F3 | logloss | 0.0064290141973589385 | [0.004605947064180462, 0.007794567271726826] | 0.000999000999000999 | 3883 |
| NBA | cand_usage_trend_5_10 | F3 | logloss | 0.006537963935150233 | [0.003990524517515345, 0.008746142924706653] | 0.000999000999000999 | 3883 |
| NBA | cand_starter_flip_rate | F3 | logloss | 0.0008076662187860008 | [-0.0006155273249536722, 0.002234935123330445] | 0.204 | 3883 |
| NBA | cand_min_range_10 | F3 | logloss | 0.005720546713852725 | [0.003982860847509011, 0.007526580796649192] | 0.000999000999000999 | 3883 |
| NBA | cand_rest_x_mincv | F3 | logloss | 0.006942966984085415 | [0.0036518560229597784, 0.009680406060795432] | 0.000999000999000999 | 3883 |
| NBA | cand_line_vs_mean_z | F3 | logloss | 0.0245865810952313 | [0.021727252478155917, 0.02782078830530835] | 0.000999000999000999 | 3883 |
| NBA | cand_prior_over_3 | F3 | logloss | 0.004668963946471989 | [0.0018003940209077671, 0.007928203088855699] | 0.000999000999000999 | 3883 |
| NBA | cand_dnp_x_usage | F3 | logloss | -0.001940322156548468 | [-0.0033976667499974024, -0.0006775012757026327] | 0.004 | 3883 |
| NBA | cand_pbp_q1_share | F3 | hit_diff | -0.10279964808015152 | [-0.14622073326808704, -0.03850292524572968] | 0.002 | 1335 |
| NBA | cand_pbp_q4_share | F3 | hit_diff | 0.13019863090562228 | [0.11341827129514993, 0.14552430606550154] | 0.000999000999000999 | 1335 |
| NBA | cand_pbp_stint_churn | F3 | hit_diff | -0.11069326283457259 | [-0.15208333333333335, -0.05448833888624466] | 0.000999000999000999 | 1335 |
| NBA | cand_min_cv_10 | F1 | logloss | 0.00029441132696606816 | [-0.0013607108364888198, 0.002040196016645223] | 0.722 | 6468 |
| NBA | cand_usage_trend_5_10 | F1 | logloss | 0.0015138505572619997 | [-0.00028017735831597633, 0.0032522461403852753] | 0.106 | 6468 |
| NBA | cand_starter_flip_rate | F1 | logloss | 0.0007522373769817091 | [-0.0008720075024815056, 0.0024084931188158706] | 0.334 | 6468 |
| NBA | cand_min_range_10 | F1 | logloss | 0.0010769896384607797 | [-0.00023038966817802393, 0.002496770376649859] | 0.094 | 6468 |
| NBA | cand_rest_x_mincv | F1 | logloss | 0.0011821331237414443 | [-0.000628948148608723, 0.0029638114456755427] | 0.214 | 6468 |
| NBA | cand_line_vs_mean_z | F1 | logloss | 0.001273974559634845 | [-0.00037160215680309173, 0.0032151347783551595] | 0.15 | 6468 |
| NBA | cand_prior_over_3 | F1 | logloss | 0.0005891442516638738 | [-0.0007673622462677181, 0.001969340775112025] | 0.402 | 6468 |
| NBA | cand_dnp_x_usage | F1 | logloss | 0.0012622766865159733 | [4.1364552005639494e-05, 0.002502568609106205] | 0.044 | 6468 |
| NBA | cand_min_cv_10 | F2 | logloss | -0.00035431287127352703 | [-0.0015456836127642583, 0.0007517721970671143] | 0.528 | 6251 |
| NBA | cand_usage_trend_5_10 | F2 | logloss | -0.0006699216907557363 | [-0.0020139519725444945, 0.0007492919661013994] | 0.35 | 6251 |
| NBA | cand_starter_flip_rate | F2 | logloss | -0.00012813373112332012 | [-0.001150613407097048, 0.0008858705394940577] | 0.788 | 6251 |
| NBA | cand_min_range_10 | F2 | logloss | 9.028206214490971e-06 | [-0.0009872650714339462, 0.000964945589738396] | 0.95 | 6251 |
| NBA | cand_rest_x_mincv | F2 | logloss | 0.0006531448431233316 | [-0.0006067531710798998, 0.00198205837710276] | 0.308 | 6251 |
| NBA | cand_line_vs_mean_z | F2 | logloss | -0.0007006323662320057 | [-0.002338761526854803, 0.00086119127717628] | 0.378 | 6251 |
| NBA | cand_prior_over_3 | F2 | logloss | -0.00018434907018406995 | [-0.0011549583452516408, 0.0008025945380815733] | 0.678 | 6251 |
| NBA | cand_dnp_x_usage | F2 | logloss | -0.0001717485247444452 | [-0.0011524281540506518, 0.0007085085401497251] | 0.688 | 6251 |
| NBA | cand_min_cv_10 | F3 | logloss | 0.00436891578046174 | [0.0030167576026449506, 0.00572170479378666] | 0.000999000999000999 | 4096 |
| NBA | cand_usage_trend_5_10 | F3 | logloss | 0.006926569092674525 | [0.005568267226990814, 0.008252976545859488] | 0.000999000999000999 | 4096 |
| NBA | cand_starter_flip_rate | F3 | logloss | 0.0017997747008025166 | [5.833391188063357e-05, 0.0033448806946496288] | 0.014 | 4096 |
| NBA | cand_min_range_10 | F3 | logloss | 0.00014531237354575453 | [-0.0015515357535485, 0.001829917595058185] | 0.856 | 4096 |
| NBA | cand_rest_x_mincv | F3 | logloss | 0.0012857897940685469 | [-0.0016712435991629966, 0.004480961051124906] | 0.174 | 4096 |
| NBA | cand_line_vs_mean_z | F3 | logloss | 0.005267049890392651 | [0.0008176728931264365, 0.01041882371103145] | 0.000999000999000999 | 4096 |
| NBA | cand_prior_over_3 | F3 | logloss | 0.00218501962643279 | [0.0006877916303460403, 0.003620378137702001] | 0.002 | 4096 |
| NBA | cand_dnp_x_usage | F3 | logloss | 0.002098535747094328 | [0.0006200882229733275, 0.003392155609164838] | 0.002 | 4096 |
| NBA | cand_pbp_q1_share | F3 | hit_diff | -0.07265589107463555 | [-0.10869807505532819, -0.04238889345272323] | 0.000999000999000999 | 1384 |
| NBA | cand_pbp_q4_share | F3 | hit_diff | 0.118097147391722 | [0.11302371541501977, 0.12018600543665742] | 0.000999000999000999 | 1384 |
| NBA | cand_pbp_stint_churn | F3 | hit_diff | -0.046980693753541636 | [-0.09055107191391404, -0.01894037246659308] | 0.000999000999000999 | 1384 |
| NBA | cand_min_cv_10 | F1 | logloss | 0.0016916874052479052 | [5.227419700153413e-05, 0.0033965811077408107] | 0.034 | 6302 |
| NBA | cand_usage_trend_5_10 | F1 | logloss | 0.00020247650276310363 | [-0.001824265207029602, 0.0023312484081604167] | 0.812 | 6302 |
| NBA | cand_starter_flip_rate | F1 | logloss | 0.0015310928986144532 | [0.00029820791577292634, 0.0027197112573624864] | 0.01 | 6302 |
| NBA | cand_min_range_10 | F1 | logloss | 0.0007558726627548726 | [-0.0006393023474314646, 0.0021720757378462267] | 0.27 | 6302 |
| NBA | cand_rest_x_mincv | F1 | logloss | 0.0010407311656561481 | [-0.0006497980149231601, 0.002720982787940666] | 0.224 | 6302 |
| NBA | cand_line_vs_mean_z | F1 | logloss | 0.0012813749681414167 | [-0.0005202306586067609, 0.0032864719983506222] | 0.174 | 6302 |
| NBA | cand_prior_over_3 | F1 | logloss | 0.0012882284915235668 | [-0.00012956555137030802, 0.002822420104316712] | 0.058 | 6302 |
| NBA | cand_dnp_x_usage | F1 | logloss | 0.0009711506464466486 | [-0.0002701633182743286, 0.002134601821834098] | 0.064 | 6302 |
| NBA | cand_min_cv_10 | F2 | logloss | 0.0007647387021539451 | [-0.00029952444249090586, 0.001840818266544006] | 0.18 | 5746 |
| NBA | cand_usage_trend_5_10 | F2 | logloss | 0.0007206306316258996 | [-0.0008628161912162736, 0.002332133181440527] | 0.382 | 5746 |
| NBA | cand_starter_flip_rate | F2 | logloss | 0.0003864771372638981 | [-0.0005344146106919582, 0.001347337223565628] | 0.406 | 5746 |
| NBA | cand_min_range_10 | F2 | logloss | -0.0003098342184149646 | [-0.0012803221662959854, 0.0006620814413862853] | 0.528 | 5746 |
| NBA | cand_rest_x_mincv | F2 | logloss | 0.001542467043261149 | [0.0003735490785277464, 0.0027607944664499104] | 0.008 | 5746 |
| NBA | cand_line_vs_mean_z | F2 | logloss | 0.0009267419032237481 | [-0.0003903875296553145, 0.002282019274945725] | 0.158 | 5746 |
| NBA | cand_prior_over_3 | F2 | logloss | 0.0007704117716193062 | [-0.00028907306682829484, 0.0018037502319457127] | 0.162 | 5746 |
| NBA | cand_dnp_x_usage | F2 | logloss | 0.00036107542793045033 | [-0.0005397625315022988, 0.001276166870427292] | 0.404 | 5746 |
| NBA | cand_min_cv_10 | F3 | logloss | -0.0010509087332366948 | [-0.0025663845095235936, 0.0004365758798512835] | 0.176 | 2846 |
| NBA | cand_usage_trend_5_10 | F3 | logloss | -0.00040927447413059963 | [-0.002109209152575986, 0.0017671277841274165] | 0.67 | 2846 |
| NBA | cand_starter_flip_rate | F3 | logloss | -0.002159531300031064 | [-0.003721739200893338, -0.0004124941315865428] | 0.006 | 2846 |
| NBA | cand_min_range_10 | F3 | logloss | -0.0014655874578613172 | [-0.0024977327590940887, -0.00026660199737927156] | 0.012 | 2846 |
| NBA | cand_rest_x_mincv | F3 | logloss | -0.0006885673240868683 | [-0.0018987879750183882, 0.0009926216211316682] | 0.394 | 2846 |
| NBA | cand_line_vs_mean_z | F3 | logloss | -0.00027758872468499615 | [-0.0018819613742252937, 0.0014250884373064776] | 0.706 | 2846 |
| NBA | cand_prior_over_3 | F3 | logloss | -0.0030424203811387713 | [-0.004529142447171226, -0.0013616037134630363] | 0.000999000999000999 | 2846 |
| NBA | cand_dnp_x_usage | F3 | logloss | -0.0015084847462329598 | [-0.002692663206122031, 4.198288357725663e-05] | 0.062 | 2846 |
| NBA | cand_pbp_q1_share | F3 | hit_diff | -0.11237343324858379 | [-0.14811082334266257, -0.06642512077294688] | 0.000999000999000999 | 947 |
| NBA | cand_pbp_q4_share | F3 | hit_diff | 0.02955895734089814 | [-0.021025183236233813, 0.07865258743636483] | 0.228 | 947 |
| NBA | cand_pbp_stint_churn | F3 | hit_diff | -0.046472729219076137 | [-0.11053063454067769, 0.0328944504554771] | 0.284 | 947 |
| NBA | cand_min_cv_10 | F1 | logloss | -0.0007274566159396607 | [-0.0023199052335468678, 0.000854564614806942] | 0.366 | 5926 |
| NBA | cand_usage_trend_5_10 | F1 | logloss | 0.0004844359111041118 | [-0.0016852452096270316, 0.0025951498155998556] | 0.678 | 5926 |
| NBA | cand_starter_flip_rate | F1 | logloss | -0.00036660433824197574 | [-0.0017646604713344783, 0.0009792249474101528] | 0.606 | 5926 |
| NBA | cand_min_range_10 | F1 | logloss | 0.000677352298653285 | [-0.0009247876968411754, 0.0021430659613772686] | 0.386 | 5926 |
| NBA | cand_rest_x_mincv | F1 | logloss | 0.0006016470559416216 | [-0.0011784841652751948, 0.0024797030719323617] | 0.504 | 5926 |
| NBA | cand_line_vs_mean_z | F1 | logloss | -0.0005331423303580246 | [-0.002957775700093762, 0.0017764198372188854] | 0.616 | 5926 |
| NBA | cand_prior_over_3 | F1 | logloss | -1.9441806746367602e-05 | [-0.0014670441554892305, 0.0013055035164204428] | 0.928 | 5926 |
| NBA | cand_dnp_x_usage | F1 | logloss | 0.00034446229847961035 | [-0.0009412062104150083, 0.001592109131355688] | 0.594 | 5926 |
| NBA | cand_min_cv_10 | F2 | logloss | 0.0017760844472808244 | [0.0004730960031291117, 0.0030429280396624043] | 0.006 | 5581 |
| NBA | cand_usage_trend_5_10 | F2 | logloss | -0.0008698062165353009 | [-0.0025961598081604125, 0.0006400412540764423] | 0.282 | 5581 |
| NBA | cand_starter_flip_rate | F2 | logloss | -0.0009330315919958313 | [-0.0020179676223119965, -1.3602013215223437e-05] | 0.048 | 5581 |
| NBA | cand_min_range_10 | F2 | logloss | -0.0008227815373767407 | [-0.0018153476578717724, 0.00011870965484590973] | 0.088 | 5581 |
| NBA | cand_rest_x_mincv | F2 | logloss | 0.0005671631922497603 | [-0.0008822676948123659, 0.0018426269849230103] | 0.434 | 5581 |
| NBA | cand_line_vs_mean_z | F2 | logloss | 0.0001793045630187252 | [-0.0017418792710139964, 0.002003013345215272] | 0.816 | 5581 |
| NBA | cand_prior_over_3 | F2 | logloss | 0.00020969784121666933 | [-0.0007203171993829506, 0.001191569159222085] | 0.666 | 5581 |
| NBA | cand_dnp_x_usage | F2 | logloss | -0.0001550479751282262 | [-0.0010835688545928531, 0.0007076970178294831] | 0.714 | 5581 |
| NBA | cand_min_cv_10 | F3 | logloss | 0.001371981835059412 | [-0.00028316794718670046, 0.0031947174409093044] | 0.124 | 3795 |
| NBA | cand_usage_trend_5_10 | F3 | logloss | -0.001760391693975141 | [-0.003374975914842295, -1.3780439196714544e-06] | 0.048 | 3795 |
| NBA | cand_starter_flip_rate | F3 | logloss | -0.0016556106343600411 | [-0.0030724245664442615, -0.00020672395050516762] | 0.018 | 3795 |
| NBA | cand_min_range_10 | F3 | logloss | -0.0020187928916296245 | [-0.002979751896730041, -0.0012230013351458547] | 0.000999000999000999 | 3795 |
| NBA | cand_rest_x_mincv | F3 | logloss | -0.0022597280532995036 | [-0.004225631748233716, -0.00044458548268746893] | 0.008 | 3795 |
| NBA | cand_line_vs_mean_z | F3 | logloss | 0.00707811908667323 | [0.004847437931521208, 0.008851090077423197] | 0.000999000999000999 | 3795 |
| NBA | cand_prior_over_3 | F3 | logloss | -0.0045215648618882765 | [-0.00583517346013149, -0.002902687998475426] | 0.000999000999000999 | 3795 |
| NBA | cand_dnp_x_usage | F3 | logloss | -0.0063879636839234465 | [-0.00766154892024508, -0.005013148266724144] | 0.000999000999000999 | 3795 |
| NBA | cand_pbp_q1_share | F3 | hit_diff | -0.10345620849877907 | [-0.13401300078176037, -0.07569957601453664] | 0.000999000999000999 | 1292 |
| NBA | cand_pbp_q4_share | F3 | hit_diff | 0.13691434705927458 | [0.13104481627882886, 0.14716292519840574] | 0.000999000999000999 | 1292 |
| NBA | cand_pbp_stint_churn | F3 | hit_diff | -0.024077908135879122 | [-0.07786722677906885, 0.044059839709322424] | 0.674 | 1292 |
| NFL | cand_ewm5_x_target | F1 | logloss | -0.017762225635710362 | [-0.02448147928913764, -0.010877041183739776] | 0.000999000999000999 | 6847 |
| NFL | cand_wopr_x_route | F1 | logloss | 0.0007410245189345017 | [-0.0037806303733300232, 0.0052510648639850985] | 0.714 | 6847 |
| NFL | cand_snap_x_ewm5 | F1 | logloss | -0.020909954258546703 | [-0.028830853071152508, -0.01280772950790214] | 0.000999000999000999 | 6847 |
| NFL | cand_rest_x_snap | F1 | logloss | -0.00034402536317789436 | [-0.003995040376417063, 0.0033928518352109075] | 0.838 | 6847 |
| NFL | cand_line_vs_ewm | F1 | logloss | -0.004864887644440171 | [-0.00787632637615358, -0.002083045519485408] | 0.000999000999000999 | 6847 |
| NFL | cand_ewm5_x_target | F2 | logloss | -0.02073778699470972 | [-0.026764484777423155, -0.014855939783842491] | 0.000999000999000999 | 7824 |
| NFL | cand_wopr_x_route | F2 | logloss | -0.000572336264620393 | [-0.003207978076337816, 0.001910299402488785] | 0.622 | 7824 |
| NFL | cand_snap_x_ewm5 | F2 | logloss | -0.022066967887558384 | [-0.027867925762152666, -0.015895561115931052] | 0.000999000999000999 | 7824 |
| NFL | cand_rest_x_snap | F2 | logloss | 0.0003442281688146897 | [-0.0015721604113792416, 0.0023478975144943914] | 0.712 | 7824 |
| NFL | cand_line_vs_ewm | F2 | logloss | -0.0026981562173850767 | [-0.0050367591085800105, -0.00032117731114766456] | 0.02 | 7824 |
| NFL | cand_ewm5_x_target | F1 | logloss | -0.0027183245518366127 | [-0.006064055271180423, 0.0008933623947980304] | 0.102 | 3658 |
| NFL | cand_wopr_x_route | F1 | logloss | 0.002286666380782516 | [-0.0010630240183931018, 0.005469712914629074] | 0.154 | 3658 |
| NFL | cand_snap_x_ewm5 | F1 | logloss | -0.003579822879415548 | [-0.006951617545986069, 3.1415149598989464e-06] | 0.052 | 3658 |
| NFL | cand_rest_x_snap | F1 | logloss | 0.003174373830864233 | [0.00030310428323384686, 0.006509431279577703] | 0.036 | 3658 |
| NFL | cand_line_vs_ewm | F1 | logloss | 0.00212510704419526 | [-0.0007363548720216024, 0.0050771243897432825] | 0.138 | 3658 |
| NFL | cand_ewm5_x_target | F2 | logloss | -0.001159010447443403 | [-0.003989735509914133, 0.0017292960866356131] | 0.402 | 2976 |
| NFL | cand_wopr_x_route | F2 | logloss | -0.00230052197515213 | [-0.004463969058330815, -0.00016533893349580345] | 0.04 | 2976 |
| NFL | cand_snap_x_ewm5 | F2 | logloss | -0.0024642289686467615 | [-0.006255249055880832, 0.001489667788672117] | 0.212 | 2976 |
| NFL | cand_rest_x_snap | F2 | logloss | -0.0023552825766933617 | [-0.004908375998137819, 0.0005172116860717942] | 0.084 | 2976 |
| NFL | cand_line_vs_ewm | F2 | logloss | 2.514298583421266e-05 | [-0.002530403716691747, 0.002750638080819744] | 0.982 | 2976 |
| NFL | cand_ewm5_x_target | F1 | logloss | 0.004829895582961865 | [-0.0032846722904885934, 0.013597012676316437] | 0.26 | 3320 |
| NFL | cand_wopr_x_route | F1 | logloss | 0.008090025944638373 | [-9.110994671626432e-06, 0.016294476398599874] | 0.026 | 3320 |
| NFL | cand_snap_x_ewm5 | F1 | logloss | -0.014649571249197 | [-0.02544442496611301, -0.004358957193890536] | 0.006 | 3320 |
| NFL | cand_rest_x_snap | F1 | logloss | -0.0017122816544153925 | [-0.010014032809893766, 0.007039306275562666] | 0.726 | 3320 |
| NFL | cand_line_vs_ewm | F1 | logloss | 0.00393146503349533 | [-0.0009125141420682388, 0.00893717457764852] | 0.114 | 3320 |
| NFL | cand_ewm5_x_target | F2 | logloss | -0.007784669963448289 | [-0.012971059196721167, -0.0020440022068070134] | 0.004 | 3784 |
| NFL | cand_wopr_x_route | F2 | logloss | -0.0013613318757413587 | [-0.004704408476542922, 0.00195484401017664] | 0.414 | 3784 |
| NFL | cand_snap_x_ewm5 | F2 | logloss | -0.023379803825272803 | [-0.032810578833351624, -0.013564856316223095] | 0.000999000999000999 | 3784 |
| NFL | cand_rest_x_snap | F2 | logloss | -0.005402863012285818 | [-0.012061839059172338, 0.0017230492995254758] | 0.11 | 3784 |
| NFL | cand_line_vs_ewm | F2 | logloss | -0.001343276184404207 | [-0.005696725492656244, 0.002726467060110235] | 0.5 | 3784 |
| NHL | cand_toi_x_pp | F1 | logloss | 0.003642646907427373 | [-0.0029547112336092093, 0.009628360190590528] | 0.27 | 1510 |
| NHL | cand_shifts_x_toi | F1 | logloss | -0.005462803330464261 | [-0.012138410695692867, 0.0023470330077071367] | 0.152 | 1510 |
| NHL | cand_rate_x_toi | F1 | logloss | -0.003208731863852871 | [-0.008907535092913619, 0.0026691933566820275] | 0.296 | 1510 |
| NHL | cand_trend_x_pp | F1 | logloss | -0.0007914762878267864 | [-0.0064818453831990835, 0.004648317562124711] | 0.764 | 1510 |
| NHL | cand_line_vs_rate | F1 | logloss | -0.005705111098975116 | [-0.011379875504680175, 0.0009367339201932128] | 0.092 | 1510 |
| NHL | cand_toi_x_pp | F2 | logloss | -0.0019763539435344413 | [-0.007374487424518435, 0.0037367255353044112] | 0.484 | 1566 |
| NHL | cand_shifts_x_toi | F2 | logloss | -0.0024794610281306966 | [-0.006733567678799954, 0.0017944018943530794] | 0.228 | 1566 |
| NHL | cand_rate_x_toi | F2 | logloss | 0.0009575084504439528 | [-0.00538498201946183, 0.00685985711509459] | 0.748 | 1566 |
| NHL | cand_trend_x_pp | F2 | logloss | -0.004537783845185111 | [-0.009026822549062155, 0.00021911635917928925] | 0.056 | 1566 |
| NHL | cand_line_vs_rate | F2 | logloss | -0.002878094067917852 | [-0.00776704078314258, 0.001825000413895964] | 0.234 | 1566 |
| NHL | cand_toi_x_pp | F1 | logloss | -0.003999987484622679 | [-0.010912826943740305, 0.0025913850673172905] | 0.24 | 1525 |
| NHL | cand_shifts_x_toi | F1 | logloss | -0.0004473789400655941 | [-0.006231280637912951, 0.004902108108209606] | 0.896 | 1525 |
| NHL | cand_rate_x_toi | F1 | logloss | -0.003313278997411552 | [-0.009826403703577066, 0.0035000036266364457] | 0.346 | 1525 |
| NHL | cand_trend_x_pp | F1 | logloss | -0.0033181847775403056 | [-0.009432773209765846, 0.0026517023123161423] | 0.254 | 1525 |
| NHL | cand_line_vs_rate | F1 | logloss | -0.002060316895127992 | [-0.00821324414834665, 0.003961724880803504] | 0.474 | 1525 |
| NHL | cand_toi_x_pp | F2 | logloss | -0.004639925631650715 | [-0.010311548654842137, 0.0016713542805728647] | 0.126 | 1527 |
| NHL | cand_shifts_x_toi | F2 | logloss | -0.0005266330953160952 | [-0.0056472460233498376, 0.005079379292264392] | 0.862 | 1527 |
| NHL | cand_rate_x_toi | F2 | logloss | -0.0012314659382258325 | [-0.005836293417374289, 0.003642696539821827] | 0.618 | 1527 |
| NHL | cand_trend_x_pp | F2 | logloss | -0.0053301658227230975 | [-0.009973765904800409, -0.0004968212817668643] | 0.022 | 1527 |
| NHL | cand_line_vs_rate | F2 | logloss | -0.0020751438644050777 | [-0.006830492932446546, 0.0031875519225271474] | 0.4 | 1527 |

- Candidate definitions: NBA full-coverage box/DuckDB candidates (min CV, usage trend 5v10, starter flip rate, min range 10, rest x min CV, line-minus-mean z, prior-over 3, DNP x usage) plus PBP-mart candidates (Q1 minute share, Q4 minute share, stint churn; only Dec-20..26 -> INCONCLUSIVE). NFL/NHL candidates are interactions of verified `f_*` columns and prior rolling means. All candidates are in the global BH/Holm family.

## 9. EDGE gate check and next branches

- EDGE gate (preregistered): fee-adjusted OOS ROI > 0, both game- and ET-date-clustered 95% CI lower > 0, BH/Holm <= 0.05, n>=50 over >=15 ET dates, consistent folds, beats B1_market_close and Kalshi mid on Brier/log-loss, beats price-matched placebo -> **False**.
- DEPLOYABLE FIX gate (replicated proper-score/calibration improvement without ROI proof) -> **False**.
- If NO EDGE: the quantile distributional model does not beat the real-vig/Kalshi market close on proper scores after exact fees; the main cause is that the market close already incorporates usage/minutes, and the quantile-to-threshold conversion adds variance.
- Next branches (2): (1) recalibrate the threshold probability with a market-logit offset and monotone residual instead of pure stat quantiles, targeting the 85-95% band; (2) test conditional conformal calibration keyed by role-state strata (starter/DNP risk) using longer historical PBP coverage.

## 10. Verified 5-line summary (for findings owner; not appended to MASTER_FINDINGS.md)

- OOS metric (primary NBA F3 85-95% band): Q vs Kalshi mid dBrier=0.04768390809679648, dLogLoss=0.12598585981813865; Q fee-adjusted ROI=-0.041146496815286634.
- 95% CI: date [-0.06687336608775139, -0.010346086428323529], game [-0.07516951632184797, -0.007153667932718417].
- n=471 bets over 18 ET dates; F3 primary prediction rows=6272; 391 formal tests, BH<=0.05=226, Holm<=0.05=0.
- Verdict: NO EDGE; frozen_evaluator blind_recompute=REPRO_OK_NO_EDGE.
- Artifacts: research/freebuff_runs/fbq1006_ml_quantile_monotonic_floor_bounds.md, .json, .py.
