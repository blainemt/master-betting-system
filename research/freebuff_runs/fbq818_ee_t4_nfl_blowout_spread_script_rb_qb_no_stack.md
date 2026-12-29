# FBQ-818: EE all-sport boosters T4 — NFL blowout spread plus losing-team RB rushing yards NO / winning-team QB passing yards NO

Research only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder touched, all new files inside `research/freebuff_runs/`, no SQLite opened (derived parquet/csv used), no paid feeds used, no maker-ROI claim. Generated: 2026-12-27T12:31:10.898219Z

**Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).

## 0. Strongest counterargument first

- **The required F3 Kalshi baseline for the yardage leg does not exist.** `quote_time_log` has 3,125,146 rows / 69,693 tickers / 544 snapshots / 22 ET dates, but NFL has only ['KXNFLGAME', 'KXNFLSPREAD', 'KXNFLTOTAL'] (game lines); no KXNFL player-prop series appears. `results.jsonl` has 31,540 lines with 0 NFL tickers. The Dec-2026 F3 book panel has 133 legs across only 7 ET dates (<15), and its 85-98c NO band count is 0 (max ask 0.7059). Dual-baseline EDGE/DEPLOYABLE FIX is structurally impossible without a Kalshi yardage mid/ask.
- **No historical real quote exists for QB passing yards NO.** `fs_parlay_legs.parquet` NFL NO markets are only player_rush_yds / player_reception_yds / player_receptions; `odds_hist.db` NFL prop_lines cover the same three markets. Historical F1/F2 can therefore test only the losing-team RB rushing NO stack; the winning-team QB passing NO stack is INCONCLUSIVE for F1/F2 and only descriptively available in the Dec-2026 close book panel.
- **The 85-98c booster band is nearly absent in the OOS RB stack cells.** In the test folds, underdog RB rush NO legs in |spread|>=7 games with ask in 0.85-0.98 number 0 (F1 test 2024-25) and 0 (F2 test 2025-26). Almost all band quotes come from 2023-24 training (and mostly non-blowout/favorite legs); the high-probability book ceiling already embeds the script.
- **No archived 2-leg combo quote exists for this stack.** `data/real_kalshi_combos.jsonl` has 394 KXNFL rows: 7 low-cost single KXNFLRECYDS NO tickets (0.1500-0.2100, none 85-98c) and 6 multi-leg KXMVECROSSCATEGORY RFQ receipts ([43, 29, 37, 34, 13, 45] legs). There is no quote for a blowout-spread + yardage-NO 2-leg stack, so combo ROI is INCONCLUSIVE per the SGP/RFQ guardrail.
- **Where the historical dependence baseline can be evaluated, the blowout script does not create consistent positive OOS lift.** F1 test blowout7 underdog-RB leg ROI is 10.60% (gid CI [-0.0710, 0.2870], p=0.1281) but it reverses in F2 test to -7.77% (gid CI [-0.2422, 0.1080], p=0.8170); neither survives BH q<=0.05. Joint blowout7 observed-minus-baseline deltas are small and non-significant (Section 4).

## 1. Data, guardrails and coverage

