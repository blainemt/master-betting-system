# Head coach: the same-minute bound was a timing dodge

Round 135 selected a cheaper nominal winner route at a candle close and bounded it inside that same candle. That calculation could not tell us whether the advantage survived a decision made at the close. Its coaching demanded actual arrival and depth but the analysis did not supply them. This round freezes the route at the first close and looks at the next recorded close. The weak point remains execution: no status, quote size, authenticated clocks or settlement parity. Next, collect a separately registered, schedule-complete, sequenced native stream with decision and arrival clocks and positive depth; stop treating this selected candle archive as a fill history.

## Verdict: NOT_GO for the fixed persistence screen; NEEDS_FORWARD_DATA for economics

Confidence is **moderate** in the reported arithmetic conditional on the saved and returned candles, **low** in generalization, and **unknown** for executable advantage. [Coaching](COACH_PROMPTS.md) and [preregistration](PREREG.md) were locally committed as `001add502` before target rows were opened or later candles requested. Both chronological blocks were already exposed to the wider program. This is one-season retrospective development, not independent OOS validation; neither the 2026–27 season nor named sealed pools were opened. No model, prediction or rule was promoted.

For each of two game outcomes, choose the cheaper of two nominally equivalent contracts using the initial close and the fee proxy `p + 0.07p(1−p)`. Keep that route fixed and compare it with the alternative at the following one-minute candle close. Positive values below mean the originally selected route remained indicated cheaper. The first and second close are different observations, but the book may have changed inside either candle or between observations, and both markets' recorded closes need not be simultaneous. The initial game selection is retrospective. No assumption of an executable offer, actual fill, identical contract settlement, fee rounding, market status, accurate tip time or complete quote stream is established.

| Previously exposed block / outcome | Games / dates | Next saving positive / zero / negative | Mean first saving | Mean next saving [95% game CI]; [95% date CI] | Next saving, +1¢ selected route | BY q |
|---|---:|---:|---:|---|---:|---:|
| Discovery / A wins | 53 / 10 | 16 / 36 / 1 | +0.356¢ | +0.282¢ [+0.151, +0.414]; [+0.175, +0.429] | −0.712¢ | .0133 |
| Discovery / A loses | 53 / 10 | 16 / 34 / 3 | +0.343¢ | +0.248¢ [+0.099, +0.398]; [+0.072, +0.406] | −0.755¢ | .0726 |
| Replay / A wins | 63 / 12 | 17 / 43 / 3 | +0.331¢ | +0.219¢ [+0.094, +0.344]; [+0.073, +0.363] | −0.774¢ | .0443 |
| Replay / A loses | 63 / 12 | 22 / 39 / 2 | +0.384¢ | +0.322¢ [+0.194, +0.452]; [+0.182, +0.449] | −0.682¢ | .0133 |

All values are cents per $1 nominal payout; +1¢ is an assumed adverse move, not measured latency. All stress observations were eligible. **Four of four** planned two-sided tests ran; the t tests weight date means equally, while the displayed effects and bootstrap intervals weight games equally. BH and BY cover the four local tests only, not the larger adaptive search. The small number of dates limits the t approximations and clustered intervals, which condition on the selected games and do not account for repeated teams or data selection. Neither direction passed the entire preregistered gate: stress means are negative in all four cells, and A-loses discovery also misses BY ≤ .05. Statistical significance of a small unverified mark does not establish execution or profitable settlement.

The inherited source contained **131** eligible previously selected games from a larger, incomplete sample. Exactly **262** later-candle requests produced **246** valid responses and **16** failures: 13 rate limits, one disconnected response and two TLS timeouts. The prespecified no-retry rule excluded **15 games**, leaving **116** with both later candles. Rate limits may cause nonrandom missingness; the calculation does not infer what happened in those omitted games. No new data were added after the cutoff and no further subsets were tested. [Study](study.py), [small results](results.json), [request receipts](receipts.jsonl) and an independent [verification](verification.json) reconstruct 232 route selections in **1,891 checks**. Verification checks arithmetic and joins, not the venue source, actual quote timing, bootstrap coverage, or execution.

The top-level historical archive was mechanically read and hashed: **683 reports, 3,760,245 bytes**, inventory digest `8297e2b5836c402d83cff847d69eb41996cf66eed572075e15f741d37856ff33`. This is a byte-level inventory rather than substantive individual review; targeted prior lane reports and keyword searches informed the hypothesis, but global novelty is not guaranteed.

## Scoreboard and parlay readiness

| Sport / market | Newly independent priced model legs | Model vs native ask log loss and calibration | Paper ROI at authenticated ask + fee / +1¢ |
|---|---:|---|---|
| NBA winner | 0 | Unknown; no independently custodied forecast or authenticated sized ask | Unknown / unknown |
| Other sports and markets | Not newly assessed | Unknown | Unknown / unknown |

New independent 75–<85% / 85–<95% model legs: **0 / 0**. Round-created 750x+ paper constructions / authenticated maker prices / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, actual maker payout, haircut and calibrated joint probability are unknown. Gross 750x and 1000x payout-implied chances are **0.133333%** and **0.100000%**, before fees; the gap to a validated actual-fill joint chance is unknown. The earlier selected mixed-sport Nov 13–15 reference remains n=473, model / ask log loss approximately .375 / .313, observed / model / ask 89.6% / 79.8% / 90.6%; it is not new NBA forward evidence.

The [scoreboard entry](SCOREBOARD_ENTRY.md) was also appended to the shared scoreboard. Its file already contained extensive concurrently staged and unstaged work from other lanes, so it is deliberately not included in this lane's commit. Five untested blind spots and an original open claim are in the [coaching prompts](COACH_PROMPTS.md); the round-only write boundary excludes the shared playbook and feature-universe files.

No bet, order, RFQ, ticket, push, file deletion, protected-service edit or sealed-pool read was made. Local commits only.
