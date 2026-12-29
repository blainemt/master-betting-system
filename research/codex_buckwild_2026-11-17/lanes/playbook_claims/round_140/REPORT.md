# Head coach: stop collecting faster than we can grade

Round 139 improved its text matching, but it reused an exposed slate, never verified live fills or settlement rules, and did not produce a calibrated forecast. A negative minimum payout is not the expected return of a middle: both contracts can win. The next drill is to grade the already-frozen cohorts when their explicit seals and other gates permit, not create another same-day cohort.

**Verdict: NEEDS_FORWARD_DATA; no model promotion.** At 03:18 PT Dec 1, selected Dec 1 games were not eligible for outcome inspection. This round formally reports the existing registrations below; it opens **zero new economic preregistrations and zero frozen cohorts**, scores **zero settlement tests**, and makes no claim of an edge. [PREREG.md](PREREG.md) is a committed plan for reporting existing work, not an enrollment protocol. Confidence is high in the conditional arithmetic below and unknown in execution, official settlement compatibility and the chance of the middle.

## Existing preregistrations: status, not settlement

| Existing protocol | Previously reported quote-stage result | Settlement status and next action |
|---|---|---|
| [R137 CBB width](../round_137/REPORT.md) | 94 selected contracts: 47 spreads and 47 totals across 47 games, one date. | Four economic slots unscored. Do not inspect any selected outcomes before Dec 2 04:00 PT **and** all are terminal; independently authenticate identities and rules before grading. One date is descriptive only. |
| [R138 CBB balanced width](../round_138/REPORT.md) | 92 selected contracts: 47 spreads and 45 totals. Two book batches failed and one ticker violated the specified tiebreak. | Four slots unscored. Its own protocol permanently excludes this incomplete, defective cohort from inference; it was already reported as such in R138. Retain receipts; after Dec 2 04:00 PT, all-terminal and independent rule/identity checks, any grade is descriptive only. |
| [R139 V1 nested totals](../round_139/REPORT.md) | Literal rule-text equality rejected all 375 candidate pairs; 0 qualified. | No selected contracts to settle; its settlement slots cannot produce a result. Zero qualification does not establish market efficiency. |
| [R139 V2](../round_139/PREREG_V2.md) | Zero Dec 2 target books requested at capture. | No selected contracts to settle; availability at that time is not proof they never list. |
| [R139 V3](../round_139/REPORT.md) | 94 pairs, 47 games, one exposed date; 0 positive fee-proxy minimum margins. Two stressed legs per pair remained affordable for 88 pairs. | Two settlement slots unscored. No selected outcomes before Dec 2 04:00 PT **and** all terminal **and** independent identity/official-rule review keyed to cohort hash. This slate is exposed; one date cannot qualify for inference or promotion. |

R139 V3's screening code used a separately committed pre-capture protocol, but receipt completeness, venue clock, official terms and fills remain unauthenticated. V1 and V2 are no-enrollment reports, not settled tests. R138 is already inferentially disqualified; no receipt or prereg was changed. All protected main-loop and lane holdouts remain sealed on their own schedules, including the separately identified Dec 8, Dec 11 and Dec 22 restrictions. C1.8 is still **OPEN / SPEC**: CBB adaptations are not its frozen NBA/NFL/NHL test. No shared claim status or model is changed.

## What the middle must overcome

For compatible full-game binary contracts at the lower and upper thresholds, buying the lower YES and upper NO pays `1 + indicator(both win)` dollars. Thus the break-even chance of both winning equals `ask_yes + ask_no + fee_yes + fee_no − 1` when this lies in [0,1]. This is the negative of R139's published conditional floor, not an independently estimated chance.

[Quote-only arithmetic](price_floor_math.py) recomputed each recorded fee proxy and verified all 94 published bounds from the frozen, outcome-free cohort. The required middle probability was **6.47% minimum, 13.33% median, 18.25% mean and 98.14% maximum**; 94 pairs span only 47 games and one date. In the 88 pairs eligible for a 1¢ stress on each leg, the mean required chance rises from **12.81% to 14.80%**. The 88-pair mean cannot be compared with the 94-pair mean as a stress effect because the denominator differs. This is a descriptive transformation of previously reported quotes; no inferential test ran and there is no CI or measured middle frequency. Nonbinary settlement, actual simultaneous fills, exact venue fees and independent event and rule verification could invalidate the simplified payoff relation. No claim of an executable opportunity follows.

## Scoreboard

| Sport / market | Newly settled | Model / ask log loss, calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NCAAB totals / spreads | 0 | Unknown: no independent forecast and no inspected outcomes | Unknown / unknown |
| Other sports / market types | Not assessed | Unknown | Unknown |

The earlier selected Nov 13–15 mixed-sport reference was 473 legs, model/ask log loss .375/.313 and hit/model/ask 89.6%/79.8%/90.6%; it is not an independent result from this round. Planned settlement slots across R137, R138 and R139 V3 total **10**, with **0 scored**; R139 V1 has two empty slots, and V2 no enrolled sample. The earlier reports' p=1/BH/BY=1 values are missing-test conventions, not observed p-values. This round built **0** 750x+ paper constructs, authenticated **0** maker payouts, and settled **0** for **0** hits; day-wide totals are unknown. Gross break-even joint chance is **0.133333% at 750x** and **0.100000% at 1000x**; actual joint chance and fill-price EV are unknown.

The proposed new [OURS] depth-imbalance idea and falsifier are in [PREREG.md](PREREG.md) as a sketch only. The explicit round-only write boundary prevents edits to the shared playbook, claims registry, integration map, class outline, engine and feature universe. A later authorized editor should reconcile those files under the playbook lock; no new claim has been filed or feature wired. The broad main-round archive and all lane reports were not exhaustively reviewed. No protected raw pool or outcome was opened, and no bet, order, RFQ, venue ticket, deletion, protected-service edit or push occurred.
