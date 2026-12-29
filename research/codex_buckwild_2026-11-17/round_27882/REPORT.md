# Round 27882 — team-specific halftime comeback probability

## Head-coach review

R27881 enforced its data gate and correctly stopped before scoring, but the work still produced no predictive or economic result. The longer program has repeatedly reused exposed outcomes, compared against weak baselines and lacked quote custody; none of that proves a betting edge. Individual substantive critiques of every prior round remain unfinished. This round's [preregistration](PREREG.md) lists five drills and selects a team-specific comeback equation for Blaine's B-MAT-07 script-conditional idea.

## Result: no reliable improvement

For Italian league matches where one team trailed at halftime, predict whether that team will draw or win at full time. The candidate shrinks that team's prior recoveries toward the earlier league recovery rate; the baseline uses that pooled rate alone. The test forecasts all matches on a date before learning from that date. Earlier seasons initialize history, and earlier evaluation dates update later predictions. The **432** evaluation matches comprise 223 in 2023–24 and 209 in 2024–25; **134/432 (31.02%)** recovered. Mean candidate probability was **29.34%**, versus **28.56%** for the baseline. The evaluation is out of fit by date, but the historical archive is exposed, not a blind prospective holdout.

| Metric | League baseline | Team candidate | Candidate − baseline | 95% game-bootstrap CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.214752 | 0.213028 | −0.001724 | [−0.005599, +0.001832] | 0.7235 |
| Log loss | 0.621144 | 0.617517 | −0.003627 | [−0.012449, +0.004517] | 0.7235 |

Lower is better. Neither comparison survives the registered two-test Holm correction; there is no supported improvement on this test. Intervals use 5,000 game resamples and are not adjusted for multiplicity, repeated teams, dates, fitted-history uncertainty, source revisions or the large adaptive research program. This is not a causal measure of team resilience. The inclusive 70–90% candidate band has zero forecasts, so its reliability is unavailable.

The archive has ten missing 2024–25 finals, excluded as specified before scoring, potentially biasing the result; all four seasons otherwise passed the fixed schedule and coverage rules. Halftime was inferred 0–0 only for 0–0 finals, which are tied and cannot enter this trailing-team study. Retrospective halftime records lack independent live receipt timestamps. There are no matched Kalshi asks, fees, depth, fills or settlement rules, so market log loss, paper ROI and executable edge cannot be assessed. No model is promoted or wired live.

## Custody, checks and remaining work

The [protocol](PREREG.md), [input hashes](inputs.sha256), and [planned look](../../codex_manager/look_ledger/SOCCER_R27882_COMEBACK_LOOK.jsonl) were committed as `00a4d7975` before scoring. The [scorer](study.py) and [synthetic tests](test_study.py) were committed as `45f634f7c` before the one attempt. Four tests passed for same-day isolation, equation arithmetic, score/ Holm behavior, schedule validation and missing finals. The [result](results.json) and [scored look](../../codex_manager/look_ledger/SOCCER_R27882_COMEBACK_SCORED.jsonl) record the first identified scored look on this family and Italian match sample; R27881's distinct study remains aborted. This test does not repair or rerun that protocol.

The existing as-of A1/A3/A4 coefficient protocol remains formally **unfit and unscored** under its unchanged 30-slate and coverage gates; those gates were not checked, waived or retired. Previously completed live-clock, NHL and player-line work is reported in R27761, R27760 and alt-line lane R74. This single-item round did not broadly regrade settled legs, and no sealed outcomes, fwd_dec3 gate, live database, real-bet file, placement code or protected process was accessed. No bet or order was placed.

No priced 750x+ paper ticket or hit was produced; joint probability and fill-adjusted EV remain unknown. Gross fair break-even probabilities before costs are 0.1333% at 750x and 0.1000% at 1000x. The [scoreboard entry](SCOREBOARD_ENTRY.md) records this result; unrelated pre-existing edits to the shared scoreboard are not included in the commit. Disk has roughly 22 GB free, below the requested 25 GB threshold; this round produced no bulky derived files of its own to compress, and no files were deleted.
