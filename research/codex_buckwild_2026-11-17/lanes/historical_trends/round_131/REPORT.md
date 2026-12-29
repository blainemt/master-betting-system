# Head-coach review — round 130

Round 130 tested the right target and found the forecast-group model worse than a constant on reused historical games. But it produced no new timed price or independent game, and its weak baseline did not answer whether Kalshi mispriced anything. The next drill is forecast and book custody followed by a genuinely independent settlement cohort; stop mistaking a weather forecast, a reused game, or a displayed book for a proven edge.

**Verdict: NEEDS_FORWARD_DATA for NFL09 economics; NOT_GO for promotion. Confidence in a profitable wind strategy is unknown.** Six already-followed games were re-observed after the [preregistration](PREREG.md) was committed as `7fd465548`. Three NWS `updateTime` values advanced since the first receipt, but all six kickoff wind values remained unchanged. One qualifying game had a two-sided, sized native book. No result was examined, and no newly independent game was created. This round completed a capture and verification drill, not the requested settled multi-season predictive or economic test; no model was changed.

## Forecast revision drill

These are the six outdoor games and approximate stadium gridpoints frozen by round 125, not a representative random sample. The initial receipts were about **1:39 PM PT** and the repeat receipts about **5:37 PM PT on November 30**, nearly six days before kickoff. Each forecast period covers the scheduled kickoff, and each recorded generation/update/receipt is more than three hours before that kickoff. `generatedAt` is response generation time, not independently proven original publication; `updateTime` is the provider's update field. Forecasts can still change, stadium gridpoints are not field measurements, and roof/venue and schedule are inherited rather than independently reauthenticated this round.

| Game | First → repeat sustained wind, mph | Source update advanced? |
|---|---:|---|
| Jacksonville at Chicago | 5 → 5 | No |
| Washington at Tennessee | 10 → 10 | Yes |
| San Francisco at NY Giants | 6 → 6 | Yes |
| Miami at Denver | 5 → 5 | No |
| Buffalo at New England | 3 → 3 | No |
| Houston at Pittsburgh | 5 → 5 | Yes |

Signed changes are **0 mph for all six**; threshold crossings **0/6**, with one game ≥10 mph. This is descriptive only; **0 inferential tests**, no effect-size CI or BH/BY q can be estimated from a zero-test family. It says nothing reliable about changes later in the week, market response to weather, scoring, or return.

## Native total book for the qualifying repeat game

For Washington–Tennessee, 19 active numeric contracts were returned and the preregistered median strike was **48.5** (`KXNFLTOTAL-26DEC06WASTEN-49`). The book was received at **5:37:07 PM PT November 30**. Exact metadata says YES means more than 48.5 combined points. The official [football-total terms](https://assets.kalshi.com/contract_terms/FOOTBALLTOTALS.pdf) include overtime for full-game markets and spell out exceptional game completion, postponement and venue-change rules; exceptional outcomes must be graded under those terms. Because scores are integers, NO ordinarily corresponds to 48 or fewer. A displayed book is a time-stamped observation, not proof of a fill or price persistence.

| Side | Derived ask | Displayed opposing-bid size | Prescribed fee per contract | Ask + fee | +1¢ ask + recomputed fee |
|---|---:|---:|---:|---:|---:|
| NO / under 48.5 | $0.51 | 1,049 contracts | $0.02 | $0.53 | $0.54 |
| YES / over 48.5 | $0.51 | 2,870.48 displayed | $0.02 | $0.53 | $0.54 |

For context only, the same strike's earlier round-126 snapshot at **2:03 PM PT** showed under $0.48 and over $0.53. The later $0.51/$0.51 book does not show what happened between observations or establish why prices moved. Forecast and quote selection were already influenced by prior work; this is neither a new game nor a causal repricing test. Fee is the specified `ceil_to_cent(0.07 × P × (1−P))`, per contract; exchange account-specific charges and actual execution are not observed.

[Raw receipts and results](capture_results.json), [capture script](capture.py), and [independent checks](verification.json) preserve source URLs, request and receipt times, first/repeat comparison, depth and hashes. The verifier checked 14 receipt hashes, all six covering periods, the median from 19 strikes, displayed-book arithmetic, fees and prereg-before-capture timing. It does not independently establish source publication, field wind, roof, quote persistence, or settlement. No orders, RFQs or tickets were placed.

## Scoreboard and next drill

New independently custodied, priced and settled legs: **0**. NFL totals model-versus-ask log loss, Brier, calibration, fee-adjusted ROI and +1¢ ROI are **unknown**. Other sports and market types were not newly assessed. Zero round-built 750x+ paper tickets, authenticated maker payouts, positive-EV proofs, settlements or hits; whole-day counts, joint probability and fill haircut are unknown. Gross pre-fee break-even is **0.133333% at 750x** and **0.100000% at 1000x**. See [scoreboard entry](SCOREBOARD_ENTRY.md).

The next round should preregister and collect previously unobserved outdoor games within the forecast horizon, freeze their unique identities and exact-side native quotes before kickoff, and distinguish forecast issue from receipt and displayed ask from fill. Follow independently settled games until the previously stipulated **≥40 games**, two-sided family, game/date clustering, fee and +1¢ tests and 90% lower-bound gate can actually be evaluated. Avoid retroactively adding these six repeat observations to the old frozen cohort.

Five new Firecrawl-sourced and mechanically tested trends were **not completed**. The required Firecrawl accounting writes outside the explicitly authorized round directory; the guard was not bypassed. Historical public splits, MLB stadium wind, verified Pinnacle closes and authenticated historical forecast publication remain missing. No [LIT→OURS] claim was confirmed. The proposed blind spots and open claim remain in [coaching prompts](COACH_PROMPTS.md); shared feature universe, playbook and original lane catalog are outside this round's write scope. The prior 664 main-loop reports were read programmatically in full, not individually reviewed in detail; global novelty and adaptive multiplicity remain unknown.
