# Head coach: R141 built a guardrail, not an edge

R141 correctly blocked incomplete settlements and false one-game confidence intervals, but its +1¢ ROI holds the original selection fixed even though R139's capture protocol also says to repeat the screen at the stressed ask. That distinction can change the population being evaluated. This round drills that ambiguity; it does not test a market hypothesis or establish a model improvement.

**Verdict: NEEDS_FORWARD_DATA.** Two existing frozen cohorts remain unscored and sealed, so the Dec 1 close-as-many-as-you-open rule forbids opening another lane prereg. No new PREREG.md or prospective capture was created. The rule allows formal reporting without equating that to a score. The requested new real-price economic test, trained team-level model and full-universe watch remain unfinished.

## Existing preregistrations: formal disposition

- [R137](../round_137/PREREG.md), schedule load versus native moneyline asks: **WAITING**. Five frozen games, four planned scenario-by-side tests; zero scored. Its current-season outcomes remain sealed absent separate authorization. Side depth, quote freshness, exact rules and execution are not authenticated. Do not backfill, grade or retire it merely because it is waiting.
- [R139](../round_139/PREREG.md), short-rest count versus native total rungs: **WAITING**. Twenty-nine frozen rungs in one game, four planned scenario-by-side tests; zero scored. Its protocol separately seals current-season outcomes. One game cannot support an independent game-cluster CI; native NO depth, freshness and settlement rules are unverified. Do not backfill, grade or retire it merely because it is waiting.
- R138 and R140 were already formally closed as empty one-shot captures in [R141](../round_141/REPORT.md); neither is a negative economic test.

## Synthetic stress drill

[stress_diagnostic.py](stress_diagnostic.py) compares two distinct quantities: fixed-entry stress (original positive-edge selections at the worse ask) and rescreened stress (reapply the positive-edge threshold using the worse ask and recomputed `0.07 × ask × (1 − ask)` fee). Both are useful but answer different questions. For an invented YES forecast of 53% and ask of 51¢, the original fee-inclusive threshold is 52.7493¢, while at a 52¢ stressed ask it is 53.7472¢: the original screen passes and the stressed screen fails. An empty stressed selection has undefined ROI, not zero. A price reaching $1 is excluded and counted; voids are excluded; incomplete settlement manifests fail closed.

Five synthetic unit tests passed: marginal selection removed, empty rescreened ROI, invalid $1 stress, void/incomplete manifests, and NO-side settlement complement. Run with `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_142 -p 'test_*.py' -v`. Inputs were entirely invented; this is not a real-data test, executable-price verification, or an end-to-end authenticated grader. The diagnostic imports R141's validator and inherits its limitations; it does not verify independent provenance, identity, timing, settlement, quote size or permission. It must not be used on sealed outcomes. Before an authorized grade, independently resolve and disclose the prereg's screening interpretation and report both quantities if appropriate, without changing the frozen protocol; implement the remaining required intervals and multiplicity checks.

## Scoreboard: this round

| Sport / market | Newly graded rungs / games | Model / ask log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA totals YES / NO | 0 / 0 | Unknown; no authorized outcomes | Unknown / unknown |
| NBA moneyline YES / NO | 0 / 0 | Unknown; no authorized outcomes | Unknown / unknown |
| NBA spreads, team totals; other sports | Not assessed | Unknown | Unknown |

Economic inference tests scored **0**, four each remain planned in R137 and R139; effect sizes, CIs, p-values and BH/BY q-values are unavailable. The previously reported selected mixed-sport Nov 13–15 reference has n=473, model/ask log loss **0.375/0.313** and observed/model/ask **89.6%/79.8%/90.6%**; it is not a new or NBA game-line result. Newly graded legs at 75–<85% / 85–<95%: **0 / 0**, with hit rate and ROI interval unknown.

Round-built ≥750x paper tickets / authenticated maker payouts / positive-EV tickets / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Day-wide counts, joint chance, payout-implied chance and fill haircut are unknown. Gross break-even before costs is **0.133333% at 750x** and **0.100000% at 1000x**; no calibrated ticket joint is available to measure an edge.

## Next drill

Preserve the two cohort seals. When an existing protocol actually permits grading, obtain independently authenticated final settlements and rule/price provenance, complete the original game-cluster inference and date-cluster sensitivity, then score every planned cell and correct for the actual multiplicity family. Only after the lane has fewer than two unscored frozen cohorts, preregister a real-price prospective NBA game-line study and build a trained timestamp-safe model and all-rung paper watch. No bets, orders, RFQs or venue tickets were placed; protected services and frozen data were untouched.
