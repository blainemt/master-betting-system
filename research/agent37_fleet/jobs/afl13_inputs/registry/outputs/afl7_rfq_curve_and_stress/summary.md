# AFL-7 — RFQ fill curve, preregistered stress tests, and pregame bust drivers

Research/paper only. No live models, parlay builders, or trading scripts were changed; no protected databases were opened; no git push; no real bets.

## Verdict

**0 candidates promoted.** The ledger contains 1062 tests (1039 with computable p-values). 85 pass global BH and 26 pass global Bonferroni, but none is a robust standalone profitable strategy.

Short combos fill much closer to posted prices than AFL-6 assumed. The 3-leg highest-ask rollover changes from −7.4% under the AFL-6 coarse haircut to +6.0% under the fine actual-fill curve, but this remains statistically weak.

## Batch telemetry

| Batch ID | Shards | Wall time | Estimated cost | Deleted | cleanup_errors | Remaining balance |
|---|---|---|---|---|---|---|
| `4d033699f4be424c9f0b681db63d23f1` | 36/36 | 55.1 s | 0.00776 USD | 36/36 | [] | $55.61 |

Each sandbox used 2 vCPU / 4 GB. Other bots’ sandboxes were left untouched. Auto top-up remains off.

## Data and cutoff

All 36 shards verified every staged parquet date: maximum game date **2026-12-26**, rows dated ≥ 2026-12-27 = **0**, final-holdout rows = **0**. Games spanning multiple dates: 0. Only the core six sports were retained; NCAAB remains shadow-only.

“Pregame” follows AFL-6: legs not flagged as in-game. This includes legs with unknown timing. A separate confirmed-pregame sensitivity excludes unknown timing.

## Track 1 — RFQ fill ratio and combo fees

Inventory: 1438 safe candidate files, listed in `rfq_inventory.csv`. Deduplicated usable data: **431 actual fills across 43 dates** and **265 quote-only RFQs across 6 dates**. AFL-6 used 182 rows because it required both multipliers on a single row and lost many records without a slate date. AFL-7 merges records for the same combo, accepts equivalent all-in fields, and reconstructs missing posted prices from leg asks. The primary curve uses actual fills only.

| Posted multiplier | Fills | Dates | Median all-in ratio | 95% date-bootstrap CI | Isotonic | Log-linear | Log-log |
|---|---|---|---|---|---|---|---|
| 1.1-2x | 8 | 5 | 0.984 | 0.966–1.083 | 0.984 | 1.063 | 1.110 |
| 2-3x | 5 | 5 | 0.966 | 0.909–0.996 | 0.974 | 1.016 | 1.039 |
| 3-5x | 12 | 9 | 0.977 | 0.906–0.984 | 0.974 | 0.975 | 0.981 |
| 5-10x | 11 | 8 | 0.846 | 0.779–0.968 | 0.909 | 0.924 | 0.913 |
| 10-20x | 22 | 11 | 0.940 | 0.800–0.960 | 0.909 | 0.866 | 0.841 |
| 20-50x | 29 | 16 | 0.744 | 0.620–0.849 | 0.744 | 0.787 | 0.752 |
| 50-100x | 53 | 22 | 0.724 | 0.607–0.859 | 0.724 | 0.711 | 0.676 |
| 100-250x | 82 | 33 | 0.648 | 0.587–0.798 | 0.648 | 0.642 | 0.613 |
| 250x+ | 209 | 37 | 0.442 | 0.379–0.511 | 0.442 | 0.444 | 0.464 |

Pooled 1.1–5x: 25 fills on 18 dates, median **0.977**, 95% CI **0.960–0.984**. Each dataset used 5,000 date-clustered bootstrap draws. The parametric fits exceed 1 at the shortest multipliers, which is not supported by the observed fills; empirical and isotonic curves are preferred.

