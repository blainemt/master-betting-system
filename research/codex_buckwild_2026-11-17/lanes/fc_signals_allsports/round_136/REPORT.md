# Head coach — a quote without a final result is still not an edge

Round 135 was right to refuse an invented return, but it left nine contracts without settlement and treated a scheduled start as the best available timing evidence. This round attempted the fixed recovery drill. The NHL game records were retrieved, but the official market lookups returned HTTP 403 and the NHL records did not supply a supported actual puck-drop timestamp. There are still **zero strictly eligible settled games**. Next round must rotate to a covered sport and produce a scored multi-season model test, while keeping this NHL recovery separately open for an authorized public settlement source and actual-start evidence. Do not repeat the same blocked request unchanged.

**Verdict: NEEDS_FORWARD_DATA / source access for both YES and NO.** Confidence is high in the nine-row reconstructed cohort and the observed HTTP results; the price edge, model accuracy and return have unknown confidence because neither direction was estimable. No change is promoted. The discovery sample is an already-exposed, selected Nov 3 slate, not prospective OOS validation; the amended selection was chosen after prior quote-schema inspection. [Coaching](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed as `4bff9b836` before retrieval or scoring.

| Fixed recovery funnel | Games |
|---|---:|
| Reconstructed round-135 sized, uniquely scheduled 5.5 total contracts | 9 |
| Exact official Kalshi current-market lookups returned 403 | 9 |
| NHL boxscore / play-by-play responses returned 200 | 9 / 9 |
| Exact local final settlement with required result, status, timestamp and rules | 0 |
| Explicit supported actual puck-drop timestamps | 0 |
| Meeting both strict settlement and timing gates | **0** |

For all nine tickers, the current [official market endpoint](https://docs.kalshi.com/api-reference/market/get-market) returned HTTP 403. The preregistered [historical endpoint](https://docs.kalshi.com/api-reference/historical/get-historical-market) was conditional on a 404, so it was not requested after the 403s; this result does not establish that historical records do not exist. Eight exact local settlement files were absent, and the remaining `KXNHLTOTAL-26NOV03ANAVAN-6` record matched identity, strike and primary rules but lacked the required final status, result and settlement timestamp. Neither a failed HTTP response nor an unfinalized file is a losing outcome.

The 18 retained official NHL response bodies identify their nine matched games, and include `startTimeUTC`, but not the supported explicit actual-start fields searched in the preregistered audit. The saved `startTimeUTC` is treated as a scheduled time, not proof of puck drop. The separately archived schedule was used for the pregame screen but does not authenticate first possession, actual start, last-minute rescheduling or execution. A positive displayed size does not prove a fill. [Results](results.json) list each ticker and sequential evidence, exact URLs, retrieval UTC, HTTP status and SHA256; [study](study.py) and [independent verification](verification.json) reproduce the fixed-cohort checks and response hashes. The verifier checks the documented root timing fields, not all possible alternate timing sources or the authenticity of quote custody.

Two prespecified directional return slots were attempted; **0/2 estimable**. Their multiplicity bookkeeping p-values would be 1, so BH/BY are not evidence of any effect. Profit, fee-adjusted ROI, +1¢ ROI, ask calibration, Brier and log loss, and effect size / 95% CI are **unknown**, not zero; game/date inference is unavailable and one slate could never provide the required 20 dates. Fees are specified as `0.07 * P * (1-P)` and the stressed price adds one cent with fee recomputed; actual venue rounding is not established. No first-received goalie news, expected starter, or frozen model forecast was obtained. This was not a Firecrawl F2b signal test; no Firecrawl credits were spent.

## Scoreboard and parlay readiness

| Sport / market | Independent priced, settled model forecasts | Model / native ask log loss, Brier, calibration | Paper ROI at sized ask / +1¢ |
|---|---:|---|---|
| NHL full-game total 5.5, YES and NO | 0 | Unknown | Unknown / unknown |
| NFL, CFB, CBB, NBA, MLB and other markets | Not newly assessed | Unknown | Unknown / unknown |

Prior exposed mixed-sport selected Nov 13–15 reference: n=473, model / ask log loss approximately **.375 / .313**, hit / model / ask **89.6% / 79.8% / 90.6%**. It is not this NHL sample or fresh forward evidence. Newly graded independent model legs in 75–<85% / 85–<95% bands: **0 / 0**. Round-built ≥750x constructs / authenticated maker prices / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket counts, maker fill haircut, model joint probability, and gap to break-even remain unknown. Gross 750x / 1000x break-even is **0.133333% / 0.100000%**, before fees. No executable 99%-versus-50% gap was demonstrated.

**Next drill:** Rotate to a covered sport with a fixed multi-season historical predictive feature, test both directions on separate seasons, and seek an independent native-ask economic link. For the fixed NHL nine, only resume source recovery when a public official exact-contract settlement source and independently documented actual puck-drop become available; preregister and freeze any alternative before examining results. Separately capture goalie expectation and first-received confirmation, freeze forecasts before sized asks, and grade verified settlements on permitted dates. Keep the Firecrawl forward pool sealed.

**New original claim [OURS, OPEN]:** A large pregame goalie surprise might produce a larger price reaction in a thin total ladder than in its most liquid rung, but depth withdrawals may instead eliminate any executable lag. Falsify with prospectively timestamped expected and confirmed starter, matched exact-rung sized bid/ask snapshots, synchronized receipt times, both directions, game/date clustering, full-family BY, independently frozen probabilities, verified settlement, fees and +1¢ stress. This round did not test the claim.

No bets, orders, RFQs, venue tickets, pushes, protected-process changes, production-model changes, or sealed-holdout reads.
