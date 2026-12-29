# Master registry — AFL-1 through AFL-19

Research and paper trading only. Data cutoff: 2026-12-26. AFL-20 is excluded from these cumulative totals.

- Batches: **19**
- Completed logical shards: **684**; launched including retries and staging: **910**.
- Estimated Agent37 spend: **$0.556875**.
- Recorded Odds API credits: **78,420**. Earlier batches without a recorded credit figure are marked unknown, not assumed to be zero.
- Hypotheses: **38,979** unique within batch; **39,130** logged records.
- Promoted after review: **0**.

| Batch | Study | Final shards | Launched | Agent37 USD | Odds API credits | Unique hypotheses | Promoted | Max date | Date evidence |
|---|---|---|---|---|---|---|---|---|---|
| AFL-1 | AFL-1 — First parallel Agent37 Tier 2 batch: multi-sport walk-forward calibration / edge / right-tail, Kalshi combos, Dabble | 39 | 39 | 0.065412 | unknown | 37 | 0 | 2026-12-26 | reported data ranges end by cutoff; no full-batch audit |
| AFL-2 | AFL-2 right-tail and calibration sweep | 44 | 60 | 0.073063 | unknown | 1198 | 0 | — | no explicit full-batch cutoff audit |
| AFL-3 | AFL-3: real Kalshi ask stress test and NBA 0.90-0.95 shrinkage | 12 | 25 | 0.021122 | unknown | 3006 | 0 | 2026-12-26 | reported data ranges end by cutoff; no full-batch audit |
| AFL-4 | AFL-3 spec sweep: priced tail-total NO boosters, piecewise calibration, availability-featured right tail | 42 | 47 | 0.056468 | unknown | 496 | 0 | — | no explicit full-batch cutoff audit |
| AFL-5 | AFL-5 — Why high-probability Kalshi legs bust, and can we avoid the busts before placement? | 43 | 86 | 0.077481 | unknown | 759 | 0 | 2026-12-26 | verified |
| AFL-6 | AFL-6 — Ticket structure, exposure caps, pregame gate, and RFQ-aware multi-leg economics | 36 | 36 | 0.016811 | unknown | 1909 | 0 | 2026-12-26 | verified |
| AFL-7 | AFL-7 — RFQ fill curve, preregistered stress tests, and pregame bust drivers | 36 | 36 | 0.007759 | unknown | 1062 | 0 | 2026-12-26 | verified |
| AFL-8 | AFL-8 — Full-board versus selected-ticket 3-leg rollover audit | 36 | 36 | 0.008406 | unknown | 1119 | 0 | 2026-12-26 | verified |
| AFL-9 | AFL-9 — Full-board bust prediction, contrarian fades, and 3-leg paper tickets | 36 | 36 | 0.007759 | unknown | 1233 | 0 | 2026-12-25 | verified |
| AFL-10 | AFL-10 — Liquid residual bust models, passive execution, and cross-book dislocations | 36 | 41 | 0.010884 | unknown | 5441 | 0 | 2026-12-26 | verified |
| AFL-11 | AFL-11 — Passive maker fills, structural pockets, pregame steam, and Dabble payouts | 36 | 36 | 0.012716 | unknown | 11128 | 0 | 2026-12-26 | verified |
| AFL-12 | AFL-12 — Post-steam maker orders, sportsbook lead-lag, historical odds, and Dabble | 36 | 44 | 0.021405 | unknown | 2297 | 0 | 2026-12-26 | verified |
| AFL-13 | AFL-13 — Start-time forensics, multi-season NFL, paid data, and cross-batch registry | 36 | 44 | 0.017427 | unknown | 1202 | 0 | 2026-12-26 | verified |
| AFL-14 | AFL-14 — Opening lines and closing line value | 36 | 90 | 0.045487 | 12420 | 1185 | 0 | 2026-12-26 | verified |
| AFL-15 | AFL-15 — Sharp-versus-soft execution and Kalshi bust audit | 36 | 78 | 0.042544 | 0 | 2971 | 0 | 2026-12-26 | verified |
| AFL-16 | AFL-16 — Kalshi bust vetoes, intraday sharp-to-soft lag, and with-steam trades | 36 | 48 | 0.023834 | 0 | 2097 | 0 | 2026-12-26 | verified |
| AFL-17 | AFL-17 — Double-lock Kalshi steam, full-point sportsbook lag, and ticket pruning | 36 | 43 | 0.025158 | 0 | 1234 | 0 | 2026-12-26 | verified |
| AFL-18 | AFL-18 — Unseen-season confirmation of sharp-versus-soft line lag | 36 | 40 | 0.009160 | 66000 | 316 | 0 | 2026-12-26 | verified |
| AFL-19 | AFL-19 — Kalshi player-role bust models and ticket autopsy | 36 | 45 | 0.013980 | 0 | 289 | 0 | 2026-12-26 | verified |

## Accounting notes

- AFL-1 through AFL-12 preserve the counts in AFL-13's master registry. AFL-4 is stored in outputs/afl3_priced_tail_and_piecewise_cal.
- Spend includes main runs, retries, and recorded cloud staging, deduplicated by Agent37 batch ID.
- Hypotheses are counted within each batch; repeated ideas across batches are not removed.
- AFL-3 recorded 131 ungraded quote rows dated 2026-12-28 in an inventory and stated that those holdout rows were not used.
- No batch reports a violation of the 2026-12-26 cutoff. AFL-1 through AFL-4 did not all preserve a complete full-batch date audit.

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

