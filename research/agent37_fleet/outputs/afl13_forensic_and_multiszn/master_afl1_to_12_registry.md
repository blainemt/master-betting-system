# Master registry — AFL-1 through AFL-12

Research and paper trading only. Data cutoff: 2026-12-26.

- Batches: **12**
- Shards: **432** completed logical shards; **522** launched including retries and staging.
- Estimated Agent37 spend: **$0.3793**
- Hypotheses: **29,685** unique within batch; **28,690** distinct names across batches; 29,836 logged records.
- Promoted after review: **0**

| Batch | Study | Final shards | Launched shards | Cost USD | Unique hypotheses | Source |
|---|---|---:|---:|---:|---:|---|
| AFL-1 | AFL-1 — First parallel Agent37 Tier 2 batch: multi-sport walk-forward calibration / edge / right-tail, Kalshi combos, Dabble | 39 | 39 | 0.06541 | 37 | summary excerpt |
| AFL-2 | AFL-2 right-tail and calibration sweep | 44 | 60 | 0.07306 | 1198 | candidates |
| AFL-3 | AFL-3: real Kalshi ask stress test and NBA 0.90-0.95 shrinkage | 12 | 25 | 0.02112 | 3006 | ledger |
| AFL-4 | AFL-3 spec sweep: priced tail-total NO boosters, piecewise calibration, availability-featured right tail | 42 | 47 | 0.05647 | 496 | candidates |
| AFL-5 | AFL-5 — Why high-probability Kalshi legs bust, and can we avoid the busts before placement? | 43 | 86 | 0.07748 | 759 | ledger |
| AFL-6 | AFL-6 — Ticket structure, exposure caps, pregame gate, and RFQ-aware multi-leg economics | 36 | 36 | 0.01681 | 1909 | ledger |
| AFL-7 | AFL-7 — RFQ fill curve, preregistered stress tests, and pregame bust drivers | 36 | 36 | 0.00776 | 1062 | ledger |
| AFL-8 | AFL-8 — Full-board versus selected-ticket 3-leg rollover audit | 36 | 36 | 0.00841 | 1119 | ledger |
| AFL-9 | AFL-9 — Full-board bust prediction, contrarian fades, and 3-leg paper tickets | 36 | 36 | 0.00776 | 1233 | ledger |
| AFL-10 | AFL-10 — Liquid residual bust models, passive execution, and cross-book dislocations | 36 | 41 | 0.01088 | 5441 | ledger |
| AFL-11 | AFL-11 — Passive maker fills, structural pockets, pregame steam, and Dabble payouts | 36 | 36 | 0.01272 | 11128 | ledger |
| AFL-12 | AFL-12 — Post-steam maker orders, sportsbook lead-lag, historical odds, and Dabble | 36 | 44 | 0.02140 | 2297 | ledger |

## Closed dead-end registry

Do not repeat these studies on the same historical data. Reopen only with materially new point-in-time data.

### D1 — Generic calibration and model shrinkage

Batches: AFL-1, AFL-2, AFL-3, AFL-4, AFL-10. Repeated generic calibration and shrinkage did not produce a promotable betting edge.

- AFL-2 (outputs/afl2_right_tail_calibration/summary.md:20): Promoted after caveats: 0.
- AFL-3 (outputs/afl3_kalshi_ask_shrinkage/summary.md:7): **No AFL-3 candidate is promoted.** Across 327 eligible hypotheses, 0 cleared game-clustered and date-clustered |t| >= 3.0 in the beneficial direction together with BH q <= 0.05 and Bonferroni <= 0.05.

### D2 — Right-tail totals and alternate-line boosters

Batches: AFL-2, AFL-4. Right-tail and priced tail-total sweeps did not clear the promotion bar.

- AFL-4 (outputs/afl3_priced_tail_and_piecewise_cal/summary.md:32): **0 non-shadow candidates promoted.**

