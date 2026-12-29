# FBQ-849 — Kalshi RFQ correlation-type pricing from real combo fills (same-game, same-player, cross-game, cross-sport)

Generated: 2026-12-28T01:37:38.990309+00:00 (UTC). Research only. Read-only inputs. No bets, no RFQ/order APIs, no SQLite, no git commit/push.

## Verdict: **NO EDGE**

- **EDGE = False. DEPLOYABLE_FIX = False.**
- **Strongest counterargument first:** Real fills are Blaine-selected tickets (mostly long cross-game/cross-sport lottery combos; only 16 same-game primary and 83 same-player-present fills) and the fixed Dec test window has only 7 ET dates, so class-level prices and realized joint hit rates are selected and low-power; also markup rises mechanically with leg count, so raw class differences are confounded.
- **Confidence:** high that no executable combo/singles rule in the real-fill sample has positive fee-adjusted OOS ROI (all class cells negative, n=321 combos / 41 ET dates); low-to-moderate for fine-grained same-game / same-player class claims because same-game primary combos are n=16 (1 hit) and same-player-present n=83 (0 hits), and the fixed Dec test split has only 7 ET dates (<15 gate)
- **What the data show:** In every correlation class, the real RFQ fill price exceeds the realized joint probability (markup minus realized dependence over product of leg asks is positive), and every class is deeply -EV vs placing singles. No class cell has positive OOS fee-adjusted ROI; no gate cell passes (all fail n/date/CI/BH/Holm and B1_market_close is unavailable for prop combos).
- **F3 guardrail:** INCONCLUSIVE for combo claims (F3 has multi-date single-leg quotes/results but no combo quotes/prices)

## 1. Data audit and guardrails

- **Inputs (read-only):** `research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet` (17881 leg rows, 555 combo tickers); `data/real_kalshi_combos.jsonl` (2229 lines); `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` (3254726 rows for mid/spread audit; 26 ET dates); `research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet` (1515041 rows, markets {'totals': 475278, 'h2h': 527635, 'spreads': 512128}); `research/model_continuous/quote_time_log/log/*.parquet` (563 parquets); `research/forward_tracker/results.jsonl` (31540 rows).
- **Combo panel:** 528 combos have an actual fill price, 410 have complete leg asks, 451 are fully settled (all legs hit/miss; unfinalized/void excluded), and the intersection is **n=321 core combos** over **41 ET slate dates** (2026-10-21 to 2026-12-25). Core leg rows 10371; unique settled core legs 6417; all-combo unique settled legs 7872.
- **Prices:** actual Kalshi fill price per contract (gross, before fees) from original fill records (yes_price / fill_yes_price / cost/contracts / aggregated fills; close and settlement rows excluded). **translated_main_fair rows used = 0**; leg asks are real `side_ask` values from the combo legs panel (not zero-vig fair). Actual recorded fill fee reported as sensitivity; primary ROI uses mandated fee `frozen_evaluator.taker_fee = ceil(0.07*p*(1-p)*100)/100 per contract`.
- **Fee:** `frozen_evaluator.taker_fee = ceil(0.07*p*(1-p)*100)/100 per contract`. For tiny-price combos this adds 0.01 per contract (ceil to the next cent), which is conservative vs the recorded fee; actual-fee ROI is also reported.
- **ET dates:** fill timestamps converted UTC→America/New_York; slate dates are ticker ET datecodes (`America/New_York` game date). No raw UTC slicing.
- **Fixed split:** train Dec 3-12 2026 (71 combos, 7 ET dates, 162 games) → test Dec 13-26 2026 (86 combos, 7 ET dates, 152 games); game overlap train/test = 0; Nov 28-29 combos never fitted (25 excluded). Test fills exist through Dec 25.
- **F3 audit:** quote_time_log 3254726 rows / 72962 tickers / 26 ET dates (2026-12-03 to 2026-12-28); results.jsonl 31540 rows / 24 ET dates / 0 combo tickers; **none (0 combo tickers in F3 quote log and results)**.
- **Maker-ROI claims:** none (no maker pricing claim made).