| RFQ dataset | Rows | 1.1–5x rows | 1.1–5x median | 95% CI | 3-leg rollover ROI |
|---|---|---|---|---|---|
| actual_fills | 431 | 25 | 0.977 | 0.960–0.984 | +6.0% |
| quote_only | 265 | 67 | 0.976 | 0.867–0.989 | +5.3% |
| combined_fills_quotes | 646 | 86 | 0.977 | 0.929–0.985 | +5.5% |
| explicit_posted_fills | 303 | 13 | 0.979 | 0.966–0.985 | +6.1% |
| short_2_to_5_legs | 65 | 58 | 0.956 | 0.843–0.985 | +5.2% |
| afl6_original | 182 | 4 | 0.980 | 0.909–1.036 | +8.9% |
| reconstructed_posted_fills | 128 | 12 | 0.972 | 0.851–0.984 | +4.1% |
| exclude_ncaab_fills | 316 | 19 | 0.977 | 0.966–0.983 | +5.4% |
| walk_forward_fills | 431 | 25 | 0.977 | 0.960–0.984 | +6.0% |

**Fees.** Across 364 distinct exchange fill records (338 combos), all 364 were taker fills. Recorded fees total $44.49, versus $44.47 from 0.07 × contracts × price × (1 − price); maximum absolute difference per fill was 0.00010 USD. 331 of 338 matched receipts agree within 1% with the fee-inclusive multiplier, and none agree with the pre-fee multiplier. Therefore all-in fill ratios already include the taker fee. Pre-fee quotes were converted to all-in exactly once. Adding another fee would double count it.

| K | Slates | Hit rate | Posted ROI | Empirical ROI | Isotonic | Log-linear | Log-log | RFQ-bootstrap ROI 95% CI | Break-even ratio | Break-even vs 1.1–5x CI |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 43 | 90.7% | -4.5% | -4.9% | — | — | — | — | 1.047 | single leg |
| 2 | 39 | 92.3% | +1.4% | -0.2% | -0.2% | +11.6% | +18.7% | -2.0% to +9.8% | 0.986 | above ci |
| 3 | 39 | 92.3% | +7.7% | +6.0% | +6.0% | +17.9% | +25.0% | +4.1% to +16.6% | 0.928 | below ci |
| 4 | 36 | 83.3% | +4.2% | +2.5% | +2.5% | +13.3% | +19.8% | +0.7% to +12.8% | 0.960 | below ci |
| 5 | 35 | 74.3% | -0.4% | -2.2% | -2.1% | +7.6% | +13.4% | -3.9% to +6.7% | 1.004 | above ci |

K=1 is a direct single-leg purchase with the Kalshi taker fee. Break-even ratio = number of tickets / sum of winning posted multipliers. The RFQ-bootstrap interval reflects pricing uncertainty only; outcome uncertainty is larger.

| K | Date-bootstrap ROI 95% CI | t game | t date | Excl. top 1 | Excl. top 3 | Walk-forward RFQ ROI |
|---|---|---|---|---|---|---|
| 1 | -14.9% to +3.2% | -1.02 | -1.02 | -5.5% | -6.6% | — |
| 2 | -10.1% to +7.9% | -0.05 | -0.05 | -1.1% | -2.1% | +0.4% |
| 3 | -4.7% to +15.0% | 1.14 | 1.14 | +4.6% | +3.2% | +6.6% |
| 4 | -14.2% to +17.7% | 0.30 | 0.30 | +0.0% | -2.8% | -0.1% |
| 5 | -22.7% to +17.2% | -0.21 | -0.21 | -5.8% | -10.2% | -4.8% |

## Track 2 — Preregistered stress tests

Structure A retains the AFL-6 construction: highest ask, ask ≥ 0.80, pregame, maximum one leg per game, player, and team, up to ten tickets per slate. Structure B removes legs from real tickets and keeps tickets with at least two remaining legs. Structure C uses the AFL-6 distinct-leg baseline with ask ≥ 0.80. The primary Track 2 family contains 14 tests.

