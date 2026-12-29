# Round 27854 — WNBA joint team-scoring equation

## Head-coach review

R27853's recency comparison missed its improvement gate; its changing effective prior also muddled the comparison. The long string of exposed, unpriced historical tests has not shown an executable edge. Five possible drills and this round's one selected idea are in the [preregistration](PREREG.md). Individual substantive critiques of every earlier round remain unfinished.

## Result

A shrunk historical covariance adjustment to the product of two team-scoring probabilities **did not meet the registered improvement criterion**. The synthetic joint event is both WNBA teams scoring at least 80 points, including overtime. Team probabilities use each team's previous up to ten eligible games; the correction uses up to 200 earlier games. All histories stop before the target's UTC date. Earlier evaluation-season games update later predictions. No parameter was fitted to the target game.

The test scored **519 games**, 239 in 2024 and 280 in 2025; teams without five previous eligible games were excluded. The baseline averaged **33.49%**, the candidate **35.32%**, and the event occurred in **37.57%** of games. The candidate's inclusive 70–90% band has four games, average forecast **70.68%**, one hit; it is much too small for a reliability conclusion.

| Metric | Independent baseline | Candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.248261 | 0.247546 | −0.000715 | [−0.002295, +0.000866] | 0.3783 |
| Log loss | 0.697647 | 0.693943 | −0.003705 | [−0.007738, +0.000380] | 0.1432 |

Lower is better. The unadjusted intervals resample whole games 5,000 times; Holm adjusts the two prespecified comparisons. Neither interval excludes zero and neither adjusted comparison passes. The covariance correction can also absorb marginal probability error, so this test cannot identify a true dependence mechanism. The seasons were previously exposed and the comparison is prequential historical research, not a blind prospective holdout. Repeated teams, dates, uncertainty in the historical fit, provider revisions and the broader adaptive search are not separately represented in the intervals.

The original archived provider files contain standard regular-season finals plus other competition types. This study checked the exact standard-final counts and excluded All-Star, Commissioner's Cup, and neutral-site games. The preceding WNBA totals study used an invalid cohort; this is a different target and equation, and its overlapping games count as an earlier sample look. Following initial registration, an outcome-free metadata check identified one neutral game in each of 2024 and 2025. The preregistration was clarified and committed **before scoring** to count standard finals before excluding those games. No source outcomes were used to select the correction or revise the protocol in this round.

No authenticated matched Kalshi asks, fees, settlement terms, depth or fills were available. Market log loss, ask-based paper ROI, execution edge and prospective performance are unknown. No model is promoted or wired live.

## Custody and verification

The [protocol](PREREG.md), [input hashes](inputs.sha256) and [planned look](../../codex_manager/look_ledger/WNBA_R27854_JOINT_LOOK.jsonl) were committed as `f5f4ec905`, with the count clarification committed as `4b715cda7`, before scoring. The [implementation](study.py) and [synthetic tests](test_study.py) were committed as `4e683e793`; all three tests passed for date isolation, competition-type rejection and score arithmetic. [Results](results.json) and the [scored ledger record](../../codex_manager/look_ledger/WNBA_R27854_JOINT_SCORED.jsonl) preserve the result. This is the first identified look on this family and the second overlapping broad 2024–25 WNBA match-sample look; earlier unindexed work remains possible. A new season or window does not reset a family cap.

The original as-of A1/A3/A4 coefficient protocol remains unfit and unscored under its existing 30-slate and coverage gates. No fwd_dec3 gate check, sealed outcome, live database, real-bet data, protected process or placement code was accessed; no bets or orders were placed. Free disk was below 25 GB and fluctuated sharply during the round; the round created no bulky derived file eligible for compression, and no files were deleted or other processes' files altered.

## Scoreboard and parlay readiness

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the model-only result. No priced 750x+ paper ticket, fill-adjusted joint estimate, paper ROI or new hit was produced. Gross fair break-even before costs is 0.1333% at 750x and 0.1000% at 1000x. The requested comprehensive regrade of settled legs was not performed in this single-item round.