- **Historical NFL RB rush NO panel:** `fs_parlay_legs.parquet` NFL rows=82,076; translated_main_fair NFL rows=0 (used=0); player_rush_yds NO rows raw=10,105; dropped overround>0.1: 0; Nov 28-29 dropped: 58; dataset join match rate=1.0000; non-RB dropped=3,329; final RB rush NO legs=6,718 (main line alt_dist=0: 1,957); median vig=0.0676; max ask=0.8930. Seasons: 2023-24, 2024-25, 2025-26 only (no 2026-27 historical book legs).
- **Alternate spread ladder coverage:** Odds API `close_alts` `alternate_spreads` maps 752 / 778 events (2024-09-05..2026-12-14) to `nfl_games` game_id on ET slate date + team pair; lines -7.5 and -10.5 paired per book with two-way devig and overround <= 0.1. `close` `alternate_spreads` adds 22 / 22 Dec-2026 events. **No 2023-24 alternate ladder exists**, so the F1 prior-season dependence fit uses main-spread two-way odds from `nfl_games.csv`; F1 alt-ladder dependence baseline is INCONCLUSIVE rather than substituted.
- **Exact fee and ROI definition:** taker fee = ceil(0.07 * p * (1-p) * 100) / 100 = ceil(7 * p * (1-p)) / 100 dollars per $1 contract; fee-adjusted ROI = sum(hit - ask - fee)/sum(ask + fee), clustered bootstrap CIs on gid and ET date; blowup = loss share = 1 - hit.
- **F3 Dec-2026 book main two-way panel:** events=22, mapped=22, paired Over/Under rows raw=1926, groups after vig=186, matched week rows=182, position dropped=49, push excluded=0, final legs=133, games=22, ET dates=7, 85-98c band n=0, max ask=0.7059, median vig=0.0652, by market={'player_rush_yds': 89, 'player_pass_yds': 44}.
- **Global F3 audit:** quote_time_log rows=3,125,146, tickers=69,693, snapshots=544, ET dates=22, window=2026-12-03T06:18:05+00:00..2026-12-27T05:42:55+00:00; NFL series rows=147,262, series=['KXNFLGAME', 'KXNFLSPREAD', 'KXNFLTOTAL'], player-prop series=[]; KXNFLSPREAD over the F3 window={'rows': 27472, 'tickers': 458}; results.jsonl lines=31,540, settled=31,540, NFL tickers=0. Archived Kalshi receipts: lines=2,173, KXNFL rows=394, prefixes={'KXNFLRECYDS': 21, 'KXMVECROSSCATEGORY': 346, 'KXMVECROSSCATEGORY0': 27}, real single tickets with cost=7, single cost range=0.1500..0.2100, single band 85-98c=0, real combo receipts=6, combo sizes=[43, 29, 37, 34, 13, 45], 2-leg stack archived quotes=0.
- **Guardrails:** paid-feed snapshots not used; no SQLite opened; no maker-ROI claim; no same-player/naive independent pA*pB baseline used (prior-season Gaussian copula dependence model fitted on train seasons only); ET slate dates via America/New_York for Odds API commence times; Nov 28-29 excluded; all features strictly prior.

## 2. Definitions (strictly prior, pregame)

- **Blowout spread leg:** favorite covers a large pregame handicap. Primary historical ladder legs: favorite covers alternate line -7.5 or -10.5 from `close_alts` `alternate_spreads` (two-way devig consensus fair = median across books; real ask = min book implied cost across books; overround <= 0.1). Comparison leg: favorite covers the main spread from `nfl_games.csv` two-way spread odds. `blowout` game condition = pregame |spread_line| >= 7.0; big blowout >= 10.0. No 2023-24 alt ladder exists.
- **Losing-team RB rushing yards NO:** underdog team's RB (`position == RB`), NO side of `player_rush_yds`, real book_contract ask/fair (historical) or real-vig devigged main-line Under ask/fair (F3 book). One main-line leg per player-game (`alt_dist == 0`) is used for the dependence stack; all quoted rungs are used for booster-cell accounting.
- **Winning-team QB passing yards NO:** favorite team's QB (`position == QB`), NO side (Under) of `player_pass_yds`, real-vig devigged main-line Under ask/fair. Only available in the Dec-2026 F3 close book panel; no historical quote exists for F1/F2.
- **Prior-season dependence baseline:** bivariate Gaussian copula with marginals equal to the real-vig consensus fair probabilities of the spread leg and yardage NO leg, correlation rho fitted by maximum likelihood on strictly prior train seasons only (F1 train 2023-24; F2 train 2023-24+2024-25; F3 train 2023-24..2025-26). No naive independent product is used as a baseline. The feature model adds candidate variables via offset logistic regression on the prior-season copula joint logit, fitted on train seasons and scored OOS on Brier/log-loss with gid/date-cluster bootstrap CIs and BH/Holm correction.
- **Vetoes (pregame):** not_blowout = |spread| < 7.0; high_total = total_line >= 47.5; high_usage = RB carries_ewm5 >= 10.0 (QB prior pass attempts per game >= 32.0 for F3); usage_jump = carries_last >= 2*carries_ewm5+2 or +5.0 jump or snap jump >= 0.15; short_week = rest <= 4. Price-matched placebo = same market + ask bin, rows outside the target blowout/favorite condition.

## 3. Fold coverage