| Structure | N | Dates | Net ROI | Date-bootstrap 95% CI | First half | Second half | LODO range | Excl. top 1 | Excl. top 3 | t game / date |
|---|---|---|---|---|---|---|---|---|---|---|
| A, K=12, all_core | 165 | 25 | -1.4% | -19.4% to +15.0% | +8.1% | -7.7% | -5.4% to +1.6% | -4.0% | -8.0% | -0.13 / -0.16 |
| A, K=12, ex_NCAAB | 138 | 22 | +15.2% | -10.7% to +42.5% | +3.6% | +22.6% | +6.0% to +19.8% | +11.3% | +4.8% | 1.07 / 1.09 |
| A, K=16, all_core | 104 | 17 | +19.3% | -25.3% to +63.8% | +18.6% | +19.9% | +6.4% to +32.0% | +7.3% | -7.6% | 0.73 / 0.82 |
| A, K=16, ex_NCAAB | 58 | 9 | +24.4% | -13.2% to +67.5% | +73.0% | +4.3% | +17.0% to +42.4% | +15.0% | -1.5% | 1.19 / 1.13 |
| B, remove in-game and ask<0.88 | 300 | 38 | +8.4% | -34.5% to +62.4% | -8.0% | +15.1% | -12.5% to +15.3% | -12.3% | -22.6% | 0.33 / 0.34 |
| B, remove in-game and ask<0.85 | 322 | 39 | -46.1% | -70.1% to -9.0% | +9.4% | -68.3% | -59.2% to -42.2% | -50.0% | -57.6% | -4.02 / -2.93 |
| B, remove in-game and ask<0.90 | 274 | 38 | -22.5% | -48.2% to +4.6% | -11.7% | -26.8% | -28.9% to -17.3% | -28.5% | -32.0% | -1.85 / -1.61 |
| C, ALL | 4189 | 40 | +0.2% | -0.5% to +1.0% | +0.4% | +0.1% | -0.0% to +0.3% | +0.1% | +0.1% | 0.28 / 0.41 |
| C, NBA | 2617 | 33 | +0.7% | -0.1% to +1.5% | +0.6% | +0.7% | +0.5% to +0.8% | +0.6% | +0.6% | 1.02 / 1.72 |

| Structure | AFL-6 coarse / single | Fine empirical | Isotonic | Log-linear | Extra fee (double count) |
|---|---|---|---|---|---|
| A, K=12, all_core | -12.2% | -1.4% | -0.5% | +4.3% | -5.2% |
| A, K=12, ex_NCAAB | +4.1% | +15.2% | +17.2% | +22.3% | +10.5% |
| A, K=16, all_core | +9.0% | +19.3% | +20.3% | +21.7% | +13.4% |
| A, K=16, ex_NCAAB | +15.1% | +24.4% | +28.0% | +31.1% | +18.6% |
| B, remove in-game and ask<0.88 | -0.9% | +8.4% | +8.1% | +10.8% | +3.4% |
| B, remove in-game and ask<0.85 | -51.3% | -46.1% | -46.1% | -44.4% | -48.4% |
| B, remove in-game and ask<0.90 | -31.1% | -22.5% | -22.6% | -18.2% | -25.1% |
| C, ALL | single: +0.2% | +5.3% | +5.3% | +17.2% | — |
| C, NBA | single: +0.7% | +1.4% | +1.4% | +12.7% | — |

For C, the RFQ columns are a separate daily 3-leg combo built from the filtered legs; standalone single legs pay only the direct taker fee.

| Improvement test | Improvement (pp) | Resulting net ROI | t game | t date | Global BH q | Bonferroni within Track 2 | Global Bonferroni |
|---|---|---|---|---|---|---|---|
| B, remove in-game and ask<0.88, paired improvement vs baseline | +86.3 | +8.4% | 3.02 | 3.19 | 0.0417 | 0.0417 | 1.0000 |
| B, remove in-game and ask<0.85, paired improvement vs baseline | +33.3 | -46.1% | 2.22 | 4.17 | 0.1944 | 0.3895 | 1.0000 |
| B, remove in-game and ask<0.90, paired improvement vs baseline | +54.1 | -22.5% | 2.83 | 2.77 | 0.0858 | 0.1232 | 1.0000 |
| C, ALL, improvement vs baseline | +1.7 | +0.2% | 4.15 | 3.83 | 0.0097 | 0.0058 | 0.4407 |
| C, NBA, improvement vs baseline | +1.9 | +0.7% | 3.63 | 3.30 | 0.0348 | 0.0320 | 1.0000 |

