# FBQ-787: Line-consistent monotone alt-line model

**Verdict: NO EDGE**  |  Generated 2026-12-26  |  Local research only; no bets, no API calls, no commit/push.

## Strongest counterargument first
Anchoring the model to the market ladder slope can only reproduce the market. Any real gain must come from rung-specific residuals, not from forcing monotonicity. The monotone/offset models were therefore judged against BOTH the real-vig consensus market (F1/F2) and Kalshi mid (F3), with game- and date-clustered intervals and BH/Holm multiplicity across every formal cell, and the two invented candidate variables were additionally tested in paired form against the base monotone model on identical OOS rows. Nothing clears that bar (see verdict logic); slope correction alone is a diagnostic, not an edge claim.

## Coverage & fixed split
- Historical real-vig consensus alt-ladder panel: **47,642 rungs** (2023-24 22,773, 2024-25 10,907, 2025-26 13,962); multi-rung only (n_rungs>=2), NBA/NFL/NHL player props; zero-vig per-book consensus averaged across nbooks>=2 with half-vig <= 0.05 (B1_market_close construction); no translated_main_fair rows.
- F3 Dec-2026 Kalshi: **29,045 settled valid YES tickers** across **20 ET dates**; multi-rung subset **26,853 tickers / 20 ET dates**. Gate (15+ dates, 23k+ legs): True.
- F3 by sport (settled valid / ET dates; multi-rung / ET dates): NBA 14,121/18, multi 13,545/18; NCAAB 12,803/18, multi 12,710/18; NHL 2,121/14, multi 598/14. NFL has 0 settled results.jsonl outcomes.
- Fixed chronological folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 2026-27 YTD frozen 2025-26 fit. Zero gid overlap in every train/test pair (script raises on overlap); Nov 28-29 excluded from fitting and scoring.
- UTC quote timestamps are converted to America/New_York slate dates before any date clustering (snapshot_ts_utc -> America/New_York date before date clustering).
- Sport/family gaps reported INCONCLUSIVE rather than substituted:
  - F1 NHL_points: insufficient train/test rows or one-class train
  - F2 NHL_points: required prior season absent (missing 2024-25)
  - F3 NHL_points: F3 family coverage below 15 ET dates (test ET dates=14)
  - CFB/NCAAF absent from quote_time_log (series present: NBA/NFL/NHL/NCAAMB only); NCAAB has no historical alt-ladder training panel; NBA/NHL spread/total and game markets have no served model_p and no settled F3 results; historical game spread/total alt ladders (Odds API close_alts) begin 2024-09-06 (NFL), 2024-10-04 (NHL), 2024-10-22 (NBA), 2024-11-04..2024-12-28 (NCAAB) with no 2023-24 season, so F1/F2 game spread/total families are INCONCLUSIVE rather than substituted.

## Served-model within-ladder slope audit (quote_time_log)
Latest pregame YES quote per ticker, ask_valid, yes_bid>0, spread<=0.05, 0.005<=mid<=0.995, model_p present. Pooled within-ladder slopes are demeaned by ladder; flat family = |model slope| < 0.25*|ask slope|. Families with model_p absent (NBA/NHL spreads/totals/game, CFB) are not served and are excluded rather than substituted.

| family | n | ladders(2+) | model slope | ask slope | ratio | model breaks | ask breaks | off ask >0.20 | flat-span ladders |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA_assists | 4,860 | 1,389 | -0.1209 | -0.1268 | 0.954 | 0 | 5 | 0.017 | 0 |
| NBA_points | 5,770 | 1,576 | -0.0439 | -0.0484 | 0.907 | 0 | 0 | 0.029 | 0 |
| NBA_rebounds | 6,284 | 1,534 | -0.1128 | -0.1174 | 0.962 | 0 | 0 | 0.013 | 0 |
| NBA_threes | 6,514 | 1,354 | -0.1765 | -0.1822 | 0.968 | 0 | 21 | 0.004 | 3 |
| NCAAB_spread | 6,571 | 942 | -0.0216 | -0.0223 | 0.971 | 1 | 82 | 0.129 | 41 |
| NCAAB_total | 8,670 | 550 | -0.0184 | -0.0192 | 0.962 | 0 | 77 | 0.057 | 0 |
| NFL_spread | 1,226 | 96 | -0.0054 | -0.0247 | 0.218 | 0 | 1 | 0.561 | 5 |
| NFL_total | 912 | 48 | -0.0065 | -0.0238 | 0.272 | 0 | 0 | 0.423 | 0 |
| NHL_points | 4,905 | 2,023 | -0.2492 | -0.2639 | 0.944 | 0 | 0 | 0.002 | 0 |

Families flagged flat by slope ratio <0.25: **NFL_spread**. NFL spread/total replicate the parent round-540 flat-ladder signature (ratios ~0.22-0.27; 42-56% of rungs off ask by >0.20 vs the pre-Dec-26 18:38Z NFL alt model slope -0.00363/point against ask -0.01693/point and 58.8% off ask >0.20); NBA/NHL props and NCAAB spread/total sit near ask slope (ratios ~0.91-0.97). NFL spread/total have no settled results.jsonl outcomes, so selected-leg hit rates cannot be computed for the flagged family itself (INCONCLUSIVE); flat-span rungs inside the settled families are reported below.

### Settled F3 served hit rates / flat-span ladders
Kalshi-mid Brier is computed on the served_p-present subset (like-for-like with served Brier); selected = served_p > ask + 0.10; flat-span ladder = >=1 served value and span(served_p) < 0.05 (>=2 rungs).

| family | settled quotes | served_p present | flat family | all hit rate | served Brier | Kalshi-mid Brier | selected n | selected hit rate | flat-span rungs / hit rate |
|---|---:|---:|:---:|---:|---:|---:|---:|---:|---:|
| NBA_assists | 2,735 | 2,735 | False | 0.395 | 0.1292 | 0.1247 | 86 | 0.326 | 0 / NA |
| NBA_points | 3,700 | 3,700 | False | 0.388 | 0.1495 | 0.1439 | 126 | 0.222 | 0 / NA |
| NBA_rebounds | 3,995 | 3,995 | False | 0.432 | 0.1371 | 0.1336 | 114 | 0.307 | 0 / NA |
| NBA_threes | 3,691 | 3,690 | False | 0.370 | 0.1373 | 0.1340 | 107 | 0.215 | 0 / NA |
| NCAAB_spread | 6,036 | 4,599 | False | 0.249 | 0.1211 | 0.1081 | 438 | 0.349 | 118 / 0.212 |
| NCAAB_total | 6,767 | 5,269 | False | 0.515 | 0.1284 | 0.1238 | 793 | 0.504 | 0 / NA |
| NHL_points | 2,121 | 2,103 | False | 0.186 | 0.1359 | 0.1333 | NA | NA | 0 / NA |

## Models evaluated
- Features: u_mkt, line_frac, alt_frac, range_rel, n_rungs, ladder_curvature, curv_usable, is_alt, main_u, u_delta.
- `U_GBDT`: unconstrained HistGradientBoostingClassifier; no monotone constraint, no within-ladder projection.
- `M_GBDT`: monotone HGB (market-probability features constrained +1, line-rung features -1) plus a within-ladder decreasing isotonic (PAVA) projection, so rungs cannot break monotonicity by construction.
- `M_OFFSET` (primary slope-anchored model): market logit + 0.5 x monotone-model logit residual, then within-ladder PAVA projection - the offset from the market ladder with the ladder slope anchored.
- `M_CROSSBOOK`, `M_BOXSHOCK`: M_GBDT plus one invented candidate variable each (cross-book dispersion from the local odds_hist book panel; lagged box/PBP role-opportunity shock), used for the paired candidate tests below.
- Baselines: F1/F2 B1_market_close = real-vig consensus fair (zero-vig per book, averaged, nbooks>=2); F3 = real Kalshi yes mid. No synthetic translated_main_fair rows are used anywhere.
- Inference: 500-replicate percentile cluster bootstrap by game (gid) and by ET date; formal improvement requires BOTH 95% CI lower bounds >0 AND BH q<=0.05 AND Holm p<=0.05 across all formal tests; ROI cells require >=50 bets, real ask 35-70c, spread<=0.05, exact per-contract fee ceil(7*p*(1-p))/100, and the same dual cluster-CI + multiplicity gate.