| Fold | Train seasons | Test season | Hist RB NO legs (main) | Underdog RB blowout7 (main) | Underdog RB blowout7 85-98c | Alt -7.5 games | Alt -10.5 games | F3 status |
|---|---|---|---:|---:|---:|---:|---:|---|
| F1 | 2023-24 | 2024-25 | 666 | 79 | 0 | 272 | 272 | TESTED |
| F2 | 2023-24, 2024-25 | 2025-26 | 722 | 101 | 0 | 272 | 272 | TESTED |
| F3_book_Dec2026 | 2023-24..2025-26 | 2026-27 Dec | 133 | 13 | 0 | 22 | 22 | INCONCLUSIVE_COVERAGE_GATE |

- F3 book cohort: 22 games / 7 ET dates (fails the 15+ ET date gate); band 85-98c n=0; no Kalshi NFL player-prop series exists, so the F3 Kalshi mid baseline is INCONCLUSIVE.

## 4. OOS stack dependence and model vs prior-season dependence baseline

| Fold | Spread leg | Player | n pairs | games | dates | Obs joint hit | Prior-season rho | Baseline joint prob | Obs-base [gid CI] | p(obs-base) | Blowout7 n | Blowout7 obs-base (p) | Model joint Brier diff vs baseline | status |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---|---:|---|
| F1 | main_fav | rb | 330 | 188 | 49 | 0.3242 | 0.2637 | 0.2923 | 0.0319 [-0.0282, 0.0888] | 0.4060 | 79 | 0.0499 (0.4526) | -0.007704 | tested |
| F1 | alt_minus7.5 | rb | 330 | 188 | 49 | 0.2576 | NA | NA | NA NA | NA | NA | NA (NA) | NA | INCONCLUSIVE_NO_PRIOR_SEASON_QUOTES |
| F1 | alt_minus10.5 | rb | 330 | 188 | 49 | 0.2000 | NA | NA | NA NA | NA | NA | NA (NA) | NA | INCONCLUSIVE_NO_PRIOR_SEASON_QUOTES |
| F2 | main_fav | rb | 359 | 191 | 48 | 0.2646 | 0.2544 | 0.2910 | -0.0264 [-0.0814, 0.0281] | 0.4160 | 101 | -0.0240 (0.6855) | -0.004850 | tested |
| F2 | alt_minus7.5 | rb | 359 | 191 | 48 | 0.2228 | 0.2605 | 0.2388 | -0.0159 [-0.0681, 0.0385] | 0.5824 | 101 | -0.0216 (0.7554) | -0.005421 | tested |
| F2 | alt_minus10.5 | rb | 359 | 191 | 48 | 0.2006 | 0.2728 | 0.1965 | 0.0041 [-0.0437, 0.0502] | 0.9517 | 101 | 0.0179 (0.7787) | 0.000665 | tested |
| F3_book | main_fav | rb | 45 | 22 | 7 | 0.2667 | 0.2285 | 0.2891 | -0.0225 [-0.1378, 0.1338] | 0.7854 | 13 | -0.0571 (0.6256) | -0.005420 | tested |
| F3_book | alt_minus7.5 | rb | 45 | 22 | 7 | 0.1556 | 0.2602 | 0.2575 | -0.1019 [-0.1996, 0.0227] | 0.1165 | 13 | -0.0195 (0.8519) | -0.004914 | tested |
| F3_book | alt_minus10.5 | rb | 45 | 22 | 7 | 0.0889 | 0.2782 | 0.2144 | -0.1255 [-0.1995, -0.0167] | 0.0266 | 13 | -0.1350 (0.1797) | -0.008164 | tested |
| F3_book | alt_minus10.5 | qb | 22 | 22 | 7 | 0.0909 | NA | NA | NA NA | NA | NA | NA (NA) | NA | INCONCLUSIVE_NO_HISTORICAL_QB_PASS_QUOTES |
| F3_book | alt_minus7.5 | qb | 22 | 22 | 7 | 0.1364 | NA | NA | NA NA | NA | NA | NA (NA) | NA | INCONCLUSIVE_NO_HISTORICAL_QB_PASS_QUOTES |
| F3_book | main_fav | qb | 22 | 22 | 7 | 0.2273 | NA | NA | NA NA | NA | NA | NA (NA) | NA | INCONCLUSIVE_NO_HISTORICAL_QB_PASS_QUOTES |

- Combo pricing is INCONCLUSIVE: no archived 2-leg quote for the spread + yardage-NO stack exists (Section 1 audit). No combo ROI/EDGE claim is made; per-leg real-ask booster accounting is in Section 5.

## 5. Booster accounting cells (real ask, exact ceil taker fee)