## 2. Correlation-class composition

Pair classes (hierarchical): `same_player` (same player token, same sport/game/date, different prop markets) ⊂ same game; `same_game` (same sport/game/date, not same player); `cross_game` (same sport, different game); `cross_sport` (different sport).

| Scope | n combos | same_player pairs | same_game pairs | cross_game pairs | cross_sport pairs |
|---|---:|---:|---:|---:|---:|
| All 555 combos | 555 | 1953 | 53727 | 236553 | 112644 |

Combo-level presence (all 555): same-player pair present 140; same-game pair present 463; cross-game pair present 543; cross-sport pair present 318. Primary (dominant-share) class all 555: {'cross_game': 352, 'cross_sport': 183, 'same_game': 20}. Hierarchical presence class core 321: {'same_game_only': 212, 'same_player_present': 83, 'cross_sport_present': 20, 'cross_game_only': 6}.

Core 321 combos by primary class: {'cross_game': 177, 'cross_sport': 128, 'same_game': 16}; by hierarchical presence: {'same_game_only': 212, 'same_player_present': 83, 'cross_sport_present': 20, 'cross_game_only': 6}.

### Pair-level realized dependence (core combos, pairs within combos)

| Pair class | pairs | pair both-hit rate | sum product of empirical marginals | lift (realized / marginal independence) |
|---|---:|---:|---:|---:|
| same_player | 1134 | 0.7196 | 850.95 | 0.959 |
| same_game | 30813 | 0.7556 | 23366.16 | 0.996 |
| cross_game | 122728 | 0.7722 | 93705.78 | 1.011 |
| cross_sport | 73513 | 0.7430 | 54543.15 | 1.001 |

Pair dependence is near 1.0 in every class (same-player 0.96, same-game 1.00, cross-game 1.01, cross-sport 1.00), consistent with GH-026 (PBP MC joints collapse to the product once marginals are calibrated). No correlation class shows positive realized dependence above marginal independence in real combo legs.

## 3. Markup vs realized dependence by correlation class (core n=321)

Definitions: markup = fill price / product(side_ask); markup_agg = sum(fill)/sum(prod ask); realized_vs_prod = sum(all-hit)/sum(prod ask); markup_minus_realized = (sum fill − sum all-hit)/sum prod ask; combo ROI = (sum hits − sum all-in mandated)/sum all-in mandated; singles ROI = same legs priced as single legs at real asks + mandated fees; costs per expected $1 payout = sum all-in / sum realized payout (n/a when 0 hits).

### All core real fills

| Class | n | ET dates | mean legs | markup median | markup mean | markup_agg | realized_vs_prod | markup−realized [date CI] [game CI] | combo ROI [date CI] [game CI] | singles ROI [date CI] [game CI] | combo cost/$1 exp | singles cost/$1 exp |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---:|
| all | 321 | 41 | 32.3 | 1.522 | 5.888 | 1.114 | 0.458 | 0.655 (p=0.0005) [27.93%, 101.33%] [29.03%, 98.40%] | -66.77% [[-92.19%, -39.44%]] [[-89.32%, -42.13%]] | -1.82% [-2.65%, -0.88%] [-3.02%, -0.50%] | 3.009 | 1.019 |

### Primary (dominant-share) class

