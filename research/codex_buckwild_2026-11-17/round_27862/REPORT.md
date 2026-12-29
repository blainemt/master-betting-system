# Round 27862 — opponent-adjusted home scoring

## Head-coach review

R27861 made the right call to abort when the source failed its coverage gate, but it produced no forecast result. The run of unpriced historical studies has not demonstrated an executable edge, and repeatedly comparing against elementary baselines can flatter progress. Individual substantive critiques of every earlier round remain unfinished. Five possible drills and this round's selected equation are recorded in the [preregistration](PREREG.md).

## Result: no supported improvement

A fixed opponent-concession adjustment **did not improve** the attack-only baseline for predicting a home team to score at least twice. The candidate was worse on both metrics, but neither comparison is statistically distinguishable from zero by the registered test. The experiment scored **582 matches** across 195 dates, 276 in 2023–24 and 306 in 2024–25; the other 30 matches lacked the required earlier team history. Historical information stops at least two UTC dates before each target match; earlier evaluation-season games may update later forecasts. These archived matches were previously exposed, so the split is chronological out-of-fit research, not an untouched prospective holdout.

| Metric | Attack-only | Opponent adjustment | Candidate − baseline | 95% match-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.240511 | 0.241260 | +0.000748 | [−0.003152, +0.004707] | 1.000 |
| Log loss | 0.674353 | 0.676557 | +0.002204 | [−0.006548, +0.010996] | 1.000 |

Lower is better. Mean predicted probability was **40.22%** baseline and **40.23%** candidate, versus **43.64%** observed. The candidate's inclusive 70–90% band had seven matches: mean forecast **75.43%**, observed **57.14%**. That small, selected band is descriptive and does not establish a haircut. Intervals resample whole matches 5,000 times; they do not separately capture repeated teams or dates, fitted-history uncertainty, revisions, or the wider adaptive search. The simple Poisson and league-average assumptions omit lineups and other factors; failure of this fixed adjustment does not establish that opponent defense is irrelevant.

No authenticated matched Kalshi asks, settlement terms, fees, depth or fills were available. Market log loss, ask-based paper ROI, executable edge and prospective performance are unknown. Nothing is promoted or wired live.

## Custody and verification

The [protocol](PREREG.md), [input hashes](inputs.sha256), and [planned look](../../codex_manager/look_ledger/SOCCER_R27862_OPP_DEFENCE_LOOK.jsonl) were committed as `4a278305c` before scoring; the [scorer](study.py) and its four passing synthetic tests were committed as `4a70e1302`. Tests cover the probability formula, the two-day history boundary, rejection of an invalid league schedule, and scoring/Holm arithmetic. Input hashes and complete ordered league schedules passed the registered checks. Exact [results](results.json) and the [scored ledger record](../../codex_manager/look_ledger/SOCCER_R27862_OPP_DEFENCE_SCORED.jsonl) preserve the one exploratory look. This is conservatively the third broad home-scoring feature look following R27845 and R27850, so that family is closed; the overlapping French 2023–25 match sample has two identified broad looks. Do not reopen a closed family by changing league or window. Older unindexed work cannot be ruled out.

The as-of A1/A3/A4 coefficient prereg remains formally unfit and unscored under its original 30-slate and input-coverage gates; this report does not waive or retire it. The prior clock, NHL and 70–90% reliability work is in R27761, R27760 and alt-line lane R74. No fwd_dec3 gate check, sealed outcomes, live databases, real-bet data, placement code or protected processes were accessed; no bet or order was placed.

## Scoreboard and limits

The [scoreboard entry](SCOREBOARD_ENTRY.md) records this model-only comparison. No priced 750x+ paper ticket, verified fill, joint probability, paper ROI or new hit was produced. Gross break-even before costs is 0.1333% at 750x and 0.1000% at 1000x; this experiment establishes no ticket edge. The shared scoreboard already contains other processes' uncommitted edits, so this round's entry is appended there but only its separate portable entry is included in the commit. This single-item round did not regrade all settled legs or provide individual critiques of all preceding rounds. Disk was under 25 GiB free; this round produced no bulky derived files to compress and deleted nothing.