| Fold | Cell | n | games | dates | Hit | Mean ask | Hit-ask | Fee | ROI $/$1 | Blowup | ROI CI gid | ROI CI date |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| F1_train_2023-24 | rb_underdog_all | 950 | 172 | 46 | 0.5463 | 0.5467 | -0.0004 | 0.0196 | -3.52% | 0.4537 | [-0.1342, 0.0766] | [-0.1343, 0.0795] |
| F1_train_2023-24 | rb_underdog_blowout7 | 191 | 39 | 23 | 0.5131 | 0.5495 | -0.0364 | 0.0195 | -9.83% | 0.4869 | [-0.2975, 0.1170] | [-0.3037, 0.1209] |
| F1_train_2023-24 | rb_underdog_blowout10 | 69 | 16 | 13 | 0.5652 | 0.5307 | 0.0346 | 0.0199 | 2.67% | 0.4348 | [-0.3882, 0.4598] | [-0.3533, 0.4406] |
| F1_train_2023-24 | rb_underdog_blowout7_mainline | 62 | 39 | 23 | 0.4839 | 0.5368 | -0.0529 | 0.0200 | -13.09% | 0.5161 | [-0.3236, 0.0693] | [-0.3072, 0.0589] |
| F1_train_2023-24 | rb_underdog_blowout7_band | 5 | 5 | 5 | 0.8000 | 0.8899 | -0.0899 | 0.0100 | -11.10% | 0.2000 | [-0.5563, 0.1153] | [-0.5563, 0.1153] |
| F1_train_2023-24 | rb_underdog_blowout10_band | 1 | 1 | 1 | 1.0000 | 0.8930 | 0.1070 | 0.0100 | 10.74% | 0.0000 | NA | NA |
| F1_train_2023-24 | rb_favorite_blowout7 | 245 | 39 | 23 | 0.5347 | 0.5418 | -0.0071 | 0.0197 | -4.77% | 0.4653 | [-0.2572, 0.1546] | [-0.2631, 0.1821] |
| F1_train_2023-24 | rb_favorite_blowout7_band | 3 | 3 | 3 | 0.6667 | 0.8751 | -0.2084 | 0.0100 | -24.68% | 0.3333 | NA | NA |
| F1_train_2023-24 | rb_all_realvig | 1979 | 173 | 46 | 0.5326 | 0.5426 | -0.0100 | 0.0197 | -5.28% | 0.4674 | [-0.1198, 0.0144] | [-0.1217, 0.0106] |
| F1_train_2023-24 | placebo_price_matched_band | 40 | 36 | 19 | 0.8250 | 0.8772 | -0.0522 | 0.0100 | -7.01% | 0.1750 | [-0.2103, 0.0472] | [-0.2330, 0.0547] |
| F1_test_2024-25 | rb_underdog_all | 1060 | 188 | 49 | 0.5349 | 0.5416 | -0.0067 | 0.0199 | -4.74% | 0.4651 | [-0.1389, 0.0556] | [-0.1501, 0.0598] |
| F1_test_2024-25 | rb_underdog_blowout7 | 251 | 47 | 22 | 0.6175 | 0.5385 | 0.0790 | 0.0198 | 10.60% | 0.3825 | [-0.0710, 0.2870] | [-0.0449, 0.2502] |
| F1_test_2024-25 | rb_underdog_blowout10 | 70 | 13 | 11 | 0.5857 | 0.5352 | 0.0505 | 0.0199 | 5.52% | 0.4143 | [-0.3255, 0.3682] | [-0.2770, 0.3657] |
| F1_test_2024-25 | rb_underdog_blowout7_mainline | 79 | 47 | 22 | 0.6203 | 0.5318 | 0.0885 | 0.0200 | 12.41% | 0.3797 | [-0.0397, 0.2961] | [-0.0191, 0.2756] |
| F1_test_2024-25 | rb_favorite_blowout7 | 289 | 46 | 22 | 0.4810 | 0.5333 | -0.0524 | 0.0199 | -13.07% | 0.5190 | [-0.3234, 0.0689] | [-0.3616, 0.0862] |
| F1_test_2024-25 | rb_all_realvig | 2183 | 189 | 49 | 0.5167 | 0.5426 | -0.0259 | 0.0199 | -8.14% | 0.4833 | [-0.1436, -0.0177] | [-0.1533, -0.0085] |
| F2_test_2025-26 | rb_underdog_all | 1228 | 191 | 48 | 0.4919 | 0.5319 | -0.0401 | 0.0200 | -10.89% | 0.5081 | [-0.2242, -0.0047] | [-0.2190, 0.0115] |
| F2_test_2025-26 | rb_underdog_blowout7 | 324 | 54 | 28 | 0.5093 | 0.5321 | -0.0229 | 0.0200 | -7.77% | 0.4907 | [-0.2422, 0.1080] | [-0.2284, 0.0815] |
| F2_test_2025-26 | rb_underdog_blowout10 | 133 | 23 | 13 | 0.5639 | 0.5332 | 0.0307 | 0.0200 | 1.93% | 0.4361 | [-0.2431, 0.3211] | [-0.1985, 0.2374] |
| F2_test_2025-26 | rb_underdog_blowout7_mainline | 101 | 54 | 28 | 0.5248 | 0.5327 | -0.0079 | 0.0200 | -5.05% | 0.4752 | [-0.2435, 0.1345] | [-0.2118, 0.0974] |
| F2_test_2025-26 | rb_favorite_blowout7 | 395 | 56 | 28 | 0.5190 | 0.5294 | -0.0104 | 0.0200 | -5.53% | 0.4810 | [-0.2292, 0.1518] | [-0.2193, 0.0869] |
| F2_test_2025-26 | rb_all_realvig | 2556 | 194 | 48 | 0.5231 | 0.5307 | -0.0076 | 0.0200 | -5.02% | 0.4769 | [-0.1126, 0.0133] | [-0.1256, 0.0361] |
| F3_book_Dec2026 | f3_rb_underdog_all | 45 | 22 | 7 | 0.4667 | 0.5302 | -0.0635 | 0.0200 | -15.18% | 0.5333 | [-0.3809, 0.0646] | [-0.3902, 0.1838] |
| F3_book_Dec2026 | f3_rb_underdog_blowout7 | 13 | 6 | 5 | 0.4615 | 0.5262 | -0.0646 | 0.0200 | -15.50% | 0.5385 | [-0.5431, 0.0515] | [-0.6367, 0.0626] |
| F3_book_Dec2026 | f3_qb_favorite_all | 22 | 22 | 7 | 0.5909 | 0.5262 | 0.0647 | 0.0200 | 8.18% | 0.4091 | [-0.2533, 0.4174] | [-0.3600, 0.4995] |
| F3_book_Dec2026 | f3_qb_favorite_blowout7 | 6 | 6 | 5 | 0.6667 | 0.5261 | 0.1406 | 0.0200 | 22.09% | 0.3333 | [-0.3920, 0.8351] | [-0.6349, 0.8351] |
| F3_book_Dec2026 | f3_rb_favorite_blowout7 | 12 | 6 | 5 | 0.2500 | 0.5181 | -0.2681 | 0.0200 | -53.54% | 0.7500 | [-1.0000, 0.2416] | [-1.0000, 0.1173] |
| F3_book_Dec2026 | f3_qb_underdog_blowout7 | 6 | 6 | 5 | 0.1667 | 0.5268 | -0.3601 | 0.0200 | -69.52% | 0.8333 | [-1.0000, -0.0856] | [-1.0000, 0.0970] |
| F3_book_Dec2026 | placebo_price_matched_qb_fav_blowout | 38 | 22 | 7 | 0.5000 | 0.5265 | -0.0265 | 0.0200 | -8.51% | 0.5000 | [-0.3907, 0.1839] | [-1.0000, 0.1039] |