### D3 — Long-ticket exposure caps and rollover staking

Batches: AFL-6, AFL-7, AFL-8. Exposure caps did not create a stable edge; the selected-ticket three-leg rollover failed on the full board.

- AFL-8 (outputs/afl8_fullboard_3leg_rollover/summary.md:50): | fullboard | baseline | 3 | full | 53 | 159 | 86.8% | -13.2% | -22.8% to -5.2% | -13.0% | -9.2% | -17.0% | -13.7% to -11.5% | -13.7% |

### D4 — Blind high-probability Kalshi favorites and blind contrarian fades

Batches: AFL-8, AFL-9, AFL-10. Kalshi midpoints are well calibrated. Crossing the spread and paying fees removes the apparent edge.

- AFL-8 (outputs/afl8_fullboard_3leg_rollover/summary.md:110): | ALL | mixed | >=0.85 | 38393 | 2012 | 91 | -1.50 | -7.78 / -6.71 | -2.2% | -8.0% | 51 |
- AFL-9 (outputs/afl9_fullboard_bust_and_fade/summary.md:188): | ALL non-shadow, opposite <= 0.15 | 25727 | 8.7% | 0.096 | 0.019 | -15.5% | -5.32 / -6.17 | -16.8% to -14.8% | -15.6% |

### D5 — Passive maker orders assuming no adverse selection

Batches: AFL-10, AFL-11. Hypothetical passive-bid profit disappeared under simulated market fills.

- AFL-11 (outputs/afl11_maker_fills_and_steam/summary.md:29): | 180-60m | bid | cross | 103,360 | 6.9% | -2.47 | 0.18 | -2.66 | 0.83 | -4.4% | -3.8% | -3.47 / -3.51 |

### D6 — NFL passing and NHL spread pockets as structural mispricings

Batches: AFL-10, AFL-11. Multi-season NFL base rates and NHL sportsbook comparisons did not confirm these pockets.

- AFL-11 (outputs/afl11_maker_fills_and_steam/summary.md:171): | 2020-2025 | 2400 | 91.2% | 85.5% | 77.0% | 66.9% | 82.1% | 1403 | 82.4% | -6.7% |
- AFL-11 (outputs/afl11_maker_fills_and_steam/summary.md:153): | NHL all contracts | sb_close | 174/180 | 86.7% | 86.1% | 83.2% | -3.50 | 0 |

### D7 — Post-steam passive bidding conditioned on future quote availability

Batches: AFL-11, AFL-12. Profit was concentrated in a small subset selected by future quote availability.

- AFL-12 (outputs/afl12_steam_maker_and_leadlag/summary.md:14): - Track 1: AFL-11's positive steam result was reproduced, but it is concentrated in a small subset defined by future quote availability. At +2 cents, 113 fills with at least three subsequent observations returned +54.3% (29 games, 6 dates), while the other 1,008 fills returned -1.2%. The original result reversed from +14.5% in the first half to -4.4% in the second half. Causal first-trigger bidding did not establish an edge.

### D8 — Dabble parlays using assumed standard payout tables

Batches: AFL-11, AFL-12. Recorded Dabble results were negative and too few payout adjustments were recorded.

- AFL-11 (outputs/afl11_maker_fills_and_steam/summary.md:267): Actual Dabble results ledger: 12 entries, USD 22.23 staked, USD 4.82 returned (-78.3%). The separate actual leg ledger contains 215 wins and 172 losses across 24 slips.

### Additional families with only negative recorded ROI

53 families had at least three ROI tests, all negative. The complete list is in the JSON registry.