| Class | n | ET dates | mean legs | markup median | markup mean | markup_agg | realized_vs_prod | markup−realized [date CI] [game CI] | combo ROI [date CI] [game CI] | singles ROI [date CI] [game CI] | combo cost/$1 exp | singles cost/$1 exp |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---:|
| cross_game | 177 | 35 | 30.4 | 1.311 | 2.582 | 1.026 | 0.419 | 0.607 (p=0.0120) [9.90%, 102.87%] [18.30%, 93.11%] | -65.99% [[-100.00%, -25.17%]] [[-92.31%, -29.20%]] | -2.21% [-3.37%, -1.00%] [-3.71%, -0.67%] | 2.940 | 1.023 |
| cross_sport | 128 | 21 | 36.3 | 1.833 | 10.921 | 1.378 | 0.446 | 0.933 (p=0.0240) [10.07%, 167.85%] [2.28%, 162.83%] | -77.34% [[-100.00%, -33.80%]] [[-100.00%, -31.06%]] | -1.72% [-3.57%, 0.48%] [-3.45%, 0.21%] | 4.413 | 1.018 |
| same_game | 16 | 9 | 21.4 | 1.258 | 2.205 | 1.297 | 0.767 | 0.530 (p=0.1869) [-43.48%, 230.71%] [-41.33%, 231.45%] | -46.85% [[-100.00%, 23.35%]] [[-100.00%, 27.19%]] | -6.63% [-10.64%, 0.62%] [-12.20%, 1.35%] | 1.881 | 1.071 |

### Hierarchical presence class

| Class | n | ET dates | mean legs | markup median | markup mean | markup_agg | realized_vs_prod | markup−realized [date CI] [game CI] | combo ROI [date CI] [game CI] | singles ROI [date CI] [game CI] | combo cost/$1 exp | singles cost/$1 exp |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---:|
| cross_game_only | 6 | 5 | 6.2 | 0.999 | 1.347 | 0.963 | 0.000 | 0.963 (p=0.0005) [91.72%, 100.34%] [92.02%, 100.87%] | -100.00% [[-100.00%, -100.00%]] [[-100.00%, -100.00%]] | 0.20% [-24.10%, 16.89%] [-23.04%, 24.07%] | n/a | 0.998 |
| cross_sport_present | 20 | 6 | 17.4 | 1.130 | 46.057 | 0.936 | 0.000 | 0.936 (p=0.0005) [90.09%, 131.91%] [90.29%, 130.37%] | -100.00% [[-100.00%, -100.00%]] [[-100.00%, -100.00%]] | -3.95% [-11.81%, 9.12%] [-12.25%, 4.28%] | n/a | 1.041 |
| same_game_only | 212 | 36 | 28.8 | 1.394 | 2.050 | 1.131 | 0.618 | 0.513 (p=0.0225) [2.02%, 101.01%] [3.30%, 94.94%] | -54.95% [[-88.89%, -18.16%]] [[-85.37%, -22.17%]] | -1.35% [-2.85%, 0.06%] [-2.88%, 0.14%] | 2.220 | 1.014 |
| same_player_present | 83 | 16 | 46.7 | 1.983 | 6.341 | 1.286 | 0.000 | 1.286 (p=0.0005) [111.13%, 170.27%] [111.77%, 171.42%] | -100.00% [[-100.00%, -100.00%]] [[-100.00%, -100.00%]] | -2.47% [-3.66%, -0.65%] [-4.49%, -0.50%] | n/a | 1.025 |

### Any same-player pair

| Class | n | ET dates | mean legs | markup median | markup mean | markup_agg | realized_vs_prod | markup−realized [date CI] [game CI] | combo ROI [date CI] [game CI] | singles ROI [date CI] [game CI] | combo cost/$1 exp | singles cost/$1 exp |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---:|
| 0 | 238 | 39 | 27.3 | 1.351 | 5.731 | 1.098 | 0.501 | 0.597 (p=0.0060) [17.05%, 100.78%] [18.99%, 94.68%] | -61.96% [[-91.21%, -29.08%]] [[-87.39%, -32.90%]] | -1.41% [-2.71%, -0.11%] [-2.93%, 0.12%] | 2.629 | 1.014 |
| 1 | 83 | 16 | 46.7 | 1.983 | 6.341 | 1.286 | 0.000 | 1.286 (p=0.0005) [111.13%, 170.27%] [111.77%, 171.42%] | -100.00% [[-100.00%, -100.00%]] [[-100.00%, -100.00%]] | -2.47% [-3.66%, -0.65%] [-4.49%, -0.50%] | n/a | 1.025 |

