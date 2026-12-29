# Amendment 1 results — paper only

The declared 3-in-4 far-Over price look meets the amendment's numerical success rule: fee-adjusted hit minus ask is **−0.0697 per contract**, with a game-clustered 95% interval **[−0.1247, −0.0081]**. The interval is entirely below zero in the predeclared direction. This is a paper result, not evidence that the fatigue factor itself is responsible for the price gap, and it does not establish executable fills. **Confidence: moderate.**

**Recommendation:** Keep this one exact 3-in-4 far-Over look on paper for prospective replication; do not promote it into betting or production. The score-only factor and the flag's residual relative to other far Overs are not distinguishable from zero. Do not pursue A or B without event-level PBP; do not score D until its 14-date gate clears; do not run E's alt step on the current sample; do not score F without a leak-free pre-tip return join. No bets or RFQs.

## Counterargument

**“In the scores” is not “the alt rung is mispriced given the main number.”** Kalshi alt rungs can reflect the main line plus a distribution assumption. A factor coefficient on actual totals, or a negative raw hit-minus-ask in a factor-defined slice, does not alone establish a factor-specific edge over the main number. The main-controlled tests below are descriptive checks, separate from the declared price success criterion. This work does not test ladder shape, spacing, or implied volatility.

## Coverage and method

The 2026-27 schedule was joined by date and team to `game_lines.db` final scores; **284 of 284** NBA results reconcile, PT dates 2026-10-21 through 2026-11-29. The primary sample is **269 games**, excluding PT November 28 and 29. There are **101** primary games with either team on a 3-in-4. The schedule flag counts two previous team games on the preceding three Eastern calendar dates. Scores from the excluded dates are not used in any fitted model, rule choice, or primary interval.

The price source is `kalshi_ladder_snapshot`, not `k_legs`. For each ticker, select its last recorded quote at least 15 minutes before tip, then require YES ask strictly between 0.03 and 0.97 and a non-push final. YES on these total contracts is Over. For that rung's quote time, use only earlier or simultaneous quotes to select the main total by midpoint, falling back to ask, closest to 0.50. Ties use the median of available pre-decision book totals, then the lower line. A book consensus was available at the relevant decision time for 959 of the 1,132 declared-look rows. A far Over has line at least 3.0 points above that contemporaneous main. Missing or ambiguous event IDs are resolved only when the same Kalshi event maps to exactly one NBA event ID; unresolved rows are dropped. The flag must be available at the quote time; the latest preceding game used for it must have started at least four hours earlier. Last-quote selection precedes the ask filter.

The four-hour completion buffer is a conservative timing assumption, not a recorded final whistle or box capture timestamp; the archives do not establish exact completion times. Prior boxes are also required to precede tip by at least four hours. This is a material provenance limitation, especially for unusually delayed games. A missing box in the recent team-game window is never imputed. Rung results are weighted equally, with 2,000 whole-game bootstrap resamples (seed 20261130); 95% intervals are percentile intervals. Outcomes and quotes are historical, not evidence of available size or a fill at ask. There is no pre-2026-27 historical Kalshi main for a historical main-controlled training test.

## A and B: PBP families

- **A — blocked-no-data, high confidence.** There is no event-level clock/foul PBP. Season FTA rates are not substituted.
- **B — blocked-no-data for true pace by lead/trail, high confidence.** `pbp_team.pkl` contains team-game aggregates only. They are **PROXY** quantities and are not used as a confirmatory look.

## C: 3-in-4 and far-Over totals

The one predeclared price look contains **1,132 asks in 84 games on 24 primary PT dates**; effective game count by rung concentration is **83.21**. Hit rate is **0.1511**, mean ask **0.2100**, and the mean after the prescribed `0.07 × ask × (1 − ask)` fee is **−0.0697**, 95% CI **[−0.1247, −0.0081]**. Thus the declared look succeeds under its stated numerical rule. The sign is not reversed into a new hypothesis; the result says those observed Overs were overpriced by this measure, not that there is an executable Under trade.