## Track 3 — Pregame bust drivers and closing lines

Closing lines were read from data/odds_api_historical/event_odds/ (close and close_alts) and joined by sport, date, and team using AFL-4’s team mapping and aliases. Matched 812 of 1269 games: MLB 0/9, NBA 325/333, NCAAB 54/245, NCAAF 0/247, NFL 162/162, NHL 271/273. Where available, previously extracted direct main closing lines were used; otherwise the main line was derived from two-sided de-vigged alternate closing lines. College coverage is limited because NCAAB and NCAAF closing exports begin December 15. None of the 25 available NCAAF closing games matched ticket games under the reused team mapping. No MLB closing lines were available.

| Ask ≥ | Player-prop contrast | Exposed n | Exposed bust | Comparison n | Comparison bust | Ask-adjusted difference (pp) | t game / date |
|---|---|---|---|---|---|---|---|
| 0.80 | abs closing spread >= 7.5 | 1521 | 12.0% | 2582 | 10.6% | +1.7 | 1.48 / 1.38 |
| 0.80, favorite | abs closing spread >= 7.5 | 819 | 12.1% | 1288 | 9.9% | +2.5 | 1.66 / 1.75 |
| 0.80, underdog | abs closing spread >= 7.5 | 702 | 11.8% | 1292 | 11.3% | +0.8 | 0.42 / 0.57 |
| 0.80 | abs closing spread >= 10.5 | 686 | 11.5% | 3417 | 11.0% | +1.8 | 1.31 / 1.09 |
| 0.80, favorite | abs closing spread >= 10.5 | 377 | 10.1% | 1730 | 10.9% | +0.5 | 0.27 / 0.30 |
| 0.80, underdog | abs closing spread >= 10.5 | 309 | 13.3% | 1685 | 11.2% | +3.3 | 1.26 / 1.27 |
| 0.80 | abs closing spread >= 13.5 | 194 | 7.7% | 3909 | 11.3% | -1.8 | -1.77 / -1.87 |
| 0.80, favorite | abs closing spread >= 13.5 | 117 | 6.8% | 1990 | 11.0% | -2.5 | -1.22 / -1.20 |
| 0.80, underdog | abs closing spread >= 13.5 | 77 | 9.1% | 1917 | 11.6% | -0.8 | -0.31 / -0.36 |
| 0.80 | favorite vs underdog | 2551 | 10.6% | 2390 | 11.2% | -0.6 | -0.54 / -0.64 |
| 0.80 | high vs low closing total | 2216 | 11.0% | 2620 | 10.7% | +0.1 | 0.06 / 0.08 |
| 0.85 | abs closing spread >= 7.5 | 1295 | 10.0% | 2116 | 8.5% | +1.6 | 1.41 / 1.30 |
| 0.85, favorite | abs closing spread >= 7.5 | 702 | 10.1% | 1052 | 7.4% | +2.6 | 1.68 / 1.70 |
| 0.85, underdog | abs closing spread >= 7.5 | 593 | 9.9% | 1064 | 9.5% | +0.5 | 0.29 / 0.35 |
| 0.85 | abs closing spread >= 10.5 | 617 | 10.0% | 2794 | 8.8% | +1.8 | 1.53 / 1.46 |
| 0.85, favorite | abs closing spread >= 10.5 | 336 | 8.9% | 1418 | 8.4% | +1.3 | 0.75 / 0.92 |
| 0.85, underdog | abs closing spread >= 10.5 | 281 | 11.4% | 1376 | 9.3% | +2.5 | 1.19 / 1.19 |
| 0.85 | abs closing spread >= 13.5 | 177 | 6.2% | 3234 | 9.2% | -1.9 | -1.82 / -1.87 |
| 0.85, favorite | abs closing spread >= 13.5 | 104 | 3.8% | 1650 | 8.8% | -3.6 | -1.71 / -1.82 |
| 0.85, underdog | abs closing spread >= 13.5 | 73 | 9.6% | 1584 | 9.7% | +0.6 | 0.25 / 0.30 |
| 0.85 | favorite vs underdog | 2110 | 8.4% | 1977 | 9.6% | -1.1 | -1.08 / -1.25 |
| 0.85 | high vs low closing total | 1823 | 8.9% | 2163 | 9.0% | -0.2 | -0.23 / -0.31 |