### Any same-game pair

| Class | n | ET dates | mean legs | markup median | markup mean | markup_agg | realized_vs_prod | markup−realized [date CI] [game CI] | combo ROI [date CI] [game CI] | singles ROI [date CI] [game CI] | combo cost/$1 exp | singles cost/$1 exp |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---:|
| 0 | 26 | 10 | 14.8 | 1.097 | 35.740 | 0.954 | 0.000 | 0.954 (p=0.0005) [91.31%, 101.26%] [91.43%, 101.30%] | -100.00% [[-100.00%, -100.00%]] [[-100.00%, -100.00%]] | -3.47% [-12.08%, 9.32%] [-11.11%, 4.34%] | n/a | 1.036 |
| 1 | 295 | 39 | 33.8 | 1.565 | 3.257 | 1.147 | 0.554 | 0.593 (p=0.0050) [13.41%, 104.39%] [20.95%, 98.84%] | -61.54% [[-90.73%, -30.69%]] [[-87.13%, -32.32%]] | -1.80% [-2.75%, -0.70%] [-3.04%, -0.55%] | 2.600 | 1.018 |

### Any cross-sport pair

| Class | n | ET dates | mean legs | markup median | markup mean | markup_agg | realized_vs_prod | markup−realized [date CI] [game CI] | combo ROI [date CI] [game CI] | singles ROI [date CI] [game CI] | combo cost/$1 exp | singles cost/$1 exp |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---:|
| 0 | 122 | 33 | 28.3 | 1.166 | 2.454 | 1.012 | 0.552 | 0.460 (p=0.0445) [-9.50%, 87.73%] [-1.08%, 87.65%] | -52.76% [[-89.25%, -8.12%]] [[-88.01%, -11.69%]] | -1.15% [-2.63%, 0.27%] [-2.88%, 0.54%] | 2.117 | 1.012 |
| 1 | 199 | 30 | 34.8 | 1.752 | 7.994 | 1.343 | 0.249 | 1.094 (p=0.0005) [54.23%, 164.21%] [57.73%, 158.28%] | -86.61% [[-100.00%, -60.25%]] [[-100.00%, -58.62%]] | -2.44% [-3.44%, -1.17%] [-4.05%, -0.88%] | 7.471 | 1.025 |

**Reading the table:** markup_agg exceeds realized_vs_prod in every class (markup−realized > 0; p small in most classes), i.e. the fill price is above the realized joint hit probability even before fees. Combo fee-adjusted ROI is negative in every class and far worse than placing the same legs as singles (singles ROI about -2% to -7%, combos -47% to -100% aggregate). Combo cost per $1 of realized expected payout is 1.9-4.4x vs singles ~1.0-1.1x. The direction of the correlation tax is present in all classes; no class is cheaper than realized dependence.

### Does class predict markup after controls? (OLS, date-cluster SE, log markup)