## 6. Veto diagnostics (with vs without, blowup and ROI)

| Fold | Base cell | Veto | n unv | hit unv | ROI unv | blowup unv | n kept | hit kept | ROI kept | blowup kept | n removed | ROI diff kept-removed | blowup diff removed-kept | p blowup | p ROI |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1_train_2023-24 | rb_underdog_all | not_blowout | 950 | 0.5463 | -3.52% | 0.4537 | 191 | 0.5131 | -9.83% | 0.4869 | 759 | -0.0791 | -0.0416 | 0.6223 | 0.6156 |
| F1_train_2023-24 | rb_underdog_all | high_total | 950 | 0.5463 | -3.52% | 0.4537 | 805 | 0.5528 | -2.11% | 0.4472 | 145 | 0.0912 | 0.0425 | 0.6589 | 0.5824 |
| F1_train_2023-24 | rb_underdog_all | rb_high_usage | 950 | 0.5463 | -3.52% | 0.4537 | 343 | 0.5539 | -3.63% | 0.4461 | 607 | -0.0018 | 0.0119 | 0.8453 | 0.9684 |
| F1_train_2023-24 | rb_underdog_all | usage_jump | 950 | 0.5463 | -3.52% | 0.4537 | 784 | 0.5740 | 1.13% | 0.4260 | 166 | 0.2689 | 0.1583 | 0.0499 | 0.0566 |
| F1_train_2023-24 | rb_underdog_all | short_week | 950 | 0.5463 | -3.52% | 0.4537 | 885 | 0.5412 | -4.49% | 0.4588 | 65 | -0.1433 | -0.0741 | 0.4725 | 0.4293 |
| F1_train_2023-24 | rb_underdog_blowout7 | high_total | 191 | 0.5131 | -9.83% | 0.4869 | 152 | 0.5855 | 3.06% | 0.4145 | 39 | 0.6276 | 0.3548 | 0.0133 | 0.0100 |
| F1_train_2023-24 | rb_underdog_blowout7 | rb_high_usage | 191 | 0.5131 | -9.83% | 0.4869 | 75 | 0.4133 | -29.43% | 0.5867 | 116 | -0.3289 | -0.1643 | 0.2829 | 0.2230 |
| F1_train_2023-24 | rb_underdog_blowout7 | usage_jump | 191 | 0.5131 | -9.83% | 0.4869 | 149 | 0.5839 | 2.15% | 0.4161 | 42 | 0.5538 | 0.3220 | 0.0366 | 0.0300 |
| F1_train_2023-24 | rb_underdog_blowout7 | short_week | 191 | 0.5131 | -9.83% | 0.4869 | 167 | 0.5030 | -11.69% | 0.4970 | 24 | -0.1492 | -0.0803 | 0.7354 | 0.6955 |
| F1_test_2024-25 | rb_underdog_all | not_blowout | 1060 | 0.5349 | -4.74% | 0.4651 | 251 | 0.6175 | 10.60% | 0.3825 | 809 | 0.2006 | 0.1083 | 0.0932 | 0.0799 |
| F1_test_2024-25 | rb_underdog_all | high_total | 1060 | 0.5349 | -4.74% | 0.4651 | 877 | 0.5393 | -3.87% | 0.4607 | 183 | 0.0502 | 0.0257 | 0.7621 | 0.7255 |
| F1_test_2024-25 | rb_underdog_all | rb_high_usage | 1060 | 0.5349 | -4.74% | 0.4651 | 417 | 0.5899 | 4.73% | 0.4101 | 643 | 0.1564 | 0.0907 | 0.1131 | 0.1231 |
| F1_test_2024-25 | rb_underdog_all | usage_jump | 1060 | 0.5349 | -4.74% | 0.4651 | 925 | 0.5232 | -6.59% | 0.4768 | 135 | -0.1433 | -0.0916 | 0.3295 | 0.3561 |
| F1_test_2024-25 | rb_underdog_all | short_week | 1060 | 0.5349 | -4.74% | 0.4651 | 981 | 0.5423 | -3.43% | 0.4577 | 79 | 0.1752 | 0.0993 | 0.3594 | 0.3295 |
| F1_test_2024-25 | rb_underdog_blowout7 | high_total | 251 | 0.6175 | 10.60% | 0.3825 | 214 | 0.5888 | 5.73% | 0.4112 | 37 | -0.3258 | -0.1950 | 0.2130 | 0.2296 |
| F1_test_2024-25 | rb_underdog_blowout7 | rb_high_usage | 251 | 0.6175 | 10.60% | 0.3825 | 116 | 0.6983 | 24.53% | 0.3017 | 135 | 0.2598 | 0.1501 | 0.2363 | 0.1963 |
| F1_test_2024-25 | rb_underdog_blowout7 | usage_jump | 251 | 0.6175 | 10.60% | 0.3825 | 234 | 0.6026 | 8.46% | 0.3974 | 17 | -0.2960 | -0.2210 | 0.1963 | 0.2729 |
| F2_test_2025-26 | rb_underdog_all | not_blowout | 1228 | 0.4919 | -10.89% | 0.5081 | 324 | 0.5093 | -7.77% | 0.4907 | 904 | 0.0424 | 0.0236 | 0.7055 | 0.7022 |
| F2_test_2025-26 | rb_underdog_all | high_total | 1228 | 0.4919 | -10.89% | 0.5081 | 878 | 0.4943 | -10.50% | 0.5057 | 350 | 0.0135 | 0.0086 | 0.9251 | 0.9218 |
| F2_test_2025-26 | rb_underdog_all | rb_high_usage | 1228 | 0.4919 | -10.89% | 0.5081 | 523 | 0.5105 | -7.39% | 0.4895 | 705 | 0.0608 | 0.0325 | 0.5158 | 0.4958 |
| F2_test_2025-26 | rb_underdog_all | usage_jump | 1228 | 0.4919 | -10.89% | 0.5081 | 1053 | 0.4995 | -9.49% | 0.5005 | 175 | 0.0982 | 0.0538 | 0.4759 | 0.4592 |
| F2_test_2025-26 | rb_underdog_all | short_week | 1228 | 0.4919 | -10.89% | 0.5081 | 1160 | 0.4853 | -12.07% | 0.5147 | 68 | -0.2134 | -0.1176 | 0.3428 | 0.2895 |
| F2_test_2025-26 | rb_underdog_blowout7 | high_total | 324 | 0.5093 | -7.77% | 0.4907 | 240 | 0.5458 | -1.13% | 0.4542 | 84 | 0.2559 | 0.1411 | 0.3095 | 0.3361 |
| F2_test_2025-26 | rb_underdog_blowout7 | rb_high_usage | 324 | 0.5093 | -7.77% | 0.4907 | 134 | 0.4478 | -18.79% | 0.5522 | 190 | -0.1879 | -0.1049 | 0.3594 | 0.3694 |
| F2_test_2025-26 | rb_underdog_blowout7 | usage_jump | 324 | 0.5093 | -7.77% | 0.4907 | 272 | 0.5368 | -2.73% | 0.4632 | 52 | 0.3129 | 0.1714 | 0.2795 | 0.2762 |
| F2_test_2025-26 | rb_underdog_blowout7 | short_week | 324 | 0.5093 | -7.77% | 0.4907 | 295 | 0.4915 | -10.92% | 0.5085 | 29 | -0.3496 | -0.1981 | 0.2762 | 0.2662 |
| F3_book_Dec2026 | f3_rb_underdog_all | not_blowout | 45 | 0.4667 | -15.18% | 0.5333 | 13 | 0.4615 | -15.50% | 0.5385 | 32 | -0.0045 | -0.0072 | 1.0000 | 0.9884 |
| F3_book_Dec2026 | f3_rb_underdog_all | high_total | 45 | 0.4667 | -15.18% | 0.5333 | 27 | 0.4444 | -19.58% | 0.5556 | 18 | -0.1108 | -0.0556 | 0.6855 | 0.5890 |
| F3_book_Dec2026 | f3_rb_underdog_all | high_usage | 45 | 0.4667 | -15.18% | 0.5333 | 24 | 0.4167 | -24.78% | 0.5833 | 21 | -0.2073 | -0.1071 | 0.4892 | 0.4659 |
| F3_book_Dec2026 | f3_rb_underdog_all | usage_jump | 45 | 0.4667 | -15.18% | 0.5333 | 38 | 0.4474 | -18.83% | 0.5526 | 7 | -0.2373 | -0.1241 | 0.5757 | 0.5125 |
| F3_book_Dec2026 | f3_qb_favorite_all | not_blowout | 22 | 0.5909 | 8.18% | 0.4091 | 6 | 0.6667 | 22.09% | 0.3333 | 16 | 0.1912 | 0.1042 | 0.6889 | 0.7055 |
| F3_book_Dec2026 | f3_qb_favorite_all | high_total | 22 | 0.5909 | 8.18% | 0.4091 | 13 | 0.6923 | 26.92% | 0.3077 | 9 | 0.4571 | 0.2479 | 0.2829 | 0.2529 |
| F3_book_Dec2026 | f3_qb_favorite_all | high_usage | 22 | 0.5909 | 8.18% | 0.4091 | 10 | 0.5000 | -8.58% | 0.5000 | 12 | -0.3076 | -0.1667 | 0.5125 | 0.3860 |