## OOS probability results (Brier and log-loss; improvement = baseline - model, positive is better)

| fold | family | model | n | Brier model | Brier base | Brier imp | game CI lo | date CI lo | BH q | LL imp | LL BH q | pass |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| F1 | NBA_assists | U_GBDT | 964 | 0.2515 | 0.2400 | -0.0115 | -0.0213 | -0.0207 | 0.0643 | -0.0255 | 0.0355 | N |
| F1 | NBA_assists | M_GBDT | 964 | 0.2431 | 0.2400 | -0.0031 | -0.0109 | -0.0106 | 0.5329 | -0.0072 | 0.5316 | N |
| F1 | NBA_assists | M_OFFSET | 964 | 0.2391 | 0.2400 | +0.0009 | -0.0030 | -0.0031 | 0.7667 | +0.0019 | 0.7161 | N |
| F1 | NBA_assists | M_CROSSBOOK | 964 | 0.2476 | 0.2400 | -0.0076 | -0.0162 | -0.0157 | 0.1236 | -0.0162 | 0.1685 | N |
| F1 | NBA_assists | M_BOXSHOCK | 964 | 0.2529 | 0.2400 | -0.0129 | -0.0237 | -0.0249 | 0.0751 | -0.0307 | 0.0503 | N |
| F1 | NBA_points | U_GBDT | 4,536 | 0.2558 | 0.2490 | -0.0068 | -0.0105 | -0.0097 | 0.0144 | -0.0146 | 0.0144 | N |
| F1 | NBA_points | M_GBDT | 4,536 | 0.2545 | 0.2490 | -0.0055 | -0.0088 | -0.0086 | 0.0144 | -0.0117 | 0.0144 | N |
| F1 | NBA_points | M_OFFSET | 4,536 | 0.2502 | 0.2490 | -0.0012 | -0.0027 | -0.0027 | 0.2776 | -0.0025 | 0.1963 | N |
| F1 | NBA_points | M_CROSSBOOK | 4,536 | 0.2557 | 0.2490 | -0.0067 | -0.0099 | -0.0097 | 0.0144 | -0.0143 | 0.0144 | N |
| F1 | NBA_points | M_BOXSHOCK | 4,536 | 0.2553 | 0.2490 | -0.0063 | -0.0092 | -0.0094 | 0.0144 | -0.0132 | 0.0144 | N |
| F1 | NBA_rebounds | U_GBDT | 1,753 | 0.2465 | 0.2424 | -0.0040 | -0.0086 | -0.0099 | 0.2448 | -0.0089 | 0.2009 | N |
| F1 | NBA_rebounds | M_GBDT | 1,753 | 0.2446 | 0.2424 | -0.0021 | -0.0065 | -0.0068 | 0.4765 | -0.0051 | 0.4765 | N |
| F1 | NBA_rebounds | M_OFFSET | 1,753 | 0.2421 | 0.2424 | +0.0004 | -0.0018 | -0.0019 | 0.8489 | +0.0008 | 0.8701 | N |
| F1 | NBA_rebounds | M_CROSSBOOK | 1,753 | 0.2464 | 0.2424 | -0.0040 | -0.0083 | -0.0088 | 0.2081 | -0.0088 | 0.2448 | N |
| F1 | NBA_rebounds | M_BOXSHOCK | 1,753 | 0.2475 | 0.2424 | -0.0050 | -0.0109 | -0.0106 | 0.1271 | -0.0111 | 0.1271 | N |
| F1 | NBA_threes | U_GBDT | 586 | 0.2457 | 0.2317 | -0.0140 | -0.0280 | -0.0290 | 0.1360 | -0.0372 | 0.0888 | N |
| F1 | NBA_threes | M_GBDT | 586 | 0.2426 | 0.2317 | -0.0109 | -0.0244 | -0.0234 | 0.2185 | -0.0259 | 0.1360 | N |
| F1 | NBA_threes | M_OFFSET | 586 | 0.2326 | 0.2317 | -0.0008 | -0.0085 | -0.0078 | 0.8806 | -0.0016 | 0.9151 | N |
| F1 | NBA_threes | M_CROSSBOOK | 586 | 0.2480 | 0.2317 | -0.0162 | -0.0298 | -0.0297 | 0.0503 | -0.0471 | 0.0439 | N |
| F1 | NBA_threes | M_BOXSHOCK | 586 | 0.2463 | 0.2317 | -0.0146 | -0.0303 | -0.0289 | 0.1317 | -0.0405 | 0.0825 | N |
| F1 | NFL_reception_yds | U_GBDT | 1,872 | 0.2572 | 0.2496 | -0.0076 | -0.0133 | -0.0127 | 0.0439 | -0.0164 | 0.0503 | N |
| F1 | NFL_reception_yds | M_GBDT | 1,872 | 0.2557 | 0.2496 | -0.0060 | -0.0117 | -0.0111 | 0.0995 | -0.0132 | 0.1199 | N |
| F1 | NFL_reception_yds | M_OFFSET | 1,872 | 0.2507 | 0.2496 | -0.0011 | -0.0040 | -0.0039 | 0.5581 | -0.0023 | 0.5639 | N |
| F1 | NFL_reception_yds | M_CROSSBOOK | 1,872 | 0.2550 | 0.2496 | -0.0054 | -0.0104 | -0.0101 | 0.0888 | -0.0117 | 0.0700 | N |
| F1 | NFL_reception_yds | M_BOXSHOCK | 1,872 | 0.2629 | 0.2496 | -0.0133 | -0.0215 | -0.0198 | 0.0262 | -0.0308 | 0.0144 | N |
| F1 | NFL_receptions | U_GBDT | 277 | 0.2575 | 0.2356 | -0.0219 | -0.0449 | -0.0412 | 0.0938 | -0.0537 | 0.1271 | N |
| F1 | NFL_receptions | M_GBDT | 277 | 0.2489 | 0.2356 | -0.0133 | -0.0353 | -0.0315 | 0.3457 | -0.0363 | 0.2429 | N |
| F1 | NFL_receptions | M_OFFSET | 277 | 0.2369 | 0.2356 | -0.0013 | -0.0127 | -0.0124 | 0.9056 | -0.0028 | 0.9151 | N |
| F1 | NFL_receptions | M_CROSSBOOK | 277 | 0.2458 | 0.2356 | -0.0102 | -0.0315 | -0.0298 | 0.4458 | -0.0307 | 0.2812 | N |
| F1 | NFL_receptions | M_BOXSHOCK | 277 | 0.2645 | 0.2356 | -0.0289 | -0.0507 | -0.0524 | 0.0643 | -0.0719 | 0.0751 | N |
| F1 | NFL_rush_yds | U_GBDT | 847 | 0.2868 | 0.2496 | -0.0372 | -0.0555 | -0.0532 | 0.0144 | -0.0852 | 0.0144 | N |
| F1 | NFL_rush_yds | M_GBDT | 847 | 0.2714 | 0.2496 | -0.0218 | -0.0381 | -0.0362 | 0.0262 | -0.0493 | 0.0144 | N |
| F1 | NFL_rush_yds | M_OFFSET | 847 | 0.2556 | 0.2496 | -0.0061 | -0.0143 | -0.0135 | 0.1721 | -0.0126 | 0.1852 | N |
| F1 | NFL_rush_yds | M_CROSSBOOK | 847 | 0.2704 | 0.2496 | -0.0209 | -0.0347 | -0.0352 | 0.0144 | -0.0473 | 0.0439 | N |
| F1 | NFL_rush_yds | M_BOXSHOCK | 847 | 0.3046 | 0.2496 | -0.0550 | -0.0733 | -0.0705 | 0.0144 | -0.1335 | 0.0144 | N |
| F1 | NHL_shots_on_goal | U_GBDT | 72 | 0.2309 | 0.2230 | -0.0080 | -0.0451 | -0.0445 | 0.7880 | -0.0151 | 0.8780 | N |
| F1 | NHL_shots_on_goal | M_GBDT | 72 | 0.2172 | 0.2230 | +0.0058 | -0.0109 | -0.0096 | 0.6509 | +0.0110 | 0.7880 | N |
| F1 | NHL_shots_on_goal | M_OFFSET | 72 | 0.2176 | 0.2230 | +0.0054 | -0.0043 | -0.0043 | 0.4242 | +0.0115 | 0.4168 | N |
| F1 | NHL_shots_on_goal | M_CROSSBOOK | 72 | 0.2260 | 0.2230 | -0.0030 | -0.0378 | -0.0324 | 0.9456 | -0.0098 | 0.8959 | N |
| F1 | NHL_shots_on_goal | M_BOXSHOCK | 72 | 0.2448 | 0.2230 | -0.0219 | -0.0561 | -0.0603 | 0.3886 | -0.0614 | 0.3369 | N |
| F2 | NBA_assists | U_GBDT | 1,068 | 0.2618 | 0.2421 | -0.0197 | -0.0272 | -0.0279 | 0.0144 | -0.0445 | 0.0144 | N |
| F2 | NBA_assists | M_GBDT | 1,068 | 0.2462 | 0.2421 | -0.0041 | -0.0091 | -0.0098 | 0.2054 | -0.0098 | 0.1721 | N |
| F2 | NBA_assists | M_OFFSET | 1,068 | 0.2428 | 0.2421 | -0.0007 | -0.0034 | -0.0034 | 0.7841 | -0.0016 | 0.7841 | N |
| F2 | NBA_assists | M_CROSSBOOK | 1,068 | 0.2507 | 0.2421 | -0.0085 | -0.0147 | -0.0152 | 0.0439 | -0.0212 | 0.0355 | N |
| F2 | NBA_assists | M_BOXSHOCK | 1,068 | 0.2532 | 0.2421 | -0.0110 | -0.0202 | -0.0205 | 0.1199 | -0.0271 | 0.0503 | N |
| F2 | NBA_points | U_GBDT | 3,803 | 0.2526 | 0.2482 | -0.0044 | -0.0069 | -0.0074 | 0.0355 | -0.0092 | 0.0262 | N |
| F2 | NBA_points | M_GBDT | 3,803 | 0.2492 | 0.2482 | -0.0011 | -0.0032 | -0.0031 | 0.4458 | -0.0022 | 0.3886 | N |
| F2 | NBA_points | M_OFFSET | 3,803 | 0.2481 | 0.2482 | +0.0001 | -0.0009 | -0.0009 | 0.8806 | +0.0003 | 0.9056 | N |
| F2 | NBA_points | M_CROSSBOOK | 3,803 | 0.2506 | 0.2482 | -0.0025 | -0.0044 | -0.0044 | 0.0751 | -0.0050 | 0.0751 | N |
| F2 | NBA_points | M_BOXSHOCK | 3,803 | 0.2512 | 0.2482 | -0.0031 | -0.0054 | -0.0055 | 0.0700 | -0.0062 | 0.0643 | N |
| F2 | NBA_rebounds | U_GBDT | 1,594 | 0.2432 | 0.2433 | +0.0001 | -0.0049 | -0.0053 | 0.9940 | -0.0002 | 0.9940 | N |
| F2 | NBA_rebounds | M_GBDT | 1,594 | 0.2399 | 0.2433 | +0.0034 | -0.0012 | -0.0010 | 0.2348 | +0.0068 | 0.3227 | N |
| F2 | NBA_rebounds | M_OFFSET | 1,594 | 0.2400 | 0.2433 | +0.0033 | 0.0011 | 0.0005 | 0.0580 | +0.0069 | 0.0355 | N |
| F2 | NBA_rebounds | M_CROSSBOOK | 1,594 | 0.2454 | 0.2433 | -0.0022 | -0.0068 | -0.0068 | 0.4458 | -0.0052 | 0.4092 | N |
| F2 | NBA_rebounds | M_BOXSHOCK | 1,594 | 0.2439 | 0.2433 | -0.0006 | -0.0064 | -0.0060 | 0.8959 | -0.0023 | 0.8489 | N |
| F2 | NBA_threes | U_GBDT | 887 | 0.2502 | 0.2310 | -0.0193 | -0.0276 | -0.0280 | 0.0144 | -0.0452 | 0.0144 | N |
| F2 | NBA_threes | M_GBDT | 887 | 0.2404 | 0.2310 | -0.0095 | -0.0162 | -0.0168 | 0.0439 | -0.0214 | 0.0355 | N |
| F2 | NBA_threes | M_OFFSET | 887 | 0.2333 | 0.2310 | -0.0023 | -0.0059 | -0.0060 | 0.3227 | -0.0050 | 0.3399 | N |
| F2 | NBA_threes | M_CROSSBOOK | 887 | 0.2450 | 0.2310 | -0.0140 | -0.0234 | -0.0238 | 0.0262 | -0.0401 | 0.0144 | N |
| F2 | NBA_threes | M_BOXSHOCK | 887 | 0.2485 | 0.2310 | -0.0175 | -0.0280 | -0.0296 | 0.0262 | -0.0445 | 0.0144 | N |
| F2 | NFL_reception_yds | U_GBDT | 4,372 | 0.2577 | 0.2498 | -0.0079 | -0.0124 | -0.0124 | 0.0144 | -0.0168 | 0.0144 | N |
| F2 | NFL_reception_yds | M_GBDT | 4,372 | 0.2547 | 0.2498 | -0.0049 | -0.0090 | -0.0091 | 0.0700 | -0.0104 | 0.0503 | N |
| F2 | NFL_reception_yds | M_OFFSET | 4,372 | 0.2505 | 0.2498 | -0.0008 | -0.0029 | -0.0028 | 0.5316 | -0.0016 | 0.5697 | N |
| F2 | NFL_reception_yds | M_CROSSBOOK | 4,372 | 0.2538 | 0.2498 | -0.0040 | -0.0081 | -0.0079 | 0.1317 | -0.0086 | 0.1236 | N |
| F2 | NFL_reception_yds | M_BOXSHOCK | 4,372 | 0.2558 | 0.2498 | -0.0060 | -0.0107 | -0.0115 | 0.0700 | -0.0131 | 0.0580 | N |
| F2 | NFL_receptions | U_GBDT | 648 | 0.2634 | 0.2372 | -0.0262 | -0.0384 | -0.0388 | 0.0144 | -0.0607 | 0.0144 | N |
| F2 | NFL_receptions | M_GBDT | 648 | 0.2465 | 0.2372 | -0.0093 | -0.0184 | -0.0181 | 0.1236 | -0.0241 | 0.0938 | N |
| F2 | NFL_receptions | M_OFFSET | 648 | 0.2394 | 0.2372 | -0.0021 | -0.0068 | -0.0066 | 0.4995 | -0.0047 | 0.4979 | N |
| F2 | NFL_receptions | M_CROSSBOOK | 648 | 0.2607 | 0.2372 | -0.0235 | -0.0341 | -0.0330 | 0.0144 | -0.0546 | 0.0144 | N |
| F2 | NFL_receptions | M_BOXSHOCK | 648 | 0.2536 | 0.2372 | -0.0164 | -0.0282 | -0.0298 | 0.0643 | -0.0399 | 0.0580 | N |
| F2 | NFL_rush_yds | U_GBDT | 1,445 | 0.2560 | 0.2500 | -0.0060 | -0.0158 | -0.0144 | 0.3018 | -0.0152 | 0.2429 | N |
| F2 | NFL_rush_yds | M_GBDT | 1,445 | 0.2562 | 0.2500 | -0.0062 | -0.0146 | -0.0117 | 0.2081 | -0.0136 | 0.1852 | N |
| F2 | NFL_rush_yds | M_OFFSET | 1,445 | 0.2502 | 0.2500 | -0.0003 | -0.0047 | -0.0032 | 0.9304 | -0.0006 | 0.9767 | N |
| F2 | NFL_rush_yds | M_CROSSBOOK | 1,445 | 0.2569 | 0.2500 | -0.0069 | -0.0158 | -0.0138 | 0.1755 | -0.0152 | 0.1755 | N |
| F2 | NFL_rush_yds | M_BOXSHOCK | 1,445 | 0.2655 | 0.2500 | -0.0155 | -0.0260 | -0.0277 | 0.0503 | -0.0343 | 0.0355 | N |
| F2 | NHL_shots_on_goal | U_GBDT | 143 | 0.2547 | 0.2206 | -0.0341 | -0.0695 | -0.0654 | 0.0938 | -0.0845 | 0.0995 | N |
| F2 | NHL_shots_on_goal | M_GBDT | 143 | 0.2190 | 0.2206 | +0.0015 | -0.0144 | -0.0147 | 0.9130 | +0.0035 | 0.9056 | N |
| F2 | NHL_shots_on_goal | M_OFFSET | 143 | 0.2155 | 0.2206 | +0.0051 | -0.0035 | -0.0028 | 0.3221 | +0.0118 | 0.3428 | N |
| F2 | NHL_shots_on_goal | M_CROSSBOOK | 143 | 0.2327 | 0.2206 | -0.0122 | -0.0341 | -0.0356 | 0.4528 | -0.0281 | 0.4092 | N |
| F2 | NHL_shots_on_goal | M_BOXSHOCK | 143 | 0.2289 | 0.2206 | -0.0084 | -0.0416 | -0.0443 | 0.7841 | -0.0367 | 0.5942 | N |
| F3 | NBA_assists | U_GBDT | 2,364 | 0.1988 | 0.1259 | -0.0729 | -0.0815 | -0.0804 | 0.0144 | -0.1749 | 0.0144 | N |
| F3 | NBA_assists | M_GBDT | 2,364 | 0.1752 | 0.1259 | -0.0492 | -0.0561 | -0.0550 | 0.0144 | -0.1261 | 0.0144 | N |
| F3 | NBA_assists | M_OFFSET | 2,364 | 0.1346 | 0.1259 | -0.0087 | -0.0119 | -0.0115 | 0.0144 | -0.0294 | 0.0144 | N |
| F3 | NBA_points | U_GBDT | 3,609 | 0.1866 | 0.1454 | -0.0412 | -0.0460 | -0.0451 | 0.0144 | -0.1011 | 0.0144 | N |
| F3 | NBA_points | M_GBDT | 3,609 | 0.2010 | 0.1454 | -0.0555 | -0.0629 | -0.0618 | 0.0144 | -0.1276 | 0.0144 | N |
| F3 | NBA_points | M_OFFSET | 3,609 | 0.1563 | 0.1454 | -0.0109 | -0.0135 | -0.0138 | 0.0144 | -0.0280 | 0.0144 | N |
| F3 | NBA_rebounds | U_GBDT | 3,971 | 0.2521 | 0.1337 | -0.1185 | -0.1253 | -0.1253 | 0.0144 | -0.2676 | 0.0144 | N |
| F3 | NBA_rebounds | M_GBDT | 3,971 | 0.2310 | 0.1337 | -0.0973 | -0.1034 | -0.1029 | 0.0144 | -0.2245 | 0.0144 | N |
| F3 | NBA_rebounds | M_OFFSET | 3,971 | 0.1502 | 0.1337 | -0.0165 | -0.0189 | -0.0184 | 0.0144 | -0.0494 | 0.0144 | N |
| F3 | NBA_threes | U_GBDT | 3,601 | 0.1790 | 0.1331 | -0.0459 | -0.0507 | -0.0514 | 0.0144 | -0.1160 | 0.0144 | N |
| F3 | NBA_threes | M_GBDT | 3,601 | 0.1590 | 0.1331 | -0.0258 | -0.0296 | -0.0286 | 0.0144 | -0.0706 | 0.0144 | N |
| F3 | NBA_threes | M_OFFSET | 3,601 | 0.1384 | 0.1331 | -0.0053 | -0.0069 | -0.0066 | 0.0144 | -0.0173 | 0.0144 | N |