| Model | term | coef | cluster SE | t | p |
|---|---|---:|---:|---:|---:|
| M1_shares_raw | p_same_player | 6.6326 | 5.7572 | 1.152 | 0.2561 |
| M1_shares_raw | p_same_game | -0.7141 | 0.4101 | -1.741 | 0.0893 |
| M1_shares_raw | p_cross_game | -0.8932 | 0.2698 | -3.311 | 0.0020 |
| M1_shares_raw | joint class Wald chi2 (df=3) | 15.320 | | | 0.0016 |
| M2_shares_controls | p_same_player | -4.4536 | 3.6497 | -1.220 | 0.2295 |
| M2_shares_controls | p_same_game | 0.4646 | 0.4610 | 1.008 | 0.3197 |
| M2_shares_controls | p_cross_game | -0.5800 | 0.1731 | -3.350 | 0.0018 |
| M2_shares_controls | log_n_legs | 0.0660 | 0.0906 | 0.728 | 0.4706 |
| M2_shares_controls | log_prod_ask | -0.2443 | 0.0446 | -5.479 | 0.0000 |
| M2_shares_controls | joint class Wald chi2 (df=3) | 13.726 | | | 0.0033 |
| M3_primary_controls | same_game | 0.0606 | 0.2828 | 0.214 | 0.8314 |
| M3_primary_controls | cross_game | -0.3045 | 0.1012 | -3.008 | 0.0045 |
| M3_primary_controls | log_n_legs | 0.0376 | 0.0845 | 0.445 | 0.6590 |
| M3_primary_controls | log_prod_ask | -0.2387 | 0.0422 | -5.658 | 0.0000 |
| M3_primary_controls | joint class Wald chi2 (df=2) | 9.093 | | | 0.0106 |
| M4_presence_controls | has_sp | 0.1536 | 0.1082 | 1.419 | 0.1635 |
| M4_presence_controls | has_sg | 0.1811 | 0.2969 | 0.610 | 0.5452 |
| M4_presence_controls | has_cs | 0.2492 | 0.0904 | 2.756 | 0.0088 |
| M4_presence_controls | log_n_legs | -0.0479 | 0.0641 | -0.747 | 0.4595 |
| M4_presence_controls | log_prod_ask | -0.2398 | 0.0405 | -5.922 | 0.0000 |
| M4_presence_controls | joint class Wald chi2 (df=3) | 9.985 | | | 0.0187 |

- **Price/n_legs-matched permutation placebo (M1_shares_raw):** observed Wald chi2 15.320 vs null mean 12.661 (p95 22.620); permutation p = 0.2695 (500 permutations within n_legs-bin × fill-price-decile strata).
- **Price/n_legs-matched permutation placebo (M2_shares_controls):** observed Wald chi2 13.726 vs null mean 9.776 (p95 17.688); permutation p = 0.1776 (500 permutations within n_legs-bin × fill-price-decile strata).

Raw markup differs by class mostly through leg count and product-ask level; after controlling log(n_legs) and log(prod_ask), the class-share coefficients and permutation tests show weak/insignificant class effects (see JSON).

## 4. OOS evaluation and gate

### Fixed split (train Dec 3-12 ET, test Dec 13-25 ET; 7 test dates)

| Cell | n | ET dates | combo ROI [date CI] [game CI] | p(ROI<=0) | singles ROI [date CI] [game CI] | p(ROI<=0) |
|---|---:|---:|---|---:|---|---:|
| pres_cls=cross_sport_present | 6 | 1 | -100.00% [-100.00%, -100.00%] [-100.00%, -100.00%] | 1.0000 | -14.02% [-14.02%, -14.02%] [-26.15%, -3.15%] | 1.0000 |
| pres_cls=same_game_only | 37 | 6 | -60.59% [-100.00%, 29.77%] [-100.00%, 27.02%] | 0.9215 | -0.65% [-2.27%, 3.94%] [-3.40%, 2.22%] | 0.6877 |
| pres_cls=same_player_present | 43 | 5 | -100.00% [-100.00%, -100.00%] [-100.00%, -100.00%] | 1.0000 | -2.93% [-4.17%, 0.37%] [-5.90%, 0.47%] | 0.9610 |
| primary_class=cross_game | 45 | 6 | -100.00% [-100.00%, -100.00%] [-100.00%, -100.00%] | 1.0000 | -1.87% [-2.74%, -0.44%] [-4.35%, 0.59%] | 0.9875 |
| primary_class=cross_sport | 38 | 5 | -10.61% [-100.00%, 47.26%] [-100.00%, 60.47%] | 0.6847 | -3.88% [-5.42%, 0.64%] [-6.95%, -0.47%] | 0.9910 |
| primary_class=same_game | 3 | 2 | -100.00% [-100.00%, -100.00%] [-100.00%, -100.00%] | 1.0000 | -8.88% [-12.12%, -7.00%] [-17.13%, 1.57%] | 1.0000 |