Spread thresholds apply to NBA, NFL, and NCAAB. High and low totals are relative to the median of earlier closing totals in the same sport. Sport-specific results are in summary.json.

| Dimension | Group | Legs | Bust rate | Mean ask | Bust − implied (pp) | Net ROI | t game / date |
|---|---|---|---|---|---|---|---|
| family | 3PM | 825 | 9.2% | 0.896 | -1.2 | +0.7% | -1.17 / -1.15 |
| family | AST | 703 | 11.4% | 0.906 | +2.0 | -2.9% | 1.71 / 1.55 |
| family | Goals | 146 | 7.5% | 0.904 | -2.1 | +1.8% | -0.93 / -2.20 |
| family | ML | 51 | 13.7% | 0.872 | +0.9 | -1.9% | 0.17 / 0.14 |
| family | NHL Points | 644 | 10.1% | 0.875 | -2.4 | +1.9% | -1.78 / -1.74 |
| family | Other | 184 | 13.0% | 0.884 | +1.5 | -2.5% | 0.86 / 0.72 |
| family | PRA | 82 | 18.3% | 0.853 | +3.6 | -5.0% | 0.70 / 0.61 |
| family | PTS | 748 | 13.1% | 0.887 | +1.8 | -2.9% | 1.37 / 1.66 |
| family | Passing | 55 | 14.5% | 0.897 | +4.2 | -5.3% | 0.97 / 1.08 |
| family | REB | 1196 | 9.2% | 0.899 | -0.9 | +0.3% | -1.14 / -1.05 |
| family | Receiving | 290 | 13.8% | 0.887 | +2.5 | -3.9% | 0.97 / 1.08 |
| family | Rushing | 76 | 15.8% | 0.890 | +4.8 | -6.6% | 1.29 / 1.10 |
| family | Spread | 385 | 13.5% | 0.875 | +1.0 | -2.1% | 0.53 / 0.52 |
| family | Total | 598 | 13.0% | 0.878 | +0.9 | -1.8% | 0.47 / 0.35 |
| ask_band | 0.80-0.85 | 1166 | 20.2% | 0.821 | +2.3 | -4.0% | 1.77 / 1.71 |
| ask_band | 0.85-0.90 | 1927 | 11.9% | 0.872 | -0.9 | +0.2% | -1.37 / -1.52 |
| ask_band | 0.90-0.95 | 2284 | 8.4% | 0.920 | +0.4 | -0.9% | 0.54 / 0.58 |
| ask_band | 0.95+ | 606 | 3.5% | 0.965 | -0.0 | -0.2% | -0.01 / -0.01 |
| side | no | 3500 | 10.4% | 0.891 | -0.5 | -0.2% | -0.86 / -1.02 |
| side | yes | 2483 | 12.5% | 0.889 | +1.4 | -2.4% | 1.71 / 1.79 |

No NHL shots-on-goal (SOG) legs were present in the staged real-Kalshi ticket data or the supplemental forward Kalshi export, so SOG could not be estimated.

