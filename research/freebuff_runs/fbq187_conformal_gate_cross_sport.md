# FBQ-187 — Cross-sport GH-008 Venn-Abers conformal gate

**Verdict: NO EDGE**

## Executive result
No new EDGE or DEPLOYABLE FIX passed the replicated clustered-CI and multiplicity criteria. The available full-season chronological results use book-derived price proxies, not executable Kalshi asks.
Taker gate accepted 8 cell/method/fold combinations across NBA; NHL and NFL had no accepted rows. Best point estimate: NBA 3PT NO p_0.95_1.00 low_cv CVAP F2, 27 accepted, ROI +0.23%, date CI [-0.0850, 0.0415], game CI [-0.0757, 0.0415]. F1 counterpart: ROI -0.0171; date CI [-0.0688, 0.0251].

## Verified coverage and omissions
| Sport | Rows | Stats in panel | Seasons | Price source |
|---|---:|---|---|---|
| NHL | 14193 | Points, SOG | 2023-24, 2024-25, 2025-26, 2026-27 | inverse book decimal odds proxy |
| NFL | 38752 | Rec, RecYds, RushYds | 2023, 2024, 2025 | inverse best book decimal odds proxy |
| NBA | 408009 | 3PT, PTS | 2023-24, 2024-25, 2025-26 | p_implied_yes/no_k proxy |

- NHL contracts: Points and SOG only; Goals are absent from this contract panel.
- NFL contracts: Receptions, Receiving Yards, Rushing Yards only; Passing Yards are absent.
- NFL contract season panel ends in season 2025; no 2026 NFL real-price panel is available.
- NBA base panel ends in 2025-26; F3 is not available for NBA.
- NHL alone has F3 2026-27 YTD; the local panel ends 2026-10-20.
- No Kalshi ask panel was supplied for these historical folds. Price proxies are book-derived and are not executable asks.
- A Dec 1-16 2026 NBA/NHL real-Kalshi-ask panel exists, but its stored f_p_model score has no verified mapping to the primary training scores; the zero-refit gate was not transferred. No NFL rows are present.
- odds_hist.db schema was inspected read-only; it contains book prop lines and no player_goals, player_pass_yds, or NFL 2026-season contract observations.

## Secondary forward real-ask inventory (not scored)
- This is a zero-refit execution sanity inventory only; no test outcomes were used to refit a calibrator.
- Verified file: `fs_parlay_forward_legs.parquet`; dates 2026-12-01..2026-12-16; 7770 NBA/NHL/NFL rows; price source(s): kalshi_ask.
- NBA: 7280 rows (2026-12-01..2026-12-16), 134 missing stored model scores; markets: rebounds, threes, points, assists, steals, blocks, steals_blocks.
- NHL: 490 rows (2026-12-01..2026-12-15), 123 missing stored model scores; markets: points, goals, assists, total, spread, moneyline.
- 124 rows share same sport/game/player/market/line across sides and would need canonical-side de-duplication.
- Not scored: No verified score mapping from forward f_p_model to the primary training scores (NBA prior_hit_yes/no_k; NHL/NFL no-vig market_p). The conformal maps are therefore not transferred to this secondary panel; no fit or outcome-based refit was done.