### D9 — Sharp-versus-soft sportsbook line lag and assumed-price NFL opening totals

Batches: AFL-13, AFL-14, AFL-15, AFL-16, AFL-17, AFL-18. The >=1.0 point sharp-versus-soft line-lag rule failed confirmation on unseen seasons. NFL opening-total results based on assumed -110 prices also failed at real two-sided prices. Do not repeat these sweeps on the same data.
- AFL-18 (outputs/afl18_unseen_sharpsoft_confirmation/summary.md:36): | P01 | unseen / Total+Spread / overall / contemporaneous | 93 | 89 | 74 | +55.9% | +5.7% | $5.30 | +0.61 / +0.65 | +3.9% / +8.0% | +4.7% | +3.78 | +2.6% |
- AFL-18 (outputs/afl18_unseen_sharpsoft_confirmation/summary.md:37): | P02 | unseen / Total+Spread / overall / next | 51 | 49 | 45 | +49.0% | -6.9% | -$3.50 | -0.53 / -0.54 | -9.0% / -3.1% | -8.9% | +3.05 | +1.2% |


- AFL-14 (outputs/afl14_opening_lines_and_clv/summary.md:38): | Total best edge>0.02 | 349 | -0.6% | -0.12 / -0.12 | -1.1% | +0.27 | +0.74 (+2.35 / +2.39) | +1.8% |

### D10 — Kalshi taker buying after favorable sharp steam

Batches: AFL-16, AFL-17. The apparent AFL-16 with-steam return disappeared when AFL-17 restricted entries to one liquid contract per game. Adverse sharp steam remains usable only as a paper risk veto.
- AFL-17 (outputs/afl17_doublelock_steam_and_pruning/summary.md:28): | P01 | T1 / s0.02 / e0.00 / sp0.03 / all / forward / contemporaneous | 160 | 36 | -3.2% | -3.2% | -0.47 / -0.52 | 0.8676 | 1 | 1 | 1 | no |
- AFL-17 (outputs/afl17_doublelock_steam_and_pruning/summary.md:29): | P02 | T1 / s0.02 / e0.00 / sp0.03 / all / forward / next | 104 | 31 | -2.3% | -2.3% | -0.27 / -0.28 | 0.8737 | 1 | 1 | 1 | no |
- AFL-17 (outputs/afl17_doublelock_steam_and_pruning/summary.md:30): | P03 | T1 / s0.03 / e0.02 / sp0.05 / mid / forward / contemporaneous | 66 | 30 | -1.3% | -1.3% | -0.13 / -0.11 | 0.9156 | 1 | 1 | 1 | no |

### Extensions to existing closed branches

- **D1:** AFL-19 walk-forward logistic, ridge, and gradient-boosting bust models did not improve on the raw Kalshi ask in Brier score.
- **D3:** AFL-18 daily $1 rollovers reached 100% maximum drawdown on unseen seasons. AFL-17 found that pruning flagged legs underperformed skipping the whole ticket.
  - AFL-17 (outputs/afl17_doublelock_steam_and_pruning/summary.md:37): | P10 | T3 / forward265 / ABCD / prune / vs_skip | 768 | 48 | -14.4% | -62.9% | -2.88 / -3.20 | 0.0586 | 0.0586 | 0.1192 | 1 | no |
- **D7:** AFL-13 confirmed that canonical causal post-steam bidding lost money.


## Paper-only risk-control spec

These controls are for paper evaluation only. None has been promoted to live trading.

1. **Pregame only.** Use only information timestamped before placement and before the canonical tipoff. Reject live or in-game legs; mark missing timing as unknown.
2. **Liquidity.** Prefer legs with Kalshi bid-ask spread <= $0.03. Treat missing bid/ask data as unknown. This was a liquidity filter in prior audits, not a component that was universally applied by the frozen AFL-19 gate.
3. **Adverse sharp steam.** Flag a leg with ask >= $0.80 when sharp sportsbooks moved at least 2 percentage points against it before placement.
4. **Player concentration.** Allow at most one leg per player within a ticket.
5. **Blowout exposure.** Flag high-probability player-YES legs when the absolute pregame spread is >= 10 points.
6. **Role and fatigue.** Flag high-probability player-YES legs for bench players (prior starter rate < 0.5) or back-to-back games. AFL-19 also selected up to two daily role/floor flags from earlier data only; volatile minutes means the coefficient of variation of the last 10 workloads is >= 0.25.
7. **Whole-ticket action.** Skip the entire paper ticket if the frozen gate flags it. Do not prune individual legs and assume a replacement combo price.
8. **Exposure accounting.** Apply any additional slate caps chronologically, counting only earlier retained paper tickets on the same Pacific placement date. Keep AFL-20 caps experimental unless the AFL-20 promotion results say otherwise.
9. **Scope and validation.** Core sports only; NCAAB remains shadow-only. Keep December 27 onward and the final holdout sealed until a separate prospective evaluation. Log every version and express all stakes and savings in dollars.

The frozen AFL-19 enhanced gate saved $270.58 on 265 forward tickets, but the tickets it retained still returned -51.0%. Saving losses by reducing exposure is not evidence of a profitable betting strategy.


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

## Updated watchlist status

- The NFL opening-total watchlist from AFL-12/13 is superseded by D9.
- The AFL-15 through AFL-19 bust veto remains a paper-only risk control.
- AFL-19 retained tickets still lost money; paper controls should not be interpreted as a positive-EV strategy.