Baseline is B1_market_close (real-vig consensus) in F1/F2 and Kalshi mid in F3; log-loss rows and per-metric BH/Holm live in the JSON (`score_rows`). A small BH q with negative improvement is a significant degradation, not a favorable test. `M_CROSSBOOK`/`M_BOXSHOCK` rows here are scored vs the market baseline; their paired value-add versus `M_GBDT` is in the next section.

## Slope consistency / monotonicity (canonical OOS panel)
Pooled within-ladder slopes demeaned by ladder; break = adjacent rung pair where probability rises as the line rises, i.e. monotonicity of the model itself on an over/YES-side ladder (any: >1e-9; material: >0.005; same convention as the served slope audit); flat-span = ladder probability span < 0.05; flat-slope = |model slope| < 0.25*|market slope|.

| fold | family | model | n | ladders | model slope | market slope | ratio | break rate (any) | break rate (mat.) | flat-span rate | flat-slope rate |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | NBA_assists | U_GBDT | 964 | 482 | -0.1481 | -0.1399 | 1.059 | 0.075 | 0.064 | 0.189 | 0.127 |
| F1 | NBA_assists | M_GBDT | 964 | 482 | -0.1670 | -0.1399 | 1.194 | 0.000 | 0.000 | 0.087 | 0.060 |
| F1 | NBA_assists | M_OFFSET | 964 | 482 | -0.1551 | -0.1399 | 1.109 | 0.000 | 0.000 | 0.015 | 0.004 |
| F1 | NBA_assists | M_CROSSBOOK | 964 | 482 | -0.1624 | -0.1399 | 1.161 | 0.000 | 0.000 | 0.205 | 0.168 |
| F1 | NBA_assists | M_BOXSHOCK | 964 | 482 | -0.1572 | -0.1399 | 1.124 | 0.000 | 0.000 | 0.058 | 0.021 |
| F1 | NBA_points | U_GBDT | 4,536 | 2,204 | -0.0426 | -0.0345 | 1.237 | 0.173 | 0.146 | 0.498 | 0.084 |
| F1 | NBA_points | M_GBDT | 4,536 | 2,204 | -0.0656 | -0.0345 | 1.902 | 0.000 | 0.000 | 0.205 | 0.015 |
| F1 | NBA_points | M_OFFSET | 4,536 | 2,204 | -0.0506 | -0.0345 | 1.466 | 0.000 | 0.000 | 0.309 | 0.006 |
| F1 | NBA_points | M_CROSSBOOK | 4,536 | 2,204 | -0.0706 | -0.0345 | 2.048 | 0.000 | 0.000 | 0.331 | 0.151 |
| F1 | NBA_points | M_BOXSHOCK | 4,536 | 2,204 | -0.0609 | -0.0345 | 1.767 | 0.000 | 0.000 | 0.263 | 0.012 |
| F1 | NBA_rebounds | U_GBDT | 1,753 | 876 | -0.1322 | -0.1170 | 1.130 | 0.041 | 0.038 | 0.099 | 0.042 |
| F1 | NBA_rebounds | M_GBDT | 1,753 | 876 | -0.1547 | -0.1170 | 1.322 | 0.000 | 0.000 | 0.030 | 0.001 |
| F1 | NBA_rebounds | M_OFFSET | 1,753 | 876 | -0.1369 | -0.1170 | 1.170 | 0.000 | 0.000 | 0.006 | 0.000 |
| F1 | NBA_rebounds | M_CROSSBOOK | 1,753 | 876 | -0.1590 | -0.1170 | 1.359 | 0.000 | 0.000 | 0.127 | 0.082 |
| F1 | NBA_rebounds | M_BOXSHOCK | 1,753 | 876 | -0.1420 | -0.1170 | 1.214 | 0.000 | 0.000 | 0.029 | 0.003 |
| F1 | NBA_threes | U_GBDT | 586 | 293 | -0.2618 | -0.2120 | 1.235 | 0.003 | 0.003 | 0.007 | 0.003 |
| F1 | NBA_threes | M_GBDT | 586 | 293 | -0.2820 | -0.2120 | 1.330 | 0.000 | 0.000 | 0.010 | 0.007 |
| F1 | NBA_threes | M_OFFSET | 586 | 293 | -0.2534 | -0.2120 | 1.196 | 0.000 | 0.000 | 0.003 | 0.000 |
| F1 | NBA_threes | M_CROSSBOOK | 586 | 293 | -0.3274 | -0.2120 | 1.544 | 0.000 | 0.000 | 0.014 | 0.014 |
| F1 | NBA_threes | M_BOXSHOCK | 586 | 293 | -0.2769 | -0.2120 | 1.306 | 0.000 | 0.000 | 0.007 | 0.003 |
| F1 | NFL_reception_yds | U_GBDT | 1,872 | 893 | -0.0163 | -0.0037 | 4.442 | 0.317 | 0.255 | 0.670 | 0.031 |
| F1 | NFL_reception_yds | M_GBDT | 1,872 | 893 | -0.0262 | -0.0037 | 7.158 | 0.000 | 0.000 | 0.714 | 0.149 |
| F1 | NFL_reception_yds | M_OFFSET | 1,872 | 893 | -0.0155 | -0.0037 | 4.219 | 0.000 | 0.000 | 0.829 | 0.170 |
| F1 | NFL_reception_yds | M_CROSSBOOK | 1,872 | 893 | -0.0333 | -0.0037 | 9.094 | 0.000 | 0.000 | 0.560 | 0.291 |
| F1 | NFL_reception_yds | M_BOXSHOCK | 1,872 | 893 | -0.0219 | -0.0037 | 5.964 | 0.000 | 0.000 | 0.722 | 0.129 |
| F1 | NFL_receptions | U_GBDT | 277 | 137 | -0.1578 | -0.1753 | 0.900 | 0.058 | 0.058 | 0.117 | 0.117 |
| F1 | NFL_receptions | M_GBDT | 277 | 137 | -0.1699 | -0.1753 | 0.969 | 0.000 | 0.000 | 0.036 | 0.015 |
| F1 | NFL_receptions | M_OFFSET | 277 | 137 | -0.1756 | -0.1753 | 1.002 | 0.000 | 0.000 | 0.000 | 0.000 |
| F1 | NFL_receptions | M_CROSSBOOK | 277 | 137 | -0.2286 | -0.1753 | 1.304 | 0.000 | 0.000 | 0.139 | 0.095 |
| F1 | NFL_receptions | M_BOXSHOCK | 277 | 137 | -0.1509 | -0.1753 | 0.861 | 0.000 | 0.000 | 0.044 | 0.022 |
| F1 | NFL_rush_yds | U_GBDT | 847 | 405 | -0.0123 | -0.0038 | 3.229 | 0.472 | 0.422 | 0.551 | 0.025 |
| F1 | NFL_rush_yds | M_GBDT | 847 | 405 | -0.0352 | -0.0038 | 9.247 | 0.000 | 0.000 | 0.578 | 0.126 |
| F1 | NFL_rush_yds | M_OFFSET | 847 | 405 | -0.0209 | -0.0038 | 5.505 | 0.000 | 0.000 | 0.760 | 0.138 |
| F1 | NFL_rush_yds | M_CROSSBOOK | 847 | 405 | -0.0408 | -0.0038 | 10.744 | 0.000 | 0.000 | 0.499 | 0.264 |
| F1 | NFL_rush_yds | M_BOXSHOCK | 847 | 405 | -0.0251 | -0.0038 | 6.608 | 0.000 | 0.000 | 0.719 | 0.099 |
| F1 | NHL_shots_on_goal | U_GBDT | 72 | 36 | -0.3083 | -0.2194 | 1.406 | 0.000 | 0.000 | 0.056 | 0.056 |
| F1 | NHL_shots_on_goal | M_GBDT | 72 | 36 | -0.3150 | -0.2194 | 1.436 | 0.000 | 0.000 | 0.028 | 0.028 |
| F1 | NHL_shots_on_goal | M_OFFSET | 72 | 36 | -0.2717 | -0.2194 | 1.238 | 0.000 | 0.000 | 0.000 | 0.000 |
| F1 | NHL_shots_on_goal | M_CROSSBOOK | 72 | 36 | -0.3424 | -0.2194 | 1.561 | 0.000 | 0.000 | 0.000 | 0.000 |
| F1 | NHL_shots_on_goal | M_BOXSHOCK | 72 | 36 | -0.3147 | -0.2194 | 1.435 | 0.000 | 0.000 | 0.028 | 0.000 |
| F2 | NBA_assists | U_GBDT | 1,068 | 534 | -0.1712 | -0.1517 | 1.129 | 0.009 | 0.004 | 0.088 | 0.054 |
| F2 | NBA_assists | M_GBDT | 1,068 | 534 | -0.1882 | -0.1517 | 1.241 | 0.000 | 0.000 | 0.011 | 0.004 |
| F2 | NBA_assists | M_OFFSET | 1,068 | 534 | -0.1718 | -0.1517 | 1.132 | 0.000 | 0.000 | 0.002 | 0.000 |
| F2 | NBA_assists | M_CROSSBOOK | 1,068 | 534 | -0.2040 | -0.1517 | 1.345 | 0.000 | 0.000 | 0.062 | 0.047 |
| F2 | NBA_assists | M_BOXSHOCK | 1,068 | 534 | -0.1839 | -0.1517 | 1.212 | 0.000 | 0.000 | 0.015 | 0.004 |
| F2 | NBA_points | U_GBDT | 3,803 | 1,817 | -0.0542 | -0.0324 | 1.672 | 0.092 | 0.085 | 0.306 | 0.033 |
| F2 | NBA_points | M_GBDT | 3,803 | 1,817 | -0.0658 | -0.0324 | 2.026 | 0.000 | 0.000 | 0.226 | 0.029 |
| F2 | NBA_points | M_OFFSET | 3,803 | 1,817 | -0.0495 | -0.0324 | 1.526 | 0.000 | 0.000 | 0.331 | 0.013 |
| F2 | NBA_points | M_CROSSBOOK | 3,803 | 1,817 | -0.0635 | -0.0324 | 1.958 | 0.000 | 0.000 | 0.346 | 0.089 |
| F2 | NBA_points | M_BOXSHOCK | 3,803 | 1,817 | -0.0611 | -0.0324 | 1.882 | 0.000 | 0.000 | 0.284 | 0.018 |
| F2 | NBA_rebounds | U_GBDT | 1,594 | 797 | -0.1580 | -0.1296 | 1.219 | 0.007 | 0.007 | 0.050 | 0.034 |
| F2 | NBA_rebounds | M_GBDT | 1,594 | 797 | -0.1745 | -0.1296 | 1.347 | 0.000 | 0.000 | 0.001 | 0.001 |
| F2 | NBA_rebounds | M_OFFSET | 1,594 | 797 | -0.1533 | -0.1296 | 1.183 | 0.000 | 0.000 | 0.000 | 0.000 |
| F2 | NBA_rebounds | M_CROSSBOOK | 1,594 | 797 | -0.1734 | -0.1296 | 1.338 | 0.000 | 0.000 | 0.089 | 0.069 |
| F2 | NBA_rebounds | M_BOXSHOCK | 1,594 | 797 | -0.1666 | -0.1296 | 1.286 | 0.000 | 0.000 | 0.003 | 0.003 |
| F2 | NBA_threes | U_GBDT | 887 | 441 | -0.2994 | -0.2311 | 1.296 | 0.009 | 0.009 | 0.011 | 0.011 |
| F2 | NBA_threes | M_GBDT | 887 | 441 | -0.3018 | -0.2311 | 1.306 | 0.000 | 0.000 | 0.000 | 0.000 |
| F2 | NBA_threes | M_OFFSET | 887 | 441 | -0.2699 | -0.2311 | 1.168 | 0.000 | 0.000 | 0.000 | 0.000 |
| F2 | NBA_threes | M_CROSSBOOK | 887 | 441 | -0.3430 | -0.2311 | 1.484 | 0.000 | 0.000 | 0.018 | 0.016 |
| F2 | NBA_threes | M_BOXSHOCK | 887 | 441 | -0.3018 | -0.2311 | 1.306 | 0.000 | 0.000 | 0.000 | 0.000 |
| F2 | NFL_reception_yds | U_GBDT | 4,372 | 1,526 | -0.0141 | -0.0028 | 5.015 | 0.533 | 0.483 | 0.459 | 0.025 |
| F2 | NFL_reception_yds | M_GBDT | 4,372 | 1,526 | -0.0245 | -0.0028 | 8.742 | 0.000 | 0.000 | 0.486 | 0.052 |
| F2 | NFL_reception_yds | M_OFFSET | 4,372 | 1,526 | -0.0138 | -0.0028 | 4.924 | 0.000 | 0.000 | 0.736 | 0.063 |
| F2 | NFL_reception_yds | M_CROSSBOOK | 4,372 | 1,526 | -0.0280 | -0.0028 | 9.991 | 0.000 | 0.000 | 0.462 | 0.165 |
| F2 | NFL_reception_yds | M_BOXSHOCK | 4,372 | 1,526 | -0.0198 | -0.0028 | 7.064 | 0.000 | 0.000 | 0.548 | 0.049 |
| F2 | NFL_receptions | U_GBDT | 648 | 314 | -0.1819 | -0.1714 | 1.061 | 0.105 | 0.096 | 0.153 | 0.121 |
| F2 | NFL_receptions | M_GBDT | 648 | 314 | -0.2295 | -0.1714 | 1.339 | 0.000 | 0.000 | 0.010 | 0.003 |
| F2 | NFL_receptions | M_OFFSET | 648 | 314 | -0.2047 | -0.1714 | 1.194 | 0.000 | 0.000 | 0.003 | 0.000 |
| F2 | NFL_receptions | M_CROSSBOOK | 648 | 314 | -0.2399 | -0.1714 | 1.400 | 0.000 | 0.000 | 0.131 | 0.124 |
| F2 | NFL_receptions | M_BOXSHOCK | 648 | 314 | -0.2162 | -0.1714 | 1.261 | 0.000 | 0.000 | 0.003 | 0.003 |
| F2 | NFL_rush_yds | U_GBDT | 1,445 | 645 | -0.0064 | -0.0056 | 1.132 | 0.588 | 0.533 | 0.581 | 0.037 |
| F2 | NFL_rush_yds | M_GBDT | 1,445 | 645 | -0.0274 | -0.0056 | 4.856 | 0.000 | 0.000 | 0.747 | 0.364 |
| F2 | NFL_rush_yds | M_OFFSET | 1,445 | 645 | -0.0168 | -0.0056 | 2.967 | 0.000 | 0.000 | 0.842 | 0.324 |
| F2 | NFL_rush_yds | M_CROSSBOOK | 1,445 | 645 | -0.0303 | -0.0056 | 5.357 | 0.000 | 0.000 | 0.600 | 0.344 |
| F2 | NFL_rush_yds | M_BOXSHOCK | 1,445 | 645 | -0.0182 | -0.0056 | 3.219 | 0.000 | 0.000 | 0.814 | 0.343 |
| F2 | NHL_shots_on_goal | U_GBDT | 143 | 71 | -0.3321 | -0.2159 | 1.538 | 0.056 | 0.042 | 0.028 | 0.028 |
| F2 | NHL_shots_on_goal | M_GBDT | 143 | 71 | -0.3803 | -0.2159 | 1.761 | 0.000 | 0.000 | 0.000 | 0.000 |
| F2 | NHL_shots_on_goal | M_OFFSET | 143 | 71 | -0.3068 | -0.2159 | 1.421 | 0.000 | 0.000 | 0.000 | 0.000 |
| F2 | NHL_shots_on_goal | M_CROSSBOOK | 143 | 71 | -0.3940 | -0.2159 | 1.825 | 0.000 | 0.000 | 0.085 | 0.085 |
| F2 | NHL_shots_on_goal | M_BOXSHOCK | 143 | 71 | -0.3565 | -0.2159 | 1.651 | 0.000 | 0.000 | 0.000 | 0.000 |
| F3 | NBA_assists | U_GBDT | 2,364 | 868 | -0.0380 | -0.1307 | 0.291 | 0.575 | 0.574 | 0.121 | 0.445 |
| F3 | NBA_assists | M_GBDT | 2,364 | 868 | -0.0599 | -0.1307 | 0.458 | 0.000 | 0.000 | 0.121 | 0.124 |
| F3 | NBA_assists | M_OFFSET | 2,364 | 868 | -0.1036 | -0.1307 | 0.792 | 0.000 | 0.000 | 0.098 | 0.067 |
| F3 | NBA_points | U_GBDT | 3,609 | 1,356 | -0.0182 | -0.0483 | 0.378 | 0.274 | 0.254 | 0.185 | 0.190 |
| F3 | NBA_points | M_GBDT | 3,609 | 1,356 | -0.0196 | -0.0483 | 0.405 | 0.000 | 0.000 | 0.185 | 0.215 |
| F3 | NBA_points | M_OFFSET | 3,609 | 1,356 | -0.0360 | -0.0483 | 0.745 | 0.000 | 0.000 | 0.000 | 0.000 |
| F3 | NBA_rebounds | U_GBDT | 3,971 | 1,377 | -0.0061 | -0.1203 | 0.051 | 0.718 | 0.718 | 0.130 | 0.772 |
| F3 | NBA_rebounds | M_GBDT | 3,971 | 1,377 | -0.0191 | -0.1203 | 0.159 | 0.000 | 0.000 | 0.499 | 0.631 |
| F3 | NBA_rebounds | M_OFFSET | 3,971 | 1,377 | -0.0800 | -0.1203 | 0.665 | 0.000 | 0.000 | 0.000 | 0.000 |
| F3 | NBA_threes | U_GBDT | 3,601 | 1,142 | -0.0903 | -0.2005 | 0.451 | 0.665 | 0.651 | 0.162 | 0.300 |
| F3 | NBA_threes | M_GBDT | 3,601 | 1,142 | -0.1116 | -0.2005 | 0.557 | 0.000 | 0.000 | 0.166 | 0.166 |
| F3 | NBA_threes | M_OFFSET | 3,601 | 1,142 | -0.1637 | -0.2005 | 0.817 | 0.000 | 0.000 | 0.005 | 0.000 |