### Expanding walk-forward by ET slate date

- **Combo all-hit model (p = prod_ask × train pres_cls lift, shrunk; expanding by ET date, Nov 28-29 excluded):** OOS n=298, dates=36, games=121; Brier model 0.01508 vs prod_ask 0.01805 (delta -0.002974, date CI [-0.72%, 0.12%], game CI [-0.83%, 0.19%], p_improve 0.1084); log-loss model 0.05115 vs ask 0.06122 (delta -0.010074, p_improve 0.0440).
- **Kalshi mid comparison (all legs matched pregame snapshots with spread<=0.05):** n=50, dates=8; Brier model 0.00594 / prod_ask 0.01645 / prod_mid 0.01488 (model−mid delta -0.008936, date CI [-2.22%, -0.03%]); log-loss model 0.02335 / ask 0.05011 / mid 0.04494. B1_market_close is unavailable for player props (book parquet has only game h2h/spreads/totals), so the B1 gate cannot be met.
- **Train-selected class strategy (buy only a pres_cls with positive prior-train ROI):** n_bets=8, dates=1, ROI -100.00% [[-100.00%, -100.00%]] [[-100.00%, -100.00%]], p=1.0000.

### Gate check

- Rule: OOS fee-adjusted ROI > 0, game & ET-date 95% CI lower > 0, n>=50, >=15 ET dates, BH q<=0.05 and Holm<=0.05, model beats B1_market_close and Kalshi mid on Brier/logloss.
- Gate cells tested: 41. **Any pass = False.** B1_market_close available for combos = False; Kalshi mid = partial (Dec-only pregame snapshots).
- Every gate cell fails: n<50 and/or dates<15 and/or ROI<=0 and/or BH/Holm and/or B1 unavailable (full failure list in metrics JSON).

## 5. Multiplicity and price-matched placebo

- **Multiplicity ledger (global across all tests):** 157 tests; p<=0.05: 26; BH q<=0.05: 19; Holm p<=0.05: 3. Family counts: {'class_roi_placebo': 14, 'singles_roi_placebo': 14, 'class_markup_vs_dependence': 14, 'class_combo_roi': 14, 'class_singles_roi': 14, 'regression_markup': 17, 'regression_placebo': 2, 'fixed_split_combo_roi': 6, 'fixed_split_singles_roi': 6, 'wf_combo_model': 2, 'wf_combo_model_mid': 1, 'wf_combo_strategy': 1, 'feature_leg_calib': 14, 'feature_leg_roi': 14, 'feature_leg_roi_placebo': 14, 'feature_combo_calib': 10}.
- **Price-matched placebo:** every class and feature ROI cell compared to a random donor set matched on fill price and leg count (combos) or ask and date (singles); results in JSON (`tests` entries with `*_placebo` families). Without exception the observed cells do not beat their price-matched placebos significantly after BH/Holm.

## 6. Feature discovery (new candidate variables, strict WF OOS, BH/Holm)

Candidate variables invented from local box/game tables (ET game-date joins, strictly prior games): `f_min_trend3` (player rolling 3-game minutes minus trailing 10-game minutes), `f_min_level3` (rolling 3-game minutes level), `f_starter_rate5` (NBA starter rate last 5), `f_b2b` (team played previous day), `f_rest_days` (team rest days before game), plus combo market-structure candidates `combo_ask_dispersion` and `combo_same_game_share`.