## 7. Dec-2026 F3 book secondary check

- F3 book main two-way props: 133 final legs / 22 games / 7 ET dates; by market {'player_rush_yds': 89, 'player_pass_yds': 44}; band 85-98c n=0; max ask=0.7059; median vig=0.0652.
- F3 stack pairs: {'rb_pairs': 135, 'rb_games': 22, 'qb_pairs': 66, 'qb_games': 22}; the winning-team QB passing NO stack is descriptive only (no historical QB pass quote / no prior-season dependence fit) and is INCONCLUSIVE.
- F3 Kalshi spread coverage over the window: {'rows': 27472, 'tickers': 458} rows/tickers; no NFL player-prop series and no settled NFL tickers in `results.jsonl`, so Kalshi mid for the yardage leg does not exist.

## 8. Feature discovery (new candidate variables, walk-forward OOS)

New strictly-prior variables invented for the clock-bleed vs trailing pass-funnel mechanism:
- `cand_team_prior_pass_rate`: team's prior pass-play share (attempts / (attempts+carries)) from strictly earlier games (2020-2026 nfl_week + nfl_games).
- `cand_team_prior_win_pass_rate`: team's prior pass share in games won by >=7 (clock-bleed tendency).
- `cand_team_prior_blowout_rate`: team's prior share of games won by >=10.
- `cand_opp_prior_rb_target_share`: opponent defense's prior share of targets allowed to RBs (pass-funnel geometry).
- `cand_spread_total_clock`: pregame |spread| / total_line * 100 (game-script clock geometry).
- `cand_rb_carry_share_prior`: player prior-ewm5 carries / team prior rush attempts per game (opportunity concentration).
- `cand_qb_prior_pass_att_pg`: QB prior pass attempts per game (strictly prior games; F3 pass legs).

