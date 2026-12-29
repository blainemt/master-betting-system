# Round 27886 — first- and second-half scoring dependence

## Head-coach review

R27885 found no reliable gain for its halftime draw model, and its unpriced, exposed history could not answer whether a bet has value. Earlier rounds repeatedly recycled outcomes, used weak controls or treated status messages as progress; the individual substantive critique of every preceding round remains unfinished. This round's [preregistration](PREREG.md) considered six drills and chose one joint-period equation, with its boundaries fixed before scoring.

## Result: no reliable improvement

For Portuguese top-division matches, the event is **at least one goal in each half**. The baseline multiplies expanding historical first-half and second-half scoring probabilities. The candidate shrinks the expanding historical joint rate toward that product. Both use only matches on earlier dates; the 2021–23 seasons initialize history, and earlier matches in the 2023–25 evaluation seasons update later predictions. This addresses dependence between non-overlapping periods, not the arithmetic overlap between a half and a full game tested in R27868.

| Metric | Independent product | Joint shrinkage | Candidate − baseline | 95% match-bootstrap CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.248402 | 0.248337 | −0.000065 | [−0.000370, +0.000244] | 1.000 |
| Log loss | 0.689950 | 0.689820 | −0.000130 | [−0.000743, +0.000491] | 1.000 |

Lower is better; neither comparison met the registered improvement rule. The test covered **612 matches**, with 334 joint events (**54.58%**); 170 of 306 in 2023–24 and 164 of 306 in 2024–25. The product averaged **52.98%** and the candidate **53.36%**. A first-half goal occurred in 424/612 matches, versus a mean forecast of 68.19%; a second-half goal occurred in 484/612, versus 77.69%. There were no candidate forecasts in the inclusive 70–90% band.

The archive was already exposed by earlier work; chronological out-of-fit forecasts are not a blind prospective holdout. The baseline and candidate are league-wide and ignore teams and lineup information. The 5,000 whole-match bootstrap intervals are unadjusted and do not separately account for recurring teams, shared dates, training-history uncertainty, revisions or the large adaptive search. Holm covers the two declared loss tests. Source receipt times and settlement rules were not independently authenticated. No matched Kalshi asks, fees, depth or fills were available, so market loss, ask-based ROI and executable edge remain unknown. Nothing is promoted or wired live.

## Custody and checks

The [protocol](PREREG.md), [input hashes](inputs.sha256) and [planned ledger record](../../codex_manager/look_ledger/SOCCER_R27886_HALVES_JOINT_LOOK.jsonl) were committed as `92ecf989b` before this test. The [scorer](study.py) and [synthetic tests](test_study.py) were committed as `5c8871767` before the single run. Three synthetic tests passed, covering same-date isolation, the registered arithmetic, schedule and score validation, and identical-probability scoring. All four archived seasons had 306 usable games; 78 missing halftime scores were logically inferred 0–0 from 0–0 finals, 38 in evaluation. Source hashes, coverage and full results are in [results.json](results.json).

The [scored ledger record](../../codex_manager/look_ledger/SOCCER_R27886_HALVES_JOINT_SCORED.jsonl) records the first identified look for this family and the **second of three** for the Portuguese 2023–25 sample after R27885. Older unindexed research cannot be ruled out. The existing A1/A3/A4 as-of coefficient protocol remains formally unfit and unscored under its unchanged 30-slate and coverage gates; this round neither checked, waived nor retired them. The clock, NHL and 70–90% player-line queue items have earlier reports in R27761, R27760 and alt-line R74. This one-item round did not broadly regrade all settled legs. No fwd_dec3 gate, sealed outcome, live database, real-bet file, placement code or protected process was accessed; no bet or order was placed.

The scoreboard entry records the unpriced result. No priced 750x+ ticket, verified fill, joint fill-adjusted EV or paper hit was produced. Gross fair break-even before costs is 0.1333% at 750x and 0.1000% at 1000x; this study establishes neither. Free disk was approximately 5.4 GiB, below the 25 GB trigger. This round created no bulky derived files to compress; no other process's files were changed and nothing was deleted.