`M_GBDT`, `M_OFFSET` and the candidate variants have zero breaks after PAVA by construction; `U_GBDT` allows breaks. The slope-anchor question is answered by the ratio column: on F1/F2 (in-season market already close to outcome-implied) ratios sit near/above 1, while on F3 the unconstrained model flattens (e.g. NBA_rebounds U_GBDT ratio 0.05) and M_OFFSET pulls it back toward 1 (0.67) - but the score table above shows that correction alone still does not beat Kalshi mid.

## Candidate variable discovery (paired vs M_GBDT on identical OOS rows, BH/Holm across all 64 tests)
Improvement = loss(M_GBDT) - loss(candidate); positive means the invented variable adds value beyond the base monotone model. Both cluster CIs must clear 0 and BH q + Holm must clear 0.05.

| fold | family | candidate | n | base Brier | cand Brier | Brier imp | game CI lo | date CI lo | BH q | LL imp | LL BH q | pass |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| F1 | NBA_assists | M_BOXSHOCK | 964 | 0.2431 | 0.2529 | -0.0097 | -0.0193 | -0.0187 | 0.1533 | -0.0234 | 0.1437 | N |
| F1 | NBA_assists | M_CROSSBOOK | 964 | 0.2431 | 0.2476 | -0.0044 | -0.0099 | -0.0099 | 0.2942 | -0.0090 | 0.3212 | N |
| F1 | NBA_points | M_BOXSHOCK | 4,536 | 0.2545 | 0.2553 | -0.0008 | -0.0031 | -0.0026 | 0.6121 | -0.0015 | 0.6674 | N |
| F1 | NBA_points | M_CROSSBOOK | 4,536 | 0.2545 | 0.2557 | -0.0012 | -0.0029 | -0.0028 | 0.2942 | -0.0027 | 0.3240 | N |
| F1 | NBA_rebounds | M_BOXSHOCK | 1,753 | 0.2446 | 0.2475 | -0.0029 | -0.0065 | -0.0072 | 0.3240 | -0.0060 | 0.3240 | N |
| F1 | NBA_rebounds | M_CROSSBOOK | 1,753 | 0.2446 | 0.2464 | -0.0019 | -0.0048 | -0.0047 | 0.3240 | -0.0037 | 0.3528 | N |
| F1 | NBA_threes | M_BOXSHOCK | 586 | 0.2426 | 0.2463 | -0.0037 | -0.0148 | -0.0150 | 0.6879 | -0.0146 | 0.4516 | N |
| F1 | NBA_threes | M_CROSSBOOK | 586 | 0.2426 | 0.2480 | -0.0053 | -0.0131 | -0.0125 | 0.2896 | -0.0211 | 0.1444 | N |
| F1 | NFL_reception_yds | M_BOXSHOCK | 1,872 | 0.2557 | 0.2629 | -0.0073 | -0.0139 | -0.0148 | 0.1444 | -0.0176 | 0.1444 | N |
| F1 | NFL_reception_yds | M_CROSSBOOK | 1,872 | 0.2557 | 0.2550 | +0.0006 | -0.0019 | -0.0021 | 0.7069 | +0.0015 | 0.7069 | N |
| F1 | NFL_receptions | M_BOXSHOCK | 277 | 0.2489 | 0.2645 | -0.0156 | -0.0311 | -0.0278 | 0.1437 | -0.0356 | 0.1444 | N |
| F1 | NFL_receptions | M_CROSSBOOK | 277 | 0.2489 | 0.2458 | +0.0031 | -0.0084 | -0.0086 | 0.7069 | +0.0056 | 0.7259 | N |
| F1 | NFL_rush_yds | M_BOXSHOCK | 847 | 0.2714 | 0.3046 | -0.0332 | -0.0496 | -0.0469 | 0.0426 | -0.0841 | 0.0426 | N |
| F1 | NFL_rush_yds | M_CROSSBOOK | 847 | 0.2714 | 0.2704 | +0.0009 | -0.0043 | -0.0035 | 0.7705 | +0.0020 | 0.7259 | N |
| F1 | NHL_shots_on_goal | M_BOXSHOCK | 72 | 0.2172 | 0.2448 | -0.0277 | -0.0625 | -0.0669 | 0.2942 | -0.0725 | 0.3006 | N |
| F1 | NHL_shots_on_goal | M_CROSSBOOK | 72 | 0.2172 | 0.2260 | -0.0088 | -0.0413 | -0.0404 | 0.7069 | -0.0208 | 0.7069 | N |
| F2 | NBA_assists | M_BOXSHOCK | 1,068 | 0.2462 | 0.2532 | -0.0070 | -0.0147 | -0.0149 | 0.2271 | -0.0173 | 0.2281 | N |
| F2 | NBA_assists | M_CROSSBOOK | 1,068 | 0.2462 | 0.2507 | -0.0045 | -0.0083 | -0.0086 | 0.1444 | -0.0113 | 0.1437 | N |
| F2 | NBA_points | M_BOXSHOCK | 3,803 | 0.2492 | 0.2512 | -0.0020 | -0.0036 | -0.0037 | 0.1444 | -0.0041 | 0.1376 | N |
| F2 | NBA_points | M_CROSSBOOK | 3,803 | 0.2492 | 0.2506 | -0.0014 | -0.0025 | -0.0024 | 0.1376 | -0.0028 | 0.1376 | N |
| F2 | NBA_rebounds | M_BOXSHOCK | 1,594 | 0.2399 | 0.2439 | -0.0040 | -0.0076 | -0.0074 | 0.1376 | -0.0091 | 0.1376 | N |
| F2 | NBA_rebounds | M_CROSSBOOK | 1,594 | 0.2399 | 0.2454 | -0.0055 | -0.0087 | -0.0084 | 0.0426 | -0.0120 | 0.0426 | N |
| F2 | NBA_threes | M_BOXSHOCK | 887 | 0.2404 | 0.2485 | -0.0081 | -0.0155 | -0.0152 | 0.1444 | -0.0231 | 0.1376 | N |
| F2 | NBA_threes | M_CROSSBOOK | 887 | 0.2404 | 0.2450 | -0.0046 | -0.0104 | -0.0095 | 0.2896 | -0.0186 | 0.1376 | N |
| F2 | NFL_reception_yds | M_BOXSHOCK | 4,372 | 0.2547 | 0.2558 | -0.0011 | -0.0053 | -0.0047 | 0.7069 | -0.0027 | 0.6879 | N |
| F2 | NFL_reception_yds | M_CROSSBOOK | 4,372 | 0.2547 | 0.2538 | +0.0009 | -0.0014 | -0.0010 | 0.6879 | +0.0018 | 0.6121 | N |
| F2 | NFL_receptions | M_BOXSHOCK | 648 | 0.2465 | 0.2536 | -0.0071 | -0.0208 | -0.0261 | 0.6121 | -0.0159 | 0.5807 | N |
| F2 | NFL_receptions | M_CROSSBOOK | 648 | 0.2465 | 0.2607 | -0.0142 | -0.0224 | -0.0207 | 0.0426 | -0.0305 | 0.0426 | N |
| F2 | NFL_rush_yds | M_BOXSHOCK | 1,445 | 0.2562 | 0.2655 | -0.0093 | -0.0182 | -0.0193 | 0.2260 | -0.0207 | 0.1490 | N |
| F2 | NFL_rush_yds | M_CROSSBOOK | 1,445 | 0.2562 | 0.2569 | -0.0007 | -0.0039 | -0.0042 | 0.7259 | -0.0015 | 0.7069 | N |
| F2 | NHL_shots_on_goal | M_BOXSHOCK | 143 | 0.2190 | 0.2289 | -0.0099 | -0.0465 | -0.0461 | 0.7069 | -0.0401 | 0.6121 | N |
| F2 | NHL_shots_on_goal | M_CROSSBOOK | 143 | 0.2190 | 0.2327 | -0.0137 | -0.0344 | -0.0334 | 0.3240 | -0.0315 | 0.3240 | N |