## Method
- Cell calibration is stratified by sport, stat, chosen side, p_ask price band, and (NBA only) training-median CV group.
- The chronological calibration slice is the latest 30% of each training cell; isotonic fit and CVAP cross-fitting never use test rows.
- The operational GH-008 IVAP/CVAP implementations are reused: inductive isotonic calibration, 5-fold cross-fitted isotonic CVAP, then a 90% absolute-residual lower bound.
- Fee scenarios use the specified exact cent rounding: taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`, and zero-fee stress. Gate is `p_low > p_ask + fee`.
- ROI is net profit divided by dollars staked using one $1-payout contract per unique line. Date- and game-clustered percentile CIs use 1,000 replicates.
- The chosen-side construction retains only the market-favored side per line; identical YES/NO line representations are deduplicated.
- BH and Holm corrections span gate ROI and tail-Brier tests across folds, cells, calibrators, fees, and cluster types.

## Walk-forward cells (taker fee)
| Sport | Fold | Stat | Side | Price band | CV group | n train/test | IVAP accepted / ROI | IVAP date CI | IVAP game CI | CVAP accepted / ROI | CVAP date CI | CVAP game CI |
|---|---|---|---|---|---|---:|---:|---|---|---:|---|---|
| NHL | F1 | Points | OVER | p_0.50_0.80 | all | 712/623 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NHL | F1 | Points | UNDER | p_0.50_0.80 | all | 1007/863 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NHL | F1 | SOG | OVER | p_0.50_0.80 | all | 1007/841 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NHL | F1 | SOG | UNDER | p_0.50_0.80 | all | 738/668 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NHL | F2 | Points | OVER | p_0.50_0.80 | all | 1335/617 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NHL | F2 | Points | UNDER | p_0.50_0.80 | all | 1870/934 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NHL | F2 | SOG | OVER | p_0.50_0.80 | all | 1848/806 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NHL | F2 | SOG | UNDER | p_0.50_0.80 | all | 1406/703 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NHL | F3 | Points | OVER | p_0.50_0.80 | all | 1952/634 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NHL | F3 | Points | UNDER | p_0.50_0.80 | all | 2804/1467 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NHL | F3 | Points | UNDER | p_0.80_0.90 | all | 216/139 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NHL | F3 | SOG | OVER | p_0.50_0.80 | all | 2654/868 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NHL | F3 | SOG | UNDER | p_0.50_0.80 | all | 2109/1035 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NFL | F1 | RecYds | OVER | p_0.50_0.80 | all | 3774/4540 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NFL | F1 | RecYds | UNDER | p_0.50_0.80 | all | 1898/1502 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NFL | F1 | RecYds | UNDER | p_0.80_0.90 | all | 346/224 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NFL | F1 | Rec | OVER | p_0.50_0.80 | all | 1147/1406 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NFL | F1 | Rec | UNDER | p_0.50_0.80 | all | 1373/1708 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NFL | F1 | Rec | UNDER | p_0.80_0.90 | all | 333/157 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NFL | F1 | RushYds | OVER | p_0.50_0.80 | all | 1758/2098 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NFL | F1 | RushYds | UNDER | p_0.50_0.80 | all | 918/863 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NFL | F2 | RecYds | OVER | p_0.50_0.80 | all | 8314/5085 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NFL | F2 | RecYds | UNDER | p_0.50_0.80 | all | 3400/2363 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NFL | F2 | Rec | OVER | p_0.50_0.80 | all | 2553/1259 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NFL | F2 | Rec | UNDER | p_0.50_0.80 | all | 3081/1566 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NFL | F2 | RushYds | OVER | p_0.50_0.80 | all | 3856/2419 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NFL | F2 | RushYds | UNDER | p_0.50_0.80 | all | 1781/1194 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | PTS | NO | p_0.50_0.80 | high_cv | 12259/15371 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | PTS | NO | p_0.50_0.80 | low_cv | 14200/14414 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | PTS | NO | p_0.80_0.90 | high_cv | 6344/8061 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | PTS | NO | p_0.80_0.90 | low_cv | 6105/5945 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | PTS | NO | p_0.90_0.95 | high_cv | 2981/3766 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | PTS | NO | p_0.90_0.95 | low_cv | 2090/1645 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | PTS | NO | p_0.95_1.00 | high_cv | 1955/2054 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | PTS | NO | p_0.95_1.00 | low_cv | 1133/557 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | PTS | YES | p_0.50_0.80 | high_cv | 12067/15095 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | PTS | YES | p_0.50_0.80 | low_cv | 13656/13763 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | PTS | YES | p_0.80_0.90 | high_cv | 3812/4958 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | PTS | YES | p_0.80_0.90 | low_cv | 3200/2789 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | PTS | YES | p_0.90_0.95 | high_cv | 649/731 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | PTS | YES | p_0.90_0.95 | low_cv | 557/312 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | 3PT | NO | p_0.50_0.80 | high_cv | 1161/1288 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | 3PT | NO | p_0.50_0.80 | low_cv | 2186/2312 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | 3PT | NO | p_0.80_0.90 | high_cv | 1482/1692 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | 3PT | NO | p_0.80_0.90 | low_cv | 1994/2255 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | 3PT | NO | p_0.90_0.95 | high_cv | 1475/1651 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | 3PT | NO | p_0.90_0.95 | low_cv | 1812/1950 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | 3PT | NO | p_0.95_1.00 | high_cv | 16962/19481 | 182 / -0.0231 | [-0.0597, 0.0110] | [-0.0584, 0.0097] | 88 / 0.0021 | [-0.0386, 0.0377] | [-0.0423, 0.0375] |
| NBA | F1 | 3PT | NO | p_0.95_1.00 | low_cv | 15096/16115 | 537 / -0.0041 | [-0.0185, 0.0108] | [-0.0199, 0.0107] | 75 / -0.0171 | [-0.0688, 0.0251] | [-0.0730, 0.0250] |
| NBA | F1 | 3PT | YES | p_0.50_0.80 | high_cv | 822/1099 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | 3PT | YES | p_0.50_0.80 | low_cv | 1636/1827 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | 3PT | YES | p_0.80_0.90 | high_cv | 433/520 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | 3PT | YES | p_0.80_0.90 | low_cv | 1284/1485 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | 3PT | YES | p_0.90_0.95 | low_cv | 781/798 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F1 | 3PT | YES | p_0.95_1.00 | low_cv | 398/512 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | PTS | NO | p_0.50_0.80 | high_cv | 25690/12815 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | PTS | NO | p_0.50_0.80 | low_cv | 30554/16283 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | PTS | NO | p_0.80_0.90 | high_cv | 13500/6633 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | PTS | NO | p_0.80_0.90 | low_cv | 12955/7092 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | PTS | NO | p_0.90_0.95 | high_cv | 6412/3041 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | PTS | NO | p_0.90_0.95 | low_cv | 4070/1912 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | PTS | NO | p_0.95_1.00 | high_cv | 3842/1684 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | PTS | NO | p_0.95_1.00 | low_cv | 1857/622 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | PTS | YES | p_0.50_0.80 | high_cv | 25292/12588 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | PTS | YES | p_0.50_0.80 | low_cv | 29289/15782 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | PTS | YES | p_0.80_0.90 | high_cv | 8239/3856 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | PTS | YES | p_0.80_0.90 | low_cv | 6520/3223 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | PTS | YES | p_0.90_0.95 | high_cv | 1298/598 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | PTS | YES | p_0.90_0.95 | low_cv | 951/364 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | PTS | YES | p_0.95_1.00 | high_cv | 270/103 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | 3PT | NO | p_0.50_0.80 | high_cv | 2377/1083 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | 3PT | NO | p_0.50_0.80 | low_cv | 4570/2334 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | 3PT | NO | p_0.80_0.90 | high_cv | 3118/1472 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | 3PT | NO | p_0.80_0.90 | low_cv | 4305/2220 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | 3PT | NO | p_0.90_0.95 | high_cv | 3062/1397 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | 3PT | NO | p_0.90_0.95 | low_cv | 3826/1980 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | 3PT | NO | p_0.95_1.00 | high_cv | 35859/16528 | 122 / -0.0241 | [-0.0726, 0.0170] | [-0.0728, 0.0137] | 12 / -0.0464 | [-0.2218, 0.0415] | [-0.2219, 0.0414] |
| NBA | F2 | 3PT | NO | p_0.95_1.00 | low_cv | 31795/16650 | 190 / -0.0147 | [-0.0485, 0.0132] | [-0.0485, 0.0134] | 27 / 0.0023 | [-0.0850, 0.0415] | [-0.0757, 0.0415] |
| NBA | F2 | 3PT | YES | p_0.50_0.80 | high_cv | 1883/974 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | 3PT | YES | p_0.50_0.80 | low_cv | 3501/1778 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | 3PT | YES | p_0.80_0.90 | high_cv | 914/358 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | 3PT | YES | p_0.80_0.90 | low_cv | 2808/1503 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | 3PT | YES | p_0.90_0.95 | low_cv | 1585/818 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |
| NBA | F2 | 3PT | YES | p_0.95_1.00 | low_cv | 913/380 | 0 / n/a | n/a | n/a | 0 / n/a | n/a | n/a |

## Calibration and fee sensitivities
| Sport | Fold | Stat | Side | Price band | CV group | Method | n test | Brier | ECE | Maker accepted / ROI | Zero-fee accepted / ROI |
|---|---|---|---|---|---|---|---:|---:|---:|---:|---:|
| NHL | F1 | Points | OVER | p_0.50_0.80 | all | IVAP | 623 | 0.2469 | 0.0294 | 0 / n/a | 0 / n/a |
| NHL | F1 | Points | OVER | p_0.50_0.80 | all | CVAP | 623 | 0.2477 | 0.0298 | 0 / n/a | 0 / n/a |
| NHL | F1 | Points | UNDER | p_0.50_0.80 | all | IVAP | 863 | 0.2501 | 0.0787 | 0 / n/a | 0 / n/a |
| NHL | F1 | Points | UNDER | p_0.50_0.80 | all | CVAP | 863 | 0.2434 | 0.0409 | 0 / n/a | 0 / n/a |
| NHL | F1 | SOG | OVER | p_0.50_0.80 | all | IVAP | 841 | 0.2507 | 0.0252 | 0 / n/a | 0 / n/a |
| NHL | F1 | SOG | OVER | p_0.50_0.80 | all | CVAP | 841 | 0.2481 | 0.0158 | 0 / n/a | 0 / n/a |
| NHL | F1 | SOG | UNDER | p_0.50_0.80 | all | IVAP | 668 | 0.2449 | 0.0528 | 0 / n/a | 0 / n/a |
| NHL | F1 | SOG | UNDER | p_0.50_0.80 | all | CVAP | 668 | 0.2423 | 0.0258 | 0 / n/a | 0 / n/a |
| NHL | F2 | Points | OVER | p_0.50_0.80 | all | IVAP | 617 | 0.2531 | 0.0640 | 0 / n/a | 0 / n/a |
| NHL | F2 | Points | OVER | p_0.50_0.80 | all | CVAP | 617 | 0.2555 | 0.0839 | 0 / n/a | 0 / n/a |
| NHL | F2 | Points | UNDER | p_0.50_0.80 | all | IVAP | 934 | 0.2263 | 0.0160 | 0 / n/a | 0 / n/a |
| NHL | F2 | Points | UNDER | p_0.50_0.80 | all | CVAP | 934 | 0.2299 | 0.0491 | 0 / n/a | 0 / n/a |
| NHL | F2 | SOG | OVER | p_0.50_0.80 | all | IVAP | 806 | 0.2453 | 0.0181 | 0 / n/a | 0 / n/a |
| NHL | F2 | SOG | OVER | p_0.50_0.80 | all | CVAP | 806 | 0.2468 | 0.0020 | 0 / n/a | 0 / n/a |
| NHL | F2 | SOG | UNDER | p_0.50_0.80 | all | IVAP | 703 | 0.2397 | 0.0207 | 0 / n/a | 0 / n/a |
| NHL | F2 | SOG | UNDER | p_0.50_0.80 | all | CVAP | 703 | 0.2408 | 0.0221 | 0 / n/a | 0 / n/a |
| NHL | F3 | Points | OVER | p_0.50_0.80 | all | IVAP | 634 | 0.2360 | 0.0382 | 0 / n/a | 0 / n/a |
| NHL | F3 | Points | OVER | p_0.50_0.80 | all | CVAP | 634 | 0.2376 | 0.0484 | 0 / n/a | 0 / n/a |
| NHL | F3 | Points | UNDER | p_0.50_0.80 | all | IVAP | 1467 | 0.2264 | 0.0196 | 0 / n/a | 0 / n/a |
| NHL | F3 | Points | UNDER | p_0.50_0.80 | all | CVAP | 1467 | 0.2264 | 0.0441 | 0 / n/a | 0 / n/a |
| NHL | F3 | Points | UNDER | p_0.80_0.90 | all | IVAP | 139 | 0.1332 | 0.0557 | 0 / n/a | 0 / n/a |
| NHL | F3 | Points | UNDER | p_0.80_0.90 | all | CVAP | 139 | 0.1275 | 0.0562 | 0 / n/a | 0 / n/a |
| NHL | F3 | SOG | OVER | p_0.50_0.80 | all | IVAP | 868 | 0.2483 | 0.0272 | 0 / n/a | 0 / n/a |
| NHL | F3 | SOG | OVER | p_0.50_0.80 | all | CVAP | 868 | 0.2484 | 0.0262 | 0 / n/a | 0 / n/a |
| NHL | F3 | SOG | UNDER | p_0.50_0.80 | all | IVAP | 1035 | 0.2436 | 0.0177 | 0 / n/a | 0 / n/a |
| NHL | F3 | SOG | UNDER | p_0.50_0.80 | all | CVAP | 1035 | 0.2435 | 0.0067 | 0 / n/a | 0 / n/a |
| NFL | F1 | RecYds | OVER | p_0.50_0.80 | all | IVAP | 4540 | 0.2497 | 0.0226 | 0 / n/a | 0 / n/a |
| NFL | F1 | RecYds | OVER | p_0.50_0.80 | all | CVAP | 4540 | 0.2497 | 0.0157 | 0 / n/a | 0 / n/a |
| NFL | F1 | RecYds | UNDER | p_0.50_0.80 | all | IVAP | 1502 | 0.2446 | 0.0148 | 0 / n/a | 0 / n/a |
| NFL | F1 | RecYds | UNDER | p_0.50_0.80 | all | CVAP | 1502 | 0.2444 | 0.0124 | 0 / n/a | 0 / n/a |
| NFL | F1 | RecYds | UNDER | p_0.80_0.90 | all | IVAP | 224 | 0.2295 | 0.1333 | 0 / n/a | 0 / n/a |
| NFL | F1 | RecYds | UNDER | p_0.80_0.90 | all | CVAP | 224 | 0.2119 | 0.0222 | 0 / n/a | 0 / n/a |
| NFL | F1 | Rec | OVER | p_0.50_0.80 | all | IVAP | 1406 | 0.2383 | 0.0263 | 0 / n/a | 0 / n/a |
| NFL | F1 | Rec | OVER | p_0.50_0.80 | all | CVAP | 1406 | 0.2356 | 0.0210 | 0 / n/a | 0 / n/a |
| NFL | F1 | Rec | UNDER | p_0.50_0.80 | all | IVAP | 1708 | 0.2330 | 0.0455 | 0 / n/a | 0 / n/a |
| NFL | F1 | Rec | UNDER | p_0.50_0.80 | all | CVAP | 1708 | 0.2349 | 0.0630 | 0 / n/a | 0 / n/a |
| NFL | F1 | Rec | UNDER | p_0.80_0.90 | all | IVAP | 157 | 0.2173 | 0.0349 | 0 / n/a | 0 / n/a |
| NFL | F1 | Rec | UNDER | p_0.80_0.90 | all | CVAP | 157 | 0.2307 | 0.1005 | 0 / n/a | 0 / n/a |
| NFL | F1 | RushYds | OVER | p_0.50_0.80 | all | IVAP | 2098 | 0.2502 | 0.0288 | 0 / n/a | 0 / n/a |
| NFL | F1 | RushYds | OVER | p_0.50_0.80 | all | CVAP | 2098 | 0.2493 | 0.0221 | 0 / n/a | 0 / n/a |
| NFL | F1 | RushYds | UNDER | p_0.50_0.80 | all | IVAP | 863 | 0.2425 | 0.0316 | 0 / n/a | 0 / n/a |
| NFL | F1 | RushYds | UNDER | p_0.50_0.80 | all | CVAP | 863 | 0.2440 | 0.0169 | 0 / n/a | 0 / n/a |
| NFL | F2 | RecYds | OVER | p_0.50_0.80 | all | IVAP | 5085 | 0.2508 | 0.0359 | 0 / n/a | 0 / n/a |
| NFL | F2 | RecYds | OVER | p_0.50_0.80 | all | CVAP | 5085 | 0.2504 | 0.0291 | 0 / n/a | 0 / n/a |
| NFL | F2 | RecYds | UNDER | p_0.50_0.80 | all | IVAP | 2363 | 0.2526 | 0.0364 | 0 / n/a | 0 / n/a |
| NFL | F2 | RecYds | UNDER | p_0.50_0.80 | all | CVAP | 2363 | 0.2477 | 0.0275 | 0 / n/a | 0 / n/a |
| NFL | F2 | Rec | OVER | p_0.50_0.80 | all | IVAP | 1259 | 0.2455 | 0.0136 | 0 / n/a | 0 / n/a |
| NFL | F2 | Rec | OVER | p_0.50_0.80 | all | CVAP | 1259 | 0.2456 | 0.0069 | 0 / n/a | 0 / n/a |
| NFL | F2 | Rec | UNDER | p_0.50_0.80 | all | IVAP | 1566 | 0.2398 | 0.0427 | 0 / n/a | 0 / n/a |
| NFL | F2 | Rec | UNDER | p_0.50_0.80 | all | CVAP | 1566 | 0.2380 | 0.0364 | 0 / n/a | 0 / n/a |
| NFL | F2 | RushYds | OVER | p_0.50_0.80 | all | IVAP | 2419 | 0.2500 | 0.0074 | 0 / n/a | 0 / n/a |
| NFL | F2 | RushYds | OVER | p_0.50_0.80 | all | CVAP | 2419 | 0.2500 | 0.0016 | 0 / n/a | 0 / n/a |
| NFL | F2 | RushYds | UNDER | p_0.50_0.80 | all | IVAP | 1194 | 0.2514 | 0.0300 | 0 / n/a | 0 / n/a |
| NFL | F2 | RushYds | UNDER | p_0.50_0.80 | all | CVAP | 1194 | 0.2489 | 0.0191 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | NO | p_0.50_0.80 | high_cv | IVAP | 15371 | 0.2147 | 0.0090 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | NO | p_0.50_0.80 | high_cv | CVAP | 15371 | 0.2184 | 0.0583 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | NO | p_0.50_0.80 | low_cv | IVAP | 14414 | 0.2188 | 0.0110 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | NO | p_0.50_0.80 | low_cv | CVAP | 14414 | 0.2245 | 0.0490 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | NO | p_0.80_0.90 | high_cv | IVAP | 8061 | 0.1329 | 0.0025 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | NO | p_0.80_0.90 | high_cv | CVAP | 8061 | 0.1378 | 0.0447 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | NO | p_0.80_0.90 | low_cv | IVAP | 5945 | 0.1384 | 0.0140 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | NO | p_0.80_0.90 | low_cv | CVAP | 5945 | 0.1429 | 0.0396 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | NO | p_0.90_0.95 | high_cv | IVAP | 3766 | 0.0967 | 0.0057 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | NO | p_0.90_0.95 | high_cv | CVAP | 3766 | 0.0966 | 0.0057 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | NO | p_0.90_0.95 | low_cv | IVAP | 1645 | 0.1098 | 0.0115 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | NO | p_0.90_0.95 | low_cv | CVAP | 1645 | 0.1117 | 0.0263 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | NO | p_0.95_1.00 | high_cv | IVAP | 2054 | 0.0661 | 0.0073 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | NO | p_0.95_1.00 | high_cv | CVAP | 2054 | 0.0661 | 0.0079 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | NO | p_0.95_1.00 | low_cv | IVAP | 557 | 0.0801 | 0.0264 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | NO | p_0.95_1.00 | low_cv | CVAP | 557 | 0.0809 | 0.0350 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | YES | p_0.50_0.80 | high_cv | IVAP | 15095 | 0.2149 | 0.0073 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | YES | p_0.50_0.80 | high_cv | CVAP | 15095 | 0.2370 | 0.1013 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | YES | p_0.50_0.80 | low_cv | IVAP | 13763 | 0.2220 | 0.0143 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | YES | p_0.50_0.80 | low_cv | CVAP | 13763 | 0.2287 | 0.0625 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | YES | p_0.80_0.90 | high_cv | IVAP | 4958 | 0.1273 | 0.0303 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | YES | p_0.80_0.90 | high_cv | CVAP | 4958 | 0.1338 | 0.0656 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | YES | p_0.80_0.90 | low_cv | IVAP | 2789 | 0.1405 | 0.0196 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | YES | p_0.80_0.90 | low_cv | CVAP | 2789 | 0.1407 | 0.0173 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | YES | p_0.90_0.95 | high_cv | IVAP | 731 | 0.0933 | 0.0245 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | YES | p_0.90_0.95 | high_cv | CVAP | 731 | 0.0949 | 0.0554 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | YES | p_0.90_0.95 | low_cv | IVAP | 312 | 0.1062 | 0.0181 | 0 / n/a | 0 / n/a |
| NBA | F1 | PTS | YES | p_0.90_0.95 | low_cv | CVAP | 312 | 0.1038 | 0.0188 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | NO | p_0.50_0.80 | high_cv | IVAP | 1288 | 0.1989 | 0.0288 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | NO | p_0.50_0.80 | high_cv | CVAP | 1288 | 0.1993 | 0.0357 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | NO | p_0.50_0.80 | low_cv | IVAP | 2312 | 0.1960 | 0.0220 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | NO | p_0.50_0.80 | low_cv | CVAP | 2312 | 0.1967 | 0.0417 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | NO | p_0.80_0.90 | high_cv | IVAP | 1692 | 0.1410 | 0.0336 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | NO | p_0.80_0.90 | high_cv | CVAP | 1692 | 0.1409 | 0.0310 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | NO | p_0.80_0.90 | low_cv | IVAP | 2255 | 0.1227 | 0.0060 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | NO | p_0.80_0.90 | low_cv | CVAP | 2255 | 0.1228 | 0.0084 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | NO | p_0.90_0.95 | high_cv | IVAP | 1651 | 0.0834 | 0.0085 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | NO | p_0.90_0.95 | high_cv | CVAP | 1651 | 0.0831 | 0.0005 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | NO | p_0.90_0.95 | low_cv | IVAP | 1950 | 0.0709 | 0.0052 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | NO | p_0.90_0.95 | low_cv | CVAP | 1950 | 0.0729 | 0.0289 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | NO | p_0.95_1.00 | high_cv | IVAP | 19481 | 0.0082 | 0.0004 | 182 / -0.0231 | 419 / -0.0096 |
| NBA | F1 | 3PT | NO | p_0.95_1.00 | high_cv | CVAP | 19481 | 0.0082 | 0.0005 | 88 / 0.0021 | 275 / -0.0150 |
| NBA | F1 | 3PT | NO | p_0.95_1.00 | low_cv | IVAP | 16115 | 0.0089 | 0.0000 | 537 / -0.0041 | 1387 / -0.0069 |
| NBA | F1 | 3PT | NO | p_0.95_1.00 | low_cv | CVAP | 16115 | 0.0089 | 0.0030 | 75 / -0.0171 | 276 / 0.0053 |
| NBA | F1 | 3PT | YES | p_0.50_0.80 | high_cv | IVAP | 1099 | 0.2070 | 0.0421 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | YES | p_0.50_0.80 | high_cv | CVAP | 1099 | 0.2113 | 0.0748 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | YES | p_0.50_0.80 | low_cv | IVAP | 1827 | 0.2132 | 0.0039 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | YES | p_0.50_0.80 | low_cv | CVAP | 1827 | 0.2138 | 0.0203 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | YES | p_0.80_0.90 | high_cv | IVAP | 520 | 0.1703 | 0.0217 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | YES | p_0.80_0.90 | high_cv | CVAP | 520 | 0.1731 | 0.0430 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | YES | p_0.80_0.90 | low_cv | IVAP | 1485 | 0.1386 | 0.0159 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | YES | p_0.80_0.90 | low_cv | CVAP | 1485 | 0.1388 | 0.0228 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | YES | p_0.90_0.95 | low_cv | IVAP | 798 | 0.0871 | 0.0265 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | YES | p_0.90_0.95 | low_cv | CVAP | 798 | 0.0880 | 0.0199 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | YES | p_0.95_1.00 | low_cv | IVAP | 512 | 0.0505 | 0.0215 | 0 / n/a | 0 / n/a |
| NBA | F1 | 3PT | YES | p_0.95_1.00 | low_cv | CVAP | 512 | 0.0504 | 0.0205 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | NO | p_0.50_0.80 | high_cv | IVAP | 12815 | 0.2135 | 0.0082 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | NO | p_0.50_0.80 | high_cv | CVAP | 12815 | 0.2144 | 0.0242 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | NO | p_0.50_0.80 | low_cv | IVAP | 16283 | 0.2137 | 0.0073 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | NO | p_0.50_0.80 | low_cv | CVAP | 16283 | 0.2303 | 0.0547 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | NO | p_0.80_0.90 | high_cv | IVAP | 6633 | 0.1312 | 0.0025 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | NO | p_0.80_0.90 | high_cv | CVAP | 6633 | 0.1311 | 0.0024 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | NO | p_0.80_0.90 | low_cv | IVAP | 7092 | 0.1318 | 0.0166 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | NO | p_0.80_0.90 | low_cv | CVAP | 7092 | 0.1325 | 0.0314 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | NO | p_0.90_0.95 | high_cv | IVAP | 3041 | 0.0957 | 0.0037 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | NO | p_0.90_0.95 | high_cv | CVAP | 3041 | 0.0959 | 0.0078 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | NO | p_0.90_0.95 | low_cv | IVAP | 1912 | 0.1071 | 0.0091 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | NO | p_0.90_0.95 | low_cv | CVAP | 1912 | 0.1081 | 0.0242 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | NO | p_0.95_1.00 | high_cv | IVAP | 1684 | 0.0671 | 0.0080 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | NO | p_0.95_1.00 | high_cv | CVAP | 1684 | 0.0672 | 0.0098 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | NO | p_0.95_1.00 | low_cv | IVAP | 622 | 0.0669 | 0.0460 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | NO | p_0.95_1.00 | low_cv | CVAP | 622 | 0.0677 | 0.0482 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | YES | p_0.50_0.80 | high_cv | IVAP | 12588 | 0.2155 | 0.0093 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | YES | p_0.50_0.80 | high_cv | CVAP | 12588 | 0.2382 | 0.1070 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | YES | p_0.50_0.80 | low_cv | IVAP | 15782 | 0.2189 | 0.0103 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | YES | p_0.50_0.80 | low_cv | CVAP | 15782 | 0.2245 | 0.0479 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | YES | p_0.80_0.90 | high_cv | IVAP | 3856 | 0.1208 | 0.0125 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | YES | p_0.80_0.90 | high_cv | CVAP | 3856 | 0.1259 | 0.0534 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | YES | p_0.80_0.90 | low_cv | IVAP | 3223 | 0.1427 | 0.0148 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | YES | p_0.80_0.90 | low_cv | CVAP | 3223 | 0.1467 | 0.0151 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | YES | p_0.90_0.95 | high_cv | IVAP | 598 | 0.0879 | 0.0391 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | YES | p_0.90_0.95 | high_cv | CVAP | 598 | 0.0986 | 0.0879 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | YES | p_0.90_0.95 | low_cv | IVAP | 364 | 0.0972 | 0.0393 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | YES | p_0.90_0.95 | low_cv | CVAP | 364 | 0.0926 | 0.0189 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | YES | p_0.95_1.00 | high_cv | IVAP | 103 | 0.0898 | 0.0875 | 0 / n/a | 0 / n/a |
| NBA | F2 | PTS | YES | p_0.95_1.00 | high_cv | CVAP | 103 | 0.1171 | 0.1727 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | NO | p_0.50_0.80 | high_cv | IVAP | 1083 | 0.1911 | 0.0194 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | NO | p_0.50_0.80 | high_cv | CVAP | 1083 | 0.1914 | 0.0047 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | NO | p_0.50_0.80 | low_cv | IVAP | 2334 | 0.2015 | 0.0088 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | NO | p_0.50_0.80 | low_cv | CVAP | 2334 | 0.2018 | 0.0129 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | NO | p_0.80_0.90 | high_cv | IVAP | 1472 | 0.1186 | 0.0139 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | NO | p_0.80_0.90 | high_cv | CVAP | 1472 | 0.1189 | 0.0230 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | NO | p_0.80_0.90 | low_cv | IVAP | 2220 | 0.1291 | 0.0067 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | NO | p_0.80_0.90 | low_cv | CVAP | 2220 | 0.1293 | 0.0041 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | NO | p_0.90_0.95 | high_cv | IVAP | 1397 | 0.0811 | 0.0152 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | NO | p_0.90_0.95 | high_cv | CVAP | 1397 | 0.0810 | 0.0124 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | NO | p_0.90_0.95 | low_cv | IVAP | 1980 | 0.0709 | 0.0047 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | NO | p_0.90_0.95 | low_cv | CVAP | 1980 | 0.0709 | 0.0039 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | NO | p_0.95_1.00 | high_cv | IVAP | 16528 | 0.0075 | 0.0012 | 122 / -0.0241 | 289 / -0.0096 |
| NBA | F2 | 3PT | NO | p_0.95_1.00 | high_cv | CVAP | 16528 | 0.0075 | 0.0026 | 12 / -0.0464 | 132 / -0.0175 |
| NBA | F2 | 3PT | NO | p_0.95_1.00 | low_cv | IVAP | 16650 | 0.0107 | 0.0009 | 190 / -0.0147 | 668 / -0.0192 |
| NBA | F2 | 3PT | NO | p_0.95_1.00 | low_cv | CVAP | 16650 | 0.0107 | 0.0005 | 27 / 0.0023 | 167 / -0.0040 |
| NBA | F2 | 3PT | YES | p_0.50_0.80 | high_cv | IVAP | 974 | 0.2258 | 0.0341 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | YES | p_0.50_0.80 | high_cv | CVAP | 974 | 0.2284 | 0.0525 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | YES | p_0.50_0.80 | low_cv | IVAP | 1778 | 0.2177 | 0.0323 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | YES | p_0.50_0.80 | low_cv | CVAP | 1778 | 0.2188 | 0.0407 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | YES | p_0.80_0.90 | high_cv | IVAP | 358 | 0.1880 | 0.0337 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | YES | p_0.80_0.90 | high_cv | CVAP | 358 | 0.1874 | 0.0223 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | YES | p_0.80_0.90 | low_cv | IVAP | 1503 | 0.1345 | 0.0199 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | YES | p_0.80_0.90 | low_cv | CVAP | 1503 | 0.1346 | 0.0211 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | YES | p_0.90_0.95 | low_cv | IVAP | 818 | 0.0927 | 0.0360 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | YES | p_0.90_0.95 | low_cv | CVAP | 818 | 0.0931 | 0.0178 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | YES | p_0.95_1.00 | low_cv | IVAP | 380 | 0.0477 | 0.0066 | 0 / n/a | 0 / n/a |
| NBA | F2 | 3PT | YES | p_0.95_1.00 | low_cv | CVAP | 380 | 0.0476 | 0.0064 | 0 / n/a | 0 / n/a |

## Tail calibration (p_ask ≥ 0.80)
| Sport | Fold | Stat | Side | CV group | Method | n | Brier raw → cal (Δ) | date-cluster Δ CI | game-cluster Δ CI | ECE raw → cal |
|---|---|---|---|---|---|---:|---:|---|---|---:|
| NBA | F1 | pts | NO | high_cv | CVAP | 13881 | 0.1209 → 0.1160 (-0.0049) | [-0.0065, -0.0034] | [-0.0063, -0.0036] | 0.0645 → 0.0255 |
| NBA | F1 | pts | NO | high_cv | IVAP | 13881 | 0.1209 → 0.1132 (-0.0077) | [-0.0093, -0.0062] | [-0.0092, -0.0064] | 0.0645 → 0.0041 |
| NBA | F1 | pts | NO | low_cv | CVAP | 8147 | 0.1368 → 0.1324 (-0.0044) | [-0.0062, -0.0028] | [-0.0060, -0.0029] | 0.0662 → 0.0366 |
| NBA | F1 | pts | NO | low_cv | IVAP | 8147 | 0.1368 → 0.1286 (-0.0081) | [-0.0103, -0.0057] | [-0.0102, -0.0060] | 0.0662 → 0.0143 |
| NBA | F1 | pts | YES | high_cv | CVAP | 5689 | 0.1511 → 0.1288 (-0.0223) | [-0.0287, -0.0167] | [-0.0275, -0.0174] | 0.1202 → 0.0643 |
| NBA | F1 | pts | YES | high_cv | IVAP | 5689 | 0.1511 → 0.1229 (-0.0282) | [-0.0350, -0.0221] | [-0.0343, -0.0226] | 0.1202 → 0.0295 |
| NBA | F1 | pts | YES | low_cv | CVAP | 3101 | 0.1424 → 0.1370 (-0.0054) | [-0.0082, -0.0028] | [-0.0085, -0.0023] | 0.0614 → 0.0175 |
| NBA | F1 | pts | YES | low_cv | IVAP | 3101 | 0.1424 → 0.1371 (-0.0053) | [-0.0083, -0.0022] | [-0.0085, -0.0022] | 0.0614 → 0.0194 |
| NBA | F1 | tpm | NO | high_cv | CVAP | 22824 | 0.0241 → 0.0234 (-0.0007) | [-0.0010, -0.0004] | [-0.0010, -0.0005] | 0.0069 → 0.0028 |
| NBA | F1 | tpm | NO | high_cv | IVAP | 22824 | 0.0241 → 0.0235 (-0.0007) | [-0.0009, -0.0005] | [-0.0009, -0.0005] | 0.0069 → 0.0031 |
| NBA | F1 | tpm | NO | low_cv | CVAP | 20320 | 0.0287 → 0.0277 (-0.0010) | [-0.0014, -0.0007] | [-0.0014, -0.0007] | 0.0122 → 0.0032 |
| NBA | F1 | tpm | NO | low_cv | IVAP | 20320 | 0.0287 → 0.0275 (-0.0012) | [-0.0015, -0.0009] | [-0.0015, -0.0009] | 0.0122 → 0.0007 |
| NBA | F1 | tpm | YES | high_cv | CVAP | 520 | 0.1886 → 0.1731 (-0.0155) | [-0.0234, -0.0083] | [-0.0221, -0.0089] | 0.0944 → 0.0430 |
| NBA | F1 | tpm | YES | high_cv | IVAP | 520 | 0.1886 → 0.1703 (-0.0183) | [-0.0289, -0.0078] | [-0.0269, -0.0089] | 0.0944 → 0.0217 |
| NBA | F1 | tpm | YES | low_cv | CVAP | 2795 | 0.1100 → 0.1081 (-0.0019) | [-0.0030, -0.0009] | [-0.0030, -0.0010] | 0.0355 → 0.0102 |
| NBA | F1 | tpm | YES | low_cv | IVAP | 2795 | 0.1100 → 0.1078 (-0.0022) | [-0.0035, -0.0011] | [-0.0034, -0.0011] | 0.0355 → 0.0130 |
| NFL | F1 | player_reception_yds | UNDER | all | CVAP | 224 | 0.2159 → 0.2119 (-0.0040) | [-0.0089, 0.0012] | [-0.0095, 0.0013] | 0.0629 → 0.0222 |
| NFL | F1 | player_reception_yds | UNDER | all | IVAP | 224 | 0.2159 → 0.2295 (0.0136) | [-0.0030, 0.0346] | [-0.0078, 0.0332] | 0.0629 → 0.1333 |
| NFL | F1 | player_receptions | UNDER | all | CVAP | 157 | 0.2283 → 0.2307 (0.0024) | [0.0006, 0.0042] | [0.0003, 0.0045] | 0.0879 → 0.1005 |
| NFL | F1 | player_receptions | UNDER | all | IVAP | 157 | 0.2283 → 0.2173 (-0.0110) | [-0.0232, 0.0018] | [-0.0245, 0.0026] | 0.0879 → 0.0349 |
| NBA | F2 | pts | NO | high_cv | CVAP | 11358 | 0.1188 → 0.1122 (-0.0067) | [-0.0083, -0.0051] | [-0.0082, -0.0050] | 0.0628 → 0.0050 |
| NBA | F2 | pts | NO | high_cv | IVAP | 11358 | 0.1188 → 0.1122 (-0.0067) | [-0.0083, -0.0050] | [-0.0084, -0.0050] | 0.0628 → 0.0036 |
| NBA | F2 | pts | NO | low_cv | CVAP | 9626 | 0.1319 → 0.1235 (-0.0084) | [-0.0104, -0.0065] | [-0.0107, -0.0063] | 0.0657 → 0.0306 |
| NBA | F2 | pts | NO | low_cv | IVAP | 9626 | 0.1319 → 0.1227 (-0.0092) | [-0.0113, -0.0072] | [-0.0113, -0.0070] | 0.0657 → 0.0166 |
| NBA | F2 | pts | YES | high_cv | CVAP | 4557 | 0.1452 → 0.1221 (-0.0231) | [-0.0289, -0.0179] | [-0.0287, -0.0181] | 0.1177 → 0.0570 |
| NBA | F2 | pts | YES | high_cv | IVAP | 4557 | 0.1452 → 0.1158 (-0.0294) | [-0.0355, -0.0232] | [-0.0355, -0.0234] | 0.1177 → 0.0177 |
| NBA | F2 | pts | YES | low_cv | CVAP | 3587 | 0.1430 → 0.1412 (-0.0018) | [-0.0040, 0.0008] | [-0.0042, 0.0006] | 0.0532 → 0.0155 |
| NBA | F2 | pts | YES | low_cv | IVAP | 3587 | 0.1430 → 0.1381 (-0.0049) | [-0.0077, -0.0021] | [-0.0078, -0.0022] | 0.0532 → 0.0171 |
| NBA | F2 | tpm | NO | high_cv | CVAP | 19397 | 0.0218 → 0.0213 (-0.0006) | [-0.0008, -0.0003] | [-0.0008, -0.0003] | 0.0066 → 0.0048 |
| NBA | F2 | tpm | NO | high_cv | IVAP | 19397 | 0.0218 → 0.0212 (-0.0006) | [-0.0009, -0.0004] | [-0.0008, -0.0004] | 0.0066 → 0.0032 |
| NBA | F2 | tpm | NO | low_cv | CVAP | 20850 | 0.0299 → 0.0290 (-0.0008) | [-0.0012, -0.0005] | [-0.0012, -0.0004] | 0.0107 → 0.0012 |
| NBA | F2 | tpm | NO | low_cv | IVAP | 20850 | 0.0299 → 0.0290 (-0.0009) | [-0.0012, -0.0005] | [-0.0013, -0.0005] | 0.0107 → 0.0010 |
| NBA | F2 | tpm | YES | high_cv | CVAP | 358 | 0.1997 → 0.1874 (-0.0124) | [-0.0222, -0.0022] | [-0.0234, -0.0011] | 0.0973 → 0.0223 |
| NBA | F2 | tpm | YES | high_cv | IVAP | 358 | 0.1997 → 0.1880 (-0.0117) | [-0.0215, -0.0024] | [-0.0217, -0.0014] | 0.0973 → 0.0337 |
| NBA | F2 | tpm | YES | low_cv | CVAP | 2701 | 0.1118 → 0.1097 (-0.0021) | [-0.0032, -0.0010] | [-0.0032, -0.0011] | 0.0332 → 0.0173 |
| NBA | F2 | tpm | YES | low_cv | IVAP | 2701 | 0.1118 → 0.1096 (-0.0022) | [-0.0034, -0.0011] | [-0.0034, -0.0011] | 0.0332 → 0.0191 |
| NHL | F3 | points | UNDER | all | CVAP | 139 | 0.1291 → 0.1275 (-0.0016) | [-0.0062, 0.0024] | [-0.0061, 0.0030] | 0.0573 → 0.0562 |
| NHL | F3 | points | UNDER | all | IVAP | 139 | 0.1291 → 0.1332 (0.0041) | [-0.0059, 0.0146] | [-0.0063, 0.0158] | 0.0573 → 0.0557 |

## Multiplicity and verdict gate
- Corrected test family size: 124 (gate ROI 48; tail Brier 76).
- Gate tests with BH q ≤ 0.05: 0; with Holm p ≤ 0.05: 0.
- Tail Brier tests with BH q ≤ 0.05: 62; with Holm p ≤ 0.05: 0.
- Replicated EDGE cells meeting taker-fee date and game CI lower-bound > 0 plus F1/F2 BH and Holm thresholds: 0.
- DEPLOYABLE FIX cells meeting F1/F2 tail-Brier clustered CI criterion: 0.
- Verdict: **NO EDGE**. Any apparent proxy ROI is insufficient for a Kalshi edge claim without actual Kalshi asks.

## Artifacts
- `fbq187_conformal_gate_cross_sport.py`
- `fbq187_conformal_gate_cross_sport.json`
- `fbq187_conformal_gate_cross_sport.md`