| Ask ≥ | YES-floor pairs | Pairs | Games | Both bust | Independent expectation | Lift | Covariance t game / date |
|---|---|---|---|---|---|---|---|
| 0.80 | same_game_different_players | 4090 | 205 | 1.22% | 0.94% | 1.30 | 0.58 / 0.67 |
| 0.80 | cross_game | 4103 | 222 | 1.36% | 0.93% | 1.47 | 1.50 / 1.65 |
| 0.80 | same_game_same_team | 1877 | 194 | 1.44% | 0.94% | 1.53 | 1.24 / 1.15 |
| 0.80 | same_game_opponents | 2213 | 184 | 1.04% | 0.94% | 1.11 | -0.57 / -0.65 |
| 0.80 | same_game_close_ge_7.5 | 1488 | 68 | 1.75% | 0.92% | 1.89 | 0.26 / 0.39 |
| 0.80 | same_game_close_lt_7.5 | 2601 | 136 | 0.92% | 0.95% | 0.98 | 0.58 / 0.50 |
| 0.80 | cross_game_anchor_close_ge_7.5 | 1499 | 74 | 2.20% | 0.93% | 2.38 | 1.88 / 2.56 |
| 0.80 | same_game_close_ge_10.5 | 654 | 32 | 1.53% | 0.83% | 1.83 | -0.02 / -0.04 |
| 0.80 | same_game_close_lt_10.5 | 3435 | 172 | 1.16% | 0.96% | 1.22 | 0.63 / 0.72 |
| 0.80 | cross_game_anchor_close_ge_10.5 | 659 | 35 | 1.97% | 0.94% | 2.09 | 1.63 / 1.47 |
| 0.80 | same_game_close_ge_13.5 | 164 | 11 | 0.61% | 0.73% | 0.83 | -1.09 / -1.10 |
| 0.80 | same_game_close_lt_13.5 | 3925 | 193 | 1.25% | 0.95% | 1.32 | 0.71 / 0.85 |
| 0.80 | cross_game_anchor_close_ge_13.5 | 167 | 12 | 0.00% | 0.94% | 0.00 | -1.12 / -1.11 |
| 0.80 | same_game_final_blowout | 527 | 17 | 2.09% | 0.96% | 2.17 | -0.68 / -0.59 |
| 0.80 | same_game_final_close | 1563 | 76 | 1.28% | 0.97% | 1.32 | 0.47 / 0.60 |
| 0.80 | cross_game_anchor_final_blowout | 528 | 18 | 2.65% | 0.94% | 2.81 | 1.82 / 1.41 |
| 0.85 | same_game_different_players | 3170 | 196 | 0.85% | 0.70% | 1.21 | 0.11 / 0.11 |
| 0.85 | cross_game | 3210 | 217 | 0.78% | 0.71% | 1.09 | -0.50 / -0.50 |
| 0.85 | same_game_same_team | 1448 | 184 | 1.10% | 0.70% | 1.58 | 0.90 / 0.87 |
| 0.85 | same_game_opponents | 1722 | 172 | 0.64% | 0.70% | 0.91 | -0.98 / -1.15 |
| 0.85 | same_game_close_ge_7.5 | 1192 | 67 | 1.26% | 0.72% | 1.75 | 0.15 / 0.18 |
| 0.85 | same_game_close_lt_7.5 | 1977 | 128 | 0.61% | 0.69% | 0.88 | -0.00 / -0.00 |
| 0.85 | cross_game_anchor_close_ge_7.5 | 1207 | 73 | 1.16% | 0.72% | 1.61 | -0.01 / -0.01 |
| 0.85 | same_game_close_ge_10.5 | 551 | 32 | 1.09% | 0.69% | 1.58 | -0.40 / -0.70 |
| 0.85 | same_game_close_lt_10.5 | 2618 | 163 | 0.80% | 0.70% | 1.14 | 0.31 / 0.32 |
| 0.85 | cross_game_anchor_close_ge_10.5 | 557 | 35 | 1.26% | 0.76% | 1.66 | 0.22 / 0.23 |
| 0.85 | same_game_close_ge_13.5 | 142 | 11 | 0.00% | 0.64% | 0.00 | -1.34 / -1.37 |
| 0.85 | same_game_close_lt_13.5 | 3027 | 184 | 0.89% | 0.70% | 1.27 | 0.25 / 0.27 |
| 0.85 | cross_game_anchor_close_ge_13.5 | 145 | 12 | 1.38% | 0.77% | 1.79 | 1.81 / 1.79 |
| 0.85 | same_game_final_blowout | 411 | 17 | 1.46% | 0.74% | 1.96 | -0.20 / -0.18 |
| 0.85 | same_game_final_close | 1248 | 76 | 1.28% | 0.78% | 1.63 | 0.81 / 1.02 |
| 0.85 | cross_game_anchor_final_blowout | 413 | 18 | 0.97% | 0.72% | 1.35 | -0.74 / -0.75 |

