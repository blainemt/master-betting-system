# Head coach: R144 protected a formula, but the team is still not scoring

R144 caught ways a grader could silently accept the wrong frozen forecast. That was useful protection, but six synthetic checks did not train a team model, score a settled game, authenticate an ask or improve parlay EV. Drill the missing team-model construction while respecting the frozen studies: a coherent score distribution can eventually support every rung and same-game scenarios, but it is not evidence of a price edge.

**Verdict: NEEDS_FORWARD_DATA.** No real games, quotes, outcomes or economics were tested in this round. No model was trained on real data or promoted; the requested independent real-Kalshi-price test remains unfinished. Confidence is high that the five listed software tests passed; confidence in NBA prediction, calibration, execution and profitability is unknown.

## Existing preregistrations and capacity

- [R137 moneyline](../round_137/PREREG.md): **WAITING**, not scored or retired. Its five frozen target games are scheduled for Dec 2 ET. Four coefficient-by-side comparisons were planned. Current-season outcomes are sealed and the protocol requires separate outcome-access authorization. Full-game terms, exact side depth, price freshness and settlement remain unauthenticated.
- [R139 totals](../round_139/PREREG.md): **WAITING**, not scored or retired. Its frozen capture has 29 rungs on one Dec 1 ET game, with four planned coefficient-by-side comparisons. The protocol separately seals current-season outcomes. Native NO depth, freshness, contract rules and settlement remain unauthenticated; one game cannot supply a game-cluster confidence interval.

These are formal reports of two already-open preregs, **not scores or retirements**. Because two frozen cohorts remain unscored, the Dec 1 manager rule prohibits opening a third; this round therefore has no new `PREREG.md`, no target quote capture and no scoring of frozen outcomes. The user also forbids peeking at sealed holdouts. Neither waiting nor software development releases a seal or opens capacity. R138/R140 were already reported as empty and closed in R141, not negative economic results. Zero economic comparisons were scored; the eight prior planned slots remain unscored. There are no observed effect sizes, CIs, p values or BH/BY q values to report.

## New offline team-score scaffold

[team_score.py](team_score.py) fits weighted ridge coefficients for team offense and opponent defense, home court and a signed rest difference. A recency-weighted, paired in-sample residual covariance drives a shared two-score simulation. One sample produces monotone strict-binary YES/NO tails for margin, total and each team total, and can represent same-game event intersections. Strictly pre-cutoff training availability, timezone-bearing timestamps, distinct team/game identity and bounded inputs are enforced in the library. [README](README.md) documents the API and limitations.

The implementation is **untrained and uncalibrated**: inputs were invented for software checks; no independent accuracy or market economics were measured. The score distribution is continuous and unbounded, its covariance is fitted in sample, the naive simulation can yield extreme 0/1 tails, and neither integer pushes nor venue void, overtime or settlement rules are represented. Source publication times and pregame rest cannot be authenticated by an input validator. There are no injury, pace, travel, consensus or roster features yet. The scaffold does not collect market rungs, verify depth or fill, schedule a watch, produce a ticket, or grant access to protected outcomes. Strict `>` events are not automatically equivalent to Kalshi contract terms.

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_team_score` passed **5/5** checks on fabricated records: duplicate/identity/score rejection, training cutoff and availability rejection, order-independent fit, deterministic shared samples and monotone complementary ladders, and malformed input rejection. This verifies only the behavior exercised by those fixtures, not data provenance, future forecast timing or real-world validity. No historical replay was used as a main test.

## Market scoreboard and parlay readiness

| Sport / market | Newly settled rows / games | Model versus ask log loss and calibration | Paper ROI at ask + fee / +1 cent |
|---|---:|---|---|
| NBA moneyline YES / NO | 0 / 0 | Unknown | Unknown / unknown |
| NBA totals YES / NO | 0 / 0 | Unknown | Unknown / unknown |
| NBA spread, team totals and other sports | Not assessed | Unknown | Unknown / unknown |

The previously exposed, selected Nov 13–15 mixed-sport reference had n=473, model/ask log loss **0.375 / 0.313**, observed/model/ask **89.6% / 79.8% / 90.6%**. It is not a new NBA game-line result. New independent graded legs in the 75–<85% and 85–<95% bands are **0 / 0**; corresponding calibration, ROI and CIs are unknown.

Round-built 750x+ paper constructs / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket counts, calibrated joint probability, actual payout-implied chance and transferable haircut are unknown. Gross breakeven joint chance is **0.133333% at 750x** and **0.100000% at 1000x**, before costs; no actual model-joint gap is measurable. The [scoreboard entry](SCOREBOARD_ENTRY.md) gives the same scope.

## Next drill

Keep R137 and R139 sealed; once their respective original windows, finality and separate access requirements are met, authenticate exact market rules, timestamps, side-specific ask/depth, frozen scenario inputs and settlement, then run each original score with game clustering, fees, +1 cent stress and its preregistered four-slot BH/BY correction. Report exact sign-flip sensitivity and broader adaptive multiplicity; neither tiny cohort meets the independent replication gate. After a legitimate grade or principled retirement opens lane capacity, preregister a genuinely independent forward multi-date test of a trained, timestamp-safe team model against native ask and midpoint on both sides, including calibration, log loss, Brier, realized fee-adjusted paper ROI and price stress. Authenticate data provenance, incorporate real lineup and schedule inputs, enforce exact contract settlement semantics and validate the score distribution's tails before any parlay joint claim.

Paper only; no bets, orders, RFQs, venue tickets, frozen datasets or protected processes were touched. Local commits only.