Formal candidate tests: 64; passes: 0; BH q<=0.05 cells: 6 (all 6 are significant degradations). Brier point estimates positive on 4 of 32 cells; best cell F1 NFL_receptions M_CROSSBOOK logloss improvement +0.0056 (BH q 0.726, game CI lo -0.0246, date CI lo -0.0249) - not significant. Candidates are strictly walk-forward lagged box/PBP/DuckDB-derived features and are not used in F3 where those features are unavailable.

## F3 real-ask fee-adjusted ROI cells (real Kalshi asks, exact ceil fee)
| family | model | n bets | hits | hit rate | avg ask | stake $ | PnL $ | ROI | game CI lo | date CI lo | BH q | pass |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| NBA_assists | U_GBDT | 11 | 11 | 1.000 | 0.5736 | 6.31 | 4.47 | +0.7084 | 0.6483 | 0.6566 | 0.0100 | N |
| NBA_assists | M_GBDT | 12 | 10 | 0.833 | 0.6042 | 7.25 | 2.51 | +0.3462 | -0.0670 | -0.1469 | 0.2462 | N |
| NBA_assists | M_OFFSET | 3 | 3 | 1.000 | 0.5900 | 1.77 | 1.17 | +0.6610 | 0.6610 | 0.6610 | 0.0100 | N |
| NBA_points | U_GBDT | 5 | 1 | 0.200 | 0.5780 | 2.89 | -1.99 | -0.6886 | -1.0353 | -1.0353 | 0.9621 | N |
| NBA_points | M_GBDT | 2 | 1 | 0.500 | 0.5200 | 1.04 | -0.08 | -0.0769 | -1.0392 | -1.0392 | 0.9248 | N |
| NBA_points | M_OFFSET | 3 | 2 | 0.667 | 0.5233 | 1.57 | 0.37 | +0.2357 | -1.0392 | -1.0392 | 0.7335 | N |
| NBA_rebounds | U_GBDT | 221 | 120 | 0.543 | 0.5457 | 120.61 | -5.03 | -0.0417 | -0.1558 | -0.1484 | 0.9248 | N |
| NBA_rebounds | M_GBDT | 256 | 136 | 0.531 | 0.5354 | 137.07 | -6.19 | -0.0452 | -0.1531 | -0.1434 | 0.9248 | N |
| NBA_rebounds | M_OFFSET | 152 | 95 | 0.625 | 0.6284 | 95.52 | -3.56 | -0.0373 | -0.1587 | -0.1453 | 0.9248 | N |
| NBA_threes | U_GBDT | 25 | 15 | 0.600 | 0.5768 | 14.42 | 0.08 | +0.0055 | -0.3226 | -0.3146 | 0.9248 | N |