Pairs use one YES floor per player per game and exclude same-player pairs. Final-margin results are postgame diagnostics only; final blowout thresholds were NBA 20, NFL 17, NCAAB 20, NCAAF 21, NHL 3, and MLB 5.

- Walk-forward blowout veto, Pregame props: 1258 of 4596 forward legs vetoed; ROI -1.0% → -0.3% (+0.8 pp), t game/date 2.01 / 1.64; clears walk-forward gate: **False**.
- Walk-forward blowout veto, Track 2 filtered legs: 501 of 3912 forward legs vetoed; ROI -0.0% → +0.2% (+0.2 pp), t game/date 0.95 / 1.61; clears walk-forward gate: **False**.

## Track 4 — Walk-forward portfolio synthesis

Each evaluated slate uses an RFQ curve fitted only on earlier dates. All bankroll strategies start with $1. Quarter-Kelly is capped at 25% of bankroll and uses only prior outcomes. bank_50c withdraws up to $0.50 of profit after each win. Flat betting contributes $1 per slate; its ending value is $1 plus cumulative profit. The blowout veto did not clear its walk-forward gate, so it was not applied.

| K | Pool | Slates | Hit | Flat ROI | 95% CI | Flat | ¼ Kelly | Bank $0.50 | Stop 2x | Stop 3x | Stop 5x | Compound |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | baseline | 35 | 91.4% | -3.8% | -14.7% to +5.0% | -$0.27 | $1.00 | $0.68 | $0.00 | $0.00 | $0.00 | $0.00 |
| 1 | filtered | 32 | 93.8% | -2.3% | -12.3% to +4.6% | -$0.33 | $1.00 | $0.44 | $0.00 | $0.00 | $0.00 | $0.00 |
| 2 | baseline | 31 | 96.8% | +3.1% | -5.1% to +8.5% | $1.96 | $1.00 | $0.82 | $2.01 | $0.00 | $0.00 | $0.00 |
| 2 | filtered | 31 | 96.8% | +3.6% | -4.6% to +9.0% | $2.11 | $1.00 | $0.90 | $2.06 | $0.00 | $0.00 | $0.00 |
| 3 | baseline | 31 | 96.8% | +9.1% | -0.2% to +16.0% | $3.82 | $1.03 | $1.81 | $2.11 | $3.63 | $5.27 | $0.00 |
| 3 | filtered | 30 | 96.7% | +8.3% | -0.6% to +14.1% | $3.50 | $1.02 | $1.93 | $2.13 | $3.67 | $5.28 | $0.00 |
| 4 | baseline | 29 | 86.2% | +4.0% | -13.5% to +19.0% | $2.15 | $0.93 | $2.89 | $2.15 | $3.28 | $5.12 | $0.00 |
| 4 | filtered | 28 | 85.7% | +2.2% | -15.0% to +16.7% | $1.63 | $0.96 | $3.02 | $2.15 | $3.32 | $5.17 | $0.00 |
| 5 | baseline | 28 | 78.6% | +1.5% | -20.1% to +22.1% | -$0.55 | $0.75 | $3.07 | $2.58 | $3.60 | $5.73 | $0.00 |
| 5 | filtered | 27 | 74.1% | -5.9% | -27.9% to +14.7% | -$0.50 | $0.98 | $2.60 | $2.58 | $3.64 | $5.79 | $0.00 |
| 10 | baseline | 24 | 50.0% | -17.1% | -51.5% to +20.4% | -$0.54 | $0.78 | $1.50 | $4.95 | $4.95 | $7.11 | $0.00 |
| 10 | filtered | 21 | 57.1% | -1.8% | -40.3% to +38.8% | -$0.51 | $0.80 | $3.00 | $4.95 | $4.95 | $7.11 | $0.00 |
| 12 | baseline | 21 | 47.6% | -4.4% | -51.4% to +48.4% | -$0.18 | $0.85 | $2.50 | $2.22 | $8.41 | $8.41 | $0.00 |
| 12 | filtered | 17 | 52.9% | +1.1% | -48.1% to +54.0% | -$0.90 | $0.82 | $2.00 | $2.22 | $10.56 | $10.56 | $0.00 |
| 16 | baseline | 16 | 31.2% | -32.6% | -77.9% to +20.9% | -$0.31 | $0.90 | $1.00 | $2.84 | $4.36 | $0.00 | $0.00 |
| 16 | filtered | 15 | 33.3% | -19.1% | -74.4% to +43.3% | -$0.31 | $0.90 | $1.00 | $2.84 | $4.36 | $0.00 | $0.00 |

