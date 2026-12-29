# Head coach — stop mistaking a proxy for a priced edge

Round 134 properly rejected both fixed CFB passing adjustments, but it again missed the decisive drill: authenticated news, an independent forecast, a sized native price and compatible settlement. The next drill must repair that chain rather than tune another team-box proxy. This round rotated to NHL and attempted a real, two-sided native-price economic test. It recovered nine pregame-schedule-matched, sized quote pairs but **zero verified settlements**, so it could not score an economic return. A displayed quote is not proof of a fill, and neither the quote nor this audit establishes a goalie-news signal.

**Verdict: NEEDS_FORWARD_DATA / settlement recovery for both YES and NO; no model or betting rule promoted.** Confidence is high that the fixed input funnel contains no usable settled observation under this protocol, and unknown about both economic directions. The main preregistration was committed as `782f014e7` before scoring; [schema](PREREG_ADDENDUM.md) and [schedule](PREREG_START_ADDENDUM.md) addenda were committed as `7b0df7165` and `628a7bb8e` before the outcome test. The half-goal correction was made after inspecting three quote rows; it is an explicitly amended discovery protocol, not a clean independent replication. The archived Nov 3 slate lies in the Firecrawl parent discovery window, has been exposed, and cannot certify an edge.

| Fixed funnel | Original floor 5.0 / status open | Amended floor 5.5 / status active |
|---|---:|---:|
| Captured total-market rows | 99 | 99 |
| Greater-than threshold matches | 0 | 11 |
| Matching status | 0 | 11 |
| Independent schedule match, quote before scheduled start | 0 | 9 |
| Valid positive-sized YES and derived NO asks | 0 | 9 |
| Unique game events | 0 | 9 |
| Exact settlement file absent | — | 8 |
| File present but settlement unverified | — | 1 |
| Eligible settled games / YES and NO observations | 0 / 0 | 0 / 0 |

The unverified file lacked an explicit settled result and time; that is not a loss or a win. Two amended quote rows had no unique, eligible exact-abbreviation scheduled-start match; they are excluded rather than guessed. The first schedule source, a Nov 4 ESPN capture, contained no Nov 3 events. The second source is an archived NHL schedule: it supplies a scheduled start, not independent proof that the game actually started at that time or that the source itself was captured before the quote. `occurrence_datetime` is not treated as proof of puck drop. NO ask is checked as `1 − YES bid`, using bid size; zero, crossed, missing or inconsistent prices are excluded. Snapshot depth can vanish before a paper or actual fill. Settlement requires the same ticker, event, strike and rule text and a final result/time after capture; no outside scoreboard substitutes for contract settlement.

[Study code](study.py), [results and input hashes](results.json), [scored rows](scored.csv) and an independent [funnel verification](verification.json) reproduce the counts; the verifier independently confirms threshold, start-matched sides, NO-price transformation and available settlement-file counts, not all source-custody, timezone, identity, cancellation or venue-settlement checks. One-day coverage would have prevented date-cluster inference even with outcomes. Planned family **m=4** consists of original YES/NO and amended YES/NO. **Zero of four economic tests were estimable**; BH/BY placeholder p and q values of 1 are bookkeeping, not statistical findings. Game-cluster CIs, fee-adjusted ROI, +1¢ ROI, price-versus-outcome Brier, log loss and calibration are all **unknown**, not zero. The prescribed fee is `0.07*P*(1-P)` and the stress adds one cent and recomputes that fee, but neither can produce a realized return without a settlement.

## Scoreboard and parlay readiness

| Sport / market | Independent priced, settled model forecasts | Model vs native ask LL / Brier / calibration | Paper ROI at sized ask / +1¢ |
|---|---:|---|---|
| NHL full-game total, greater than 5.5 and opposite | 0 | Unknown | Unknown / unknown |
| NHL other markets; NFL, CFB, CBB, NBA, MLB | Not newly assessed | Unknown | Unknown / unknown |

The earlier exposed mixed-sport selected Nov 13–15 reference remains n=473, model/ask LL .375/.313 and observed/model/ask 89.6%/79.8%/90.6%; it is not an NHL-specific result or a new OOS sample. New independent graded model legs in the 75–<85% / 85–<95% bands: **0 / 0**. Round-built ≥750x paper constructs / authenticated maker-priced / proven positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**; whole-day counts, maker fill haircut, joint calibrated chance and gap to breakeven remain unknown. Gross 750x / 1000x payout-implied probability is **0.133333% / 0.100000%** before fees. No executable 99%-versus-50% opportunity was demonstrated.

## Next drill

Before inspecting any additional outcomes, preregister a separate source-recovery audit for the nine exact tickers: acquire an immutable, rule-compatible Kalshi final-settlement record and timestamp for each, independently confirm puck-drop time, and report explicit missingness. Treat the recovered Nov 3 sample only as exposed discovery. Then prospectively capture expected versus confirmed goalie and first receipt, freeze each side's model forecast after news and before a positive-depth native quote, and score verified settlement on separate validation dates, both directions, game/date clustered, full-family correction, fee and +1¢ stress. Do not access the sealed Firecrawl forward pool before its release. This round used no Firecrawl credits.

**New original claim [OURS, OPEN]:** following an unexpected goalie confirmation, unchanged displayed price with falling same-side depth may convey information earlier than a price change, or depth may be ordinary order-book churn. Falsify with prospectively recorded expectation and first receipt, synchronized sized bids and asks with cancellation-aware sequence, fixed directions and dates, game/date clustering, full-family BY, a custodied prequote forecast, compatible settlement, fee and +1¢ stress. This round did not test the claim.

No bets, orders, RFQs, venue tickets, pushes, protected-process changes, production-model changes, or held-out data reads.