Rule: p_model >= ask + 0.01, ask 35-70c, spread <= 0.05, fee = ceil(7*p*(1-p))/100 per contract, stake = ask per contract. Eligible cells (n>=50): 3 - NBA_rebounds/M_GBDT ROI -0.0452 (stake $137.07, P&L $-6.19); NBA_rebounds/M_OFFSET ROI -0.0373 (stake $95.52, P&L $-3.56); NBA_rebounds/U_GBDT ROI -0.0417 (stake $120.61, P&L $-5.03). ROI gate passes: 0. Cells below 50 bets are descriptive only and cannot support an edge claim. No ROI claim is made from zero-vig synthetic rows and no maker-ROI claim is made (fill-conditional maker simulator not invoked).

## Verdict logic & limitations
- Dual-baseline predictive passes (both cluster CI lower bounds >0, BH q<=0.05 and Holm<=0.05 vs B1_market_close in F1/F2 AND Kalshi mid in F3): **0** of 184 formal score tests.
- Candidate paired passes vs base M_GBDT: **0** of 64.
- F3 real-ask ROI passes (n>=50, ROI>0, both cluster CI lower bounds >0, BH q<=0.05): **0** of 10 cells (3 eligible, all with ROI<0).
- EDGE requires beating BOTH baselines on Brier or log-loss with clustered CIs, BH q<=0.05, AND fee-adjusted taker ROI > 0 with CI lower bounds > 0 and >=50 bets: **0**. Verdict = **NO EDGE**.
- DEPLOYABLE FIX requires a significant predictive/calibration/risk improvement under the same dual-baseline and multiplicity rules without a profitable-ROI claim: **0** qualifying cells, so no DEPLOYABLE FIX either.
- INCONCLUSIVE coverage (not substituted): CFB absent; NFL F3 no settled outcomes; NCAAB no historical alt-ladder training; F3 NHL points 14 ET dates (<15); NHL points lacks 2024-25 for F2 and F1 one-class train; game spread/total families lack a verified historical walk-forward panel; NBA/NHL spread/total and game markets have no served model_p.
- Guardrails honored: odds_hist.db opened read-only via `?mode=ro`; no translated_main_fair synthetic rows in any score or ROI cell; ET slate-date joins (UTC -> America/New_York) everywhere; F3 coverage gate 15+ dates / 23k+ legs verified (20 dates / 26,853 legs); DNP/scalar settlements excluded upstream; exact ceil fee; no bets/RFQs/live APIs/secrets; no DB writes; no git commit/push; heavy fitting and bootstrap offloaded to Agent37 Tier 2 sandboxes.