| Batch | Family | Tests | Median ROI |
|---|---|---:|---:|
| AFL-11 | Dabble / all_in / 2 / p_sportsbook / forward | 6 | -100.0% |
| AFL-11 | Dabble / all_in / 2 / p_sportsbook / full | 6 | -100.0% |
| AFL-11 | Dabble / all_in / 5 / p_kalshi / forward | 6 | -100.0% |
| AFL-11 | Dabble / all_in / 5 / p_kalshi / full | 6 | -100.0% |
| AFL-11 | Dabble / all_in / 6 / p_kalshi / forward | 6 | -100.0% |
| AFL-11 | Dabble / all_in / 6 / p_kalshi / full | 6 | -100.0% |
| AFL-11 | Dabble / hedge / 6 / p_kalshi / forward | 6 | -100.0% |
| AFL-11 | Dabble / hedge / 6 / p_kalshi / full | 6 | -100.0% |
| AFL-11 | Dabble / all_in / 7 / p_kalshi / forward | 6 | -100.0% |
| AFL-11 | Dabble / all_in / 7 / p_kalshi / full | 6 | -100.0% |
| AFL-11 | Dabble / hedge / 7 / p_kalshi / forward | 6 | -100.0% |
| AFL-11 | Dabble / hedge / 7 / p_kalshi / full | 6 | -100.0% |
| AFL-11 | Dabble / all_in / 8 / p_kalshi / forward | 6 | -100.0% |
| AFL-11 | Dabble / all_in / 8 / p_kalshi / full | 6 | -100.0% |
| AFL-11 | Dabble / hedge / 8 / p_kalshi / forward | 6 | -100.0% |
| AFL-11 | Dabble / hedge / 8 / p_kalshi / full | 6 | -100.0% |
| AFL-11 | Dabble / all_in / 9 / p_kalshi / full | 6 | -100.0% |
| AFL-11 | Dabble / hedge / 9 / p_kalshi / full | 6 | -100.0% |
| AFL-11 | Dabble / all_in / 10 / p_kalshi / full | 6 | -100.0% |
| AFL-11 | Dabble / hedge / 10 / p_kalshi / full | 6 | -100.0% |
| AFL-12 | NBA / fs_legs / real_sportsbook / tpm | 3 | -100.0% |
| AFL-12 | NBA / odds_api_close / real_sportsbook / Total | 7 | -100.0% |
| AFL-12 | MLB / mlb_sbr / real_sportsbook / Total | 3 | -100.0% |
| AFL-6 | actual_ticket_size_ev | 12 | -77.9% |
| AFL-11 | Dabble / hedge / 5 / p_kalshi / full | 6 | -68.3% |
| AFL-11 | Dabble / hedge / 5 / p_kalshi / forward | 6 | -62.5% |
| AFL-6 | ticket_rule_level_ev | 13 | -53.4% |
| AFL-6 | ticket_rule_paired_ev | 12 | -52.4% |
| AFL-12 | afl11 / game_snapshots / lag5m / POOLED / consensus2+ | 4 | -27.1% |
| AFL-9 | watchlist_fade | 3 | -25.7% |
| AFL-12 | NFL / sbr_2011_2021 / translated_proxy / Total | 3 | -21.5% |
| AFL-6 | portfolio_daily_ev | 24 | -16.1% |
| AFL-12 | afl11 / game_snapshots / lag30m / POOLED / consensus2+ | 4 | -14.9% |
| AFL-12 | afl11 / game_snapshots / lag30m / POOLED / all_books | 4 | -14.9% |
| AFL-12 | afl11 / game_snapshots / lag30m / NHL / consensus2+ | 4 | -14.9% |
| AFL-12 | NFL / fs_legs / real_sportsbook / player_rush_yds | 7 | -12.8% |
| AFL-12 | NCAAF / ncaaf_draftkings_open / real_sportsbook / Spread | 7 | -11.8% |
| AFL-12 | MLB / mlb_fair_only / translated_proxy / ML | 7 | -11.2% |
| AFL-12 | NCAAF / ncaaf_draftkings_close / real_sportsbook / Spread | 7 | -10.2% |
| AFL-12 | NBA / odds_api_open / real_sportsbook / Total | 7 | -9.9% |

