# Head coach: a better joint score still did not produce a price

Round 134 finished an assists/rebounds dependence drill, but its played-only, previously searched sportsbook sample supplied neither an independently frozen forecast nor an authenticated Kalshi combo offer. The coaching correctly demanded both directions and evidence of execution; the work did not deliver that evidence. Another pair from the same archive would not fix it. This round instead drills whether a close-selected cheaper representation remains cheaper within the recorded minute. Next, acquire a schedule-complete, independently sequenced native stream with market status, displayed size, decision and arrival times, and compatible settlement; don't tune this retrospective bound into a trading rule.

## Verdict: NOT_GO for this fixed positive-mean-bound screen; NEEDS_FORWARD_DATA for execution

Confidence is **moderate** in the conditional arithmetic, **low** in generalization, and **unknown** for any executable edge. [Coaching](COACH_PROMPTS.md) and the [preregistration](PREREG.md) were committed as `923f2bde8` before the target rows were read. These dates have already been studied; the chronological replay is **not independent OOS confirmation**. There is only one completed season, not the requested three to five. No model, feature, trading rule or ticket was promoted, and the current 2026–27 season and named sealed pools remained unopened.

On 131 previously selected NBA winner games, choose at candle close the cheaper of the two nominal representations of the same outcome: A YES versus B NO for A wins; A NO versus B YES for A loses. Apply the unrounded fee proxy `0.07 × p × (1−p)`. The **dominance bound** is the alternative route's lowest within-minute fee-adjusted mark minus the chosen route's highest. A positive value says the chosen route was cheaper throughout that recorded minute **only if** the candles completely bound valid quotes and the contracts settle identically. The close selection is retrospective; highs and lows are unsized and may occur at different instants. A negative bound does not establish that the chosen route was actually more expensive at any common instant. None of the marks establishes an executable offer or a fill.

The numbers below are **cents per $1 payout**; positive is favorable to the close-selected route. CIs are 95% game and whole-date clustered percentile intervals on the game-weighted mean. The p-values used for correction instead test equally weighted date means. Both directions share the same games and dates; local BY covers all four planned tests, not the wider adaptive research program.

| Period / direction | Games / dates | Positive / zero / negative bounds | Mean close saving | Mean bound [game CI]; [date CI] | Mean bound, selected route +1¢ | BY q |
|---|---:|---:|---:|---|---:|---:|
| Discovery / A wins | 63 / 10 | 16 / 44 / 3 | +0.348¢ | +0.204¢ [+0.077, +0.333]; [+0.062, +0.354] | −0.791¢ | .1087 |
| Discovery / A loses | 63 / 10 | 15 / 44 / 4 | +0.335¢ | +0.177¢ [+0.049, +0.306]; [+0.018, +0.328] | −0.826¢ | .1692 |
| Replay / A wins | 68 / 12 | 18 / 47 / 3 | +0.321¢ | +0.232¢ [+0.103, +0.364]; [+0.106, +0.366] | −0.761¢ | .0576 |
| Replay / A loses | 68 / 12 | 19 / 45 / 4 | +0.372¢ | +0.239¢ [+0.105, +0.376]; [+0.111, +0.375] | −0.765¢ | .1087 |

All **4/4 planned two-sided tests ran**; neither direction met the preregistered BY ≤ .05 requirement in both periods, and both had negative mean bounds under the +1¢ stress. All stress values were eligible. Nominal confidence intervals above zero do not override the multiplicity and stress gates; they describe a different weighting from the date-level tests. This result does not show a profitable or unprofitable strategy, exclude rare opportunities, or establish whether a sampled price survives into the next minute.

The inherited extraction attempted **133** selected games and excluded **2** for missing or invalid candles; all **131** saved rows passed this round's validation. They covered 22 dates, not complete NBA schedules. The source carries retrospective event selection and unauthenticated original tip times, candle clocks, market status, depth, rule equivalence, fees and settlements. Fee rounding can overwhelm sub-cent differences. A pregame arrival can occur after the recorded minute, and equal candle endpoints do not synchronize the two books. These caveats do not imply no tradable quote existed; they mean this dataset cannot prove one existed.

[Study](study.py), [compact results](results.json), and an independent [verification](verification.json) reproduce the bound, stress, p-values, corrections and 262 route selections in **822 checks**. Verification does not authenticate the source or independently establish bootstrap coverage.

## Scoreboard and parlay readiness

| Sport / market | Newly independent priced legs | Model vs native ask log loss and calibration | Paper ROI at authenticated ask after fees / +1¢ |
|---|---:|---|---|
| NBA game winner | 0 | Unknown; no independent model forecast or authenticated ask | Unknown / unknown |
| Other sports and markets | Not newly assessed | Not newly assessed | Not newly assessed |

New independently graded 75–<85% / 85–<95% model legs: **0 / 0**. This round's 750x+ paper constructions / authenticated maker prices / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, actual maker payout, haircut and calibrated joint probability remain unknown. Gross 750x and 1000x break-even chances are **0.133333%** and **0.100000%** before costs; the gap to validated actual-fill joint probability is unknown. The previously exposed, selected mixed-sport Nov 13–15 reference remains n=473, model/ask log loss approximately .375/.313 and observed/model/ask 89.6%/79.8%/90.6%; it is not this round's NBA forward result.

**[OURS, OPEN]** A route selected from a historical close can appear cheaper throughout the recorded minute, yet any true saving can vanish before arrival or lack size. The next test must prospectively freeze both routes and full event coverage, distinguish venue and receipt clocks, verify settlement compatibility and test both directions with actual displayed liquidity. This round's write boundary excludes edits to the shared playbook and feature universe; the original claim and five additional blind spots are recorded in the coaching and preregistration for handoff.

No bet, order, RFQ, ticket, push, file deletion, protected-service edit or sealed-pool read was made. Local commits only.