## Artifacts
- Report: `research/freebuff_runs/fbq787_ml_line_consistent_monotone_alt_ladder.md`
- Metrics: `research/freebuff_runs/fbq787_ml_line_consistent_monotone_alt_ladder.json` (canonical score/ROI rows plus appended derived sections: `model_slope_audit`, `candidate_paired_tests`, `served_f3_hit_rates`, `verdict_detail`)
- OOS predictions: `research/freebuff_runs/fbq787_ml_line_consistent_monotone_alt_ladder_preds.csv` (164,970 rows; columns: p_model, p_market, p_b1, kalshi_mid, ask, outcome, date, gid, fold, model, family, ladder_id, line, sport_name, ticker)
- Script: `research/freebuff_runs/fbq787_ml_line_consistent_monotone_alt_ladder.py` (canonical Agent37 fixed-split runner)
- Work caches: `research/freebuff_runs/fbq787_work/` (hist_panel.parquet, f3_panel.parquet, served_slope_audit.csv/json, cand_slope.json, builders, fbq787_cand_slope_job.py)
- Superseded exports preserved as `_legacy.py/_legacy.json/_legacy.csv` (earlier run whose metrics JSON was overwritten; not numerically interchangeable with the canonical panel).

## Independent Agent37 reproducibility pass (canonical check)