## Surviving paper watchlists

- **NBA spread model fade (AFL-9)** — Positive but noisy fades at real opposite asks.
  - outputs/afl9_fullboard_bust_and_fade/summary.md:265: | NBA Spread, top10 | 645 | 12.1% | 0.082 | 0.021 | +38.0% | 1.36 / 1.36 | +23.2% to +44.4% | +36.4% |
- **NFL passing YES 0.85–0.90 (AFL-10)** — Earlier positive pocket; AFL-11 did not confirm a structural mispricing. Low-priority paper observation only.
  - outputs/afl10_liquid_residual_and_dislocation/summary.md:204: | forward | 58 | 38 | 98.3% | +11.7% | 6.01 / 5.92 | 0.000 | 0.116 | +11.2% to +13.7% | +11.7% |
- **NFL multi-season totals (AFL-12)** — Positive but statistically insignificant in AFL-12; retested in AFL-13.
  - outputs/afl12_steam_maker_and_leadlag/summary.md:52: | up>=0.03  /  ask_lt50_ge3 | 164 | 26 | 15.9% | 24.57 | 3.25 | +103.2% | +105.3% | 3.51 / 3.27 | +33.1% / +134.0% | +82.9% to +130.7% | +98.4% |
- **Short cross-game combo execution (AFL-7)** — Short combos fill closer to posted prices; this is an execution observation, not a standalone edge.
  - outputs/afl7_rfq_curve_and_stress/summary.md:33: | 3-5x | 12 | 9 | 0.977 | 0.906–0.984 | 0.974 | 0.975 | 0.981 |

## Exact unfilled data gaps

- **Point-in-time paid analytics:** Daily archived PFF, Evolving-Hockey, Basketball Index, Cleaning the Glass, and KenPom snapshots with capture timestamps across multiple seasons. Dec 26 snapshots cannot be applied to historical games.
- **Synchronized pregame market data:** Minute-level Kalshi order books and trades synchronized with sharp sportsbook quotes and one authoritative scheduled start, especially NFL and NCAAF.
- **Historical opening and closing prices:** Multi-season opening and closing sportsbook lines with actual two-sided prices for all core sports, including MLB.
- **Timestamped injuries and weather forecasts:** Injury, lineup, and weather-forecast publications timestamped before each decision.
- **Maker queue and fill data:** Queue position, order duration, cancellations, and trade-through records.
- **Dabble payout adjustments:** Displayed and settled Dabble multipliers for every leg and slip, including losing slips.

## Accounting notes

- AFL-4 is stored in outputs/afl3_priced_tail_and_piecewise_cal; its summary identifies it as AFL-4.
- Spend includes main runs, retries, and recorded cloud staging, deduplicated by Agent37 batch ID.
- Final shards are completed logical shards; launched shards also count retries and staging.
- Hypotheses are deduplicated by track, family, and hypothesis within each batch. AFL-1 retains only a summary excerpt; AFL-2 and AFL-4 use candidate lists because no ledger CSV exists.
- The cross-batch count merges identical hypothesis strings only; differently named tests can still overlap.

## AFL-13 update

- Original ge3 fills: 113; at or after canonical tipoff: 0; independently confirmed pregame: 113. Verdict: genuine_pregame_timing.
- AFL-13 promoted strategies: 0. See summary.md for details.
- AFL-13 canonical causal post-steam bidding lost money: 30-minute, +2c, bid, no guard returned -4.3% over 8,969 fills (t=-2.94/-3.31). Close this strategy on existing data.
- NFL closing-line totals and spreads showed no reliable edge across 2010–2026. SBR opening totals remain a paper watchlist item, but opening prices were assumed to be −110 and the strongest model used observed weather.
- PFF, Evolving-Hockey, Basketball Index, Cleaning the Glass, and KenPom: no eligible multi-date historical exports found; only Odds API historical data was testable.