| Feature | nonnull legs | frac | WF OOS n | dates | Brier delta [date CI] [game CI] | p_improve | logloss delta [date CI] | p_improve |
|---|---:|---:|---:|---:|---|---:|---|---:|
| f_min_trend3 | 2986 | 0.3793 | 2818 | 30 | 0.000174 [-0.04%, 0.07%] [-0.04%, 0.07%] | 0.7276 | 0.000622 [-0.12%, 0.24%] | 0.7381 |
| f_min_level3 | 3031 | 0.385 | 2859 | 30 | 0.000082 [-0.03%, 0.04%] [-0.02%, 0.04%] | 0.6972 | 0.000409 [-0.07%, 0.14%] | 0.7726 |
| f_starter_rate5 | 2155 | 0.2738 | 1958 | 26 | 0.000144 [-0.05%, 0.07%] [-0.05%, 0.08%] | 0.6807 | 0.000601 [-0.20%, 0.25%] | 0.6907 |
| f_b2b | 3124 | 0.3968 | 2951 | 30 | 0.000047 [-0.02%, 0.03%] [-0.02%, 0.03%] | 0.6417 | -0.000041 [-0.07%, 0.09%] | 0.4698 |
| f_rest_days | 3124 | 0.3968 | 2951 | 30 | 0.000099 [-0.01%, 0.03%] [-0.01%, 0.03%] | 0.8391 | 0.000162 [-0.05%, 0.09%] | 0.6962 |
| combo_ask_dispersion | 7872 | 1.0 | 7542 | 43 | 0.000152 [0.00%, 0.04%] [0.00%, 0.03%] | 0.9800 | 0.000338 [-0.00%, 0.08%] | 0.9700 |
| combo_same_game_share | 7872 | 1.0 | 7542 | 43 | 0.000088 [-0.01%, 0.03%] [-0.01%, 0.03%] | 0.8406 | 0.000186 [-0.04%, 0.08%] | 0.7546 |

Leg-level WF OOS ROI cells (high/low vs prior-train median; fee-adjusted at real asks) and their price-matched placebo p-values, plus combo-level feature Brier/logloss tests, are in the metrics JSON (`feature_roi_cells_leg`, `feature_calibration_combo`). No feature cell passes BH/Holm; no feature improves both Brier and log-loss with clustered CI lower < 0 and survives multiplicity.

## 7. Verdict, strongest counterargument, confidence

- **Verdict: NO EDGE.** EDGE=False; DEPLOYABLE_FIX=False.
- **Strongest counterargument first:** Real fills are Blaine-selected tickets (mostly long cross-game/cross-sport lottery combos; only 16 same-game primary and 83 same-player-present fills) and the fixed Dec test window has only 7 ET dates, so class-level prices and realized joint hit rates are selected and low-power; also markup rises mechanically with leg count, so raw class differences are confounded.
- **Confidence:** high that no executable combo/singles rule in the real-fill sample has positive fee-adjusted OOS ROI (all class cells negative, n=321 combos / 41 ET dates); low-to-moderate for fine-grained same-game / same-player class claims because same-game primary combos are n=16 (1 hit) and same-player-present n=83 (0 hits), and the fixed Dec test split has only 7 ET dates (<15 gate)
- **Mechanism:** the RFQ fill markup over the product of leg asks is above 1 in every class, while realized joint hit rate is below the product of asks (multi-leg vig compounds in the asks) and pair-level realized dependence is ~1.0. Therefore the correlation-type classes do not identify a class where markup is below realized dependence; all real combo classes are -EV vs placing the legs as singles, and the data give no OOS-positive rule.
- **What would change this:** more same-game / same-player primary combos (currently n=16 / 83 with 1 / 0 hits), multi-month real fills, and a full F3 with combo quotes (F3 currently has 0 combo tickers).

## 8. Artifacts and hygiene

- Report: `research/freebuff_runs/fbq849_corr_rfq_correlation_tax_by_type_real_fills.md`
- Metrics: `research/freebuff_runs/fbq849_corr_rfq_correlation_tax_by_type_real_fills.json`
- Script: `research/freebuff_runs/fbq849_corr_rfq_correlation_tax_by_type_real_fills.py`
- OOS predictions CSV: none (verdict NO EDGE; not written per artifact rule).
- No intermediate prediction parquet/CSV dumps; panel computed in memory. No shared input modified; no SQLite opened; no bets/APIs/secrets/live wiring; no git commit/push.