**Strongest counterargument first:** forcing the market slope cannot establish an edge; the candidate has to add rung-specific information beyond the real-vig book and Kalshi mid. In the independent fixed-split rerun, the market-offset model did not beat the Kalshi-mid baseline on any eligible F3 NBA family, the paired candidate tests added no significant value beyond the base monotone model, and no predictive or real-ask ROI cell passed the dual-baseline gate.

- **Execution/data:** Heavy fitting and clustered resampling ran on Agent37 Tier 2 sandboxes (8 GiB; sandboxes deleted after outputs downloaded). The canonical pass read only the prebuilt `fbq787_work/hist_panel.parquet` and `f3_panel.parquet`; the derived slope/paired-candidate job (`fbq787_work/fbq787_cand_slope_job.py`) read only the canonical OOS panel. No SQLite was opened in either pass. Historical panel: 47,642 rungs across 2023-24 (22,773), 2024-25 (10,907), and 2025-26 (13,962). F3 multi-rung panel: 26,853 settled tickers across 20 ET quote dates; the 15-date/23k-leg gate passes. UTC `snapshot_ts_utc` was converted to `America/New_York` before ET date grouping. The fixed F1/F2 season masks exclude Nov 28-29 as enforced in the panel builders.
- **Independent model set:** unconstrained GBDT, monotone GBDT, half-weight market-logit residual offset with decreasing isotonic ladder projection, plus two separately evaluated OOS candidates: cross-book dispersion and lagged box/PBP role shock. F1/F2 used real-vig consensus fair as B1 baseline; F3 used the real Kalshi mid. 500-replicate game/date cluster bootstrap, BH and Holm across tested score cells; 184 eligible score cells, 64 paired candidate tests, and 10 F3 ROI cells.
- **Dual-baseline check:** 0 score cells pass both clustered-CI and multiplicity requirements; 0 paired candidate tests pass; 0 real-ask ROI cells pass. F3 M_OFFSET Brier (model vs Kalshi mid): NBA assists 0.13460 vs 0.12594 (improvement -0.00866, BH q 0.0144); points 0.15626 vs 0.14540 (-0.01086); rebounds 0.15017 vs 0.13365 (-0.01651); threes 0.13840 vs 0.13313 (-0.00526). These are significant degradations, not favorable tests. The single score cell whose both clustered CI lower bounds are positive was F2 NBA rebounds M_OFFSET (+0.0033 vs B1, game CI lo +0.0011, date CI lo +0.0005) but it misses multiplicity (BH q 0.0580, Holm p 1.0), so it is not a pass.
- **Real-ask check:** exact per-contract fee `ceil(7*p*(1-p))/100`, asks 35-70c, spread <=5c. Largest eligible cell was NBA rebounds M_GBDT: 256 contracts, $137.07 stake, -$6.19 P&L (-4.52% ROI); M_OFFSET had 152 contracts, $95.52 stake, -$3.56 P&L (-3.73%); U_GBDT 221 contracts, $120.61 stake, -$5.03 P&L (-4.17%). Small positive cells were below 50 contracts. No maker ROI was claimed, so the fill-conditional maker simulator was not invoked to support a claim.
- **Family gaps remain inconclusive:** CFB absent; NFL F3 has no settled outcomes; NCAAB has no prior-season historical ladder fit; NHL F3 has 14 ET dates and is excluded; NHL points lacks the required 2024-25 training season for F2; game spread/total families lack a verified historical walk-forward panel. These gaps were not substituted with another sport or season.
- **Artifact state:** this report presents the canonical Agent37 pass throughout - every OOS, slope, candidate and ROI table above is generated directly from the canonical metrics JSON, the canonical `_preds.csv`, `fbq787_work/cand_slope.json` and `fbq787_work/served_slope_audit.json`. The earlier orphaned run tables were replaced by this rebuild; those prior exports remain only as `_legacy.*` files. The five-point FBQ-787 entry already present in `MASTER_FINDINGS.md` is consistent on verdict and coverage and was left untouched because that tracked file already had unrelated uncommitted edits.

**Verified disposition:** **NO EDGE**. The independent pass confirms the key dual-baseline and real-ask gates fail; it does not support a DEPLOYABLE FIX or ROI claim.
