# Round 27875 — NFL offensive touchdown dispersion: aborted

## Head-coach review

R27874's dispersion equation did not reliably beat Poisson for home soccer goals, and its unpriced, previously exposed history did not show a betting edge. Across this program, repeated status reports, recycled historical samples, weak comparators and missing price custody have not established executable value. The individual substantive review of every preceding round remains incomplete. Five potential drills and the selected team-touchdown equation are in the [preregistration](PREREG.md).

## Result: no score

The single registered test **aborted before team aggregation, forecasting or scoring**. The preregistered integrity gate requires a player identifier on every regular-season source row. A subsequent missingness-only diagnosis found **107 rows with missing player IDs**; there were **zero duplicate season/game/player rows**. Passing and rushing touchdown columns had no missing values. These counts alone do not show whether unidentified rows could contribute touchdowns or be safely excluded, and relaxing the rule after the attempt would change the protocol. No model forecast, Brier score, log loss, confidence interval, Holm p-value or predictive conclusion was produced. The one attempt is [recorded as ABORTED_UNSCORED](../../codex_manager/look_ledger/NFL_R27875_TEAM_TD_ABORT.jsonl), not a scored look; the input history was opened during validation and is exposed. Do not rerun this protocol by dropping rows or changing its gate.

The fixed experiment would have compared a negative-binomial probability for at least two team passing-plus-rushing touchdowns against a same-mean Poisson probability, with prior eight-game team history and walk-forward evaluation in 2024–25. This deliberately excludes defensive and return touchdowns and is not proven to match a Kalshi settlement definition. A future separate study would need a pre-specified way to establish the identity and completeness of these records, an eligible family and sample, and registration before any new test. This failure says nothing about which probability equation is better.

## Custody and checks

The [protocol](PREREG.md), [source hashes](inputs.sha256), and [planned ledger record](../../codex_manager/look_ledger/NFL_R27875_TEAM_TD_LOOK.jsonl) were committed as `1c804ba7b` before the attempt. The [scorer](study.py) and [synthetic tests](test_study.py) were committed as `5323fea9f` before the attempt. Three tests passed for the probability formulas, same-week isolation, and game bootstrap/Holm arithmetic. These tests do not establish source completeness. No frozen forward cohort was opened, no fwd_dec3 gate checked, no live database or protected process accessed, and no bets or orders placed.

The existing as-of A1/A3/A4 coefficient protocol remains formally unfit and unscored under its unchanged 30-slate and coverage gates; this neither waives nor retires it. The clock, NHL v2/v3 and player-line reliability work is documented in R27761, R27760 and alt-line R74. Broad regrading and individual reviews of all previous rounds were not performed in this one-item round.

## Scoreboard and parlay readiness

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the aborted attempt. Market log loss, calibration, ask-based paper ROI, joint ticket EV and fill evidence are unavailable. No priced 750x+ paper ticket or hit was produced. Fair gross break-even before costs is 0.1333% at 750x and 0.1000% at 1000x; this aborted test supplies no evidence of an edge. The shared scoreboard already has unrelated working changes; this entry is appended without staging them.

Free disk was approximately 5.6 GiB, below the 25 GiB trigger. This round produced no bulky derived files to compress; no files were deleted or taken from other processes.
