# Head coach: a clean-looking gain still needs clean inputs

Round 129 improved the baseline comparison but its last-three histories could silently skip games. This round propagates missing and invalid games through those histories. The drill exposed another weakness: San Antonio has different team codes in the two feeds, so the strict protocol rejects games where those codes disagree and resets the affected histories. That is a selective historical subset, not an authenticated repair. Next drill: preregister canonical team-code normalization and independently authenticate the schedule and clock source before running the fixed comparison again.

**Verdict: NOT_GO for model promotion; NEEDS_FORWARD_DATA for matched-price economics.** Rotation variability for 20+ points passes this round's *local developmental* gate; five comparisons fail. Confidence is moderate in the arithmetic on the constructed subset and low in generalization. Independently priced edge is unknown. The protocol was locally committed as `84281aa12` before the test. These seasons were exposed by earlier rounds; the current season and sealed pools were not opened.

## P12: strict union-history replay

The box and period-feed union contains 1,230 regular-season IDs per year. Shared IDs had 82, 82, 80, and 82 team/date/home mismatches in 2022–23 through 2025–26; an inspection of 2025–26 identified the `SAN` versus `SAS` code difference. Seven 2024–25 period-feed games were absent from box files. Invalid or discrepant games trigger team-history and team-keyed player-history resets, and eight clean team games and three observed player appearances are required. The counts of bad games were 91, 89, 134 and 157 by year, including the mismatches; the eight-game history requirement excluded 839, 836, 1,149 and 1,265 team sides. This approach can introduce selection bias, and matching two feeds does not prove schedule completeness. Player histories are keyed by team, a conservative restriction for traded players. [Audit and hashes](audit.json); [reconstruction](build.py).

The historical minute format remains unverified: older rows are whole minutes, later values often resemble minutes:seconds, and invalid seconds are excluded. Predictions are conditional on appearing, without availability or settlement treatment. Discovery contains 28,850 player-games. Validation contains 19,387 player-games in 1,458 distinct games; November 2025 has 1,136 player-games. The same fixed .01 penalty was used for baseline and challenger, residualization was fit on discovery only, and gain means baseline minus challenger log loss. Intervals cluster by game; date-cluster intervals are in [predictive.json](predictive.json).

| Floor | Added prior-three feature | LL gain [95% game CI] | BY q, 12 slots | Gate |
|---|---|---:|---:|---|
| 10+ | Rotation variability | +0.0000003 [−0.0000130, +0.0000135] | 1.000 | fail |
| 10+ | Largest win | −0.0000604 [−0.0001341, +0.0000131] | 1.000 | fail |
| 10+ | Largest loss | −0.0000013 [−0.0000596, +0.0000555] | 1.000 | fail |
| 20+ | Rotation variability | +0.0004149 [+0.0002283, +0.0006002] | 0.0037 | developmental pass |
| 20+ | Largest win | +0.0002794 [−0.0000594, +0.0006156] | 1.000 | fail |
| 20+ | Largest loss | +0.0003270 [+0.0000806, +0.0005716] | 0.2755 | fail |

For the rotation-variability 20+ comparison, 2024–25 and 2025–26 gains were +0.0002740 and +0.0005808, respectively; November 2025 gain was +0.0005130. The pooled date-cluster CI was [+0.0002330, +0.0006005]. The 20+ baseline/challenger log loss was .315180/.314765 and Brier .096520/.096398; observed rate 16.59%, baseline mean 16.93%, challenger mean 16.88%. For 10+, baseline log loss/Brier .516616/.172305 and observed/baseline mean 49.62%/49.61%. The win/loss features' failure differs from R129; sample selection and refitting differ, so this is not a clean causal attribution. BY includes six unavailable economic-side slots set to p=1; it does not correct previous adaptive searches. Bootstrap intervals condition on fitted parameters and do not capture all player/team dependence or source revisions.

An independent Newton-score implementation reproduced all six pooled gains within 2.6×10⁻¹⁰; it did not independently verify input histories or uncertainty intervals ([verification](verification.json)). No current-season final test, market-beating claim, or model change follows from this replay.

## Market and parlay scoreboard

Feature-matched NBA points independent forecasts versus sized Kalshi asks: **n=0**, model/market log loss and Brier, calibration against the market, fee-adjusted ROI and +1¢ ROI **unknown**. NBA game lines and other sports were not newly assessed. Per-contract fee in the prospective protocol is 0.07 × price × (1 − price). The input has neither executable price nor matched forward settlement, so the scoring comparison above is not an economic test. No new independently graded 75–<85% or 85–<95% model legs.

This round built **0** paper tickets of 750x+; 0 maker-priced, 0 known positive-EV, 0 settled and 0 hits. Whole-day ticket counts and realized returns are unknown. Gross break-even hit chances are 0.133333% at 750x and 0.100000% at 1000x; calibrated joint probability, actual maker payout and the model-to-break-even gap are unknown. No 99%-versus-50% executable gap was established.

Next round: define and freeze team-code equivalence before examining results, authenticate clock units and an independent full schedule, then reconstruct histories. Add prospective pregame forecast custody, timestamped sized native asks and settlement before any claim of market edge; compare both sides after fees and +1¢ stress. Paper only; no RFQs, orders or bets. No sealed pool, frozen list, live process or model was changed.
