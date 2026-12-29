# Head coach: a useful measurement drill still is not a betting model

Round 133 measured a worst-case bound that expanded mechanically with the number of listed players, and its fatigue cell had no observations. Those results did not show how large actual reconstruction changes were. This round deliberately removed seconds from recorded clocks and measured the change in a rotation statistic, including a feasible back-to-back comparison. That is a more concrete check, but it still uses incomplete, previously examined data. Next drill: obtain complete, independently verified second-level official boxes and an authenticated game schedule, then test whether better historical labels improve a frozen pregame forecast against an executable ask. Stop calling input precision a priced edge.

**Verdict: NOT_GO for model promotion; NEEDS_FORWARD_DATA for executable economics.** The [preregistration](PREREG.md) was committed as `b770d64b644bbe54a2646caf37a1660740e22fdf` before the test. Confidence is moderate in the calculated changes for this recorded feed, low in generalization to complete official rosters, and unknown for forecasting or profitability. Neither 2026–27 nor named sealed holdouts were read.

## What was tested

On each listed team-game, calculate the share of recorded team minutes held by the five most-used players. Treat the source's later-season `minute.second` fields as the reference, then deliberately floor each recorded player's seconds and calculate that share again. This is **synthetic truncation of recorded data**, not a verified reconstruction of the earlier feed or proof of true official clock error. The source has previously shown missing and unresolved appearances. Both reconstructed and reference totals omit any such player. We required plausible, mutually consistent team clocks and reciprocal game records, but those checks do not authenticate a complete roster or exact seconds. Context refers to the completed game and is available only after that game, not before it.

The exposed 2024–25 discovery season contains 1,169 accepted games, and exposed 2025–26 validation has 1,157; 54 and 73 source games respectively were rejected by the registered checks. The venue-independent observed-game spine is not an authenticated full schedule; the back-to-back indicator may be wrong if a team game is missing. Neither season is a fresh independent holdout. Differences and intervals below are **percentage points of top-five recorded-minute share**, not hit rates, forecast error, ROI or probabilities. Groups count team-games; both teams in the same game are clustered together.

| Validation comparison | Team-games, first / second | Mean absolute synthetic error, first / second | Difference [95% game-cluster CI] | Local BY q |
|---|---:|---:|---:|---:|
| 20+ point blowout vs 0–5 point game | 536 / 564 | 0.454 / 0.373 | +0.082 [+0.050, +0.113] | .000735 |
| Played previous calendar day vs 3+ days since previous observed game | 414 / 438 | 0.396 / 0.416 | −0.020 [−0.056, +0.017] | 1.000 |
| Fifth/sixth player tied in floored minutes vs gap ≥3 minutes | 346 / 1,034 | 0.314 / 0.446 | −0.132 [−0.161, −0.103] | .000735 |

The corresponding discovery differences were +0.117, +0.007 and −0.122 percentage points. The 2025 November subset, descriptive only, gave +0.043, −0.045 and −0.148. Date-cluster intervals and signed errors are in [results](results.json); the two local descriptive passes have both date and game intervals excluding zero in the same direction and match discovery. The rest contrast fails its fixed gate. All three comparisons ran. BH and BY cover six preallocated slots: three measured contrasts and three unavailable priced tests assigned p=1. They do not correct the full history of adaptive research, and game/date clusters do not account for every repeated-player or team dependency.

The tied fifth/sixth group has **smaller measured aggregate share error** here; it can still conceal a change in player identity. This outcome does not contradict round 133's wider worst-case bound: an allowed range and a realized deviation answer different questions, and their samples and constructions differ. Blowout and tie groups can differ in roster size and other composition, so the contrasts are not causal coaching or fatigue effects. The neighboring simulator lane's selected official-box experiment supports a separate conditional imputation idea, not authentication of these whole-season rows.

[Study code](study.py) checks source hashes and the pretest commit; [verification](verification.json) independently recalculated 300 sampled team-game errors and all six seasonal point differences, maximum arithmetic discrepancy 2.3e−16 percentage points. It did not independently verify the raw providers, all exclusions, schedule, clustering, bootstrap intervals or quote custody. The compressed [slice](clock_slice.csv.gz) contains only the registered historical team-game fields.

## Market and parlay readiness

| Sport / market | Independently frozen model vs native ask log loss, calibration | Fee-adjusted paper ROI at ask / +1¢ |
|---|---|---|
| NBA player props | Unknown; 0 feature-matched independent settled priced legs | Unknown / unknown |
| NBA game lines | Unknown; 0 feature-matched independent settled priced legs | Unknown / unknown |
| Other sports and markets | Not newly assessed | Not newly assessed |

The previously reported selected mixed-sport Nov 13–15 benchmark is **473 legs**, model/ask log loss about **0.375 / 0.313**, and hit/model/ask **89.6% / 79.8% / 90.6%**. It is not a new result or an independent test of this feature. New independently graded legs in model bands 75–<85% and 85–<95%: **0 / 0**, with calibration and ROI intervals unknown. No new blend weight can be estimated.

This round built **0** paper 750x+ tickets and observed **0** actual maker fills and **0** paper hits; whole-day counts are unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before fees. The model joint chance, maker fill haircut, payout-implied chance on a real ticket, and joint-to-breakeven gap are unknown. No executable 99%-versus-50% opportunity was established. No model, feature, ticket rule, order, RFQ or wager was promoted or placed.

## Next drill

Acquire a multi-season official source with stable player IDs and exact seconds, retaining sub-minute appearances and source revision timestamps. Independently reconcile every dated game and team-clock total, and quantify missingness and any effect on actual rotation forecasts using a fixed chronological replay. Separately precommit feature-matched pregame forecasts before future games and match timestamped native side asks, displayed size and final settlement. Compare model versus market proper scores and fee-adjusted paper returns, including the registered +1¢ stress and game clustering. Only a separately preregistered prospective OOS gate can justify promotion.

Original open claim: **the size and direction of rotation-share error after rounding may vary with substitution depth even when the fifth/sixth tie is less harmful in aggregate**. A complete, independent exact-clock sample where measured errors do not vary by predeclared depth, or reverse consistently, falsifies the corresponding direction. This claim remains untested as a market or prediction improvement.