**Break-even leg calibration edge**, in percentage points added uniformly to every leg’s ask, assuming independent legs. Negative values mean the ticket can tolerate some underperformance.

| K | Pool | Mean ask | Posted | All-in empirical | RFQ lower band | RFQ upper band | Extra fee (double count) |
|---|---|---|---|---|---|---|---|
| 1 | baseline | 0.950 | -0.00 | +0.35 | — | — | +0.35 |
| 1 | filtered | 0.959 | -0.00 | +0.28 | — | — | +0.28 |
| 2 | baseline | 0.956 | -0.00 | +0.81 | +1.78 | -2.72 | +1.05 |
| 2 | filtered | 0.954 | -0.00 | +0.78 | +1.74 | -2.71 | +1.04 |
| 3 | baseline | 0.953 | -0.00 | +0.53 | +1.13 | -1.81 | +0.80 |
| 3 | filtered | 0.953 | -0.00 | +0.52 | +1.11 | -1.82 | +0.79 |
| 4 | baseline | 0.948 | -0.00 | +0.39 | +0.83 | -1.86 | +0.69 |
| 4 | filtered | 0.948 | -0.00 | +0.39 | +0.82 | -1.87 | +0.68 |
| 5 | baseline | 0.946 | -0.00 | +0.32 | +0.69 | -1.45 | +0.62 |
| 5 | filtered | 0.946 | -0.00 | +0.31 | +0.65 | -1.49 | +0.61 |
| 10 | baseline | 0.937 | -0.00 | +0.24 | +0.56 | -0.48 | +0.53 |
| 10 | filtered | 0.941 | -0.00 | +0.20 | +0.48 | -0.53 | +0.47 |
| 12 | baseline | 0.935 | -0.00 | +0.24 | +0.59 | -0.21 | +0.51 |
| 12 | filtered | 0.942 | -0.00 | +0.20 | +0.54 | -0.25 | +0.46 |
| 16 | baseline | 0.934 | -0.00 | +0.29 | +0.62 | +0.04 | +0.53 |
| 16 | filtered | 0.938 | -0.00 | +0.20 | +0.50 | -0.01 | +0.45 |

## Promotion and limitations

Promotion required a non-shadow core-sport strategy, at least 30 forward games and 5 forward dates, game- and date-clustered t ≥ 3, global BH q ≤ 0.05, global Bonferroni p ≤ 0.05, positive net ROI, and positive ROI after removing the top payout. Three Track 2 improvement tests pass Bonferroni within the 14-test preregistered family, but they measure improvement over a losing baseline rather than significant standalone profit.

Two secondary tests passed global Bonferroni only because a confirmed-pregame 3-leg combination won all 10 of its tickets and the parametric curves priced those tickets above the posted multiplier. They have fewer than 30 forward games and were not promoted.

All historical dates through December 26 were already examined in AFL-6, so the internal forward splits are not an untouched holdout. The leg universe also contains only legs selected for real tickets.

## Recommendation for AFL-8

For AFL-8, freeze the 3-leg highest-ask pregame rollover and the filtered-leg rule as paper candidates. Use additional safe historical RFQ data to evaluate a single preregistered 3-leg, cross-game structure excluding NCAAB, with contemporaneous all-in quotes, and compare flat staking with stopping at a fixed profit target. Keep December 27 onward and the final holdout untouched.

AFL-8 was not launched.

## Files

- Output directory: /workspace/master-betting/research/agent37_fleet/outputs/afl7_rfq_curve_and_stress
- Worker: /workspace/master-betting/research/agent37_fleet/jobs/afl7_worker.py
- Inputs: /workspace/master-betting/research/agent37_fleet/jobs/afl7_inputs
- Preregistration: /workspace/master-betting/research/agent37_fleet/jobs/afl7_preregistration.json