---

## 9. Comparison with Exp 334 V-402a and FBQ-084

- Exp 334 V-402a found NFL QB pass NO + opponent RB1 rush YES lift -1.23pp (not significant) and real-ask NFL data blocked. FBQ-084 (game-script residual correlation, 2023-2025) found **NO EDGE**: big-spread (>7) residual correlations near zero across pair types and no profitable script-consistent 2-leg stack.
- FBQ-818 extends the same mechanism to blowout alt-spread + losing-team RB rush NO / winning-team QB pass NO: historical real quotes exist only for RB rush NO, the 85-98c OOS band is empty, archived combo quotes are absent, and F3 lacks a Kalshi yardage baseline. The mechanism remains unverified for tradeable stacks.

## 10. Multiplicity and gate status

- Formal tests=260 (valid p=260); BH q<=0.05=0; Holm p<=0.05=0; families={'new_variable': 91, 'score_vs_baseline': 62, 'veto_blowup': 33, 'veto_roi': 33, 'cell_roi': 25, 'dependence': 14, 'placebo': 2}.
- **Gates:** verdict=INCONCLUSIVE; EDGE=False; DEPLOYABLE_FIX=False; F3 Kalshi coverage gate=False; historical QB pass quote coverage=0; archived 2-leg combo quotes=0; F3 ET dates=7 (<15); coverage insufficient=True; ROI-pass cells=0; score-pass tests=0; dual-baseline pass=False; veto blowup-pass tests=0.
- **Maker adverse-selection guardrail:** no maker-ROI claim is made; no fill-conditional maker simulation is used because this study makes no maker claim.

## 11. Artifacts, frozen evaluation and hygiene

- **OOS prediction rows evaluated:** 1,477; frozen_evaluator ran=True rc=0 variant=FBQ818_NFL_BLOWOUT_SCRIPT_RB_NO_OOS n=1,477 brier=0.250872 brier_skill_vs_market=-0.004735 log_loss=0.695021 roi_post_fee=0.000097 hit_rate=0.5193.
- **blind_recompute:** result=REPRO_OK_NO_EDGE rc=0; reproduction_ok=True.
- **Disk hygiene:** verdict is not EDGE/DEPLOYABLE FIX, so the raw OOS prediction CSV and work intermediates were deleted after frozen evaluation/blind recompute; only compact eval JSON, this Markdown report and the script remain. Artifacts: `fbq818_ee_t4_nfl_blowout_spread_script_rb_qb_no_stack.py`, `fbq818_ee_t4_nfl_blowout_spread_script_rb_qb_no_stack.json`, `fbq818_ee_t4_nfl_blowout_spread_script_rb_qb_no_stack.md`; MASTER_FINDINGS verified 5-line summary appended; no existing report overwritten; no bets/APIs/secrets/live wiring/git push; no database writes.
