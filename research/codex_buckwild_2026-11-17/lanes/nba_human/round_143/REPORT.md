# Head coach: R142 improved the grader, but validation still has blind spots

R142 built a score-agreement guard and correctly waited for four unfinished cohorts. That was progress on process, not evidence of an edge. Its scorer still accepts internally inconsistent event and settlement metadata in synthetic tests. Drill the complete provenance and rules gates before asking for or scoring target outcomes; then score the frozen slates only after their original gates.

**Verdict: NEEDS_FORWARD_DATA; confidence high for the deterministic mock checks, unknown for real-cohort correctness and profitability.** As of Dec 1, 2026, 4:20 AM PT, none of R137–R140 has reached its original post-tip outcome gate. This round formally reports four previously open preregistrations, opened **zero new economic preregistrations**, scored **zero economic tests**, and promoted nothing. Formal status reports are not scores or closures. The four remain open; none was retired. The old requirement to score a real-price outcome was not met because the newer cohort cap and unexpired gates prevent an honest score.

| Prior study | Previously frozen sample | Earliest registered gate PT | Status |
|---|---:|---|---|
| [R137 adjacent NBA ladders](../round_137/REPORT.md) | 286 priced pairs, 8 games | Dec 2, 4:00 AM | WAITING; verify all venue outcomes and matched settlement rules after the gate. |
| [R138 recovery and altitude](../round_138/REPORT.md) | 1 physical game, 4 factor/side rows | Dec 2, 1:30 AM | WAITING; factor rows overlap and one date is inadequate for inference. |
| [R139 prior-game script](../round_139/REPORT.md) | 4 physical games, 8 factor/side rows | Dec 2, 4:00 AM | WAITING; check identity and rules as well as outcomes. |
| [R140 starter workload and totals](../round_140/REPORT.md) | 5 games | Dec 2, 4:00 AM | WAITING; R141 flagged its original grader's weak finality check. |

These times are necessary conditions, not guarantees that a game or venue market has settled. This round did not fetch any target outcome, new target quote, or sealed holdout. The R137 pregame screen previously reported zero positive fee-adjusted lower bounds among 286 pairs; it is not a settled outcome or proof of executable liquidity. No new model-versus-market loss, calibration, effect size, confidence interval or paper ROI can be calculated here.

## Offline scorer challenge

The [audit plan](PREREG.md) and [coaching board](COACH_PROMPTS.md) were committed as `af7440c01` before the mock checks. This plan opened no economic study. [Synthetic tests](audit_synthetic.py) called R142's `validate` function directly with fabricated JSON; [results](audit_synthetic.json) record all five cases. The valid baseline was accepted, and a venue result contradicting the final game score was rejected. Three altered mock inputs were also accepted: a contradictory `event_ticker`, inverted ESPN home/away labels, and rules rewritten from full-game including overtime to first-half excluding overtime. Thus the validator by itself checks neither those metadata fields nor contract terms. It correctly checks the ticker string, team abbreviation set, normal final status, untied scores, binary final settlement and consistency between result and expected winner.

This does **not** show any real market is wrong: the input examples are invented, and original capture and independent review can provide evidence outside this function. Some inconsistencies may be impossible in a genuine venue response. Nor do these mock cases establish actual settlement ambiguity or probability of misgrading. They show that the scorer must not be treated as a complete independent identity and terms gate. R142's own eight synthetic checks still pass. Four predeclared adverse mock cases were attempted, three exposed missing checks and the score-disagreement control was rejected; no BH/BY correction is applicable to mock software checks, and no economic hypothesis was tested.

## Next drill

Before fetching outcomes, verify each captured row's exact event, market, team, home/away role and rule version using the original pregame receipts and an independent contemporaneous source. Distinguish local archive consistency from independent historical authentication; current rules alone do not establish past rules. Enforce a fail-closed gate for missing or conflicting evidence. After the original time gate and authentication, verify official finality and settlement for every frozen row, retain missing, void and disputed observations and apply the original six- or twelve-slot multiple-testing family, +1¢ stress, fee proxy and game/date clustering. The seven-day validation windows cannot themselves meet the original ten-date inference gates. Do not silently replace those gates or inspect Dec 8–14 or any other protected pool.

## Scoreboard and parlay readiness

| Sport / market | Newly scored games | Model / ask log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA winner: R138–139 | 0 | unknown / unknown | unknown / unknown |
| NBA total: R140 | 0 | unknown / unknown | unknown / unknown |
| NBA spread, total and points ladder: R137 | 0 | unknown / unknown | unknown / unknown |
| Other sports and markets | not assessed | unknown | unknown |

The selected Nov 13–15 mixed-sport background is 473 legs, model/ask log loss approximately .375/.313, and hit/model/ask 89.6%/79.8%/90.6%; it is not a fresh or sport-specific score. Round-built 750x+ constructs / authenticated maker payouts / proven positive-EV constructs / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Day-wide counts, calibrated joint chance, actual fill and haircut are unknown. Before costs, break-even is **0.133333% at 750x** and **0.100000% at 1000x**. No executable 99%-versus-50% opportunity is claimed.

No bets, orders, RFQs or tickets; no production model changes. The shared logs already contain unrelated uncommitted changes; only this round's files are committed. The scoreboard and feature entries are also preserved as round-owned files.

VERDICT_SUMMARY: NEEDS_FORWARD_DATA; four existing cohorts reported waiting, zero new economic preregs, zero economic tests, three of three synthetic metadata/terms challenge cases accepted, no promotion; confidence: high for synthetic checks, unknown for economic edge.