Q-A is separate from success. With prior-rating B0 and a game-level 3-in-4 flag, the training coefficient is **−1.110 points** (3,597 games; CI **[−2.352, 0.136]**) and the primary OOS coefficient is **−2.290 points** (269 games; CI **[−6.997, 2.144]**). Training-only B0-plus-flag predictions yield OOS RMSE improvement of **−0.0025 points**, CI **[−0.0644, 0.0626]**; positive would be improvement. There is no established OOS score-only factor effect.

Controlling for the contemporaneous main total, the OOS game-total flag coefficient is **−3.033 points**, CI **[−7.639, 1.989]**, on 220 games. A descriptive regression of fee-adjusted hit-minus-ask on the flag and main across all far Overs gives a flag coefficient of **−0.0339**, CI **[−0.1079, 0.0458]**, on 2,921 rungs in 220 games. These intervals include zero. They do not establish that the flagged slice differs from other far Overs after controlling for the main; the declared raw price interval is not such a comparison. No additional cut is promoted.

B0 is fitted solely on 2023–25 paired historical games: an intercept plus home and away exponentially weighted prior points scored and allowed (20-game half-life, five prior observations). Ratings are frozen at the end of training for OOS scoring. In-sample and OOS game-level coefficients control for that frozen baseline prediction; RMSE compares frozen training-only fits. The flag and main-control regressions use a game-clustered bootstrap.

## D: starter minutes

**TOO SHORT, high confidence in the gate.** Five likely starters per team are the starters in its latest observed completed prior box. Their prior seven-calendar-day minutes are summed only if every prior game of that team in the window has a box; a missing game is not assigned zero. Both teams must join. This gives **79 primary games on 11 PT dates** (November 16–25, excluding no-game November 26, plus November 27). That is below 14, so the look stops without a tail, side, or outcome test. The team-game completeness check cannot rule out unobserved minutes on another team after a trade; it is an upper bound on reliable join coverage, not a reason to extend the window. October 20 minutes are not carried through the gap.

## E: trailing pace

**Q-A not real OOS; no alt test, moderate confidence.** Team pace is rebuilt from player boxes using estimated possessions `(FGA + 0.44 × FTA − OREB + turnovers)`, averaged with the opponent's possessions and adjusted by team minutes; its trailing EWMA has a 15-game half-life and uses only contiguous observed prior boxes after the gap. This is reconstructed `t_pace`, not a lead/trail or other proxy. Both team paces are summed. The regression of total on main and trailing pace has **109 primary games**, coefficient **−0.201 points per unit of the two-team pace sum**, 95% CI **[−1.314, 0.854]**. Its interval includes zero, so the predeclared conditional alt step is not run. No gap is filled and no ladder-shape test is performed.

## F: injury return

**blocked-join, moderate confidence.** The 35 dated injury snapshots exist. In **79** primary games a pre-tip snapshot and both starter-load records join, and **37** have at least one last-game starter appearing in the snapshot. But the feed's structured statuses are only `Out`, `Day-To-Day`, and `Suspension`; they do not identify a confirmed first game back. A last-game starter cannot be a player who missed that last game, and disappearance from an injury list does not prove a pre-tip return. Current-game participation would leak, while reconstructing missing absences across the box gap would impute it. Accordingly the required injury-return-to-likely-starter-minutes feature does not join leak-free; stop rather than invent a return rule. Historical `first_back`/`missed_before` are train-only and `games_since_return` is not used.

## Reproduction and validation

From the repository root run `python3 -B research/alt_factors_2026-11-30/amendment_1.py`, then `python3 -B research/alt_factors_2026-11-30/amendment_1_verify.py` and `python3 -B research/alt_factors_2026-11-30/amendment_1_audit.py`. The saved game, quote, and injury-join parquet files and the results and verification JSON files are the numeric record. The verification checks all 284 result keys, 6,725 saved quote rows, 94 injury joins, timing, fee, threshold, price bounds, starter-window checks, and the primary date gate. No F1–F4 model was retuned or reopened.
